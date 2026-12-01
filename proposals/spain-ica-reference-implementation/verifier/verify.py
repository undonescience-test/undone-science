"""Verifier for spain-ica-reference-implementation (artifact-tests).

Imports the submission's ica.py and runs every case in tests/cases.json.
"""

import importlib.util
import json
import os
from pathlib import Path

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None, details=None):
    (OUT / "verdict.json").write_text(json.dumps({
        "schema_version": 1, "pass": passed, "score": score, "summary": summary, "details": details or {},
    }), encoding="utf-8")


def run_case(module, case):
    fn = getattr(module, case["call"])
    expected = case["expected"]
    try:
        got = fn(*case["args"])
    except Exception as exc:  # noqa: BLE001 - any exception is compared with the expectation
        if expected.get("error") == type(exc).__name__:
            return None
        return f"raised {type(exc).__name__}: {exc}"
    if "error" in expected:
        return f"expected {expected['error']}, got {got!r}"
    if got != expected["value"]:
        return f"expected {expected['value']!r}, got {got!r}"
    return None


def main():
    path = SUBMISSION / "ica.py"
    if not path.is_file():
        return verdict(False, "ica.py not found in the submission")
    try:
        spec = importlib.util.spec_from_file_location("submission_ica", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.classify, module.compute  # noqa: B018 - presence check
    except Exception as exc:  # noqa: BLE001
        return verdict(False, f"could not import classify and compute from ica.py: {type(exc).__name__}: {exc}")

    cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]
    failures = []
    for case in cases:
        problem = run_case(module, case)
        if problem:
            failures.append(f"{case['name']}: {problem}")
    passed = len(cases) - len(failures)
    summary = f"{passed}/{len(cases)} cases pass"
    if failures:
        summary += "; first failures: " + "; ".join(failures[:3])
    verdict(not failures, summary, passed / len(cases), {"failures": failures[:50]})


if __name__ == "__main__":
    main()
