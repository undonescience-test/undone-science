"""Judge for co2-mauna-loa-trend (reproducible-computation).

Stages (docs/CONTRACTS.md, "Stages"): run_compute.py (untrusted) runs the submission's
compute.py and leaves result.json in /work. This file reads it as plain data and compares it
with the reference. It never runs anything from the submission.
"""

import json
import math
import os
from pathlib import Path

REFERENCE = 1.613318
TOLERANCE = 0.001

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
WORK = Path(os.environ.get("US_WORK", "/work"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None):
    OUT.joinpath("verdict.json").write_text(
        json.dumps({"schema_version": 1, "pass": passed, "score": score, "summary": summary[:900]}), encoding="utf-8"
    )


def small_text(path, limit=20000):
    if path.is_symlink() or not path.is_file():
        return None
    with open(path, "rb") as f:
        return f.read(limit).decode("utf-8", "replace")


def main():
    if not (SUBMISSION / "compute.py").is_file():
        return verdict(False, "compute.py not found in the submission")
    rc_text = small_text(WORK / "rc")
    if rc_text is None or not rc_text.strip().lstrip("-").isdigit():
        return verdict(False, "compute.py did not finish (crashed or ran out of resources)")
    rc = int(rc_text)
    if rc == 124:
        return verdict(False, "compute.py took longer than 120 seconds")
    if rc != 0:
        return verdict(False, f"compute.py exited with code {rc}: {(small_text(WORK / 'log') or '')[-300:]}")
    try:
        value = float(json.loads(small_text(WORK / "result" / "result.json"))["value"])
        if not math.isfinite(value):
            raise ValueError("not finite")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return verdict(False, f"could not read a numeric value from result.json: {exc}")
    diff = abs(value - REFERENCE)
    verdict(diff <= TOLERANCE, f"slope {value:.6f} ppm/yr, reference {REFERENCE}, |diff| {diff:.6f} (tolerance {TOLERANCE})", value)


if __name__ == "__main__":
    main()
