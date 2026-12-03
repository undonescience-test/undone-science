"""Run stage for spain-ica-reference-implementation (untrusted).

Imports the submission's ica.py and calls it on every case in tests/cases.json.
It only records what happened, in /work/results.json; it cannot write a verdict.
The judge (verify.py) compares the record with the expected values.
"""

import importlib.util
import json
import os
from pathlib import Path

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
WORK = Path(os.environ.get("US_WORK", "/work"))


def record(value):
    """A JSON-safe copy of what a call returned, or a marker if it is not plain data."""
    try:
        json.dumps(value)
        if isinstance(value, (tuple, set, frozenset)):
            raise TypeError
        return {"value": value}
    except (TypeError, ValueError):
        return {"unserialisable": type(value).__name__, "repr": repr(value)[:200]}


def main():
    result = {"cases": {}}
    path = SUBMISSION / "ica.py"
    if path.is_file():
        try:
            spec = importlib.util.spec_from_file_location("submission_ica", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.classify, module.compute  # noqa: B018 - presence check
        except Exception as exc:  # noqa: BLE001
            result["import_error"] = f"{type(exc).__name__}: {exc}"[:300]
            module = None
        if module is not None:
            cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]
            for case in cases:
                try:
                    out = record(getattr(module, case["call"])(*case["args"]))
                except Exception as exc:  # noqa: BLE001 - any exception is compared with the expectation
                    out = {"error": type(exc).__name__, "message": str(exc)[:200]}
                result["cases"][case["name"]] = out
    (WORK / "results.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()
