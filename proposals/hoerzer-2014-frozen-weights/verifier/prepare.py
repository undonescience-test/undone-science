"""Prepare stage for hoerzer-2014-frozen-weights (trusted).

Draws a fresh seed for each of the 10 trials, generates the networks (recurrent and feedback
weights, initial state) and writes them to /prep. The run stage trains on them; the judge
simulates the test period with the same networks. No submitted code is present here.
"""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

import numpy as np
from scipy import sparse

N = 1000
P_CONNECT = 0.1
TRIALS = 10

PREP = Path(os.environ.get("US_PREP", "/prep"))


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


def main():
    seeds = [secrets.randbelow(2**31 - 2) for _ in range(TRIALS)]
    for i, seed in enumerate(seeds):
        trial = PREP / f"trial_{i}"
        trial.mkdir()
        np.savez(trial / "network.npz", **make_network(seed), seed=seed)
    (PREP / "seeds.json").write_text(json.dumps(seeds), encoding="utf-8")


if __name__ == "__main__":
    main()
