"""Judge for iso8601-duration-parser (artifact-tests).

Stages (docs/CONTRACTS.md, "Stages"): run_cases.py (untrusted) imports the submission's
duration.py and records what parse_duration returns for every case in tests/cases.json.
This file compares that record, read as plain data, with the expected values. It never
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
    OUT.joinpath("verdict.json").write_text(
        json.dumps({"schema_version": 1, "pass": passed, "score": score, "summary": summary[:900], "details": details or {}}),
        encoding="utf-8",
    )


def main():
    if not (SUBMISSION / "duration.py").is_file():
        return verdict(False, "duration.py not found in the submission")
    cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))
    try:
        results = json.loads((WORK / "results.json").read_text(encoding="utf-8"))
        if "import_error" not in results:
            assert len(results["valid"]) == len(cases["valid"]) and len(results["invalid"]) == len(cases["invalid"])
    except Exception:  # noqa: BLE001 - the run stage did not finish: rejection, not a fault
        return verdict(False, "the test run did not finish (crashed or ran out of resources)")
    if "import_error" in results:
        return verdict(False, f"could not import parse_duration: {results['import_error']}")

    failures = []
    for (text, expected), got in zip(cases["valid"], results["valid"]):
        if "value" not in got or abs(got["value"] - expected) > 1e-9:
            seen = got.get("value", got.get("bad_type") or f"raised {got.get('error')}")
            failures.append(f"{text!r}: expected {expected}, got {seen!r}")
    for text, got in zip(cases["invalid"], results["invalid"]):
        if got.get("error") != "ValueError":
            failures.append(f"{text!r}: expected ValueError, got {got!r}")

    total = len(cases["valid"]) + len(cases["invalid"])
    passed = total - len(failures)
    summary = f"{passed}/{total} cases pass"
    if failures:
        summary += "; first failures: " + "; ".join(failures[:3])
    verdict(not failures, summary, passed / total, {"failures": failures[:50]})


if __name__ == "__main__":
    main()
