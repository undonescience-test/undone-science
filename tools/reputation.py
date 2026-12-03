#!/usr/bin/env python3
"""Compute reputation from the repository and its public GitHub history.

Usage:
    python tools/reputation.py compute [--repo R] [--json FILE] [--markdown FILE]
    python tools/reputation.py reviewer HANDLE [--repo R]

The rules are REPUTATION.md, with the numbers from governance/parameters.yaml.
compute() is a pure function of the problems on disk and a list of events
collected from GitHub, so anyone can recompute and audit the result.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
from common import REPO_ROOT, load_params, load_yaml, utf8_output  # noqa: E402


@dataclass
class Events:
    """Facts that only GitHub knows."""
    # Proposal pull requests: {"number", "author", "decided": bool, "reviewers": [handles that approved or objected]}.
    # "decided" means merged, or closed by somebody other than its author.
    proposals: list[dict] = field(default_factory=list)
    # Closed challenge issues: {"author", "problem", "outcome": "accepted" | "frivolous" | "other"}
    challenges: list[dict] = field(default_factory=list)
    # Authors of pull requests labelled spam (one entry per pull request)
    spam_authors: list[str] = field(default_factory=list)
    # Board comment URL -> author, for dead ends cited by solutions
    comment_authors: dict[str, str] = field(default_factory=dict)
    # Number of a suggestion issue cited by an admitted problem -> its author
    suggestions: dict[int, str] = field(default_factory=dict)


@dataclass
class Ledger:
    items: dict[str, list[tuple[str, float]]] = field(default_factory=lambda: defaultdict(list))
    # Handle -> suggestions of theirs that became admitted problems (accepted contributions)
    suggested: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def add(self, handle: str, points: float, reason: str) -> None:
        self.items[handle.lower()].append((reason, round(points, 4)))

    def totals(self) -> dict[str, float]:
        return {h: max(0.0, round(sum(p for _, p in items), 2)) for h, items in self.items.items()}


def value(problem: dict, params: dict) -> float:
    return (problem.get("difficulty") or 0) * params["reputation"]["points_per_difficulty"]


def compute(root: Path, events: Events, params: dict) -> Ledger:
    rep = params["reputation"]
    ledger = Ledger()
    problems = {p["id"]: p for p in (load_yaml(f) for f in sorted((root / "problems").glob("*/problem.yaml")))}

    for pid, problem in problems.items():
        v = value(problem, params)
        if problem["status"] == "resolved" and problem.get("verification"):
            solution = load_yaml(root / problem["verification"]["solution"] / "solution.yaml")
            authors = solution["authors"]
            for a in authors:
                ledger.add(a, v / len(authors), f"solved {pid}")
            ledger.add(problem["proposer"], rep["proposer_share"] * v, f"proposed {pid} (resolved)")
            for url in solution.get("dead_ends_cited", []):
                author = events.comment_authors.get(url)
                if author:
                    ledger.add(author, rep["dead_end_points"], f"dead end cited in {pid}")
        for n, record in enumerate(problem.get("records", []), start=1):
            sol = load_yaml(root / record["solution"] / "solution.yaml")
            pts = v * rep["improvement_decay"] ** n
            for a in sol["authors"]:
                ledger.add(a, pts / len(sol["authors"]), f"benchmark record {n} on {pid}")

    credited: set[int] = set()
    for pid, problem in problems.items():
        number = problem.get("suggestion")
        author = events.suggestions.get(number)
        # Once per suggestion, and nothing for citing your own.
        if not author or number in credited or author.lower() == problem["proposer"].lower():
            continue
        credited.add(number)
        ledger.add(author, rep["suggestion_points"], f"suggested {pid} (admitted)")
        ledger.suggested[author.lower()] += 1

    for pr in events.proposals:
        if not pr["decided"]:
            continue
        for reviewer in sorted({r.lower() for r in pr["reviewers"]} - {pr["author"].lower()}):
            ledger.add(reviewer, rep["review_points"], f"reviewed proposal #{pr['number']}")

    for ch in events.challenges:
        problem = problems.get(ch["problem"])
        if ch["outcome"] == "accepted" and problem:
            ledger.add(ch["author"], rep["challenge_share"] * value(problem, params), f"accepted challenge on {ch['problem']}")
        elif ch["outcome"] == "frivolous":
            ledger.add(ch["author"], -rep["penalty_frivolous_challenge"], f"frivolous challenge on {ch['problem']}")

    for author in events.spam_authors:
        ledger.add(author, -rep["penalty_spam_pr"], "pull request closed as spam")
    return ledger


def render_markdown(ledger: Ledger, now: dt.datetime) -> str:
    totals = sorted(ledger.totals().items(), key=lambda kv: (-kv[1], kv[0]))
    lines = ["| # | Contributor | Reputation |", "|---|---|---|"]
    lines += [f"| {i} | @{h} | {p:g} |" for i, (h, p) in enumerate(totals, start=1) if p > 0]
    lines += ["", f"<sub>Computed {now:%Y-%m-%d %H:%M} UTC by tools/reputation.py. Rules: REPUTATION.md.</sub>"]
    return "\n".join(lines)


# ---------------------------------------------------------------- GitHub facts

def collect(repo: str, root: Path, params: dict) -> Events:
    labels = params["project"]["labels"]
    events = Events()

    prs = gh.run_json(["pr", "list", "--repo", repo, "--label", labels["proposal"], "--state", "all",
                       "--limit", "1000", "--json", "number,author,state"]) or []
    for pr in prs:
        decided = pr["state"] == "MERGED"
        if pr["state"] == "CLOSED":
            # Closing your own proposal must not hand out review points (REPUTATION.md).
            closed = gh.run_json(["api", f"repos/{repo}/issues/{pr['number']}"]) or {}
            closer = (closed.get("closed_by") or {}).get("login")
            decided = bool(closer) and closer.lower() != pr["author"]["login"].lower()
        reviewers: set[str] = set()
        if decided:
            for review in gh.run_json(["api", f"repos/{repo}/pulls/{pr['number']}/reviews", "--paginate"]) or []:
                body = (review.get("body") or "").lstrip()
                if review.get("state") == "APPROVED" or body.startswith("OBJECTION:"):
                    reviewers.add(review["user"]["login"])
            for comment in gh.run_json(["api", f"repos/{repo}/issues/{pr['number']}/comments", "--paginate"]) or []:
                if (comment.get("body") or "").lstrip().startswith("OBJECTION:"):
                    reviewers.add(comment["user"]["login"])
        events.proposals.append({"number": pr["number"], "author": pr["author"]["login"],
                                 "decided": decided, "reviewers": sorted(reviewers)})

    issues = gh.run_json(["issue", "list", "--repo", repo, "--state", "closed", "--search", '"CHALLENGE:" in:title',
                          "--limit", "1000", "--json", "author,title,labels"]) or []
    for issue in issues:
        m = re.match(r"^CHALLENGE:\s*(\S+)", issue["title"])
        if not m:
            continue
        names = {lab["name"] for lab in issue.get("labels", [])}
        outcome = ("accepted" if labels["challenge_accepted"] in names
                   else "frivolous" if labels["challenge_frivolous"] in names else "other")
        events.challenges.append({"author": issue["author"]["login"], "problem": m.group(1), "outcome": outcome})

    spam = gh.run_json(["pr", "list", "--repo", repo, "--label", labels["spam"], "--state", "all",
                        "--limit", "1000", "--json", "author"]) or []
    events.spam_authors = [pr["author"]["login"] for pr in spam]

    for path in sorted((root / "problems").glob("*/problem.yaml")):
        number = load_yaml(path).get("suggestion")
        if number:
            # Who wrote it comes from GitHub, never from the proposal.
            issue = gh.run_json(["api", f"repos/{repo}/issues/{number}"]) or {}
            names = {lab["name"] for lab in issue.get("labels", [])}
            if labels["suggestion"] in names and "pull_request" not in issue and issue.get("user"):
                events.suggestions[number] = issue["user"]["login"]

    for path in sorted((root / "solutions").glob("*/*/solution.yaml")):
        for url in load_yaml(path).get("dead_ends_cited", []):
            m = re.search(r"#issuecomment-(\d+)$", url)
            if m and url not in events.comment_authors:
                comment = gh.run_json(["api", f"repos/{repo}/issues/comments/{m.group(1)}"]) or {}
                if comment.get("user"):
                    events.comment_authors[url] = comment["user"]["login"]
    return events


def reviewer_status(handle: str, repo: str, ledger: Ledger, params: dict, today: dt.date) -> list[tuple[bool, str]]:
    req = params["reviewer"]
    user = gh.run_json(["api", f"users/{handle}"]) or {}
    created = dt.date.fromisoformat(user["created_at"][:10])
    age = (today - created).days
    merged = gh.run_json(["pr", "list", "--repo", repo, "--author", handle, "--state", "merged",
                          "--limit", "100", "--json", "number"]) or []
    rep = ledger.totals().get(handle.lower(), 0.0)
    accepted = len(merged) + ledger.suggested.get(handle.lower(), 0)
    return [
        (age >= req["min_account_age_days"], f"account age {age} days (needs {req['min_account_age_days']})"),
        (accepted >= req["min_accepted_contributions"], f"{accepted} accepted contributions (needs {req['min_accepted_contributions']})"),
        (rep >= req["min_reputation"], f"reputation {rep:g} (needs {req['min_reputation']})"),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("compute")
    p.add_argument("--repo")
    p.add_argument("--json", type=Path)
    p.add_argument("--markdown", type=Path)
    p = sub.add_parser("reviewer")
    p.add_argument("handle")
    p.add_argument("--repo")
    args = parser.parse_args(argv)
    utf8_output()
    params = load_params(REPO_ROOT)
    repo = args.repo or params["project"]["repository"]
    ledger = compute(REPO_ROOT, collect(repo, REPO_ROOT, params), params)
    if args.cmd == "compute":
        now = dt.datetime.now(dt.timezone.utc)
        data = {h: {"reputation": ledger.totals()[h], "items": items} for h, items in ledger.items.items()}
        if args.json:
            args.json.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        markdown = render_markdown(ledger, now)
        if args.markdown:
            args.markdown.write_text(markdown, encoding="utf-8")
        print(markdown)
        return 0
    checks = reviewer_status(args.handle, repo, ledger, params, dt.date.today())
    for ok, text in checks:
        print(f"[{'x' if ok else ' '}] {text}")
    is_reviewer = all(ok for ok, _ in checks)
    print(f"@{args.handle} is {'an' if is_reviewer else 'not yet an'} established reviewer")
    return 0 if is_reviewer else 1


if __name__ == "__main__":
    sys.exit(main())
