"""Template verifier. Follows the interface in docs/CONTRACTS.md.

Directories (read-only unless stated), always taken from environment variables:
  $US_PROBLEM     this problem's directory                  (/problem in the sandbox)
  $US_SUBMISSION  the submission under test                 (/submission)
  $US_DATA        input data, already downloaded and hash-checked (/data)
  $US_HIDDEN      hidden benchmark data, or empty           (/hidden)
  $US_PREP        written by an optional trusted prepare stage (/prep)
  $US_WORK        written by an optional run stage, where submitted code executes (/work)
  $US_OUT         writable; the verdict goes to $US_OUT/verdict.json (/out)

If your verifier executes the submission, do not do it here: put that in a separate run stage
and have this file (the judge) read the result from $US_WORK as plain data. See docs/CONTRACTS.md.

Exit 0 whenever a verdict was written, pass or fail. Any other exit code is a
FAULT (a bug in the verifier or the infrastructure), never a rejection.
Only the Python standard library is available in python:*-slim images, and
there is no network.

Try it locally:
  python tools/ci.py self-test proposals/<id> --engine local
"""

import json
import os
from pathlib import Path

TOLERANCE = 0.01

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
DATA = Path(os.environ.get("US_DATA", "/data"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def expected_value() -> float:
    # A real verifier computes or stores the reference here (e.g. from DATA).
    return 14.2


def write_verdict(passed, summary, score=None):
    verdict = {"schema_version": 1, "pass": passed, "score": score, "summary": summary, "details": {}}
    (OUT / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")


def main() -> None:
    try:
        value = float(json.loads((SUBMISSION / "answer.json").read_text(encoding="utf-8"))["value"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return write_verdict(False, f"could not read a numeric 'value' from answer.json: {exc}")
    reference = expected_value()
    diff = abs(value - reference)
    write_verdict(diff <= TOLERANCE, f"|{value} - reference| = {diff:.4f} (tolerance {TOLERANCE})", value)


if __name__ == "__main__":
    main()
