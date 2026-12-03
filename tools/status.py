#!/usr/bin/env python3
"""Automatic status changes on problem.yaml.

Usage (in the status workflow):
    python tools/status.py on-merge --before SHA --after SHA [--repo R] [--dry-run]
        For each solution added to main between the two commits whose pull
        request carries the 'verified' label: an open problem becomes
        'verified' (with its verification block); a resolved benchmark gets
        a new entry in 'records'.
    python tools/status.py resolve-due [--repo R] [--dry-run]
        A verified problem becomes 'resolved' once its challenge window has
        closed with no open challenge, and SOLUTION.md, the DOI and the
        notices are in place.

Only whole top-level keys are rewritten, so comments elsewhere survive.
The workflow commits the changed files.
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board  # noqa: E402
import gh  # noqa: E402
from common import REPO_ROOT, load_params, load_yaml, set_top_level, utf8_output  # noqa: E402


TRUSTED_COMMENTER = "github-actions"  # the login `gh` reports for comments made with the workflow's GITHUB_TOKEN


def mark_verified(text: str, solution: str, pr: int, date: str) -> str:
    text = set_top_level(text, "status", "verified")
    return set_top_level(text, "verification", {"solution": solution, "pull_request": pr, "date": date})


def add_record(text: str, records: list[dict], solution: str, pr: int, date: str, score) -> str:
    entry = {"solution": solution, "pull_request": pr, "date": date, "score": score}
    return set_top_level(text, "records", [*records, entry])


def mark_resolved(text: str) -> str:
    return set_top_level(text, "status", "resolved")


def apply_merge(root: Path, solution: str, pr: int, date: str, score=None) -> str | None:
    """Update the problem for a verified, merged solution. Returns a description or None."""
    pid = PurePosixPath(solution).parts[1]
    path = root / "problems" / pid / "problem.yaml"
    if not path.is_file():
        return None
    problem = load_yaml(path)
    text = path.read_text(encoding="utf-8")
    if problem["status"] == "open":
        path.write_text(mark_verified(text, solution, pr, date), encoding="utf-8")
        return f"{pid}: open -> verified by #{pr}"
    if problem["status"] == "resolved" and problem["contract"]["type"] == "benchmark":
        path.write_text(add_record(text, problem.get("records", []), solution, pr, date, score), encoding="utf-8")
        return f"{pid}: new benchmark record #{pr}"
    return f"{pid}: status '{problem['status']}', nothing to change for #{pr}"


def added_solutions(before: str, after: str, root: Path) -> list[str]:
    out = subprocess.run(["git", "diff", "--name-only", "--diff-filter=A", f"{before}..{after}", "--", "solutions"],
                         cwd=root, capture_output=True, text=True, check=True).stdout
    found = []
    for line in out.splitlines():
        parts = PurePosixPath(line).parts
        if len(parts) == 4 and parts[3] == "solution.yaml":
            found.append("/".join(parts[:3]))
    return sorted(set(found))


def merged_pr_for(repo: str, root: Path, solution: str) -> dict | None:
    sha = subprocess.run(["git", "log", "--diff-filter=A", "--format=%H", "-1", "--", f"{solution}/solution.yaml"],
                         cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    if not sha:
        return None
    pulls = gh.run_json(["api", f"repos/{repo}/commits/{sha}/pulls"]) or []
    merged = [p for p in pulls if p.get("merged_at")]
    return merged[0] if merged else None


def score_from_comments(repo: str, pr: int) -> float | None:
    """Score from the trusted verdict comment, if it reported one."""
    data = gh.run_json(["pr", "view", str(pr), "--repo", repo, "--json", "comments"]) or {}
    for c in reversed(data.get("comments", [])):
        # Anyone can comment on a pull request; only the verdict workflow's own comments count.
        if (c.get("author") or {}).get("login") != TRUSTED_COMMENTER:
            continue
        body = c.get("body", "")
        if "Trusted verdict" in body and "- Score: `" in body:
            try:
                return float(body.split("- Score: `", 1)[1].split("`", 1)[0])
            except ValueError:
                return None
    return None


def on_merge(root: Path, repo: str, before: str, after: str, dry_run: bool) -> list[str]:
    verified_label = load_params(root)["project"]["labels"]["verified"]
    changes = []
    if set(before) == {"0"}:  # first push of a branch: nothing to compare against
        return ["no previous commit to compare against; nothing to do"]
    for solution in added_solutions(before, after, root):
        pr = merged_pr_for(repo, root, solution)
        if pr is None:
            changes.append(f"{solution}: no merged pull request found, skipped")
            continue
        labels = {lab["name"] for lab in pr.get("labels", [])}
        if verified_label not in labels:
            changes.append(f"{solution}: #{pr['number']} is not labelled '{verified_label}', skipped")
            continue
        date = pr["merged_at"][:10]
        if dry_run:
            changes.append(f"{solution}: would apply verified merge #{pr['number']} on {date}")
            continue
        result = apply_merge(root, solution, pr["number"], date, score_from_comments(repo, pr["number"]))
        if result:
            changes.append(result)
    return changes


def resolve_due(root: Path, repo: str | None, today: dt.date, dry_run: bool) -> list[str]:
    window = load_params(root)["resolution"]["challenge_window_days"]
    changes = []
    for path in sorted((root / "problems").glob("*/problem.yaml")):
        problem = load_yaml(path)
        if problem["status"] != "verified":
            continue
        challenges = board.count_open_challenges(repo, problem["id"]) if repo else None
        checklist = board.resolution_checklist(problem, root, today, window, challenges)
        missing = [text for ok, text in checklist if not ok]
        if challenges is None:
            missing.append("open challenges could not be checked (no repository given)")
        if missing:
            changes.append(f"{problem['id']}: not yet resolvable: " + "; ".join(missing))
            continue
        changes.append(f"{problem['id']}: verified -> resolved")
        if not dry_run:
            path.write_text(mark_resolved(path.read_text(encoding="utf-8")), encoding="utf-8")
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("on-merge")
    p.add_argument("--before", required=True)
    p.add_argument("--after", required=True)
    p.add_argument("--repo")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("resolve-due")
    p.add_argument("--repo")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    utf8_output()
    repo = args.repo or load_params(REPO_ROOT)["project"]["repository"]
    if args.cmd == "on-merge":
        changes = on_merge(REPO_ROOT, repo, args.before, args.after, args.dry_run)
    else:
        changes = resolve_due(REPO_ROOT, repo, dt.date.today(), args.dry_run)
    for line in changes:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
