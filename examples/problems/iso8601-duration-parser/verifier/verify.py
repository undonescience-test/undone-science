"""Verifier for iso8601-duration-parser (artifact-tests).

Imports the submission's duration.py and runs tests/cases.json against it.
"""

import importlib.util
import json
import os
from pathlib import Path

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None, details=None):
    OUT.joinpath("verdict.json").write_text(
        json.dumps({"schema_version": 1, "pass": passed, "score": score, "summary": summary, "details": details or {}}),
        encoding="utf-8",
    )


def main():
    module_path = SUBMISSION / "duration.py"
    if not module_path.is_file():
        return verdict(False, "duration.py not found in the submission")
    try:
        spec = importlib.util.spec_from_file_location("submission_duration", module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        parse = module.parse_duration
    except Exception as exc:  # noqa: BLE001 - any import failure is a rejection
        return verdict(False, f"could not import parse_duration: {type(exc).__name__}: {exc}")

    cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))
    failures = []
    for text, expected in cases["valid"]:
        try:
            got = parse(text)
            if not isinstance(got, (int, float)) or abs(got - expected) > 1e-9:
                failures.append(f"{text!r}: expected {expected}, got {got!r}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{text!r}: raised {type(exc).__name__}")
    for text in cases["invalid"]:
        try:
            got = parse(text)
            failures.append(f"{text!r}: expected ValueError, got {got!r}")
        except ValueError:
            pass
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{text!r}: expected ValueError, raised {type(exc).__name__}")

    total = len(cases["valid"]) + len(cases["invalid"])
    passed = total - len(failures)
    summary = f"{passed}/{total} cases pass"
    if failures:
        summary += "; first failures: " + "; ".join(failures[:3])
    verdict(not failures, summary, passed / total, {"failures": failures})


if __name__ == "__main__":
    main()
