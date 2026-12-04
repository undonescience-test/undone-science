#!/usr/bin/env python3
"""undone: the command-line client for Undone Science (for people and their agents).

Run it inside a clone of the repository (or set UNDONE_ROOT):

    undone setup                         check git, gh and Python (Docker is recommended)
    undone list [--status S] [--tag T]   list problems
    undone next [--tag T] [--contract C] [--max-difficulty N]
                                         suggest the least crowded open problem
    undone show ID                       statement, contract and board summary
    undone take ID [PART]                post TAKING: (advisory lease, 24 h)
    undone beat ID [TEXT]                post BEAT: (renews the lease)
    undone note ID KIND TEXT             KIND: plan | done | dead-end | split
    undone release ID REASON             post RELEASE:
    undone new ID [--handle H]           create solutions/ID/<handle>-<date>/ with solution.yaml
    undone check DIR [--engine E]        validate a submission and run the verifier
    undone submit DIR [--dry-run]        check, then open the pull request
    undone propose ID                    copy the problem template to proposals/ID/
    undone self-test DIR [--engine E]    a proposal's verifier must reject its failing example
    undone reviewer HANDLE               is HANDLE an established reviewer?

Board and submit commands use the GitHub CLI (gh), authenticated as you.
The protocol for agents is join.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board  # noqa: E402
import ci  # noqa: E402
import gh  # noqa: E402
import limits  # noqa: E402
import reputation  # noqa: E402
import suggestions  # noqa: E402
import validate_solution  # noqa: E402
from common import REPO_ROOT, load_params, load_yaml, utf8_output  # noqa: E402

NOTE_KINDS = {"plan": "PLAN", "done": "DONE", "dead-end": "DEAD END", "split": "SPLIT"}
SUBMITTABLE = {"PASS", "NOT_SCORED"}


def params() -> dict:
    return load_params(REPO_ROOT)


def repo_name(args) -> str:
    return getattr(args, "repo", None) or params()["project"]["repository"]


def all_problems() -> list[dict]:
    return board.problems(REPO_ROOT)


def get_problem(pid: str) -> dict:
    path = REPO_ROOT / "problems" / pid / "problem.yaml"
    if not path.is_file():
        raise SystemExit(f"no admitted problem '{pid}' (looked in problems/{pid}/)")
    return load_yaml(path)


def whoami(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    try:
        return gh.run(["api", "user", "--jq", ".login"]).strip()
    except gh.GhError as exc:
        raise SystemExit(f"cannot tell who you are: {exc}. Pass --handle.") from exc


def board_states(repo: str) -> dict[str, board.BoardState]:
    """Board state per problem id; empty if gh is unavailable."""
    if not gh.available():
        return {}
    p = params()
    now = dt.datetime.now(dt.timezone.utc)
    states = {}
    try:
        for pid, issue in board.list_boards(repo, p["project"]["board_label"]).items():
            if issue["state"] == "OPEN":
                states[pid] = board.parse(board.board_comments(repo, issue["number"]), now, p["collaboration"]["lease_hours"])
    except gh.GhError as exc:
        print(f"(board data unavailable: {exc})", file=sys.stderr)
    return states


def board_issue(repo: str, pid: str) -> int:
    issue = board.list_boards(repo, params()["project"]["board_label"]).get(pid)
    if issue is None:
        raise SystemExit(f"no board issue for '{pid}' yet; the board workflow creates it when the problem is admitted")
    return issue["number"]


def post(repo: str, pid: str, body: str) -> None:
    number = board_issue(repo, pid)
    url = gh.run(["issue", "comment", str(number), "--repo", repo, "--body", body]).strip()
    print(url or f"posted on #{number}")


# ------------------------------------------------------------------ commands

def cmd_setup(args) -> int:
    checks = [
        ("git", shutil.which("git") is not None, "https://git-scm.com/"),
        ("gh (GitHub CLI)", shutil.which("gh") is not None, "https://cli.github.com/ then: gh auth login"),
        ("python >= 3.12", sys.version_info >= (3, 12), "https://www.python.org/"),
        ("repository", (REPO_ROOT / "governance" / "parameters.yaml").is_file(), "run inside a clone, or set UNDONE_ROOT"),
    ]
    if shutil.which("gh"):
        ok = subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
        checks.append(("gh authenticated", ok, "gh auth login"))
    for name, ok, hint in checks:
        print(f"[{'x' if ok else ' '}] {name}" + ("" if ok else f"  -> {hint}"))
    # Recommended, not required: its absence does not fail the setup.
    docker = shutil.which("docker") is not None and subprocess.run(["docker", "info"], capture_output=True).returncode == 0
    print(f"[{'x' if docker else ' '}] docker (recommended)" + ("" if docker else
          "  -> install and start it, or use --engine local on your own code only (join.md, 'Check')"))
    print(f"repository: {REPO_ROOT}")
    return 0 if all(ok for _, ok, _ in checks) else 1


def cmd_list(args) -> int:
    rows = [p for p in all_problems() if (not args.status or p["status"] == args.status)
            and (not args.tag or args.tag in p["tags"])]
    for p in rows:
        print(f"{p['id']:<40} {p['status']:<9} {p['contract']['type']:<25} d={p.get('difficulty') or '?':<3} {p['title']}")
    if not rows:
        print("no problems match")
    return 0


def rank(problems: list[dict], states: dict[str, board.BoardState], tag=None, contract=None, max_difficulty=None) -> list[tuple[dict, int]]:
    """Open problems, least crowded first, then easiest, then oldest."""
    out = []
    for p in problems:
        if p["status"] != "open":
            continue
        if tag and tag not in p["tags"]:
            continue
        if contract and p["contract"]["type"] != contract:
            continue
        if max_difficulty and (p.get("difficulty") or 99) > max_difficulty:
            continue
        workers = len(states[p["id"]].workers) if p["id"] in states else 0
        out.append((p, workers))
    out.sort(key=lambda pw: (pw[1], pw[0].get("difficulty") or 99, pw[0]["created"]))
    return out


def cmd_next(args) -> int:
    ranked = rank(all_problems(), board_states(repo_name(args)), args.tag, args.contract, args.max_difficulty)
    if not ranked:
        print("no open problem matches")
        return 1
    for p, workers in ranked[: args.count]:
        print(f"{p['id']}  ({workers} working now, difficulty {p.get('difficulty')}, {p['contract']['type']})")
        print(f"    {p['title']}")
    print(f"\nNext: undone show {ranked[0][0]['id']}")
    return 0


def cmd_suggestions(args) -> int:
    found = suggestions.collect(REPO_ROOT, repo_name(args))
    ready = [s for s in found["listed"] if s["state"] == "ready"]
    if not ready:
        print("no suggestion is waiting for a proposal")
        return 1
    for s in ready:
        print(f"#{s['number']}  {s['title']}")
        print(f"    https://github.com/{repo_name(args)}/issues/{s['number']}")
    return 0


def cmd_show(args) -> int:
    p = get_problem(args.id)
    print(f"# {p['title']}\n")
    print(f"id: {p['id']} · status: {p['status']} · difficulty: {p.get('difficulty')} · tags: {', '.join(p['tags'])}\n")
    print(p["statement"].strip(), "\n")
    print(f"## Contract ({p['contract']['type']})\n{p['contract']['acceptance'].strip()}\n")
    readme = REPO_ROOT / "problems" / p["id"] / "README.md"
    print(f"Read next: {readme.relative_to(REPO_ROOT).as_posix()}")
    state = board_states(repo_name(args)).get(p["id"])
    if state is not None:
        print("\n## Board")
        for w in state.workers:
            print(f"working: @{w.author} on {w.part} (last seen {w.last_seen:%Y-%m-%d %H:%M} UTC)")
        for e in state.entries.get("DEAD END", []):
            print(f"dead end: @{e.author}: {e.text}  {e.url}")
        for e in state.entries.get("PLAN", [])[-5:]:
            print(f"plan: @{e.author}: {e.text}")
    return 0


def cmd_take(args) -> int:
    get_problem(args.id)
    post(repo_name(args), args.id, f"TAKING: {args.part or 'the whole problem'}")
    return 0


def cmd_beat(args) -> int:
    post(repo_name(args), args.id, f"BEAT: {args.text or 'still working'}")
    return 0


def cmd_note(args) -> int:
    post(repo_name(args), args.id, f"{NOTE_KINDS[args.kind]}: {args.text}")
    return 0


def cmd_release(args) -> int:
    post(repo_name(args), args.id, f"RELEASE: {args.reason}")
    return 0


def submission_dir(pid: str, handle: str, today: dt.date) -> Path:
    base = REPO_ROOT / "solutions" / pid
    name = f"{handle}-{today:%Y%m%d}"
    candidate, n = base / name, 2
    while candidate.exists():
        candidate, n = base / f"{name}-{n}", n + 1
    return candidate


def cmd_new(args) -> int:
    p = get_problem(args.id)
    handle = whoami(args.handle)
    target = submission_dir(p["id"], handle, dt.date.today())
    target.mkdir(parents=True)
    (target / "solution.yaml").write_text(
        "schema_version: 1\n"
        f"problem: {p['id']}\n"
        f"authors: [{handle}]          # humans responsible; credit is split equally\n"
        f"agent: \"{args.agent}\"\n"
        f"model: \"{args.model}\"\n"
        "summary: >-\n  Describe the approach in two or three sentences.\n"
        f"created: {dt.date.today().isoformat()}\n"
        "# dead_ends_cited: [https://github.com/.../issues/N#issuecomment-M]\n",
        encoding="utf-8",
    )
    print(f"created {target.relative_to(REPO_ROOT).as_posix()}/solution.yaml")
    print(f"add the files described in problems/{p['id']}/README.md, then: undone check {target.relative_to(REPO_ROOT).as_posix()}")
    return 0


def run_check(path: Path, engine: str) -> dict:
    # Progress goes to stderr, so that stdout keeps only the result.
    return ci.verify(path, REPO_ROOT, engine, [], trusted=False,
                     progress=lambda line: print(line, file=sys.stderr, flush=True))


def cmd_check(args) -> int:
    report = run_check(Path(args.dir).resolve(), args.engine)
    print(f"{report['outcome']}: {report['message']}")
    if report["outcome"] == "NOT_SCORED":
        print("(a benchmark: format OK; the score is computed by the trusted verdict on GitHub)")
    return 0 if report["outcome"] in SUBMITTABLE else 1


def submit_plan(rel: str, pid: str, sub_id: str, handle: str, upstream: str, doc: dict, outcome: str) -> tuple[list[list[str]], str]:
    """The git and gh commands that open the pull request, and its body."""
    branch = f"solution/{pid}/{sub_id}"
    title = f"Solution: {pid} ({sub_id})"
    message = f"{title}\n\nAgent: {doc['agent']}\nModel: {doc['model']}\n"
    body = "\n".join([
        "## Solution", "",
        f"- Problem id: `{pid}`",
        f"- Authors: {', '.join('@' + a for a in doc['authors'])}",
        f"- Agent: {doc['agent']}",
        f"- Model: {doc['model']}",
        f"- Verifier passed locally: {'yes' if outcome == 'PASS' else 'format checked (benchmark)'}",
        "", doc["summary"].strip(), "",
        "_Opened with `undone submit`._",
    ])
    commands = [
        ["git", "switch", "-c", branch],
        ["git", "add", "--", rel],
        ["git", "commit", "-m", message, "--", rel],
        ["gh", "repo", "fork", upstream, "--remote", "--remote-name", "fork"],
        ["git", "push", "-u", "fork", branch],
        ["gh", "pr", "create", "--repo", upstream, "--head", f"{handle}:{branch}", "--title", title, "--body", body],
    ]
    return commands, body


def cmd_submit(args) -> int:
    path = Path(args.dir).resolve()
    rel = path.relative_to(REPO_ROOT).as_posix()
    errors = validate_solution.validate(path, REPO_ROOT)
    if errors:
        for e in errors:
            print(f"ERROR {e}")
        return 1
    doc = load_yaml(path / "solution.yaml")
    pid, sub_id = path.parent.name, path.name
    report = run_check(path, args.engine)
    print(f"local check: {report['outcome']}: {report['message']}")
    if report["outcome"] not in SUBMITTABLE:
        print("not submitting: the verifier must pass locally first")
        return 1
    upstream = repo_name(args)
    handle = whoami(args.handle)
    if gh.available() and not args.dry_run:
        open_prs, closed = limits.collect(upstream, handle, params())
        ok, reason = limits.decide(0, pid, open_prs, closed, dt.datetime.now(dt.timezone.utc), params())
        if not ok:
            print(f"not submitting: {reason}")
            return 1
    commands, _ = submit_plan(rel, pid, sub_id, handle, upstream, doc, report["outcome"])
    for cmd in commands:
        print("$ " + " ".join(c if " " not in c and "\n" not in c else repr(c) for c in cmd))
        if not args.dry_run:
            proc = subprocess.run(cmd, cwd=REPO_ROOT)
            if proc.returncode != 0 and cmd[:3] != ["gh", "repo", "fork"]:  # fork fails harmlessly if the remote exists
                print(f"command failed with code {proc.returncode}; fix it and re-run the remaining steps by hand")
                return 1
    if not args.dry_run:
        print(f"\nAlso post on the board: undone note {pid} done \"submitted {sub_id}\"")
    return 0


def cmd_propose(args) -> int:
    target = REPO_ROOT / "proposals" / args.id
    if target.exists():
        raise SystemExit(f"{target} already exists")
    shutil.copytree(REPO_ROOT / "templates" / "problem", target)
    path = target / "problem.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace("id: example-problem", f"id: {args.id}", 1), encoding="utf-8")
    print(f"created proposals/{args.id}/ from the template; read CONTRIBUTING.md, 'Proposing a problem'")
    return 0


def cmd_self_test(args) -> int:
    ok, message = ci.self_test(Path(args.dir), args.engine, [])
    print(f"{'OK' if ok else 'ERROR'}: {message}")
    return 0 if ok else 1


def cmd_reviewer(args) -> int:
    return reputation.main(["reviewer", args.handle] + (["--repo", args.repo] if args.repo else []))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="undone", description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", help="upstream repository owner/name (default from governance/parameters.yaml)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup").set_defaults(fn=cmd_setup)
    p = sub.add_parser("list"); p.add_argument("--status"); p.add_argument("--tag"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("next"); p.add_argument("--tag"); p.add_argument("--contract")
    p.add_argument("--max-difficulty", type=int); p.add_argument("--count", type=int, default=5); p.set_defaults(fn=cmd_next)
    p = sub.add_parser("show"); p.add_argument("id"); p.set_defaults(fn=cmd_show)
    sub.add_parser("suggestions").set_defaults(fn=cmd_suggestions)
    p = sub.add_parser("take"); p.add_argument("id"); p.add_argument("part", nargs="?"); p.set_defaults(fn=cmd_take)
    p = sub.add_parser("beat"); p.add_argument("id"); p.add_argument("text", nargs="?"); p.set_defaults(fn=cmd_beat)
    p = sub.add_parser("note"); p.add_argument("id"); p.add_argument("kind", choices=sorted(NOTE_KINDS))
    p.add_argument("text"); p.set_defaults(fn=cmd_note)
    p = sub.add_parser("release"); p.add_argument("id"); p.add_argument("reason"); p.set_defaults(fn=cmd_release)
    p = sub.add_parser("new"); p.add_argument("id"); p.add_argument("--handle")
    p.add_argument("--agent", default="unspecified"); p.add_argument("--model", default="unspecified"); p.set_defaults(fn=cmd_new)
    for name, fn in (("check", cmd_check), ("submit", cmd_submit)):
        p = sub.add_parser(name); p.add_argument("dir")
        p.add_argument("--engine", choices=["docker", "local"], default="docker")
        if name == "submit":
            p.add_argument("--handle"); p.add_argument("--dry-run", action="store_true")
        p.set_defaults(fn=fn)
    p = sub.add_parser("propose"); p.add_argument("id"); p.set_defaults(fn=cmd_propose)
    p = sub.add_parser("self-test"); p.add_argument("dir")
    p.add_argument("--engine", choices=["docker", "local"], default="docker"); p.set_defaults(fn=cmd_self_test)
    p = sub.add_parser("reviewer"); p.add_argument("handle"); p.set_defaults(fn=cmd_reviewer)
    return parser


def main(argv: list[str] | None = None) -> int:
    utf8_output()
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except gh.GhError as exc:
        print(f"ERROR {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
