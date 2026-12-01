"""Tests for tools/validate_problem.py.

Each test builds a throwaway repository root with the real schema, the real
governance parameters and a copy of templates/problem, then mutates it.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import validate_problem  # noqa: E402


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for sub in ("governance", "schema"):
        shutil.copytree(REPO / sub, tmp_path / sub)
    (tmp_path / "proposals").mkdir()
    (tmp_path / "problems").mkdir()
    shutil.copytree(REPO / "templates" / "problem", tmp_path / "proposals" / "example-problem")
    return tmp_path


def problem_yaml(root: Path, location: str = "proposals", pid: str = "example-problem") -> Path:
    return root / location / pid / "problem.yaml"


def edit(path: Path, fn) -> None:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def messages(root: Path) -> list[str]:
    return [msg for _, msg in validate_problem.run(root).errors]


def assert_error(root: Path, fragment: str) -> None:
    msgs = messages(root)
    assert any(fragment in m for m in msgs), f"expected an error containing {fragment!r}, got {msgs}"


def test_template_is_valid(root):
    assert messages(root) == []


def test_repository_itself_is_valid():
    report = validate_problem.run(REPO)
    assert report.ok, report.errors


def test_id_must_match_directory(root):
    edit(problem_yaml(root), lambda d: d.update(id="other-name"))
    assert_error(root, "must equal the directory name")


def test_planned_contract_type_is_rejected(root):
    edit(problem_yaml(root), lambda d: d["contract"].update(type="prediction"))
    assert_error(root, "planned but not enabled")


def test_every_ethics_item_must_be_true(root):
    edit(problem_yaml(root), lambda d: d["ethics"].update(no_personal_data=False))
    assert_error(root, "ethics/no_personal_data")


def test_failing_example_must_exist(root):
    shutil.rmtree(root / "proposals" / "example-problem" / "examples")
    assert_error(root, "failing example")


def test_paths_cannot_escape_problem_directory(root):
    edit(problem_yaml(root), lambda d: d["contract"].update(failing_example="../elsewhere"))
    assert_error(root, "contract/failing_example")


def test_admitted_problem_needs_difficulty(root):
    shutil.move(root / "proposals" / "example-problem", root / "problems" / "example-problem")
    edit(problem_yaml(root, "problems"), lambda d: d.update(status="open"))
    assert_error(root, "difficulty must be set")
    edit(problem_yaml(root, "problems"), lambda d: d.update(difficulty=3))
    assert messages(root) == []


def test_status_must_match_location(root):
    edit(problem_yaml(root), lambda d: d.update(status="open"))
    assert_error(root, "is not allowed under proposals/")


def test_closed_requires_reason(root):
    shutil.move(root / "proposals" / "example-problem", root / "problems" / "example-problem")
    edit(problem_yaml(root, "problems"), lambda d: d.update(status="closed", difficulty=2))
    assert_error(root, "closed_reason")


def test_data_licence_must_be_allowed(root):
    edit(problem_yaml(root), lambda d: d["data"][0].update(license="CC-BY-NC-4.0"))
    assert_error(root, "is not in the allowed list")


def test_benchmark_requires_metric_and_hidden_data(root):
    def make_benchmark(d):
        d["contract"]["type"] = "benchmark"

    edit(problem_yaml(root), make_benchmark)
    assert_error(root, "'metric' is a required property")
    assert_error(root, "'hidden_data' is a required property")


def test_verifier_image_must_be_pinned_by_digest(root):
    edit(problem_yaml(root), lambda d: d["contract"]["verifier"].update(image="python:3.12-slim"))
    assert_error(root, "contract/verifier/image")


def test_mvp_requires_fitting_in_ci(root):
    edit(problem_yaml(root), lambda d: d["compute"].update(fits_ci=False))
    assert_error(root, "must fit in CI")


def test_urls_must_be_http(root):
    edit(problem_yaml(root), lambda d: d["prior_art"].update(links=["ftp://example.org/x"]))
    assert_error(root, "not an http(s) URL")


def test_duplicate_ids_across_locations(root):
    shutil.copytree(root / "proposals" / "example-problem", root / "problems" / "example-problem")
    assert_error(root, "also exists at")


def test_parent_must_exist(root):
    edit(problem_yaml(root), lambda d: d.update(parent="no-such-problem"))
    assert_error(root, "parent problem 'no-such-problem' does not exist")


def test_cli_exit_codes(root):
    assert validate_problem.main(["--root", str(root)]) == 0
    edit(problem_yaml(root), lambda d: d.update(id="mismatch"))
    assert validate_problem.main(["--root", str(root)]) == 1
