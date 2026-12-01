"""Verifier for hoerzer-2014-frozen-weights (reproducible-computation).

For each trial the verifier:
  1. draws a fresh seed, generates the network (recurrent and feedback weights,
     initial state) itself, and writes it to network.npz;
  2. runs the submission's train.py, which must learn readout weights for
     400 s of simulated time with the reward-modulated Hebbian rule of the
     paper and write model.npz;
  3. freezes the readout and simulates the testing period itself (500 s, no
     exploration noise, state noise 0.05), with the equations in README.md;
  4. scores the readout output with the paper's drift-corrected MSE.

Pass: the median whole-test MSE over the trials is below 0.01, and the MSE in
the last second of the test is below 0.01 in at least 6 of 10 trials.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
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
TRAIN_TIMEOUT = 40 * 60          # s of wall-clock time per trial
ABORT_AFTER_SECONDS = 50         # a trial whose first 50 s are hopeless is stopped early
ABORT_MSE = 0.1

SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
OUT = Path(os.environ.get("US_OUT", "/out"))


def target(t: np.ndarray) -> np.ndarray:
    """Equation S5: four sinusoids of 1, 2, 3 and 4 Hz, period 1 s."""
    two_pi = 2 * np.pi
    return (1.3 / 1.5 * np.sin(two_pi * 1 * t) + 1.3 / 3 * np.sin(two_pi * 2 * t)
            + 1.3 / 9 * np.sin(two_pi * 3 * t) + 1.3 / 3 * np.sin(two_pi * 4 * t))


def make_network(seed: int) -> dict:
    """Supplementary Methods: sparse Gaussian recurrent weights (variance 1/(pN)),
    uniform feedback weights in [-1, 1]. The recurrent matrix is stored unscaled;
    the dynamics multiply it by LAMBDA."""
    rng = np.random.default_rng(seed)
    w_rec = sparse.random(N, N, density=P_CONNECT, format="csr", random_state=rng,
                          data_rvs=lambda k: rng.normal(0.0, np.sqrt(1.0 / (P_CONNECT * N)), k))
    return {
        "rec_data": w_rec.data, "rec_indices": w_rec.indices, "rec_indptr": w_rec.indptr,
        "w_fb": rng.uniform(-1.0, 1.0, N),
        "x0": rng.normal(0.0, 0.5, N),
    }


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


def run_trial(index: int, seed: int, workdir: Path) -> dict:
    trial_dir = workdir / f"trial_{index}"
    trial_dir.mkdir()
    net = make_network(seed)
    np.savez(trial_dir / "network.npz", **net, seed=seed)
    model_path = trial_dir / "model.npz"
    cmd = [sys.executable, str(SUBMISSION / "train.py"), "--network", str(trial_dir / "network.npz"),
           "--seed", str(seed), "--out", str(model_path)]
    started = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=TRAIN_TIMEOUT, cwd=trial_dir)
    except subprocess.TimeoutExpired:
        return {"seed": seed, "ok": False, "error": f"train.py exceeded {TRAIN_TIMEOUT // 60} minutes"}
    if proc.returncode != 0:
        return {"seed": seed, "ok": False, "error": f"train.py exited with {proc.returncode}: {proc.stderr[-300:]}"}
    try:
        model = np.load(model_path)
        w_out = np.asarray(model["w_out"], dtype=float).reshape(N)
        b = float(np.asarray(model["b"]).reshape(()))
        x = np.asarray(model["x"], dtype=float).reshape(N)
        learned = float(np.asarray(model["learn_seconds"]).reshape(()))
    except Exception as exc:  # noqa: BLE001 - malformed output is a rejection
        return {"seed": seed, "ok": False, "error": f"model.npz unreadable: {type(exc).__name__}: {exc}"}
    if not (np.isfinite(w_out).all() and np.isfinite(x).all() and np.isfinite(b)):
        return {"seed": seed, "ok": False, "error": "model.npz contains non-finite values"}
    if abs(learned - LEARN_SECONDS) > 1e-9:
        return {"seed": seed, "ok": False, "error": f"learn_seconds is {learned}, must be {LEARN_SECONDS}"}
    train_wall = time.monotonic() - started
    z = simulate_frozen(net, w_out, b, x, TEST_SECONDS, seed + 1, abort_after=ABORT_AFTER_SECONDS)
    mse = drift_corrected_mse(z)
    return {
        "seed": seed, "ok": True, "test_seconds": len(z) * DT, "aborted": len(z) * DT < TEST_SECONDS,
        "mse_mean": float(mse.mean()), "mse_last_second": float(mse[-1]),
        "success": bool(len(z) * DT >= TEST_SECONDS and mse[-1] < MSE_THRESHOLD),
        "train_wall_seconds": round(train_wall, 1),
    }


def verdict(passed, summary, score=None, details=None):
    (OUT / "verdict.json").write_text(json.dumps({
        "schema_version": 1, "pass": passed, "score": score, "summary": summary, "details": details or {},
    }), encoding="utf-8")


def main():
    if not (SUBMISSION / "train.py").is_file():
        return verdict(False, "train.py not found in the submission")
    seeds = [secrets.randbelow(2**31 - 2) for _ in range(TRIALS)]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, seed in enumerate(seeds):
            results.append(run_trial(i, seed, Path(tmp)))
            failures = sum(1 for r in results if not r.get("success"))
            if failures > TRIALS - MIN_SUCCESSES:
                break  # passing has become impossible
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
