#!/usr/bin/env python3
"""Validate Undone Science problems and proposals.

Checks every problem directory under proposals/ and problems/ (or only the
directories given on the command line) against schema/problem.schema.json and
against the rules that depend on governance/parameters.yaml.

Usage:
    python tools/validate_problem.py                 # everything
    python tools/validate_problem.py proposals/foo   # selected directories
    python tools/validate_problem.py --root PATH     # another repository root

Exit code 0 if everything is valid, 1 otherwise. Inside GitHub Actions, errors
are also printed as workflow annotations.

This checks structure and rules only. That the verifier really rejects the
failing example is checked by `python tools/ci.py self-test <dir>`.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, inside, load_params, load_yaml, schema_errors, schema_validator  # noqa: E402
LOCATIONS = ("proposals", "problems")
ALLOWED_STATUS = {
    "proposals": {"proposed"},
    "problems": {"open", "verified", "resolved", "closed"},
}


@dataclass
class Report:
    errors: list[tuple[Path, str]] = field(default_factory=list)

    def error(self, path: Path, message: str) -> None:
        self.errors.append((path, message))

    @property
    def ok(self) -> bool:
        return not self.errors


def _is_http_url(value: str) -> bool:
    return isinstance(value, str) and value.startswith(("https://", "http://")) and " " not in value


def data_filename(item: dict) -> str:
    """Name a dataset gets inside /data: 'filename', else the URL's last path segment."""
    if item.get("filename"):
        return item["filename"]
    from urllib.parse import urlparse

    name = Path(urlparse(item["url"]).path).name
    return name or item["sha256"]


def find_problem_dirs(root: Path) -> list[Path]:
    dirs = []
    for location in LOCATIONS:
        base = root / location
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and not child.name.startswith((".", "_")):
                dirs.append(child)
    return dirs


def validate_dir(problem_dir: Path, root: Path, params: dict, schema_validator, report: Report) -> None:
    location = problem_dir.parent.name
    if location not in LOCATIONS or problem_dir.parent.parent.resolve() != root.resolve():
        report.error(problem_dir, f"must live directly under one of: {', '.join(LOCATIONS)}/")
        return

    yaml_path = problem_dir / "problem.yaml"
    if not yaml_path.is_file():
        report.error(problem_dir, "missing problem.yaml")
        return
    if not (problem_dir / "README.md").is_file():
        report.error(problem_dir, "missing README.md (context, background and how to get started)")

    try:
        doc = load_yaml(yaml_path)
    except yaml.YAMLError as exc:
        report.error(yaml_path, f"invalid YAML: {exc}")
        return
    if not isinstance(doc, dict):
        report.error(yaml_path, "problem.yaml must be a mapping")
        return

    errors = schema_errors(schema_validator, doc)
    for message in errors:
        report.error(yaml_path, message)
    if errors:
        return  # the checks below assume a structurally valid document

    contracts = params["contracts"]

    # Identity and location
    if doc["id"] != problem_dir.name:
        report.error(yaml_path, f"id '{doc['id']}' must equal the directory name '{problem_dir.name}'")
    if doc["status"] not in ALLOWED_STATUS[location]:
        allowed = ", ".join(sorted(ALLOWED_STATUS[location]))
        report.error(yaml_path, f"status '{doc['status']}' is not allowed under {location}/ (allowed: {allowed})")

    if location == "proposals" and "admitted_without_review" in doc:
        report.error(yaml_path, "admitted_without_review is set at admission, not in a proposal")

    # Difficulty is set by reviewers at admission
    difficulty = doc.get("difficulty")
    if location == "problems" and difficulty is None:
        report.error(yaml_path, "difficulty must be set (by the approving reviewers) once a problem is admitted")
    if difficulty is not None and not (contracts["difficulty_min"] <= difficulty <= contracts["difficulty_max"]):
        report.error(yaml_path, f"difficulty must be between {contracts['difficulty_min']} and {contracts['difficulty_max']}")

    # Contract
    contract = doc["contract"]
    if contract["type"] not in contracts["enabled_types"]:
        if contract["type"] in contracts.get("planned_types", []):
            report.error(yaml_path, f"contract type '{contract['type']}' is planned but not enabled yet")
        else:
            report.error(yaml_path, f"contract type '{contract['type']}' is unknown")
    if contract["verifier"]["timeout_minutes"] > contracts["max_timeout_minutes"]:
        report.error(yaml_path, f"verifier timeout exceeds {contracts['max_timeout_minutes']} minutes")
    if contracts["require_fits_ci"] and not doc["compute"]["fits_ci"]:
        report.error(yaml_path, "during the MVP, verification must fit in CI (compute.fits_ci: true)")

    for key, label in (("failing_example", "failing example"), ("tests", "tests")):
        if key in contract:
            target = inside(problem_dir, contract[key])
            if target is None or not target.exists():
                report.error(yaml_path, f"contract.{key}: {label} '{contract[key]}' not found in the problem directory")
    verifier = contract["verifier"]
    if "run" not in verifier and verifier.get("runs_submission_code") is not False:
        report.error(yaml_path, "contract.verifier needs a 'run' stage, which is where submitted code executes apart from the judge; "
                                "only a verifier that never executes the submission may say 'runs_submission_code: false' instead")
    if "run" in verifier and verifier.get("runs_submission_code") is False:
        report.error(yaml_path, "contract.verifier cannot have a 'run' stage and 'runs_submission_code: false'")
    budget = verifier["timeout_minutes"] + sum(verifier[s]["timeout_minutes"] for s in ("prepare", "run") if s in verifier)
    if budget > contracts["max_timeout_minutes"]:
        report.error(yaml_path, f"the stages' time limits add up to {budget} minutes, more than {contracts['max_timeout_minutes']}")
    verifier_dir = inside(problem_dir, contract["verifier"]["path"])
    if verifier_dir is None or not verifier_dir.is_dir():
        report.error(yaml_path, f"contract.verifier.path: directory '{contract['verifier']['path']}' not found")

    # URLs (jsonschema does not check the uri format without extra packages)
    urls = list(doc["prior_art"]["links"])
    urls += [d["url"] for d in doc["data"]]
    urls += [b["public_channel"] for b in doc["why_it_matters"]["beneficiaries"] if "public_channel" in b]
    for url in urls:
        if not _is_http_url(url):
            report.error(yaml_path, f"not an http(s) URL: {url!r}")

    # Data licences
    allowed = set(params["data"]["allowed_licenses"])
    for item in doc["data"]:
        if item["license"] not in allowed:
            report.error(yaml_path, f"data '{item['name']}': licence '{item['license']}' is not in the allowed list")

    # Data file names must be unique: they become files in /data
    names = [data_filename(item) for item in doc["data"]]
    for name in sorted({n for n in names if names.count(n) > 1}):
        report.error(yaml_path, f"two data entries map to the same file name '{name}'; set 'filename'")

    # A verified or resolved problem records which solution verified it
    if doc["status"] in ("verified", "resolved") and "verification" not in doc:
        report.error(yaml_path, f"status '{doc['status']}' requires a 'verification' block")
    if "verification" in doc:
        sol = doc["verification"]["solution"]
        if not sol.startswith(f"solutions/{doc['id']}/"):
            report.error(yaml_path, f"verification.solution must be under solutions/{doc['id']}/")
        elif not (root / sol / "solution.yaml").is_file():
            report.error(yaml_path, f"verification.solution '{sol}' not found")

    # Subproblems
    parent = doc.get("parent")
    if parent is not None:
        if parent == doc["id"]:
            report.error(yaml_path, "a problem cannot be its own parent")
        elif not (root / "problems" / parent / "problem.yaml").is_file():
            report.error(yaml_path, f"parent problem '{parent}' does not exist under problems/")


def check_duplicates(dirs: list[Path], report: Report) -> None:
    seen: dict[str, Path] = {}
    for d in dirs:
        if d.name in seen:
            report.error(d, f"id '{d.name}' also exists at {seen[d.name]}")
        else:
            seen[d.name] = d


def run(root: Path, targets: list[Path] | None = None, config_root: Path | None = None) -> Report:
    """Validate problems under root. Schema and parameters come from config_root
    (default: root itself), so examples/ can be checked with the real rules."""
    config_root = config_root or root
    params = load_params(config_root)
    validator = schema_validator("problem.schema.json", config_root)

    report = Report()
    all_dirs = find_problem_dirs(root)
    check_duplicates(all_dirs, report)
    for d in targets if targets else all_dirs:
        validate_dir(d, root, params, validator, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dirs", nargs="*", type=Path, help="problem directories to check (default: all)")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="root holding proposals/ and problems/")
    parser.add_argument("--config-root", type=Path, default=None, help="root holding schema/ and governance/ (default: --root)")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    config_root = args.config_root.resolve() if args.config_root else None
    targets = [d.resolve() if d.is_absolute() else (Path.cwd() / d).resolve() for d in args.dirs] or None
    report = run(root, targets, config_root)

    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for path, message in report.errors:
        try:
            shown = path.resolve().relative_to(root).as_posix()
        except ValueError:
            shown = str(path)
        print(f"ERROR {shown}: {message}")
        if in_actions:
            print(f"::error file={shown}::{message}")

    checked = len(targets) if targets else len(find_problem_dirs(root))
    if report.ok:
        print(f"OK: {checked} problem director{'y' if checked == 1 else 'ies'} valid")
        return 0
    print(f"FAILED: {len(report.errors)} error(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
