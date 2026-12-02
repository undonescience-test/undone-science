"""Tests for tools/admit.py: the admission decision and the admitted problem.yaml."""

from __future__ import annotations

import copy
import datetime as dt
import shutil
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import admit  # noqa: E402
import validate_problem  # noqa: E402
from common import load_params  # noqa: E402

NOW = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.timezone.utc)
PARAMS = load_params(REPO)
SEED = "spain-ica-reference-implementation"


def cand(pid="some-proposal", proposer="alice", days=8, entries=(), labels=(), parent=None, kind="pr"):
    return admit.Candidate(kind, 7, pid, proposer, NOW - dt.timedelta(days=days), set(labels),
                           [admit.Entry(*e) if isinstance(e, tuple) else e for e in entries], parent)


def approve(author, difficulty=None, review=False):
    body = "" if review else "APPROVE: looks good"
    if difficulty is not None:
        body += f"\ndifficulty: {difficulty}"
    return admit.Entry(author, body, approved_review=review)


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
    d = admit.decide(cand(days=6, entries=[approve("mia", 4)]), PARAMS, NOW, {"mia"}, nobody)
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
