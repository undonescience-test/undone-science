"""Trivial submission that must be rejected: it learns nothing and returns a
zero readout. Shows the required command line and output format."""

import argparse

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--network", required=True)
parser.add_argument("--seed", type=int, required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()

net = np.load(args.network)
n = net["w_fb"].shape[0]
np.savez(args.out, w_out=np.zeros(n), b=0.0, x=net["x0"], learn_seconds=400.0)
