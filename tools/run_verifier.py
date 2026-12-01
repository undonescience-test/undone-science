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
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, utf8_output, load_params, load_yaml, schema_errors, schema_validator  # noqa: E402

EXIT = {"PASS": 0, "FAIL": 1, "FAULT": 2, "NOT_SCORED": 3}
EXPECT = {"pass": "PASS", "fail": "FAIL", "not-scored": "NOT_SCORED"}
MOUNTS = ("problem", "verifier", "submission", "data", "hidden", "out")
LOG_LIMIT = 20_000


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


def docker_command(image: str, command: list[str], dirs: dict[str, Path | None], params: dict, name: str) -> list[str]:
    """Build the docker run invocation. dirs maps mount name -> host directory (or None)."""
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
        mode = "rw" if mount == "out" else "ro"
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


def read_verdict(out_dir: Path, params: dict, hidden_given: bool) -> Result:
    path = out_dir / "verdict.json"
    if not path.is_file():
        return Result("FAULT", "the verifier exited without writing verdict.json")
    try:
        verdict = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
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


def run(
    problem_dir: Path,
    submission_dir: Path,
    data_dir: Path,
    out_dir: Path,
    hidden_dir: Path | None = None,
    engine: str = "docker",
    params: dict | None = None,
) -> Result:
    params = params or load_params(REPO_ROOT)
    problem_dir = Path(problem_dir).resolve()
    doc = load_yaml(problem_dir / "problem.yaml")
    verifier = doc["contract"]["verifier"]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stale = out_dir / "verdict.json"
    if stale.exists():
        stale.unlink()
    os.chmod(out_dir, 0o777)  # the container runs as an unprivileged user

    dirs = {
        "problem": problem_dir,
        "verifier": problem_dir / verifier["path"],
        "submission": Path(submission_dir),
        "data": Path(data_dir),
        "hidden": Path(hidden_dir) if hidden_dir else None,
        "out": out_dir,
    }
    timeout = verifier["timeout_minutes"] * 60
    name = f"us-verify-{uuid.uuid4().hex[:12]}"

    if engine == "docker":
        for mount in ("data", "hidden"):
            if dirs[mount] is not None:
                _make_world_readable(dirs[mount])
        cmd = docker_command(verifier["image"], verifier["command"], dirs, params, name)
        env = None
    elif engine == "local":
        cmd = local_command(verifier["command"], dirs)
        env = {**os.environ, **_env({m: dirs[m] for m in MOUNTS})}
    else:
        raise ValueError(f"unknown engine {engine!r}")

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env,
                              cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired as exc:
        if engine == "docker":
            subprocess.run(["docker", "kill", name], capture_output=True)
        log = ((exc.stdout or "") + (exc.stderr or "")) if isinstance(exc.stdout, str) else ""
        return Result("FAULT", f"the verifier exceeded its {verifier['timeout_minutes']}-minute timeout", log=log[-LOG_LIMIT:])
    except OSError as exc:
        return Result("FAULT", f"could not start the verifier: {exc}")

    log = (proc.stdout + proc.stderr)[-LOG_LIMIT:]
    (out_dir / "verifier.log").write_text(log, encoding="utf-8")
    if proc.returncode != 0:
        message = f"the verifier exited with code {proc.returncode}"
        if engine == "docker" and proc.returncode in (125, 126, 127):
            # Docker itself failed (bad option, missing image, ...): say why.
            message = f"the container could not start (docker exit {proc.returncode}): {proc.stderr.strip()[-400:]}"
        return Result("FAULT", message, log=log)
    result = read_verdict(out_dir, params, hidden_given=hidden_dir is not None)
    result.log = log
    return result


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
