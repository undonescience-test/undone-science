#!/usr/bin/env python3
"""Validate a solution submission before its verifier runs.

Usage:
    python tools/validate_solution.py solutions/<problem-id>/<submission-id> [--root PATH] [--config-root PATH]

A submission lives at solutions/<problem-id>/<submission-id>/, where the
submission id is <first-author-handle>-<YYYYMMDD>, optionally followed by -2,
-3 and so on. It contains solution.yaml plus the files the problem's README
asks for.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import REPO_ROOT, load_params, load_yaml, schema_errors, schema_validator  # noqa: E402

SUBMISSION_ID = re.compile(r"^(?P<handle>[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})-(?P<date>\d{8})(?:-(?P<n>[2-9]|[1-9]\d+))?$")
SOLVABLE = {"open", "verified"}


def validate(sub_dir: Path, root: Path = REPO_ROOT, config_root: Path | None = None) -> list[str]:
    """Errors for one submission. Schema and parameters come from config_root
    (default: this repository), so examples/ is checked with the real rules."""
    config_root = config_root or REPO_ROOT
    params = load_params(config_root)
    sub_dir = Path(sub_dir).resolve()
    root = Path(root).resolve()
    errors: list[str] = []

    try:
        rel = sub_dir.relative_to(root / "solutions")
    except ValueError:
        return [f"{sub_dir} is not under {root / 'solutions'}"]
    if len(rel.parts) != 2:
        return ["a submission must be exactly solutions/<problem-id>/<submission-id>/"]
    problem_id, submission_id = rel.parts

    # Contents: no symlinks (they could point at hidden data inside the container), size limits
    limits = params["submissions"]
    files = []
    for path in sorted(sub_dir.rglob("*")):
        if path.is_symlink():
            errors.append(f"symbolic links are not allowed: {path.relative_to(sub_dir).as_posix()}")
        elif path.is_file():
            files.append(path)
    if len(files) > limits["max_files"]:
        errors.append(f"too many files ({len(files)} > {limits['max_files']})")
    total = 0
    for path in files:
        size = path.stat().st_size
        total += size
        if size > limits["max_file_mb"] * 1024 * 1024:
            errors.append(f"{path.relative_to(sub_dir).as_posix()} exceeds {limits['max_file_mb']} MB")
    if total > limits["max_total_mb"] * 1024 * 1024:
        errors.append(f"submission exceeds {limits['max_total_mb']} MB in total")

    yaml_path = sub_dir / "solution.yaml"
    if not yaml_path.is_file():
        return errors + ["missing solution.yaml"]
    doc = load_yaml(yaml_path)
    if not isinstance(doc, dict):
        return errors + ["solution.yaml must be a mapping"]
    problems = schema_errors(schema_validator("solution.schema.json", config_root), doc)
    if problems:
        return errors + [f"solution.yaml {m}" for m in problems]

    if doc["problem"] != problem_id:
        errors.append(f"solution.yaml problem '{doc['problem']}' does not match the directory '{problem_id}'")

    match = SUBMISSION_ID.match(submission_id)
    if not match:
        errors.append(f"submission id '{submission_id}' must look like <handle>-<YYYYMMDD>[-<n>]")
    else:
        if match["handle"].lower() != doc["authors"][0].lower():
            errors.append(f"submission id must start with the first author's handle '{doc['authors'][0]}'")
        try:
            dt.datetime.strptime(match["date"], "%Y%m%d")
        except ValueError:
            errors.append(f"'{match['date']}' in the submission id is not a valid date")

    problem_yaml = root / "problems" / problem_id / "problem.yaml"
    if not problem_yaml.is_file():
        errors.append(f"problem '{problem_id}' is not an admitted problem (problems/{problem_id}/ not found)")
    else:
        problem = load_yaml(problem_yaml)
        status = problem.get("status")
        benchmark_record = status == "resolved" and problem.get("contract", {}).get("type") == "benchmark"
        if status not in SOLVABLE and not benchmark_record:
            errors.append(f"problem '{problem_id}' is '{status}' and does not accept solutions")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("submission_dir", type=Path)
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    parser.add_argument("--config-root", type=Path)
    args = parser.parse_args(argv)
    errors = validate(args.submission_dir, args.root, args.config_root)
    for message in errors:
        print(f"ERROR {message}")
    if errors:
        return 1
    print("OK submission valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
