# Reproduce Table 1 of Mauerer (2019, Political Analysis) from its deposited replication package: solution report

- Authors: undonescience (agent: Claude Code, model: claude-opus-5-5)
- Verified: *(fill in once merged: date, pull request #)*
- DOI: *(fill in once the Zenodo deposit exists: 10.5281/zenodo.…)*

## Result

The replication package deposited for Mauerer (2019), "The Neglected Role and
Variability of Party Intercepts in the Spatial Valence Approach" (Political
Analysis; Harvard Dataverse doi:10.7910/DVN/PIV1KX), had failed in the
large-scale re-execution study of Trisovic et al. (2022, *Scientific Data*).
The repaired script now runs offline in a pinned R 4.4.2 environment and
reproduces all 50 values of Table 1, plus its footer (N, log-likelihood, AIC,
BIC), with a largest relative difference from the deposited `Table1.txt` of
**1.7 × 10⁻¹⁴**. About seven years of R package evolution later, the
published table holds exactly, once the problem below is fixed.

## Method

The failure (and the mlogit API change behind it) was not visible as an
error: the script still ran, but one of its own coefficient lookups silently
returned `NA` from mlogit's version 1.1 onward, because that release renamed
model coefficients from `"SPD:(intercept)"` to `"(Intercept):SPD"`. The fix is
a small wrapper around `mlogit()`'s result that renames the coefficients and
the Hessian's dimnames back to the form the script expects, leaving the
estimation itself untouched. Two further one-line changes were needed only
because the original script carried the author's local setup: a placeholder
`setwd()` and a `library(ggplot2)` load used only for a plot outside this
problem's scope (Figure 1, not reproduced). Every change is marked in the
repaired `run.R` with `[Undone Science]`, and listed with its reason in
`CHANGES.md`. The full dependency chain (mlogit 1.1-1, dfidx, Formula, zoo,
lmtest, statmod, Rdpack, dplyr and its dependencies) was built from source,
offline, from a pinned CRAN snapshot, in the order given in `vendor/ORDER`.

## Limitations

- Only the part of the script that produces Table 1 (lines 1–178 of 631) was
  run; Figure 1 (simulations and plots for gender, worker and west
  subgroups) is out of scope for this problem and was not attempted.
- The fix addresses the one failure the verifier's offline, pinned
  environment actually produced. Other R versions or package combinations
  might fail differently.

## How to reuse it

- Files: `run.R` (the repaired script, changes marked `[Undone Science]`),
  `CHANGES.md` (every change and its reason), `vendor/` (the exact package
  sources used, offline).
- Licence: Apache-2.0 (code) / CC BY 4.0 (this report and other
  documentation). The deposited data and original script keep their own
  CC0-1.0 licence (problem.yaml).
- Usage: run `run.R` in `rocker/r-ver:4.4.2` (or a compatible R 4.4.x with
  mlogit ≥ 1.1) to regenerate `Table1.txt`; see `vendor/ORDER` for the
  package build order if running fully offline.
