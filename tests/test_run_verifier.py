"""Tests for the staged runner in tools/run_verifier.py (local engine: no isolation, logic only)."""

from __future__ import annotations

import os
import sys
import textwrap
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import run_verifier  # noqa: E402
from common import load_params  # noqa: E402

PARAMS = load_params(REPO)


def can_symlink(tmp_path: Path) -> bool:
    try:
        os.symlink(tmp_path, tmp_path / "probe-link")
        return True
    except (OSError, NotImplementedError):
        return False


def make_problem(tmp_path: Path, run_script: str | None, judge: str, prepare: str | None = None, extra=None) -> Path:
    problem = tmp_path / "problem"
    (problem / "verifier").mkdir(parents=True)
    verifier = {"image": "unused", "path": "verifier", "command": ["python", "/verifier/judge.py"], "timeout_minutes": 1}
    (problem / "verifier" / "judge.py").write_text(textwrap.dedent(judge), encoding="utf-8")
    if run_script is not None:
        (problem / "verifier" / "run.py").write_text(textwrap.dedent(run_script), encoding="utf-8")
        verifier["run"] = {"command": ["python", "/verifier/run.py"], "timeout_minutes": 1}
    if prepare is not None:
        (problem / "verifier" / "prepare.py").write_text(textwrap.dedent(prepare), encoding="utf-8")
        verifier["prepare"] = {"command": ["python", "/verifier/prepare.py"], "timeout_minutes": 1}
    verifier.update(extra or {})
    (problem / "problem.yaml").write_text(yaml.safe_dump({"contract": {"verifier": verifier}}), encoding="utf-8")
    return problem


def go(tmp_path: Path, problem: Path):
    sub, data = tmp_path / "sub", tmp_path / "data"
    sub.mkdir(exist_ok=True)
    data.mkdir(exist_ok=True)
    return run_verifier.run(problem, sub, data, tmp_path / "out", engine="local", params=PARAMS)


JUDGE_READS_WORK = """
    import json, os
    from pathlib import Path
    ok = Path(os.environ["US_WORK"], "answer.txt").read_text() == Path(os.environ["US_PREP"], "secret.txt").read_text()
    Path(os.environ["US_OUT"], "verdict.json").write_text(json.dumps(
        {"schema_version": 1, "pass": ok, "score": None, "summary": "judged"}))
"""
PREPARE = """
    import os
    from pathlib import Path
    Path(os.environ["US_PREP"], "secret.txt").write_text("42")
"""


def test_three_stages_hand_data_over(tmp_path):
    run_script = """
        import os
        from pathlib import Path
        Path(os.environ["US_WORK"], "answer.txt").write_text(Path(os.environ["US_PREP"], "secret.txt").read_text())
    """
    result = go(tmp_path, make_problem(tmp_path, run_script, JUDGE_READS_WORK, PREPARE))
    assert result.outcome == "PASS", result.message


def test_the_run_stage_has_no_out_directory(tmp_path):
    """A submission that tries to write the verdict finds no /out to write to, and its verdict is not read."""
    run_script = """
        import json, os
        from pathlib import Path
        out = os.environ.get("US_OUT", "")
        assert out == "", "the run stage must not be given an output directory"
        Path(os.environ["US_WORK"], "answer.txt").write_text("wrong")
    """
    result = go(tmp_path, make_problem(tmp_path, run_script, JUDGE_READS_WORK, PREPARE))
    assert result.outcome == "FAIL"  # the judge decided on the data, not the submission


def test_a_crashing_run_stage_is_left_to_the_judge(tmp_path):
    result = go(tmp_path, make_problem(tmp_path, "raise SystemExit(3)", """
        import json, os
        from pathlib import Path
        Path(os.environ["US_OUT"], "verdict.json").write_text(json.dumps(
            {"schema_version": 1, "pass": False, "score": None, "summary": "no result"}))
    """))
    assert result.outcome == "FAIL" and result.message == "no result"


def test_the_prepare_stage_does_not_see_the_submission(tmp_path):
    prepare = """
        import os
        assert os.environ.get("US_SUBMISSION", "") == "", "prepare must not be given the submission"
    """
    result = go(tmp_path, make_problem(tmp_path, "pass", """
        import json, os
        from pathlib import Path
        Path(os.environ["US_OUT"], "verdict.json").write_text(json.dumps(
            {"schema_version": 1, "pass": True, "score": None, "summary": "ok"}))
    """, prepare))
    assert result.outcome == "PASS", result.message


def test_a_failing_prepare_stage_is_a_fault(tmp_path):
    result = go(tmp_path, make_problem(tmp_path, "pass", "pass", "raise SystemExit(1)"))
    assert result.outcome == "FAULT"


def test_a_symlink_left_in_work_is_rejected(tmp_path):
    if not can_symlink(tmp_path):
        pytest.skip("symbolic links are not available here")
    run_script = """
        import os
        os.symlink("/etc/passwd", os.path.join(os.environ["US_WORK"], "answer.txt"))
    """
    result = go(tmp_path, make_problem(tmp_path, run_script, JUDGE_READS_WORK, PREPARE))
    assert result.outcome == "FAIL" and "symbolic link" in result.message


def test_too_much_output_is_rejected(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "big").write_bytes(b"x" * (2 * 1024 * 1024))
    assert "2 MB of output" in run_verifier.check_work_dir(work, 1)
    assert run_verifier.check_work_dir(work, 3) is None


def test_read_regular_file_refuses_links_and_directories(tmp_path):
    (tmp_path / "ok").write_text("hi")
    assert run_verifier.read_regular_file(tmp_path / "ok", 100) == b"hi"
    assert run_verifier.read_regular_file(tmp_path / "missing", 100) is None
    (tmp_path / "dir").mkdir()
    with pytest.raises(ValueError):
        run_verifier.read_regular_file(tmp_path / "dir", 100)
    with pytest.raises(ValueError):
        run_verifier.read_regular_file(tmp_path / "ok", 1)
    if can_symlink(tmp_path):
        os.symlink(tmp_path / "ok", tmp_path / "link")
        with pytest.raises(ValueError):
            run_verifier.read_regular_file(tmp_path / "link", 100)


def test_a_verdict_that_is_a_symlink_is_a_fault(tmp_path):
    if not can_symlink(tmp_path):
        pytest.skip("symbolic links are not available here")
    (tmp_path / "elsewhere.json").write_text('{"schema_version": 1, "pass": true, "score": null, "summary": "forged"}')
    out = tmp_path / "out"
    out.mkdir()
    os.symlink(tmp_path / "elsewhere.json", out / "verdict.json")
    result = run_verifier.read_verdict(out, PARAMS, hidden_given=False)
    assert result.outcome == "FAULT"


def test_progress_reports_each_finished_trial_once(tmp_path, monkeypatch):
    monkeypatch.setattr(run_verifier, "PROGRESS_SECONDS", 0.01)
    prep, work = tmp_path / "prep", tmp_path / "work"
    for i in range(3):
        (prep / f"trial_{i}").mkdir(parents=True)
    work.mkdir()
    lines: list[str] = []
    with run_verifier.watch_trials(work, prep, lines.append):
        (work / "trial_0").mkdir()
        (work / "trial_0" / "rc").write_text("0")
        (work / "trial_1").mkdir()  # still running: no rc
        (work / "other").mkdir()    # not a trial
        (work / "other" / "rc").write_text("0")
    assert len(lines) == 1
    assert "trial 1 of 3 finished" in lines[0]

