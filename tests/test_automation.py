"""Tests for milestone 3: board, status, reputation, limits and the CLI.
GitHub is replaced by a fake `gh` runner.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "examples"
sys.path.insert(0, str(REPO / "tools"))

import board  # noqa: E402
import gh  # noqa: E402
import limits  # noqa: E402
import reputation  # noqa: E402
import status  # noqa: E402
import undone_cli  # noqa: E402
import validate_problem  # noqa: E402
from common import load_params, load_yaml, set_top_level  # noqa: E402

NOW = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.timezone.utc)
PARAMS = load_params(REPO)


@pytest.fixture
def tree(tmp_path):
    """A repository-like tree with the example problems admitted."""
    for sub in ("governance", "schema", "templates"):
        shutil.copytree(REPO / sub, tmp_path / sub)
    shutil.copytree(EXAMPLES / "problems", tmp_path / "problems")
    shutil.copytree(EXAMPLES / "solutions", tmp_path / "solutions")
    (tmp_path / "proposals").mkdir()
    return tmp_path


@pytest.fixture
def fake_gh():
    calls = []
    responses = {}

    def runner(args):
        calls.append(args)
        for key, value in responses.items():
            if all(part in args for part in key):
                return value if isinstance(value, str) else json.dumps(value)
        return ""

    gh.runner = runner
    yield calls, responses
    gh.runner = None


def comment(author, body, hours_ago, n=0):
    at = NOW - dt.timedelta(hours=hours_ago)
    return {"author": author, "body": body, "createdAt": at.isoformat().replace("+00:00", "Z"),
            "url": f"https://github.com/o/r/issues/1#issuecomment-{n or int(hours_ago * 10)}"}


# ------------------------------------------------------------ YAML key edits

def test_set_top_level_keeps_comments_and_layout():
    text = "# header\nid: x   # the id\nstatus: open\nnotes: |\n  a\n  b\n\n# trailing comment\ntags: [a]\n"
    out = set_top_level(text, "status", "verified")
    assert "# header\nid: x   # the id\nstatus: verified\n" in out
    out = set_top_level(out, "notes", None)
    assert "notes" not in out and "# trailing comment" in out and "tags: [a]" in out
    out = set_top_level(out, "verification", {"solution": "solutions/x/a-20261201", "pull_request": 3, "date": "2026-12-01"})
    assert yaml.safe_load(out)["verification"]["pull_request"] == 3
    out = set_top_level(out, "verification", {"solution": "solutions/x/b-20261202", "pull_request": 4, "date": "2026-12-02"})
    assert out.count("verification:") == 1 and yaml.safe_load(out)["verification"]["pull_request"] == 4


# --------------------------------------------------------------------- board

def test_classify():
    assert board.classify("DEAD END: tried X\nlong details") == ("DEAD END", "tried X")
    assert board.classify("  TAKING:   part A") == ("TAKING", "part A")
    assert board.classify("I am TAKING: this") is None
    assert board.classify("plan: lowercase") is None


def test_leases_lapse_and_release():
    comments = [
        comment("alice", "TAKING: data cleaning", 30),
        comment("alice", "BEAT: still here", 2),
        comment("bob", "TAKING: modelling", 30),          # silent for 30 h: lapsed
        comment("carol", "TAKING: figures", 5),
        comment("carol", "RELEASE: out of time", 1),
        comment("dave", "DEAD END: linear model underfits", 3),
    ]
    state = board.parse(comments, NOW, 24)
    assert [w.author for w in state.workers] == ["alice"]
    assert state.workers[0].part == "data cleaning"
    assert state.entries["DEAD END"][0].author == "dave"


def test_render_and_checklist(tree):
    problem = load_yaml(tree / "problems" / "co2-mauna-loa-trend" / "problem.yaml")
    problem.update(status="verified", verification={"solution": "solutions/co2-mauna-loa-trend/demo-20261201",
                                                    "pull_request": 7, "date": "2026-12-01"})
    checklist = board.resolution_checklist(problem, tree, NOW.date(), 14, open_challenges=0)
    assert (False, "challenge window ends 2026-12-15") in checklist
    assert any(not ok and "SOLUTION.md" in text for ok, text in checklist)
    state = board.parse([comment("alice", "TAKING: all", 1), comment("bob", "DEAD END: a|b", 2)], NOW, 24)
    body = board.render(problem, state, "o/r", NOW, 24, checklist)
    assert "@alice" in body and "a\\|b" in body and "Resolution checklist" in body
    assert body.startswith(board.START) and body.endswith(board.END)


def test_sync_creates_and_closes_boards(tree, fake_gh):
    calls, responses = fake_gh
    path = tree / "problems" / "iso8601-duration-parser" / "problem.yaml"
    path.write_text(set_top_level(path.read_text(encoding="utf-8"), "status", "closed") + "closed_reason: withdrawn\n", encoding="utf-8")
    responses[("issue", "list", "--label")] = [
        {"number": 5, "title": "[board] iso8601-duration-parser", "state": "OPEN", "body": ""},
        {"number": 6, "title": "[board] co2-mauna-loa-trend", "state": "OPEN", "body": "intro"},
    ]
    responses[("issue", "view", "6")] = {"comments": [{"author": {"login": "alice"}, "body": "TAKING: all",
                                                       "createdAt": "2026-12-10T11:00:00Z", "url": "u"}]}
    actions = board.sync(tree, "o/r", NOW)
    assert "close board for iso8601-duration-parser (closed)" in actions
    assert "create board for synthetic-classification-demo" in actions
    assert "update board for co2-mauna-loa-trend" in actions
    edit = next(c for c in calls if c[:3] == ["issue", "edit", "6"])
    assert "intro" in edit[-1] and "@alice" in edit[-1]


def test_activity_counts_people_once_and_only_active_claims(tree, fake_gh):
    _, responses = fake_gh
    responses[("issue", "list", "--label")] = [
        {"number": 5, "title": "[board] iso8601-duration-parser", "state": "OPEN", "body": ""},
        {"number": 6, "title": "[board] co2-mauna-loa-trend", "state": "OPEN", "body": ""},
    ]

    def claim(author, body, at):
        return {"author": {"login": author}, "body": body, "createdAt": at, "url": "u"}

    responses[("issue", "view", "5")] = {"comments": [claim("alice", "TAKING: parser", "2026-12-10T11:00:00Z")]}
    responses[("issue", "view", "6")] = {"comments": [
        claim("alice", "TAKING: fit", "2026-12-10T10:00:00Z"),
        claim("bob", "TAKING: data", "2026-12-08T10:00:00Z"),  # lapsed
    ]}
    assert board.activity(tree, "o/r", NOW) == {"people": 1, "problems": 2}


# -------------------------------------------------------------------- status

def test_merge_verifies_open_problem_and_stays_valid(tree):
    sol = "solutions/co2-mauna-loa-trend/demo-20261201"
    assert status.apply_merge(tree, sol, 12, "2026-12-02") == "co2-mauna-loa-trend: open -> verified by #12"
    doc = load_yaml(tree / "problems" / "co2-mauna-loa-trend" / "problem.yaml")
    assert doc["status"] == "verified" and doc["verification"]["pull_request"] == 12
    assert validate_problem.run(tree, config_root=REPO).errors == []


def test_merge_on_resolved_benchmark_adds_record(tree):
    path = tree / "problems" / "synthetic-classification-demo" / "problem.yaml"
    text = status.mark_verified(path.read_text(encoding="utf-8"), "solutions/synthetic-classification-demo/demo-20261201", 3, "2026-11-01")
    path.write_text(status.mark_resolved(text), encoding="utf-8")
    status.apply_merge(tree, "solutions/synthetic-classification-demo/demo-20261201", 9, "2026-12-05", 0.99)
    doc = load_yaml(path)
    assert doc["records"] == [{"solution": "solutions/synthetic-classification-demo/demo-20261201",
                               "pull_request": 9, "date": "2026-12-05", "score": 0.99}]
    assert validate_problem.run(tree, config_root=REPO).errors == []


def test_resolve_due_needs_everything(tree, fake_gh):
    _, responses = fake_gh
    pid = "co2-mauna-loa-trend"
    path = tree / "problems" / pid / "problem.yaml"
    status.apply_merge(tree, f"solutions/{pid}/demo-20261201", 12, "2026-11-01")
    responses[("issue", "list", "--search")] = []  # no open challenges
    first = status.resolve_due(tree, "o/r", NOW.date(), dry_run=False)
    assert "not yet resolvable" in first[0] and "SOLUTION.md" in first[0]
    doc = load_yaml(path)
    ver = {**doc["verification"], "doi": "10.5281/zenodo.123456", "notices": ["https://example.org/forum/1"]}
    path.write_text(set_top_level(path.read_text(encoding="utf-8"), "verification", ver), encoding="utf-8")
    (tree / "problems" / pid / "SOLUTION.md").write_text("# report\n")
    assert status.resolve_due(tree, "o/r", NOW.date(), dry_run=False) == [f"{pid}: verified -> resolved"]
    assert load_yaml(path)["status"] == "resolved"


def test_resolve_due_blocked_by_open_challenge(tree, fake_gh):
    _, responses = fake_gh
    pid = "co2-mauna-loa-trend"
    status.apply_merge(tree, f"solutions/{pid}/demo-20261201", 12, "2026-11-01")
    responses[("issue", "list", "--search")] = [{"number": 40, "title": f"CHALLENGE: {pid} leaked data"}]
    assert "1 open" in status.resolve_due(tree, "o/r", NOW.date(), dry_run=True)[0]


# ---------------------------------------------------------------- reputation

def _admitted(tree, pid, proposer, suggestion):
    folder = tree / "problems" / pid
    folder.mkdir(parents=True)
    (folder / "problem.yaml").write_text(
        f"id: {pid}\nstatus: open\ndifficulty: 3\nproposer: {proposer}\nsuggestion: {suggestion}\n", encoding="utf-8")


def test_admitted_suggestions_credit_their_author_once(tree):
    _admitted(tree, "first-idea", "alice", 41)
    _admitted(tree, "same-idea-again", "alice", 41)
    _admitted(tree, "second-idea", "alice", 42)
    _admitted(tree, "own-idea", "carol", 43)
    events = reputation.Events(suggestions={41: "Bea", 42: "bea", 43: "Carol"})
    ledger = reputation.compute(tree, events, PARAMS)
    assert ledger.totals()["bea"] == 2 * PARAMS["reputation"]["suggestion_points"]
    assert ledger.suggested["bea"] == 2
    assert "carol" not in ledger.totals() and "carol" not in ledger.suggested


def test_an_admitted_suggestion_can_make_a_reviewer(tree, monkeypatch):
    _admitted(tree, "first-idea", "alice", 41)
    _admitted(tree, "second-idea", "alice", 42)
    ledger = reputation.compute(tree, reputation.Events(suggestions={41: "bea", 42: "bea"}), PARAMS)
    answers = {"api": {"created_at": "2026-01-01T00:00:00Z"}, "pr": []}   # no merged pull request
    monkeypatch.setattr(reputation.gh, "run_json", lambda args: answers[args[0]])
    checks = reputation.reviewer_status("bea", "o/r", ledger, PARAMS, dt.date(2026, 6, 1))
    assert all(ok for ok, _ in checks), checks


@pytest.mark.parametrize("closer, points", [("author", 0), ("maintainer", 2)])
def test_closing_your_own_proposal_gives_no_review_points(tree, monkeypatch, closer, points):
    def run_json(args):
        if args[:2] == ["pr", "list"]:
            return [{"number": 5, "author": {"login": "author"}, "state": "CLOSED"}] if "proposal" in args else []
        if args[0] == "api" and args[1].endswith("/issues/5"):
            return {"closed_by": {"login": closer}}
        if args[0] == "api" and args[1].endswith("/issues/5/comments"):
            return [{"user": {"login": "objector"}, "body": "OBJECTION: unclear"}]
        return []

    monkeypatch.setattr(reputation.gh, "run_json", run_json)
    events = reputation.collect("o/r", tree, PARAMS)
    assert reputation.compute(tree, events, PARAMS).totals().get("objector", 0) == points


def test_reputation(tree):
    pid = "co2-mauna-loa-trend"
    sol_dir = tree / "solutions" / pid / "demo-20261201"
    sol = load_yaml(sol_dir / "solution.yaml")
    sol.update(authors=["Alice", "bob"], dead_ends_cited=["https://github.com/o/r/issues/1#issuecomment-9"])
    (sol_dir / "solution.yaml").write_text(yaml.safe_dump(sol), encoding="utf-8")
    path = tree / "problems" / pid / "problem.yaml"
    text = status.mark_verified(path.read_text(encoding="utf-8"), f"solutions/{pid}/demo-20261201", 3, "2026-11-01")
    text = set_top_level(status.mark_resolved(text), "difficulty", 4)  # V = 40
    path.write_text(text, encoding="utf-8")
    events = reputation.Events(
        proposals=[{"number": 1, "author": "demo", "decided": True, "reviewers": ["carol", "demo", "Carol"]},
                   {"number": 2, "author": "x", "decided": False, "reviewers": ["carol"]}],
        challenges=[{"author": "erin", "problem": pid, "outcome": "accepted"},
                    {"author": "frank", "problem": pid, "outcome": "frivolous"}],
        spam_authors=["frank"],
        comment_authors={"https://github.com/o/r/issues/1#issuecomment-9": "dave"},
    )
    totals = reputation.compute(tree, events, PARAMS).totals()
    assert totals["alice"] == 20 and totals["bob"] == 20       # 40 split equally
    assert totals["demo"] == 8                                 # 20 % of 40; no points for reviewing own proposal
    assert totals["carol"] == 2                                # one decided review, counted once
    assert totals["erin"] == 20                                # 50 % of 40
    assert totals["dave"] == 1
    assert totals["frank"] == 0                                # -5 -2, floored at 0


# -------------------------------------------------------------------- limits

def test_limits():
    ok, _ = limits.decide(3, "p", [{"number": 1, "problem": "p"}, {"number": 3, "problem": "p"}], [], NOW, PARAMS)
    assert ok
    ok, reason = limits.decide(3, "p", [{"number": 1, "problem": "p"}, {"number": 2, "problem": "p"}, {"number": 3, "problem": "p"}], [], NOW, PARAMS)
    assert not ok and "per problem" in reason
    many = [{"number": i, "problem": f"q{i}"} for i in range(10)]
    assert not limits.decide(99, "p", many, [], NOW, PARAMS)[0]
    recent = [{"merged": False, "rejected": True, "closed_at": "2026-12-09T00:00:00Z"}] * 19 + \
             [{"merged": True, "rejected": False, "closed_at": "2026-11-01T00:00:00Z"}]
    ok, reason = limits.decide(1, "p", [], recent, NOW, PARAMS)
    assert not ok and "paused until 2026-12-16" in reason
    assert limits.decide(1, "p", [], recent, NOW + dt.timedelta(days=8), PARAMS)[0]
    assert limits.decide(1, "p", [], recent[:10], NOW, PARAMS)[0]  # fewer than 20: no throttling


# ----------------------------------------------------------------------- CLI

def test_rank_prefers_least_crowded_then_easiest():
    probs = [
        {"id": "a", "status": "open", "difficulty": 5, "created": "2026-01-01", "tags": ["x"], "contract": {"type": "benchmark"}},
        {"id": "b", "status": "open", "difficulty": 2, "created": "2026-01-02", "tags": ["x"], "contract": {"type": "benchmark"}},
        {"id": "c", "status": "verified", "difficulty": 1, "created": "2026-01-01", "tags": ["x"], "contract": {"type": "benchmark"}},
        {"id": "d", "status": "open", "difficulty": 1, "created": "2026-01-01", "tags": ["y"], "contract": {"type": "artifact-tests"}},
    ]
    busy = board.BoardState(workers=[board.Worker("z", "all", NOW)])
    ranked = undone_cli.rank(probs, {"d": busy})
    assert [p["id"] for p, _ in ranked] == ["b", "a", "d"]
    assert [p["id"] for p, _ in undone_cli.rank(probs, {}, tag="y")] == ["d"]
    assert [p["id"] for p, _ in undone_cli.rank(probs, {}, max_difficulty=3)] == ["d", "b"]


def test_new_and_submit_plan(tree, monkeypatch):
    monkeypatch.setattr(undone_cli, "REPO_ROOT", tree)
    assert undone_cli.main(["new", "co2-mauna-loa-trend", "--handle", "demo", "--agent", "A", "--model", "M"]) == 0
    new = [d for d in (tree / "solutions" / "co2-mauna-loa-trend").iterdir() if d.name != "demo-20261201"]
    assert len(new) == 1 and new[0].name.startswith("demo-")
    doc = load_yaml(new[0] / "solution.yaml")
    assert doc["authors"] == ["demo"] and doc["agent"] == "A"
    commands, body = undone_cli.submit_plan("solutions/p/demo-20261201", "p", "demo-20261201", "demo", "o/r",
                                            {"agent": "A", "model": "M", "authors": ["demo"], "summary": "s"}, "PASS")
    assert commands[0] == ["git", "switch", "-c", "solution/p/demo-20261201"]
    assert commands[-1][:4] == ["gh", "pr", "create", "--repo"] and "demo:solution/p/demo-20261201" in commands[-1]
    assert "Verifier passed locally: yes" in body


def test_submission_dir_avoids_collisions(tree, monkeypatch):
    monkeypatch.setattr(undone_cli, "REPO_ROOT", tree)
    day = dt.date(2026, 12, 1)
    assert undone_cli.submission_dir("co2-mauna-loa-trend", "demo", day).name == "demo-20261201-2"
    assert undone_cli.submission_dir("co2-mauna-loa-trend", "eve", day).name == "eve-20261201"


def test_check_and_propose(tree, monkeypatch, capsys):
    monkeypatch.setattr(undone_cli, "REPO_ROOT", tree)
    monkeypatch.setattr(undone_cli, "run_check", lambda path, engine: __import__("ci").verify(path, tree, "local", [EXAMPLES / "mirror"]))
    assert undone_cli.main(["check", str(tree / "solutions" / "co2-mauna-loa-trend" / "demo-20261201")]) == 0
    assert "PASS" in capsys.readouterr().out
    assert undone_cli.main(["propose", "my-new-problem"]) == 0
    doc = load_yaml(tree / "proposals" / "my-new-problem" / "problem.yaml")
    assert doc["id"] == "my-new-problem"
