#!/usr/bin/env python3
"""Enforce the anti-spam limits on solution pull requests (CONTRIBUTING.md, "Limits").

Usage (triage workflow, when a solution pull request is opened):
    python tools/limits.py check --pr N --author HANDLE --problem ID [--repo R]
Exit 0 when within limits; 1 with the reason printed otherwise.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
from common import REPO_ROOT, load_params, utf8_output  # noqa: E402


def problem_of(files: list[str]) -> str | None:
    for f in files:
        parts = PurePosixPath(f).parts
        if len(parts) >= 3 and parts[0] == "solutions":
            return parts[1]
    return None


def decide(pr: int, problem: str, open_prs: list[dict], recent_closed: list[dict], now: dt.datetime,
           params: dict) -> tuple[bool, str]:
    """open_prs: the author's open solution PRs [{number, problem}], including this one.
    recent_closed: the author's closed solution PRs, newest first [{merged, rejected, closed_at}]."""
    lim = params["anti_spam"]
    others = [p for p in open_prs if p["number"] != pr]
    same = [p for p in others if p["problem"] == problem]
    if len(same) + 1 > lim["max_open_solution_prs_per_problem"]:
        return False, (f"you already have {len(same)} open solution pull request(s) for `{problem}` "
                       f"(limit {lim['max_open_solution_prs_per_problem']} per problem)")
    if len(others) + 1 > lim["max_open_solution_prs_total"]:
        return False, f"you already have {len(others)} open solution pull requests (limit {lim['max_open_solution_prs_total']})"
    window = recent_closed[: lim["throttle_window_prs"]]
    if len(window) >= lim["throttle_window_prs"]:
        rejected = [p for p in window if p["rejected"]]
        rate = len(rejected) / len(window)
        if rate > lim["throttle_rejection_rate"] and rejected:
            last = max(dt.datetime.fromisoformat(p["closed_at"].replace("Z", "+00:00")) for p in rejected)
            until = last + dt.timedelta(days=lim["throttle_days"])
            if now < until:
                return False, (f"{rate:.0%} of your last {len(window)} solution pull requests were rejected; "
                               f"new submissions are paused until {until:%Y-%m-%d %H:%M} UTC")
    return True, "within limits"


def collect(repo: str, author: str, params: dict) -> tuple[list[dict], list[dict]]:
    labels = params["project"]["labels"]
    open_raw = gh.run_json(["pr", "list", "--repo", repo, "--author", author, "--label", labels["solution"],
                            "--state", "open", "--limit", "100", "--json", "number,files"]) or []
    open_prs = [{"number": p["number"], "problem": problem_of([f["path"] for f in p.get("files", [])])} for p in open_raw]
    closed_raw = gh.run_json(["pr", "list", "--repo", repo, "--author", author, "--label", labels["solution"],
                              "--state", "closed", "--limit", str(params["anti_spam"]["throttle_window_prs"]),
                              "--json", "number,mergedAt,closedAt,labels"]) or []
    closed = [{"merged": bool(p.get("mergedAt")),
               "rejected": not p.get("mergedAt") and labels["rejected"] in {lab["name"] for lab in p.get("labels", [])},
               "closed_at": p["closedAt"]} for p in closed_raw]
    closed.sort(key=lambda p: p["closed_at"], reverse=True)
    return open_prs, closed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--author", required=True)
    p.add_argument("--problem", required=True)
    p.add_argument("--repo")
    args = parser.parse_args(argv)
    utf8_output()
    params = load_params(REPO_ROOT)
    repo = args.repo or params["project"]["repository"]
    open_prs, closed = collect(repo, args.author, params)
    ok, reason = decide(args.pr, args.problem, open_prs, closed, dt.datetime.now(dt.timezone.utc), params)
    print(reason)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
