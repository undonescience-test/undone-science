#!/usr/bin/env python3
"""Orchestration used by the GitHub workflows (and runnable locally).

Subcommands:
    submission --base REF [--head REF]
        Print the single submission directory a pull request adds. Fails if the
        pull request touches anything else, or more than one submission.
    find-pr --repo R --sha SHA
        The one open pull request whose head is SHA (the commit a workflow_run was triggered
        by), as key=value lines for $GITHUB_OUTPUT: number, base_sha, head_sha, author, labels.
        Prints nothing and fails if there is no such pull request, or more than one.
    touches-solutions --base REF [--head REF]
        Print "true" if the pull request changes anything under solutions/, else "false".
    changed-problems --base REF [--head REF]
        Print the problem directories (proposals/<id>, problems/<id>) a pull request touches.
    self-test PROBLEM_DIR [--engine E] [--mirror DIR] [--hidden-archive FILE]
        Fetch the data and check that the verifier rejects the failing example.
    verify SUBMISSION_DIR [--engine E] [--mirror DIR] [--hidden-archive FILE | --hidden-repo R]
                          [--report-dir DIR]
        Validate a submission, fetch data (and hidden data), run the verifier,
        and write report.json and report.md.
    e2e [--root DIR] [--engine E]
        Run the whole circuit on a tree of example problems and solutions:
        every failing example must fail and every solution must pass.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_data  # noqa: E402
import fetch_hidden  # noqa: E402
import run_verifier  # noqa: E402
import validate_problem  # noqa: E402
import validate_solution  # noqa: E402
from common import REPO_ROOT, utf8_output, load_params, load_yaml  # noqa: E402


# ----------------------------------------------------------------- git helpers

def changed_paths(base: str, head: str = "HEAD", cwd: Path = REPO_ROOT) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...{head}"],
        cwd=cwd, capture_output=True, text=True, check=True,
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def find_submission(paths: list[str]) -> str:
    """The one solutions/<problem>/<submission> directory all paths belong to."""
    if not paths:
        raise ValueError("the pull request changes no files")
    roots = set()
    for p in paths:
        parts = PurePosixPath(p).parts
        if len(parts) < 4 or parts[0] != "solutions":
            raise ValueError(f"a solution pull request may only add files under solutions/<problem>/<submission>/; it also touches {p}")
        roots.add("/".join(parts[:3]))
    if len(roots) > 1:
        raise ValueError(f"one submission per pull request; found {', '.join(sorted(roots))}")
    return roots.pop()


def find_problems(paths: list[str]) -> list[str]:
    found = set()
    for p in paths:
        parts = PurePosixPath(p).parts
        if len(parts) >= 3 and parts[0] in ("proposals", "problems") and not parts[1].startswith((".", "_")):
            found.add("/".join(parts[:2]))
    return sorted(found)


def find_pr(repo: str, sha: str, head_repo_id: int | None = None) -> dict:
    """The open pull request whose head commit is sha. The number comes from the API, never
    from the event payload, which a pull request from a fork cannot fill in."""
    import gh
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("not a commit SHA")
    found = []
    for page in gh.run_json(["api", "--paginate", "--slurp", f"repos/{repo}/pulls?state=open&per_page=100"]) or []:
        found += [pr for pr in page if pr["head"]["sha"] == sha and pr["base"]["repo"]["full_name"].lower() == repo.lower()
                  # Another repository may hold the same commit; only the one that triggered counts.
                  and (head_repo_id is None or (pr["head"].get("repo") or {}).get("id") == head_repo_id)]
    if len(found) != 1:
        raise ValueError(f"{len(found)} open pull requests have head {sha}; expected exactly one")
    pr = found[0]
    clean = lambda text: re.sub(r"[^\w.,:/ -]", "", str(text))  # noqa: E731 - single-line output values
    return {"number": int(pr["number"]), "base_sha": pr["base"]["sha"], "head_sha": sha,
            "author": clean(pr["user"]["login"]), "labels": ",".join(clean(lab["name"]) for lab in pr["labels"])}


# ---------------------------------------------------------------- circuit steps

def self_test(problem_dir: Path, engine: str, mirrors: list[Path], hidden_archive: Path | None = None) -> tuple[bool, str]:
    problem_dir = Path(problem_dir).resolve()
    doc = load_yaml(problem_dir / "problem.yaml")
    failing = problem_dir / doc["contract"]["failing_example"]
    is_benchmark = doc["contract"]["type"] == "benchmark"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        try:
            fetch_data.fetch(problem_dir, tmp / "data", mirrors)
        except fetch_data.DataError as exc:
            return False, f"data: {exc}"
        hidden = None
        if hidden_archive is not None:
            hidden = tmp / "hidden"
            try:
                fetch_hidden.unpack(Path(hidden_archive), doc["contract"]["hidden_data"]["sha256"], hidden)
            except fetch_hidden.HiddenDataError as exc:
                return False, f"hidden data: {exc}"
        result = run_verifier.run(problem_dir, failing, tmp / "data", tmp / "out", hidden, engine)
    if result.outcome == "FAIL":
        return True, f"failing example rejected as expected ({result.message})"
    if result.outcome == "NOT_SCORED" and is_benchmark and hidden is None:
        return True, "benchmark checked without hidden data: format accepted, not scored (re-run with hidden data at admission)"
    return False, f"failing example gave {result.outcome}, expected FAIL ({result.message})"


def verify(
    submission_dir: Path,
    root: Path,
    engine: str,
    mirrors: list[Path],
    hidden_archive: Path | None = None,
    hidden_repo: str | None = None,
    config_root: Path | None = None,
    trusted: bool = False,
    progress=None,
) -> dict:
    """Run the circuit on one submission and return a report dict.

    trusted: this is the trusted verdict, so a benchmark must be scored; missing
    hidden data is then a FAULT rather than NOT_SCORED.
    """
    submission_dir = Path(submission_dir).resolve()
    report = {"submission": submission_dir.relative_to(Path(root).resolve()).as_posix(), "problem": None,
              "outcome": None, "message": "", "score": None}
    errors = validate_solution.validate(submission_dir, root, config_root)
    if errors:
        report.update(outcome="FAIL", message="invalid submission: " + "; ".join(errors))
        return report
    problem_dir = Path(root).resolve() / "problems" / submission_dir.parent.name
    doc = load_yaml(problem_dir / "problem.yaml")
    report["problem"] = doc["id"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        try:
            fetch_data.fetch(problem_dir, tmp / "data", mirrors)
        except fetch_data.DataError as exc:
            report.update(outcome="FAULT", message=f"data: {exc}")
            return report
        hidden = None
        if trusted and doc["contract"]["type"] == "benchmark" and not (hidden_archive or hidden_repo):
            report.update(outcome="FAULT", message="hidden data is not configured for the trusted verdict")
            return report
        if doc["contract"]["type"] == "benchmark" and (hidden_archive or hidden_repo):
            hidden = tmp / "hidden"
            try:
                fetch_hidden.fetch_hidden(problem_dir, hidden, hidden_archive, hidden_repo)
            except fetch_hidden.HiddenDataError as exc:
                report.update(outcome="FAULT", message=f"hidden data: {exc}")
                return report
        result = run_verifier.run(problem_dir, submission_dir, tmp / "data", tmp / "out", hidden, engine,
                                  progress=progress)
    report.update(outcome=result.outcome, message=result.message,
                  score=(result.verdict or {}).get("score"))
    return report


def _plain(text: object, limit: int) -> str:
    """Text that came from a submission or a verifier, made safe to show in a comment: no control
    characters, no backticks (so it cannot close a code span or block), and a length cap."""
    text = "".join(ch if ch.isprintable() or ch == "\n" else " " for ch in str(text))
    return text.replace("`", "'")[:limit]


def render_markdown(report: dict, trusted: bool) -> str:
    icon = {"PASS": "✅", "FAIL": "❌", "FAULT": "⚠️", "NOT_SCORED": "ℹ️"}.get(report["outcome"], "")
    stage = "Trusted verdict" if trusted else "Preliminary check (untrusted, no hidden data)"
    lines = [
        f"### {icon} {stage}: {_plain(report['outcome'], 20)}",
        "",
        f"- Problem: `{_plain(report['problem'] or '?', 100)}`",
        f"- Submission: `{_plain(report['submission'], 200)}`",
    ]
    if report.get("score") is not None:
        lines.append(f"- Score: `{_plain(report['score'], 40)}`")
    lines += ["", "```", _plain(report["message"], 2000), "```"]
    if trusted and report["outcome"] == "PASS":
        lines += ["", "Once merged, the problem becomes **verified** and the challenge window opens (GOVERNANCE.md)."]
    if report["outcome"] == "FAULT":
        lines += ["", "A FAULT is a problem with the verifier or the infrastructure, not with the submission. A maintainer will look into it."]
    return "\n".join(lines) + "\n"


def e2e(root: Path, engine: str) -> list[str]:
    """Return a list of failures; empty means the whole circuit works on root."""
    root = Path(root).resolve()
    failures = []
    report = validate_problem.run(root, config_root=REPO_ROOT)
    failures += [f"{p}: {m}" for p, m in report.errors]
    mirrors = [root / "mirror"] if (root / "mirror").is_dir() else []
    for problem_dir in validate_problem.find_problem_dirs(root):
        pid = problem_dir.name
        archive = root / "hidden" / f"{pid}.tar.gz"
        archive = archive if archive.is_file() else None
        ok, message = self_test(problem_dir, engine, mirrors, archive)
        print(f"{'ok  ' if ok else 'FAIL'} self-test {pid}: {message}")
        if not ok:
            failures.append(f"self-test {pid}: {message}")
        for sub in sorted((root / "solutions" / pid).glob("*")) if (root / "solutions" / pid).is_dir() else []:
            rep = verify(sub, root, engine, mirrors, hidden_archive=archive, config_root=REPO_ROOT, trusted=True)
            good = rep["outcome"] == "PASS"
            print(f"{'ok  ' if good else 'FAIL'} solution {rep['submission']}: {rep['outcome']} ({rep['message']})")
            if not good:
                failures.append(f"solution {rep['submission']}: {rep['outcome']} ({rep['message']})")
    return failures


# --------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("submission")
    p.add_argument("--base", required=True)
    p.add_argument("--head", default="HEAD")

    p = sub.add_parser("find-pr")
    p.add_argument("--head-repo-id", type=int)
    p.add_argument("--repo", required=True)
    p.add_argument("--sha", required=True)

    p = sub.add_parser("touches-solutions")
    p.add_argument("--base", required=True)
    p.add_argument("--head", default="HEAD")

    p = sub.add_parser("changed-problems")
    p.add_argument("--base", required=True)
    p.add_argument("--head", default="HEAD")

    p = sub.add_parser("self-test")
    p.add_argument("problem_dirs", nargs="+", type=Path)
    p.add_argument("--engine", choices=["docker", "local"], default="docker")
    p.add_argument("--mirror", type=Path, action="append", default=[])
    p.add_argument("--hidden-archive", type=Path)

    p = sub.add_parser("verify")
    p.add_argument("submission_dir", type=Path)
    p.add_argument("--root", type=Path, default=REPO_ROOT)
    p.add_argument("--engine", choices=["docker", "local"], default="docker")
    p.add_argument("--mirror", type=Path, action="append", default=[])
    hidden = p.add_mutually_exclusive_group()
    hidden.add_argument("--hidden-archive", type=Path)
    hidden.add_argument("--hidden-repo")
    p.add_argument("--trusted", action="store_true", help="label the report as the trusted verdict")
    p.add_argument("--report-dir", type=Path)

    p = sub.add_parser("e2e")
    p.add_argument("--root", type=Path, default=REPO_ROOT / "examples")
    p.add_argument("--engine", choices=["docker", "local"], default="docker")

    args = parser.parse_args(argv)
    utf8_output()

    if args.cmd == "submission":
        try:
            print(find_submission(changed_paths(args.base, args.head)))
        except ValueError as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 1
        return 0

    if args.cmd == "find-pr":
        try:
            info = find_pr(args.repo, args.sha, args.head_repo_id)
        except (ValueError, KeyError) as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 1
        for key, value in info.items():
            print(f"{key}={value}")
        return 0

    if args.cmd == "touches-solutions":
        paths = changed_paths(args.base, args.head)
        print("true" if any(PurePosixPath(p).parts[:1] == ("solutions",) for p in paths) else "false")
        return 0

    if args.cmd == "changed-problems":
        for d in find_problems(changed_paths(args.base, args.head)):
            if (REPO_ROOT / d / "problem.yaml").is_file():
                print(d)
        return 0

    if args.cmd == "self-test":
        all_ok = True
        for d in args.problem_dirs:
            ok, message = self_test(d, args.engine, args.mirror, args.hidden_archive)
            print(f"{'OK' if ok else 'ERROR'} {d.as_posix()}: {message}")
            all_ok &= ok
        return 0 if all_ok else 1

    if args.cmd == "verify":
        try:
            report = verify(args.submission_dir, args.root, args.engine, args.mirror, args.hidden_archive,
                            args.hidden_repo, trusted=args.trusted)
        except Exception as exc:  # noqa: BLE001 - a crash is the infrastructure's fault, never a rejection
            print(f"internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
            report = {"submission": args.submission_dir.as_posix(), "problem": None, "outcome": "FAULT",
                      "message": "the verification tooling crashed (see the workflow log)", "score": None}
        markdown = render_markdown(report, args.trusted)
        if args.report_dir:
            args.report_dir.mkdir(parents=True, exist_ok=True)
            (args.report_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            (args.report_dir / "report.md").write_text(markdown, encoding="utf-8")
        print(markdown)
        return run_verifier.EXIT[report["outcome"]]

    if args.cmd == "e2e":
        failures = e2e(args.root, args.engine)
        if failures:
            print(f"FAILED: {len(failures)} problem(s)")
            for f in failures:
                print(f"  - {f}")
            return 1
        print("OK: the verification circuit works on every example")
        return 0
    return 2


if __name__ == "__main__":
    load_params(REPO_ROOT)  # fail early if the parameters file is broken
    sys.exit(main())
