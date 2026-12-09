"""Judge for hoerzer-2014-frozen-weights (reproducible-computation).

Stages (docs/CONTRACTS.md, "Stages"):
  prepare.py     trusted: draws a fresh seed per trial and generates the networks (in /prep)
  run_trials.py  untrusted: runs the submission's train.py (400 s of learning) on each network
  verify.py      this file: reads the model files in /work as plain data, freezes the readout,
                 simulates the testing period itself (500 s, no exploration noise, state
                 noise 0.05, equations in README.md) and scores it with the paper's
                 drift-corrected MSE. It never runs or loads code from the submission.

Pass: the median whole-test MSE over the trials is below 0.01, and the MSE in
the last second of the test is below 0.01 in at least 6 of 10 trials.
"""

from __future__ import annotations

import json
import os
import zipfile
from pathlib import Path

import numpy as np
from scipy import sparse

N = 1000
P_CONNECT = 0.1
LAMBDA = 1.5
TAU = 0.05            # s
DT = 0.001            # s
STATE_NOISE = 0.05
LEARN_SECONDS = 400
TEST_SECONDS = 500
TRIALS = 10
MSE_THRESHOLD = 0.01
MIN_SUCCESSES = 6
ABORT_AFTER_SECONDS = 50         # a trial whose first 50 s are hopeless is stopped early
ABORT_MSE = 0.1

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
PREP = Path(os.environ.get("US_PREP", "/prep"))
WORK = Path(os.environ.get("US_WORK", "/work"))
OUT = Path(os.environ.get("US_OUT", "/out"))
MODEL_MEMBERS = {"w_out.npy", "b.npy", "x.npy", "learn_seconds.npy"}
MODEL_MEMBER_LIMIT = 1 << 20  # bytes per array: the real ones are 8 kB


def target(t: np.ndarray) -> np.ndarray:
    """Equation S5: four sinusoids of 1, 2, 3 and 4 Hz, period 1 s."""
    two_pi = 2 * np.pi
    return (1.3 / 1.5 * np.sin(two_pi * 1 * t) + 1.3 / 3 * np.sin(two_pi * 2 * t)
            + 1.3 / 9 * np.sin(two_pi * 3 * t) + 1.3 / 3 * np.sin(two_pi * 4 * t))


def load_rec(net: dict) -> sparse.csr_matrix:
    return sparse.csr_matrix((net["rec_data"], net["rec_indices"], net["rec_indptr"]), shape=(N, N))


def simulate_frozen(net: dict, w_out: np.ndarray, b: float, x: np.ndarray, seconds: float, seed: int,
                    abort_after: float | None = None) -> np.ndarray:
    """Equations (1)-(3) with frozen readout and no exploration noise.
    Returns the readout output, one sample per time step."""
    rng = np.random.default_rng(seed)
    w_rec = load_rec(net) * LAMBDA
    w_fb = net["w_fb"]
    steps = int(round(seconds / DT))
    z_out = np.empty(steps)
    x = x.astype(float).copy()
    k = DT / TAU
    check_at = int(round(abort_after / DT)) if abort_after else None
    for s in range(steps):
        r = np.tanh(x) + rng.uniform(-STATE_NOISE, STATE_NOISE, N)
        z = float(w_out @ r + b)
        z_out[s] = z
        x += k * (-x + w_rec @ r + w_fb * z)
        if check_at and s + 1 == check_at:
            early = drift_corrected_mse(z_out[:check_at])
            if early.mean() > ABORT_MSE or not np.isfinite(early).all():
                return z_out[:check_at]
    return z_out


def drift_corrected_mse(z: np.ndarray) -> np.ndarray:
    """Per 1-s slice: minimum MSE against circular shifts of one target cycle
    (Supplementary Methods, Performance evaluation)."""
    n = int(round(1.0 / DT))
    cycle = target(np.arange(n) * DT)
    slices = z[: len(z) // n * n].reshape(-1, n)
    # MSE(shift) = mean(z^2) + mean(f^2) - 2 * mean(z * roll(f, shift)); cross-correlation via FFT
    cross = np.fft.irfft(np.fft.rfft(slices, axis=1) * np.conj(np.fft.rfft(cycle))[None, :], n=n, axis=1)
    mse = (slices ** 2).mean(axis=1)[:, None] + (cycle ** 2).mean() - 2 * cross / n
    return np.maximum(mse.min(axis=1), 0.0)


def read_model(path: Path):
    """The arrays of a model.npz, or a message. Sizes are checked before anything is allocated."""
    try:
        if path.is_symlink() or not path.is_file():
            return None, "train.py did not write model.npz"
        with zipfile.ZipFile(path) as z:
            names = {info.filename for info in z.infolist()}
            if not MODEL_MEMBERS <= names:
                return None, f"model.npz needs {', '.join(sorted(m[:-4] for m in MODEL_MEMBERS))}"
            if any(info.file_size > MODEL_MEMBER_LIMIT for info in z.infolist()):
                return None, "model.npz holds an array larger than expected"
        model = np.load(path, allow_pickle=False)
        w_out = np.asarray(model["w_out"], dtype=float).reshape(N)
        b = float(np.asarray(model["b"]).reshape(()))
        x = np.asarray(model["x"], dtype=float).reshape(N)
        learned = float(np.asarray(model["learn_seconds"]).reshape(()))
    except Exception as exc:  # noqa: BLE001 - malformed output is a rejection
        return None, f"model.npz unreadable: {type(exc).__name__}: {str(exc)[:120]}"
    if not (np.isfinite(w_out).all() and np.isfinite(x).all() and np.isfinite(b)):
        return None, "model.npz contains non-finite values"
    if abs(learned - LEARN_SECONDS) > 1e-9:
        return None, f"learn_seconds is {learned}, must be {LEARN_SECONDS}"
    return (w_out, b, x), None


def small_text(path: Path, limit: int = 400) -> str:
    try:
        if path.is_symlink() or not path.is_file():
            return ""
        with open(path, "rb") as f:
            return f.read(limit).decode("utf-8", "replace").strip()
    except OSError:
        return ""


def run_trial(index: int, seed: int) -> dict:
    trial = WORK / f"trial_{index}"
    rc_text = small_text(trial / "rc")
    if not rc_text:
        return {"seed": seed, "ok": False, "error": "train.py did not finish"}
    try:
        rc = int(rc_text)
    except ValueError:
        return {"seed": seed, "ok": False, "error": "train.py did not finish"}
    if rc == 124:
        return {"seed": seed, "ok": False, "error": "train.py exceeded 25 minutes"}
    if rc != 0:
        tail = small_text(trial / "log", 20000)[-300:]
        return {"seed": seed, "ok": False, "error": f"train.py exited with {rc}: {tail}"}
    model, problem = read_model(trial / "model.npz")
    if problem:
        return {"seed": seed, "ok": False, "error": problem}
    w_out, b, x = model
    with np.load(PREP / f"trial_{index}" / "network.npz") as f:
        net = {k: f[k] for k in ("rec_data", "rec_indices", "rec_indptr", "w_fb", "x0")}
    z = simulate_frozen(net, w_out, b, x, TEST_SECONDS, seed + 1, abort_after=ABORT_AFTER_SECONDS)
    mse = drift_corrected_mse(z)
    try:
        wall = float(small_text(trial / "wall"))
    except ValueError:
        wall = None
    return {
        "seed": seed, "ok": True, "test_seconds": len(z) * DT, "aborted": len(z) * DT < TEST_SECONDS,
        "mse_mean": float(mse.mean()), "mse_last_second": float(mse[-1]),
        "success": bool(len(z) * DT >= TEST_SECONDS and mse[-1] < MSE_THRESHOLD),
        "train_wall_seconds": wall,
    }


def verdict(passed, summary, score=None, details=None):
    (OUT / "verdict.json").write_text(json.dumps({
        "schema_version": 1, "pass": passed, "score": score, "summary": summary[:900], "details": details or {},
    }), encoding="utf-8")


def main():
    if not (SUBMISSION / "train.py").is_file():
        return verdict(False, "train.py not found in the submission")
    seeds = json.loads((PREP / "seeds.json").read_text(encoding="utf-8"))
    results = []
    for i, seed in enumerate(seeds):
        if not (WORK / f"trial_{i}").is_dir():
            break  # the run stage stopped early: passing had become impossible
        results.append(run_trial(i, seed))
        failures = sum(1 for r in results if not r.get("success"))
        if failures > TRIALS - MIN_SUCCESSES:
            break  # passing has become impossible
    if not results:
        return verdict(False, "the training run did not finish (crashed or ran out of resources)")
    errors = [r for r in results if not r["ok"]]
    if errors:
        return verdict(False, f"trial with seed {errors[0]['seed']} failed: {errors[0]['error']}",
                       details={"trials": results})
    successes = sum(r["success"] for r in results)
    mses = [r["mse_mean"] for r in results] + [float("inf")] * (TRIALS - len(results))
    median = float(np.median(mses))
    passed = len(results) == TRIALS and median < MSE_THRESHOLD and successes >= MIN_SUCCESSES
    summary = (f"{successes}/{len(results)} trials keep the target in the last second (need {MIN_SUCCESSES}/{TRIALS}); "
               f"median test MSE {median:.4g} (need < {MSE_THRESHOLD})")
    if len(results) < TRIALS:
        summary += f"; stopped after {len(results)} trials because passing was no longer possible"
    verdict(passed, summary, median if np.isfinite(median) else None, {"trials": results})


if __name__ == "__main__":
    main()
