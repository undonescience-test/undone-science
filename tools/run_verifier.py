#!/usr/bin/env python3
"""Run a problem's verifier on a submission and read its verdict.

Usage:
    python tools/run_verifier.py PROBLEM_DIR SUBMISSION_DIR --data DIR [--hidden DIR]
                                 [--out DIR] [--engine docker|local] [--expect pass|fail|not-scored]

Outcomes and exit codes:
    PASS        0   the verifier accepted the submission
    FAIL        1   the verifier rejected it
    FAULT       2   the verifier or the infrastructure broke (never the submitter's fault)
    NOT_SCORED  3   a benchmark checked without its hidden data (format only)
With --expect, the exit code is 0 if the outcome matches and 1 otherwise.

Stages (docs/CONTRACTS.md, "Stages"). A verifier that executes submitted code
must keep it apart from the process that decides, so up to three containers run
in turn, each started fresh:
    prepare  trusted, optional: writes /prep (no submission, no hidden data)
    run      untrusted, optional: executes the submission, writes /work
             (no /out, no hidden data); what it leaves is only data
    judge    trusted: reads /work and /prep as data, writes the verdict to /out
A problem whose verifier never executes submitted code declares
runs_submission_code: false and has only the judge.

Engines:
    docker  the real one: offline, read-only mounts, no capabilities, unprivileged user,
            resource limits from governance/parameters.yaml
    local   development only: runs the command on this machine with NO isolation.
            Paths in the command that start with a mount point (/verifier, /problem, ...)
            are rewritten to the real directories. Never use it on untrusted submissions.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, utf8_output, load_params, load_yaml, schema_errors, schema_validator  # noqa: E402

EXIT = {"PASS": 0, "FAIL": 1, "FAULT": 2, "NOT_SCORED": 3}
EXPECT = {"pass": "PASS", "fail": "FAIL", "not-scored": "NOT_SCORED"}
MOUNTS = ("problem", "verifier", "submission", "data", "hidden", "prep", "work", "out")
LOG_LIMIT = 20_000
TRIAL = re.compile(r"trial_\d{1,4}")
PROGRESS_SECONDS = 2.0
VERDICT_MAX_BYTES = 1 << 20


@dataclass
class Result:
    outcome: str
    message: str
    verdict: dict | None = None
    log: str = ""

    @property
    def exit_code(self) -> int:
        return EXIT[self.outcome]


def _env(paths: dict[str, Path | str | None]) -> dict[str, str]:
    env = {f"US_{name.upper()}": str(path) if path else "" for name, path in paths.items()}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def docker_command(image: str, command: list[str], dirs: dict[str, Path | None], params: dict, name: str,
                   writable: frozenset[str] = frozenset({"out"})) -> list[str]:
    """Build the docker run invocation. dirs maps mount name -> host directory (or None).
    Every mount is read-only except those named in writable."""
    limits = params["verifier"]
    cmd = [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--read-only",
        "--tmpfs", f"/tmp:rw,exec,size={limits['tmpfs_mb']}m",  # exec: compiled R/Python packages load from /tmp
        "--memory", f"{limits['memory_gb']}g",
        # Docker refuses more CPUs than the host has (private-repo runners have 2).
        "--cpus", str(min(limits["cpus"], os.cpu_count() or 1)),
        "--pids-limit", str(limits["pids_limit"]),
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "--workdir", "/tmp",
    ]
    for mount in MOUNTS:
        host = dirs.get(mount)
        if host is None:
            continue
        mode = "rw" if mount in writable else "ro"
        cmd += ["--mount", f"type=bind,source={Path(host).resolve()},target=/{mount},{'readonly' if mode == 'ro' else ''}".rstrip(",")]
    env = _env({m: (f"/{m}" if dirs.get(m) is not None else None) for m in MOUNTS})
    env["HOME"] = "/tmp"
    for key, value in sorted(env.items()):
        cmd += ["--env", f"{key}={value}"]
    return cmd + [image] + command


def local_command(command: list[str], dirs: dict[str, Path | None]) -> list[str]:
    """Rewrite mount-point paths to host paths, and 'python' to this interpreter."""
    out = []
    for i, arg in enumerate(command):
        if i == 0 and arg in ("python", "python3"):
            out.append(sys.executable)
            continue
        for mount in MOUNTS:
            host = dirs.get(mount)
            prefix = f"/{mount}"
            if host is not None and (arg == prefix or arg.startswith(prefix + "/")):
                rest = arg[len(prefix) + 1:]
                arg = str(Path(host).resolve() / rest) if rest else str(Path(host).resolve())
                break
        out.append(arg)
    return out


def _make_world_readable(directory: Path) -> None:
    """The container runs as an unprivileged user; files we created must be readable by it."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    os.chmod(directory, 0o755)
    for path in directory.rglob("*"):
        if path.is_symlink():
            continue
        os.chmod(path, 0o755 if path.is_dir() else 0o644)


def read_regular_file(path: Path, limit: int) -> bytes | None:
    """Contents of a regular file inside a directory a container could write to.
    Never follows a symbolic link; None if the file is missing; ValueError if it is
    anything but a small regular file."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("it is not a regular file")
    if info.st_size > limit:
        raise ValueError(f"it is larger than {limit} bytes")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        with os.fdopen(fd, "rb") as fh:
            return fh.read(limit + 1)
    except OSError as exc:
        raise ValueError(str(exc)) from exc


def read_verdict(out_dir: Path, params: dict, hidden_given: bool) -> Result:
    path = out_dir / "verdict.json"
    try:
        raw = read_regular_file(path, VERDICT_MAX_BYTES)
    except (ValueError, OSError) as exc:
        return Result("FAULT", f"verdict.json cannot be used: {exc}")
    if raw is None:
        return Result("FAULT", "the verifier exited without writing verdict.json")
    try:
        verdict = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        return Result("FAULT", f"verdict.json is not valid JSON: {exc}")
    errors = schema_errors(schema_validator("verdict.schema.json", REPO_ROOT), verdict)
    if errors:
        return Result("FAULT", "verdict.json does not follow the schema: " + "; ".join(errors))
    limit = params["verifier"]["max_summary_chars"]
    if len(verdict["summary"]) > limit:
        verdict["summary"] = verdict["summary"][: limit - 1] + "…"
    if verdict["pass"] is None:
        if hidden_given:
            return Result("FAULT", "the verifier did not score the submission although hidden data was given", verdict)
        return Result("NOT_SCORED", verdict["summary"], verdict)
    return Result("PASS" if verdict["pass"] else "FAIL", verdict["summary"], verdict)


def _exec(engine: str, image: str, command: list[str], dirs: dict[str, Path | None], writable: frozenset[str],
          timeout_minutes: int, params: dict) -> tuple[str, str]:
    """Run one stage. Returns (status, log), status in: ok, exit:<code>, timeout, docker:<code>, error:<text>."""
    name = f"us-verify-{uuid.uuid4().hex[:12]}"
    if engine == "docker":
        for mount in ("data", "hidden"):
            if dirs.get(mount) is not None:
                _make_world_readable(dirs[mount])
        cmd = docker_command(image, command, dirs, params, name, writable)
        env = None
    elif engine == "local":
        cmd = local_command(command, dirs)
        env = {**os.environ, **_env({m: dirs.get(m) for m in MOUNTS})}
    else:
        raise ValueError(f"unknown engine {engine!r}")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_minutes * 60, env=env,
                              cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired as exc:
        if engine == "docker":
            subprocess.run(["docker", "kill", name], capture_output=True)
        out = exc.stdout if isinstance(exc.stdout, str) else ""
        return "timeout", out[-LOG_LIMIT:]
    except OSError as exc:
        return f"error:{exc}", ""
    log = (proc.stdout + proc.stderr)[-LOG_LIMIT:]
    if proc.returncode == 0:
        return "ok", log
    if engine == "docker" and proc.returncode in (125, 126, 127):
        # Docker itself failed (bad option, missing image, ...): say why.
        return f"docker:{proc.returncode}", proc.stderr.strip()[-400:]
    return f"exit:{proc.returncode}", log


def check_work_dir(work: Path, limit_mb: int) -> str | None:
    """What the run stage left behind is data for the judge. Refuse anything that could
    make the judge read something else: links, devices, sockets, and too much data."""
    total = 0
    problems: list[str] = []
    for root, dirs, files in os.walk(work, onerror=lambda e: problems.append(f"cannot read {e.filename}")):
        for name in [*dirs, *files]:
            path = Path(root) / name
            info = os.lstat(path)
            if stat.S_ISLNK(info.st_mode):
                problems.append(f"symbolic link {path.relative_to(work).as_posix()}")
            elif stat.S_ISREG(info.st_mode):
                total += info.st_size
            elif not stat.S_ISDIR(info.st_mode):
                problems.append(f"special file {path.relative_to(work).as_posix()}")
    if total > limit_mb * 1024 * 1024:
        problems.append(f"{total // (1024 * 1024)} MB of output (limit {limit_mb} MB)")
    return ("the submission left something the judge will not read: " + "; ".join(problems[:3])) if problems else None


def finished_trials(work: Path) -> set[str]:
    """Trials a run stage has finished: directories trial_<i> holding a file `rc`.
    The submission can write in `work`, so only names are looked at: nothing is
    opened and no link is followed."""
    try:
        with os.scandir(work) as entries:
            return {e.name for e in entries
                    if TRIAL.fullmatch(e.name) and e.is_dir(follow_symlinks=False)
                    and os.path.lexists(os.path.join(e.path, "rc"))}
    except OSError:
        return set()


@contextmanager
def watch_trials(work: Path, prep: Path | None, progress: Callable[[str], None] | None):
    """While the block runs, report each trial as it finishes. Verifiers without
    trials report nothing. The total is the number of trial_<i> in /prep."""
    if progress is None:
        yield
        return
    total = sum(1 for p in prep.iterdir() if TRIAL.fullmatch(p.name)) if prep else 0
    seen: set[str] = set()
    stop = threading.Event()
    started = time.monotonic()

    def report() -> None:
        for name in sorted(finished_trials(work) - seen, key=lambda n: int(n.split("_")[1])):
            seen.add(name)
            minutes, seconds = divmod(int(time.monotonic() - started), 60)
            progress(f"  trial {len(seen)}{f' of {total}' if total else ''} finished ({minutes}m {seconds:02d}s so far)")

    def watch() -> None:
        while not stop.wait(PROGRESS_SECONDS):
            report()

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        report()


def run(
    problem_dir: Path,
    submission_dir: Path,
    data_dir: Path,
    out_dir: Path,
    hidden_dir: Path | None = None,
    engine: str = "docker",
    params: dict | None = None,
    progress: Callable[[str], None] | None = None,
) -> Result:
    """progress, if given, receives a line when each stage starts and each trial ends."""
    say = progress or (lambda line: None)
    params = params or load_params(REPO_ROOT)
    problem_dir = Path(problem_dir).resolve()
    doc = load_yaml(problem_dir / "problem.yaml")
    verifier = doc["contract"]["verifier"]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stale = out_dir / "verdict.json"
    if stale.is_symlink() or stale.exists():
        stale.unlink()
    os.chmod(out_dir, 0o777)  # the container runs as an unprivileged user

    base = {
        "problem": problem_dir,
        "verifier": problem_dir / verifier["path"],
        "submission": Path(submission_dir),
        "data": Path(data_dir),
    }
    image = verifier["image"]
    log = ""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        # Directories the containers write to are not cleaned up reliably: they hold files
        # owned by the container's user. They live under a temporary directory and are
        # never read back except through check_work_dir() and the judge.
        prep: Path | None = None
        work: Path | None = None

        stage = verifier.get("prepare")
        if stage:
            prep = Path(scratch) / "prep"
            prep.mkdir()
            os.chmod(prep, 0o777)
            say("preparing the verifier...")
            status, log = _exec(engine, image, stage["command"],
                                {**{k: v for k, v in base.items() if k != "submission"}, "prep": prep}, frozenset({"prep"}),
                                stage["timeout_minutes"], params)
            if status != "ok":
                return Result("FAULT", f"the prepare stage failed ({_describe(status)})", log=log)

        stage = verifier.get("run")
        if stage:
            work = Path(scratch) / "work"
            work.mkdir()
            os.chmod(work, 0o777)
            say(f"running the submission (time limit {stage['timeout_minutes']} minutes)...")
            with watch_trials(work, prep, progress):
                status, log = _exec(engine, image, stage["command"], {**base, "prep": prep, "work": work},
                                    frozenset({"work"}), stage["timeout_minutes"], params)
            if status == "timeout":
                return Result("FAIL", f"the submission exceeded the {stage['timeout_minutes']}-minute limit of the run stage", log=log)
            if status.startswith(("docker:", "error:")):
                return Result("FAULT", f"the run stage could not start ({_describe(status)})", log=log)
            # Any other exit (the submission crashed, ran out of memory, ...) is left to the judge,
            # which sees what was produced.
            problem = check_work_dir(work, params["verifier"]["max_work_mb"])
            if problem:
                return Result("FAIL", problem, log=log)

        say("judging the results (this can take several minutes, with no further output)...")
        status, log = _exec(engine, image, verifier["command"], {**base, "hidden": Path(hidden_dir) if hidden_dir else None,
                                                                "prep": prep, "work": work, "out": out_dir},
                            frozenset({"out"}), verifier["timeout_minutes"], params)
        if status == "timeout":
            return Result("FAULT", f"the verifier exceeded its {verifier['timeout_minutes']}-minute timeout", log=log)
        if status != "ok":
            return Result("FAULT", f"the verifier could not finish ({_describe(status)})", log=log)
        result = read_verdict(out_dir, params, hidden_given=hidden_dir is not None)
        result.log = log
        return result


def _describe(status: str) -> str:
    kind, _, detail = status.partition(":")
    return {"exit": f"exit code {detail}", "docker": f"docker exit {detail}", "error": detail}.get(kind, status)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("problem_dir", type=Path)
    parser.add_argument("submission_dir", type=Path)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--hidden", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--engine", choices=["docker", "local"], default="docker")
    parser.add_argument("--expect", choices=sorted(EXPECT))
    args = parser.parse_args(argv)
    utf8_output()

    with tempfile.TemporaryDirectory() as tmp:
        out = args.out or Path(tmp) / "out"
        result = run(args.problem_dir, args.submission_dir, args.data, out, args.hidden, args.engine)
    print(f"{result.outcome}: {result.message}")
    if result.outcome == "FAULT" and result.log:
        print("--- verifier log (tail) ---")
        print(result.log[-4000:])
    if args.expect:
        return 0 if result.outcome == EXPECT[args.expect] else 1
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
