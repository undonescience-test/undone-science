"""Verifier for co2-mauna-loa-trend (reproducible-computation).

Runs the submission's compute.py, then compares its result with the reference.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REFERENCE = 1.613318
TOLERANCE = 0.001

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
DATA = Path(os.environ.get("US_DATA", "/data"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None):
    OUT.joinpath("verdict.json").write_text(
        json.dumps({"schema_version": 1, "pass": passed, "score": score, "summary": summary}), encoding="utf-8"
    )


def main():
    program = SUBMISSION / "compute.py"
    if not program.is_file():
        return verdict(False, "compute.py not found in the submission")
    with tempfile.TemporaryDirectory() as result_dir:
        env = {**os.environ, "US_RESULT": result_dir}
        try:
            proc = subprocess.run([sys.executable, str(program)], env=env, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return verdict(False, "compute.py took longer than 120 seconds")
        if proc.returncode != 0:
            return verdict(False, f"compute.py exited with code {proc.returncode}: {proc.stderr[-300:]}")
        try:
            value = float(json.loads(Path(result_dir, "result.json").read_text(encoding="utf-8"))["value"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return verdict(False, f"could not read a numeric value from result.json: {exc}")
    diff = abs(value - REFERENCE)
    verdict(diff <= TOLERANCE, f"slope {value:.6f} ppm/yr, reference {REFERENCE}, |diff| {diff:.6f} (tolerance {TOLERANCE})", value)


if __name__ == "__main__":
    main()
