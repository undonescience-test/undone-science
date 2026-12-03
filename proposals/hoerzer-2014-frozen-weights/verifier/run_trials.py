"""Run stage for hoerzer-2014-frozen-weights (untrusted).

Runs the submission's train.py once per trial, on the networks the prepare stage wrote to /prep,
and leaves in /work/trial_<i>/ the model.npz it wrote plus rc (exit code, 124 = time limit),
log (its output) and wall (seconds). It cannot write a verdict: the judge simulates the test
period itself, from the model files as plain data.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
PREP = Path(os.environ.get("US_PREP", "/prep"))
WORK = Path(os.environ.get("US_WORK", "/work"))
TRAIN_TIMEOUT = 25 * 60   # s of wall-clock time per trial
MIN_SUCCESSES = 6         # passing needs 6 of 10 trials: after 5 trials without a model, stop


def main():
    if not (SUBMISSION / "train.py").is_file():
        return
    seeds = json.loads((PREP / "seeds.json").read_text(encoding="utf-8"))
    without_model = 0
    for i, seed in enumerate(seeds):
        trial = WORK / f"trial_{i}"
        trial.mkdir()
        cmd = [sys.executable, str(SUBMISSION / "train.py"), "--network", str(PREP / f"trial_{i}" / "network.npz"),
               "--seed", str(seed), "--out", str(trial / "model.npz")]
        started = time.monotonic()
        with open(trial / "log", "w", encoding="utf-8", errors="replace") as log:
            try:
                rc = subprocess.run(cmd, stdout=log, stderr=log, timeout=TRAIN_TIMEOUT, cwd=trial).returncode
            except subprocess.TimeoutExpired:
                rc = 124
        (trial / "wall").write_text(str(round(time.monotonic() - started, 1)), encoding="utf-8")
        (trial / "rc").write_text(str(rc), encoding="utf-8")
        if rc != 0 or not (trial / "model.npz").is_file():
            without_model += 1
            if without_model > len(seeds) - MIN_SUCCESSES:
                break


if __name__ == "__main__":
    main()
