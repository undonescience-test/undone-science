#!/usr/bin/env python3
"""Collaboration boards: one GitHub issue per problem, titled "[board] <id>".

People and agents post comments starting with PLAN:, TAKING:, BEAT:, DONE:,
DEAD END:, SPLIT: or RELEASE:. This module parses them and keeps a summary in
the issue body.

Usage (in the board workflow, with GH_TOKEN set):
    python tools/board.py sync [--repo OWNER/NAME] [--dry-run]

sync creates boards for open and verified problems, refreshes every summary,
and closes the boards of problems that no longer accept work.

activity prints how many people hold an active claim, which the website shows.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
from common import REPO_ROOT, load_params, load_yaml, utf8_output  # noqa: E402

PREFIXES = ("PLAN", "TAKING", "BEAT", "DONE", "DEAD END", "SPLIT", "RELEASE")
_PREFIX = re.compile(r"^\s*(PLAN|TAKING|BEAT|DONE|DEAD END|SPLIT|RELEASE)\s*:\s*(.*)$", re.DOTALL)
START, END = "<!-- board:start -->", "<!-- board:end -->"
ACCEPTS_WORK = {"open", "verified"}
MAX_ITEMS = 15


@dataclass
class Entry:
    kind: str
    author: str
    text: str
    url: str
    at: dt.datetime


@dataclass
class Worker:
    author: str
    part: str
    last_seen: dt.datetime


@dataclass
class BoardState:
    workers: list[Worker] = field(default_factory=list)
    entries: dict[str, list[Entry]] = field(default_factory=dict)


def parse_time(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def classify(body: str) -> tuple[str, str] | None:
    """('DEAD END', 'tried X') for a prefixed comment, None otherwise."""
    m = _PREFIX.match(body or "")
    if not m:
        return None
    first_line = m.group(2).strip().splitlines()[0] if m.group(2).strip() else ""
    return m.group(1), first_line[:200]


def parse(comments: list[dict], now: dt.datetime, lease_hours: float) -> BoardState:
    """comments: [{author, body, createdAt, url}] in any order."""
    state = BoardState(entries={k: [] for k in PREFIXES})
    last_seen: dict[str, dt.datetime] = {}
    taking: dict[str, str | None] = {}  # author -> part, None after RELEASE
    for c in sorted(comments, key=lambda c: c["createdAt"]):
        at = parse_time(c["createdAt"])
        author = c["author"]
        last_seen[author] = max(at, last_seen.get(author, at))
        kind_text = classify(c["body"])
        if kind_text is None:
            continue
        kind, text = kind_text
        state.entries[kind].append(Entry(kind, author, text, c.get("url", ""), at))
        if kind == "TAKING":
            taking[author] = text or "the whole problem"
        elif kind == "RELEASE":
            taking[author] = None
    lease = dt.timedelta(hours=lease_hours)
    for author, part in taking.items():
        if part is not None and now - last_seen[author] <= lease:
            state.workers.append(Worker(author, part, last_seen[author]))
    state.workers.sort(key=lambda w: w.last_seen, reverse=True)
    return state


def resolution_checklist(problem: dict, root: Path, today: dt.date, window_days: int,
                         open_challenges: int | None = None) -> list[tuple[bool, str]]:
    """What is still missing before a verified problem can be resolved."""
    ver = problem.get("verification") or {}
    if not ver:
        return []
    verified_on = dt.date.fromisoformat(ver["date"])
    window_end = verified_on + dt.timedelta(days=window_days)
    channels = sum(1 for b in problem["why_it_matters"]["beneficiaries"] if b.get("public_channel"))
    needed_notices = max(1, channels)
    items = [
        (True, f"verified on {verified_on} via #{ver['pull_request']}"),
        (today >= window_end, f"challenge window ends {window_end}"),
    ]
    if open_challenges is not None:
        items.append((open_challenges == 0, f"no open challenges ({open_challenges} open)"))
    items += [
        ((root / "problems" / problem["id"] / "SOLUTION.md").is_file(), "SOLUTION.md written"),
        (bool(ver.get("doi")), "DOI recorded in verification.doi"),
        (len(ver.get("notices", [])) >= needed_notices, f"beneficiaries notified ({len(ver.get('notices', []))}/{needed_notices} notices in verification.notices)"),
    ]
    return items


def render(problem: dict, state: BoardState, repo: str, now: dt.datetime, lease_hours: float,
           checklist: list[tuple[bool, str]] | None = None) -> str:
    pid = problem["id"]
    link = f"https://github.com/{repo}/tree/main/problems/{pid}"
    out = [
        START,
        f"**[{problem['title']}]({link})**",
        "",
        f"Status: `{problem['status']}` · contract: `{problem['contract']['type']}` · difficulty: {problem.get('difficulty') or '?'}",
        *(["", "**Admitted without independent review** (founder exception, GOVERNANCE.md)."]
          if problem.get("admitted_without_review") else []),
        "",
        f"### Working now (leases lapse after {lease_hours:g} h of silence)",
    ]
    if state.workers:
        out += ["| Who | On | Last seen (UTC) |", "|---|---|---|"]
        out += [f"| @{w.author} | {_cell(w.part)} | {w.last_seen:%Y-%m-%d %H:%M} |" for w in state.workers]
    else:
        out.append("Nobody. Post `TAKING:` to start.")
    for kind, heading in (("PLAN", "Plans"), ("DONE", "Done"), ("DEAD END", "Dead ends (read these first)"), ("SPLIT", "Proposed splits")):
        entries = state.entries.get(kind, [])
        if not entries:
            continue
        out += ["", f"### {heading}"]
        for e in entries[-MAX_ITEMS:]:
            out.append(f"- @{e.author}: {_cell(e.text) or '(no text)'} ([link]({e.url}))")
        if len(entries) > MAX_ITEMS:
            out.append(f"- … and {len(entries) - MAX_ITEMS} earlier")
    if checklist:
        out += ["", "### Resolution checklist"]
        out += [f"- [{'x' if ok else ' '}] {text}" for ok, text in checklist]
    out += [
        "",
        f"<sub>Updated {now:%Y-%m-%d %H:%M} UTC by the board workflow. Comment with "
        "`PLAN:`, `TAKING:`, `BEAT:`, `DONE:`, `DEAD END:`, `SPLIT:` or `RELEASE:` (see CONTRIBUTING.md).</sub>",
        END,
    ]
    return "\n".join(out)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


# ----------------------------------------------------------------- GitHub sync

def list_boards(repo: str, label: str) -> dict[str, dict]:
    issues = gh.run_json(["issue", "list", "--repo", repo, "--label", label, "--state", "all",
                          "--limit", "1000", "--json", "number,title,state,body"]) or []
    boards = {}
    for issue in issues:
        m = re.match(r"^\[board\]\s+(\S+)", issue["title"])
        if m:
            boards[m.group(1)] = issue
    return boards


def board_comments(repo: str, number: int) -> list[dict]:
    data = gh.run_json(["issue", "view", str(number), "--repo", repo, "--json", "comments"]) or {}
    return [
        {"author": (c.get("author") or {}).get("login", "ghost"), "body": c.get("body", ""),
         "createdAt": c["createdAt"], "url": c.get("url", "")}
        for c in data.get("comments", [])
    ]


def count_open_challenges(repo: str, pid: str) -> int:
    issues = gh.run_json(["issue", "list", "--repo", repo, "--state", "open", "--search",
                          f'"CHALLENGE: {pid}" in:title', "--json", "number,title"]) or []
    return sum(1 for i in issues if i["title"].strip().startswith(f"CHALLENGE: {pid}"))


def problems(root: Path) -> list[dict]:
    out = []
    for path in sorted((root / "problems").glob("*/problem.yaml")):
        out.append(load_yaml(path))
    return out


def accepts_work(problem: dict) -> bool:
    return problem["status"] in ACCEPTS_WORK or (
        problem["status"] == "resolved" and problem["contract"]["type"] == "benchmark")


def sync(root: Path, repo: str, now: dt.datetime, dry_run: bool = False) -> list[str]:
    params = load_params(root)
    label = params["project"]["board_label"]
    lease_hours = params["collaboration"]["lease_hours"]
    window = params["resolution"]["challenge_window_days"]
    boards = list_boards(repo, label)
    actions = []
    for problem in problems(root):
        pid = problem["id"]
        issue = boards.get(pid)
        if not accepts_work(problem):
            if issue and issue["state"] == "OPEN":
                actions.append(f"close board for {pid} ({problem['status']})")
                if not dry_run:
                    gh.run(["issue", "close", str(issue["number"]), "--repo", repo, "--comment",
                            f"This problem is now `{problem['status']}`; the board is closed."])
            continue
        comments = board_comments(repo, issue["number"]) if issue else []
        state = parse(comments, now, lease_hours)
        checklist = None
        if problem["status"] == "verified":
            checklist = resolution_checklist(problem, root, now.date(), window, count_open_challenges(repo, pid))
        body = render(problem, state, repo, now, lease_hours, checklist)
        if issue is None:
            actions.append(f"create board for {pid}")
            if not dry_run:
                gh.run(["issue", "create", "--repo", repo, "--title", f"[board] {pid}", "--label", label, "--body", body])
        else:
            old = issue.get("body") or ""
            new = _replace_summary(old, body)
            if issue["state"] != "OPEN":
                actions.append(f"reopen board for {pid}")
                if not dry_run:
                    gh.run(["issue", "reopen", str(issue["number"]), "--repo", repo])
            if _strip_timestamp(new) != _strip_timestamp(old):
                actions.append(f"update board for {pid}")
                if not dry_run:
                    gh.run(["issue", "edit", str(issue["number"]), "--repo", repo, "--body", new])
    return actions


def activity(root: Path, repo: str, now: dt.datetime) -> dict[str, int]:
    """How many accounts hold an active claim, and on how many problems (for the website)."""
    params = load_params(root)
    lease_hours = params["collaboration"]["lease_hours"]
    boards = list_boards(repo, params["project"]["board_label"])
    people: set[str] = set()
    busy = 0
    for problem in problems(root):
        issue = boards.get(problem["id"])
        if issue is None or not accepts_work(problem):
            continue
        workers = parse(board_comments(repo, issue["number"]), now, lease_hours).workers
        people.update(w.author for w in workers)
        busy += bool(workers)
    return {"people": len(people), "problems": busy}


def _replace_summary(old: str, summary: str) -> str:
    if START in old and END in old:
        return old[: old.index(START)] + summary + old[old.index(END) + len(END):]
    return summary + ("\n\n" + old if old.strip() else "")


def _strip_timestamp(text: str) -> str:
    return re.sub(r"Updated \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC", "", text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sync")
    p.add_argument("--repo")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("activity", help="print the number of active claims as JSON")
    p.add_argument("--repo")
    args = parser.parse_args(argv)
    utf8_output()
    repo = args.repo or load_params(REPO_ROOT)["project"]["repository"]
    now = dt.datetime.now(dt.timezone.utc)
    if args.cmd == "activity":
        print(json.dumps(activity(REPO_ROOT, repo, now)))
        return 0
    for action in sync(REPO_ROOT, repo, now, args.dry_run):
        print(action)
    return 0


if __name__ == "__main__":
    sys.exit(main())
