"""Judge for spain-ica-reference-implementation (artifact-tests).

Stages (docs/CONTRACTS.md, "Stages"): run_cases.py (untrusted) imports the submission and
calls it on every case in tests/cases.json, recording the outcomes in /work/results.json.
This file reads that record as plain data and compares it with the expected values. It never
imports or runs anything from the submission.
"""

import json
import os
from pathlib import Path

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
WORK = Path(os.environ.get("US_WORK", "/work"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None, details=None):
    (OUT / "verdict.json").write_text(json.dumps({
        "schema_version": 1, "pass": passed, "score": score, "summary": summary[:900], "details": details or {},
    }), encoding="utf-8")


def judge_case(case, got):
    expected = case["expected"]
    if got is None:
        return "no result recorded"
    if "error" in got:
        if expected.get("error") == got["error"]:
            return None
        return f"raised {got['error']}: {got.get('message', '')}"
    if "error" in expected:
        return f"expected {expected['error']}, got {got.get('value', got.get('repr'))!r}"
    if "unserialisable" in got or got["value"] != expected["value"]:
        return f"expected {expected['value']!r}, got {got.get('value', got.get('repr'))!r}"
    return None


def main():
    if not (SUBMISSION / "ica.py").is_file():
        return verdict(False, "ica.py not found in the submission")
    try:
        results = json.loads((WORK / "results.json").read_text(encoding="utf-8"))
        recorded = results["cases"]
        if not isinstance(recorded, dict):
            raise ValueError("cases is not an object")
    except Exception:  # noqa: BLE001 - the run stage did not finish: rejection, not a fault
        return verdict(False, "the test run did not finish (crashed or ran out of resources)")
    if "import_error" in results:
        return verdict(False, f"could not import classify and compute from ica.py: {results['import_error']}")

    cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]
    failures = []
    for case in cases:
        problem = judge_case(case, recorded.get(case["name"]))
        if problem:
            failures.append(f"{case['name']}: {problem}")
    passed = len(cases) - len(failures)
    summary = f"{passed}/{len(cases)} cases pass"
    if failures:
        summary += "; first failures: " + "; ".join(failures[:3])
    verdict(not failures, summary, passed / len(cases), {"failures": failures[:50]})


if __name__ == "__main__":
    main()
