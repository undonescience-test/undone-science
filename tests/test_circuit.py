"""Tests for the verification circuit: fetch_data, fetch_hidden, run_verifier,
validate_solution and ci. The docker engine itself runs in CI (e2e job); here
the circuit runs with the local engine and the docker invocation is inspected.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tarfile
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "examples"
sys.path.insert(0, str(REPO / "tools"))

import ci  # noqa: E402
import fetch_data  # noqa: E402
import fetch_hidden  # noqa: E402
import run_verifier  # noqa: E402
import validate_solution  # noqa: E402
from common import load_params, sha256_file  # noqa: E402

CO2 = EXAMPLES / "problems" / "co2-mauna-loa-trend"
BENCH = EXAMPLES / "problems" / "synthetic-classification-demo"
BENCH_ARCHIVE = EXAMPLES / "hidden" / "synthetic-classification-demo.tar.gz"


# ------------------------------------------------------------- the whole circuit

def test_e2e_examples_local_engine():
    assert ci.e2e(EXAMPLES, "local") == []


def test_trusted_benchmark_without_hidden_data_is_a_fault():
    sub = EXAMPLES / "solutions" / "synthetic-classification-demo" / "demo-20261201"
    report = ci.verify(sub, EXAMPLES, "local", [], trusted=True)
    assert report["outcome"] == "FAULT"


def test_untrusted_benchmark_is_not_scored():
    sub = EXAMPLES / "solutions" / "synthetic-classification-demo" / "demo-20261201"
    report = ci.verify(sub, EXAMPLES, "local", [])
    assert report["outcome"] == "NOT_SCORED"


def test_benchmark_self_test_without_hidden_data_is_accepted_as_format_only():
    ok, message = ci.self_test(BENCH, "local", [])
    assert ok and "not scored" in message


# ------------------------------------------------------------ pull request shape

def test_find_submission_accepts_one_directory():
    paths = ["solutions/p/alice-20261201/solution.yaml", "solutions/p/alice-20261201/src/x.py"]
    assert ci.find_submission(paths) == "solutions/p/alice-20261201"


@pytest.mark.parametrize(
    "paths, fragment",
    [
        ([], "changes no files"),
        (["solutions/p/alice-20261201/a", "problems/p/problem.yaml"], "only add files"),
        (["solutions/p/alice-20261201/a", "solutions/p/bob-20261201/a"], "one submission per pull request"),
        (["solutions/p/loose-file"], "only add files"),
    ],
)
def test_find_submission_rejects(paths, fragment):
    with pytest.raises(ValueError, match=fragment):
        ci.find_submission(paths)


def test_find_problems():
    paths = ["proposals/a/problem.yaml", "proposals/a/verifier/v.py", "problems/b/README.md", "docs/x.md", "proposals/README.md"]
    assert ci.find_problems(paths) == ["problems/b", "proposals/a"]


def test_markdown_report_cannot_break_out_of_code_block():
    md = ci.render_markdown({"submission": "s", "problem": "p", "outcome": "FAIL", "message": "```\n# injected", "score": None}, True)
    assert "```\n# injected" not in md


# ---------------------------------------------------------------------- sandbox

def test_docker_command_is_locked_down(tmp_path):
    dirs = {m: tmp_path / m for m in ("problem", "verifier", "submission", "data", "out")}
    dirs["hidden"] = None
    cmd = run_verifier.docker_command("img@sha256:" + "0" * 64, ["python", "/verifier/v.py"], dirs, load_params(), "n")
    joined = " ".join(cmd)
    for flag in ("--network none", "--read-only", "--cap-drop ALL", "no-new-privileges", "--user 65534:65534"):
        assert flag in joined
    mounts = [cmd[i + 1] for i, a in enumerate(cmd) if a == "--mount"]
    assert all(m.endswith(",readonly") for m in mounts if not m.endswith("target=/out"))
    assert any(m.endswith("target=/out") for m in mounts)
    assert not any("target=/hidden" in m for m in mounts)
    assert "US_HIDDEN=" in cmd
    assert cmd[-3:] == ["img@sha256:" + "0" * 64, "python", "/verifier/v.py"]


def test_local_command_rewrites_mount_paths(tmp_path):
    cmd = run_verifier.local_command(["python", "/verifier/v.py", "/data", "/database"], {"verifier": tmp_path, "data": tmp_path / "d"})
    assert cmd[0] == sys.executable
    assert cmd[1] == str(tmp_path.resolve() / "v.py")
    assert cmd[2] == str((tmp_path / "d").resolve())
    assert cmd[3] == "/database"


@pytest.mark.parametrize(
    "content, hidden, outcome",
    [
        (None, False, "FAULT"),
        ("not json", False, "FAULT"),
        ({"pass": True}, False, "FAULT"),
        ({"schema_version": 1, "pass": None, "summary": "x"}, True, "FAULT"),
        ({"schema_version": 1, "pass": None, "summary": "x"}, False, "NOT_SCORED"),
        ({"schema_version": 1, "pass": False, "summary": "x"}, False, "FAIL"),
        ({"schema_version": 1, "pass": True, "summary": "x"}, False, "PASS"),
    ],
)
def test_read_verdict(tmp_path, content, hidden, outcome):
    if content is not None:
        text = content if isinstance(content, str) else json.dumps(content)
        (tmp_path / "verdict.json").write_text(text, encoding="utf-8")
    assert run_verifier.read_verdict(tmp_path, load_params(), hidden).outcome == outcome


def test_long_summary_is_truncated(tmp_path):
    (tmp_path / "verdict.json").write_text(json.dumps({"schema_version": 1, "pass": True, "summary": "x" * 5000}))
    result = run_verifier.read_verdict(tmp_path, load_params(), False)
    assert len(result.verdict["summary"]) == load_params()["verifier"]["max_summary_chars"]


def test_verifier_crash_is_a_fault(tmp_path):
    problem = tmp_path / "p"
    shutil.copytree(CO2, problem)
    (problem / "verifier" / "verify.py").write_text("raise SystemExit(3)\n")
    result = run_verifier.run(problem, problem / "examples" / "failing", tmp_path / "data", tmp_path / "out", engine="local")
    assert result.outcome == "FAULT" and "code 3" in result.message


# ------------------------------------------------------------------------- data

def test_fetch_from_mirror(tmp_path):
    files = fetch_data.fetch(CO2, tmp_path / "data", [EXAMPLES / "mirror"])
    assert [f.name for f in files] == ["co2-annmean-mlo.csv"]


def test_fetch_rejects_wrong_hash(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    doc = yaml.safe_load((CO2 / "problem.yaml").read_text(encoding="utf-8"))
    (mirror / doc["data"][0]["sha256"]).write_text("tampered")
    problem = tmp_path / "p"
    shutil.copytree(CO2, problem)
    doc["data"][0]["url"] = "http://127.0.0.1:9/unreachable.csv"
    (problem / "problem.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(fetch_data.DataError):
        fetch_data.fetch(problem, tmp_path / "data", [mirror])
    assert not (tmp_path / "data" / "unreachable.csv").exists()


def test_hidden_archive_hash_is_checked(tmp_path):
    with pytest.raises(fetch_hidden.HiddenDataError, match="mismatch"):
        fetch_hidden.unpack(BENCH_ARCHIVE, "0" * 64, tmp_path / "h")
    fetch_hidden.unpack(BENCH_ARCHIVE, sha256_file(BENCH_ARCHIVE), tmp_path / "h")
    assert (tmp_path / "h" / "labels.csv").is_file()


def test_hidden_archive_cannot_escape(tmp_path):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        info = tarfile.TarInfo("../escaped.txt")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    archive = tmp_path / "evil.tar.gz"
    archive.write_bytes(raw.getvalue())
    with pytest.raises(fetch_hidden.HiddenDataError):
        fetch_hidden.unpack(archive, sha256_file(archive), tmp_path / "dest")
    assert not (tmp_path / "escaped.txt").exists()


# ------------------------------------------------------------------- submissions

@pytest.fixture
def tree(tmp_path):
    shutil.copytree(EXAMPLES / "problems", tmp_path / "problems")
    shutil.copytree(EXAMPLES / "solutions", tmp_path / "solutions")
    return tmp_path


def sub_dir(tree, name="demo-20261201", pid="co2-mauna-loa-trend"):
    return tree / "solutions" / pid / name


def test_demo_submissions_are_valid():
    for sub in (EXAMPLES / "solutions").glob("*/*"):
        assert validate_solution.validate(sub, EXAMPLES) == [], sub


def test_submission_id_must_start_with_first_author(tree):
    shutil.move(sub_dir(tree), sub_dir(tree, "alice-20261201"))
    errors = validate_solution.validate(sub_dir(tree, "alice-20261201"), tree)
    assert any("first author" in e for e in errors)


def test_submission_id_date_must_be_valid(tree):
    shutil.move(sub_dir(tree), sub_dir(tree, "demo-20261341"))
    assert any("not a valid date" in e for e in validate_solution.validate(sub_dir(tree, "demo-20261341"), tree))


def test_problem_must_accept_solutions(tree):
    path = tree / "problems" / "co2-mauna-loa-trend" / "problem.yaml"
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    doc.update(status="closed", closed_reason="withdrawn")
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    assert any("does not accept solutions" in e for e in validate_solution.validate(sub_dir(tree), tree))


def test_problem_must_be_admitted(tree):
    shutil.rmtree(tree / "problems" / "co2-mauna-loa-trend")
    assert any("not an admitted problem" in e for e in validate_solution.validate(sub_dir(tree), tree))


def test_symlinks_are_rejected(tree):
    link = sub_dir(tree) / "labels.csv"
    try:
        os.symlink("/hidden/labels.csv", link)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create symlinks on this system")
    assert any("symbolic links" in e for e in validate_solution.validate(sub_dir(tree), tree))


def test_size_limits(tree, tmp_path):
    config = tmp_path / "config"
    shutil.copytree(REPO / "schema", config / "schema")
    shutil.copytree(REPO / "governance", config / "governance")
    params_path = config / "governance" / "parameters.yaml"
    params = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    params["submissions"].update(max_files=1, max_file_mb=0)
    params_path.write_text(yaml.safe_dump(params), encoding="utf-8")
    errors = validate_solution.validate(sub_dir(tree), tree, config)
    assert any("too many files" in e for e in errors)
    assert any("exceeds 0 MB" in e for e in errors)


# ---------------------------------------------------------------- find-pr (workflow_run trigger)

def _pr(number, sha, repo="o/r", author="alice", labels=()):
    return {"number": number, "head": {"sha": sha}, "base": {"sha": "b" * 40, "repo": {"full_name": repo}},
            "user": {"login": author}, "labels": [{"name": n} for n in labels]}


def test_find_pr_picks_the_one_pull_request_with_that_head(monkeypatch):
    import ci
    import gh
    sha = "a" * 40
    pages = [[_pr(1, "c" * 40), _pr(2, sha, author="bob[bot]", labels=["solution"])], [_pr(3, "d" * 40)]]
    monkeypatch.setattr(gh, "run_json", lambda args: pages)
    assert ci.find_pr("o/r", sha) == {"number": 2, "base_sha": "b" * 40, "head_sha": sha,
                                      "author": "bobbot", "labels": "solution"}


def test_find_pr_refuses_unknown_ambiguous_and_malformed(monkeypatch):
    import ci
    import gh
    sha = "a" * 40
    monkeypatch.setattr(gh, "run_json", lambda args: [[_pr(1, "c" * 40)]])
    with pytest.raises(ValueError):
        ci.find_pr("o/r", sha)
    monkeypatch.setattr(gh, "run_json", lambda args: [[_pr(1, sha), _pr(2, sha)]])
    with pytest.raises(ValueError):
        ci.find_pr("o/r", sha)
    with pytest.raises(ValueError):
        ci.find_pr("o/r", "not-a-sha; echo pwned")


def test_find_pr_ignores_the_same_commit_offered_from_another_repository(monkeypatch):
    import ci
    import gh
    sha = "a" * 40
    mine, copy_ = _pr(1, sha), _pr(2, sha)
    mine["head"]["repo"], copy_["head"]["repo"] = {"id": 11}, {"id": 22}
    gone = _pr(3, sha)
    gone["head"]["repo"] = None  # a deleted fork
    monkeypatch.setattr(gh, "run_json", lambda args: [[mine, copy_, gone]])
    assert ci.find_pr("o/r", sha, 11)["number"] == 1
