"""Tests for tools/admit.py: the admission decision and the admitted problem.yaml."""

from __future__ import annotations

import copy
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import admit  # noqa: E402
import gh  # noqa: E402
import reputation  # noqa: E402
import validate_problem  # noqa: E402
from common import load_params, set_top_level  # noqa: E402

NOW = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.timezone.utc)
PARAMS = load_params(REPO)
SEED = "spain-ica-reference-implementation"


HEAD = "0123456789abcdef0123456789abcdef01234567"


def cand(pid="some-proposal", proposer="alice", days=8, entries=(), labels=(), parent=None, kind="pr",
         author=None, head=HEAD, stray=()):
    return admit.Candidate(kind, 7, pid, proposer, NOW - dt.timedelta(days=days), set(labels),
                           [admit.Entry(*e) if isinstance(e, tuple) else e for e in entries], parent,
                           author or proposer, head, list(stray))


def approve(author, difficulty=None, review=False):
    body = "" if review else f"APPROVE: looks good (commit: {HEAD[:9]})"
    if difficulty is not None:
        body += f"\ndifficulty: {difficulty}"
    return admit.Entry(author, body, approved_review=review, commit=HEAD if review else None)


def phase(n):
    p = copy.deepcopy(PARAMS)
    p["governance"]["phase"] = n
    return p


nobody = lambda handle: False  # noqa: E731
everyone = lambda handle: True  # noqa: E731


def test_phase0_one_maintainer_approval_suffices():
    d = admit.decide(cand(entries=[approve("mia", 4)]), PARAMS, NOW, {"mia"}, nobody)
    assert d.admit and d.difficulty == 4 and d.approvers == ["mia"]


def test_waits_for_the_window():
    p = copy.deepcopy(PARAMS)
    p["admission"]["min_open_days"] = 7  # independent of the configured value
    d = admit.decide(cand(days=6, entries=[approve("mia", 4)]), p, NOW, {"mia"}, nobody)
    assert not d.admit and any("open 6 of 7 days" in r for r in d.reasons)


def test_objection_blocks_until_ruled():
    entries = [approve("mia", 4), admit.Entry("bob", "OBJECTION: already-solved, see https://example.org")]
    assert not admit.decide(cand(entries=entries), PARAMS, NOW, {"mia"}, nobody).admit
    ruled = cand(entries=entries, labels=["objections-resolved"])
    assert admit.decide(ruled, PARAMS, NOW, {"mia"}, nobody).admit


def test_proposer_cannot_approve_own_proposal():
    d = admit.decide(cand(proposer="mia", entries=[approve("mia", 4)]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and d.approvers == []


def test_seed_exception_allows_the_maintainer_proposer():
    c = cand(pid=SEED, proposer="mia", entries=[approve("mia", 2)], kind="issue")
    assert admit.decide(c, PARAMS, NOW, {"mia"}, nobody).admit
    # The exception is for the maintainer only: a non-maintainer proposer still cannot self-approve.
    not_maintainer = cand(pid=SEED, proposer="zoe", entries=[approve("zoe", 2)])
    assert not admit.decide(not_maintainer, PARAMS, NOW, {"mia"}, nobody).admit


def test_phase1_needs_two_established_reviewers():
    entries = [approve("r1", 3), approve("r2", 6, review=True)]
    d = admit.decide(cand(entries=entries), phase(1), NOW, {"mia"}, everyone)
    assert d.admit and d.difficulty == 5  # median 4.5 rounds half up
    one = admit.decide(cand(entries=entries[:1]), phase(1), NOW, {"mia"}, everyone)
    assert not one.admit
    unestablished = admit.decide(cand(entries=entries), phase(1), NOW, {"mia"}, nobody)
    assert not unestablished.admit


def test_subproblem_needs_one_reviewer():
    d = admit.decide(cand(entries=[approve("r1", 3)], parent="big-problem"), phase(1), NOW, set(), everyone)
    assert d.admit


def test_difficulty_is_required_and_bounded():
    d = admit.decide(cand(entries=[approve("mia")]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and any("difficulty" in r for r in d.reasons)
    d = admit.decide(cand(entries=[approve("mia", 42)]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit  # out of range suggestions are ignored


def test_outsiders_do_not_set_the_difficulty():
    entries = [approve("mia", 4), approve("stranger", 10), approve("other", 10)]
    d = admit.decide(cand(entries=entries), PARAMS, NOW, {"mia"}, nobody)
    assert d.admit and d.difficulty == 4 and d.approvers == ["mia"]
    # nor do they supply the one the maintainer left out
    d = admit.decide(cand(entries=[approve("mia"), approve("stranger", 10)]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and d.difficulty is None


def test_established_reviewers_count_beside_the_maintainer():
    entries = [approve("mia", 4), approve("r1", 8), approve("stranger", 10)]
    d = admit.decide(cand(entries=entries), PARAMS, NOW, {"mia"}, lambda handle: handle == "r1")
    assert d.difficulty == 6 and d.approvers == ["mia", "r1"]


def test_plain_comments_are_not_approvals():
    d = admit.decide(cand(entries=[admit.Entry("mia", "I approve, difficulty: 3")]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit


def test_admitted_problem_yaml_is_valid(tmp_path):
    for sub in ("governance", "schema"):
        shutil.copytree(REPO / sub, tmp_path / sub)
    (tmp_path / "proposals").mkdir()
    # The seed moves from proposals/ to problems/ when it is admitted.
    src = next(d for d in (REPO / "proposals" / SEED, REPO / "problems" / SEED) if d.is_dir())
    shutil.copytree(src, tmp_path / "problems" / SEED)
    # Once verified, problem.yaml points at the accepted solution.
    if (REPO / "solutions" / SEED).is_dir():
        shutil.copytree(REPO / "solutions" / SEED, tmp_path / "solutions" / SEED)
    path = tmp_path / "problems" / SEED / "problem.yaml"
    path.write_text(admit.admitted_text(path.read_text(encoding="utf-8"), 2), encoding="utf-8")
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert doc["status"] == "open" and doc["difficulty"] == 2
    assert validate_problem.run(tmp_path).errors == []


# ---------------------------------------------------------- founder exception

PROBE_LINE = "\nPROBE: 2026-12-03, a private solution passed the verifier in Docker"
NO_REVIEWERS = admit.FounderContext(established=0, unresolved=0)


def own_approval(probe=True):
    return admit.Entry("mia", f"APPROVE: self (commit: {HEAD[:9]})\ndifficulty: 3" + (PROBE_LINE if probe else ""))


def founder_decide(context=NO_REVIEWERS, params=PARAMS, **kwargs):
    kwargs.setdefault("proposer", "mia")
    kwargs.setdefault("days", 14)
    kwargs.setdefault("entries", [own_approval()])
    return admit.decide(cand(**kwargs), params, NOW, {"mia"}, nobody, context)


def test_founder_exception_admits_and_marks():
    d = founder_decide()
    assert d.admit and d.founder and d.difficulty == 3 and d.approvers == ["mia"]


def test_founder_exception_waits_longer():
    d = founder_decide(days=13)
    assert not d.admit and "open 13 of 14 days" in d.reasons


def test_founder_exception_needs_the_probe_line():
    d = founder_decide(entries=[own_approval(probe=False)])
    assert not d.admit and any("PROBE" in r for r in d.reasons)


def test_founder_cannot_rule_on_objections_to_own_proposal():
    objection = admit.Entry("bob", "OBJECTION: unclear, which table?")
    d = founder_decide(entries=[own_approval(), objection], labels=["objections-resolved"])
    assert not d.admit and any("only their author" in r for r in d.reasons)


def test_founder_exception_limits():
    assert not founder_decide(admit.FounderContext(established=0, unresolved=5)).admit
    assert founder_decide(admit.FounderContext(established=1, unresolved=4)).admit
    lapsed = founder_decide(admit.FounderContext(established=2, unresolved=0))
    assert not lapsed.admit and not lapsed.founder


def test_founder_exception_scope():
    assert not founder_decide(params=phase(1)).admit
    assert not founder_decide(kind="issue").admit
    off = copy.deepcopy(PARAMS)
    off["admission"]["founder_exception"]["enabled"] = False
    assert not founder_decide(params=off).admit
    # Only a maintainer's own proposal: others cannot approve themselves.
    other = admit.Entry("zoe", "APPROVE: self\ndifficulty: 3" + PROBE_LINE)
    assert not founder_decide(proposer="zoe", entries=[other]).admit
    # Someone else's proposal still follows the normal rules.
    normal = founder_decide(proposer="alice", days=8, entries=[approve("mia", 4)])
    assert normal.admit and not normal.founder


def test_unreviewed_mark_and_count(tmp_path):
    for name, status, marked in (("a", "open", True), ("b", "resolved", True), ("c", "open", False)):
        d = tmp_path / "problems" / name
        d.mkdir(parents=True)
        text = admit.admitted_text(f"id: {name}\nstatus: proposed\ndifficulty: null\n", 3, marked)
        (d / "problem.yaml").write_text(text.replace("status: open", f"status: {status}"), encoding="utf-8")
    assert admit.count_unreviewed(tmp_path) == 1


def test_run_applies_the_exception_to_a_maintainer_pull_request(tmp_path, monkeypatch):
    shutil.copytree(REPO / "governance", tmp_path / "governance")
    pid = "own-problem"
    opened = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=15)).isoformat()

    def fake(args):
        if args[:2] == ["pr", "list"] and "proposal" in args and "open" in args:
            return json.dumps([{"number": 7, "createdAt": opened, "labels": [], "headRefOid": HEAD,
                                "author": {"login": "mia"}}])
        if args[0] == "api" and args[-1].endswith("/files"):
            return json.dumps([[{"filename": f"proposals/{pid}/problem.yaml"}]])
        if args[:2] == ["pr", "view"]:
            return json.dumps({"reviews": [], "comments": [{"author": {"login": "mia"}, "body": own_approval().body}]})
        if args[0] == "api" and "contents" in args[1]:
            return "proposer: mia\n"
        return "[]"

    monkeypatch.setattr(gh, "runner", fake)
    report = admit.run("mia/repo", tmp_path, dry_run=True)
    assert report == [f"{pid} (#7): admissible, difficulty 3, approved by mia (founder exception)"]


def test_no_proposer_points_without_review(tmp_path):
    for name, marked in (("reviewed", False), ("unreviewed", True)):
        d = tmp_path / "problems" / name
        d.mkdir(parents=True)
        doc = {"id": name, "status": "resolved", "difficulty": 3, "proposer": f"{name}-proposer",
               "verification": {"solution": "solutions/s"}}
        if marked:
            doc["admitted_without_review"] = True
        (d / "problem.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    (tmp_path / "solutions" / "s").mkdir(parents=True)
    (tmp_path / "solutions" / "s" / "solution.yaml").write_text("authors: [sol]\n", encoding="utf-8")
    totals = reputation.compute(tmp_path, reputation.Events(), PARAMS).totals()
    assert totals == {"sol": 60.0, "reviewed-proposer": 6.0}


def test_a_proposal_cannot_mark_itself(tmp_path):
    for sub in ("governance", "schema"):
        shutil.copytree(REPO / sub, tmp_path / sub)
    target = tmp_path / "proposals" / "iso8601-duration-parser"
    shutil.copytree(REPO / "examples" / "problems" / "iso8601-duration-parser", target)
    path = target / "problem.yaml"
    text = path.read_text(encoding="utf-8")
    for key, value in (("status", "proposed"), ("difficulty", None), ("admitted_without_review", True)):
        text = set_top_level(text, key, value)
    path.write_text(text + "difficulty: null\n", encoding="utf-8")
    errors = [message for _, message in validate_problem.run(tmp_path).errors]
    assert errors == ["admitted_without_review is set at admission, not in a proposal"]


def test_approval_of_an_earlier_commit_does_not_count():
    old = admit.Entry("mia", "APPROVE: ok (commit: 1111111) difficulty: 4")
    d = admit.decide(cand(entries=[old]), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and any("do not name the current commit" in r for r in d.reasons)
    no_sha = admit.Entry("mia", "APPROVE: ok difficulty: 4")
    assert not admit.decide(cand(entries=[no_sha]), PARAMS, NOW, {"mia"}, nobody).admit
    stale_review = admit.Entry("mia", "difficulty: 4", approved_review=True, commit="1" * 40)
    assert not admit.decide(cand(entries=[stale_review]), PARAMS, NOW, {"mia"}, nobody).admit


def test_issue_candidates_do_not_need_a_commit():
    entry = admit.Entry("mia", "APPROVE: ok difficulty: 4")
    assert admit.decide(cand(kind="issue", entries=[entry], head=None), PARAMS, NOW, {"mia"}, nobody).admit


def test_pull_request_touching_other_files_is_not_admissible():
    d = admit.decide(cand(entries=[approve("mia", 4)], stray=["tools/admit.py", ".github/workflows/x.yml"]),
                     PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and any("outside proposals/" in r for r in d.reasons)


def test_pull_request_author_must_be_the_proposer():
    d = admit.decide(cand(entries=[approve("mia", 4)], author="mallory"), PARAMS, NOW, {"mia"}, nobody)
    assert not d.admit and any("names alice as proposer" in r for r in d.reasons)


def test_one_failing_candidate_does_not_stop_the_others(monkeypatch, tmp_path):
    first, second = cand(pid="first", kind="issue"), cand(pid="second", kind="issue")
    monkeypatch.setattr(admit, "maintainers", lambda repo: set())
    monkeypatch.setattr(admit, "reviewer_checker", lambda *a: nobody)
    monkeypatch.setattr(admit, "pr_candidates", lambda *a: [])
    monkeypatch.setattr(admit, "issue_candidates", lambda *a: [first, second])
    monkeypatch.setattr(admit.gh, "run_json", lambda args: [])
    monkeypatch.setattr(admit.gh, "run", lambda args: "")
    monkeypatch.setattr(admit, "decide", lambda *a: admit.Decision(True, 3, ["mia"], []))
    restored = []
    monkeypatch.setattr(admit, "git", lambda *a, root: restored.append(a[0]) or "")

    def open_pr(repo, root, c, d):
        if c.pid == "first":
            raise admit.gh.GhError("merge refused")
        return "https://github.com/o/r/pull/2"

    monkeypatch.setattr(admit, "open_admission_pr", open_pr)
    report = admit.run("o/r", REPO, dry_run=False)
    assert any(admit.FAILED in line and line.startswith("first") for line in report)
    assert "second: admission pull request https://github.com/o/r/pull/2" in report
    assert restored == ["restore"]
