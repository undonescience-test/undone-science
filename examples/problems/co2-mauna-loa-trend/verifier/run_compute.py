"""Run stage for co2-mauna-loa-trend (untrusted).

Runs the submission's compute.py with US_RESULT pointing at /work/result and leaves its exit
code (rc, 124 = time limit) and output (log) in /work. It cannot write a verdict: the judge
(verify.py) reads result.json from /work as plain data.
"""

import os
import subprocess
import sys
from pathlib import Path

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
WORK = Path(os.environ.get("US_WORK", "/work"))


def main():
    program = SUBMISSION / "compute.py"
    if not program.is_file():
        return
    result = WORK / "result"
    result.mkdir()
    env = {**os.environ, "US_RESULT": str(result)}
    with open(WORK / "log", "w", encoding="utf-8", errors="replace") as log:
        try:
            rc = subprocess.run([sys.executable, str(program)], env=env, stdout=log, stderr=log, timeout=120).returncode
        except subprocess.TimeoutExpired:
            rc = 124
    (WORK / "rc").write_text(str(rc), encoding="utf-8")


if __name__ == "__main__":
    main()
