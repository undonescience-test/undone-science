"""Run stage for iso8601-duration-parser (untrusted).

Imports the submission's duration.py and calls parse_duration on every case in
tests/cases.json, recording the outcomes in /work/results.json. It cannot write a verdict.
"""

import importlib.util
import json
import os
from pathlib import Path

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
WORK = Path(os.environ.get("US_WORK", "/work"))


def call(parse, text):
    try:
        got = parse(text)
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__}
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return {"bad_type": type(got).__name__}
    return {"value": float(got)}


def main():
    result = {}
    path = SUBMISSION / "duration.py"
    if path.is_file():
        try:
            spec = importlib.util.spec_from_file_location("submission_duration", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            parse = module.parse_duration
        except Exception as exc:  # noqa: BLE001
            result["import_error"] = f"{type(exc).__name__}: {exc}"[:300]
        else:
            cases = json.loads((PROBLEM / "tests" / "cases.json").read_text(encoding="utf-8"))
            result["valid"] = [call(parse, text) for text, _ in cases["valid"]]
            result["invalid"] = [call(parse, text) for text in cases["invalid"]]
    (WORK / "results.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()
