# Changes to the original script

**Original.** `Election_Data_Command_File.R` from
[doi:10.7910/DVN/PIV1KX](https://doi.org/10.7910/DVN/PIV1KX). It is 631 lines
long and was run by the author in R 3.5.1 on Windows.

**Repaired.** `run.R` contains lines 1–178 of the original: everything up to
and including the writing of `Table1.txt`. Every change is marked in the code
with `[Undone Science]`.

| # | Change | Reason |
|---|---|---|
| 1 | `setwd("...")` commented out | Placeholder path left by the author; the script runs in the working directory. |
| 2 | `library(ggplot2)` commented out | Only needed for Figure 1, which is outside the scope of the problem. |
| 3 | A wrapper around `mlogit()` that renames coefficients and Hessian dimnames from `(Intercept):SPD` back to `SPD:(intercept)` | **API change in mlogit ≥ 1.1.** The script looks up `coef(m)["SPD:(intercept)"]`, which now returns `NA`. The script still ran, but produced a table full of `NA`, a *silent* failure. Estimation is untouched. |
| 4 | Lines 179–631 not run | The Figure 1 code (simulations and plots for gender, worker and west). |

## Result

The repaired script reproduces all 50 values of Table 1 and the footer (N, logLik,
AIC, BIC). The largest relative difference from the deposited `Table1.txt` is
**1.7 × 10⁻¹⁴**. It also behaves correctly when the verifier removes the last
5 respondents: N becomes 710, sample shares follow the data and the estimates
change.

This means the published Table 1 holds exactly, about seven years of
package evolution later, once the renamed coefficients are mapped back.

## Environment

- **R**: 4.4.2, the `rocker/r-ver:4.4.2` image pinned by digest. Its CRAN
  snapshot is P3M 2025-02-27.
- **Packages**: built from source, offline, in the order given in
  `vendor/ORDER`:
  - mlogit 1.1-1 and dfidx 0.1-0;
  - Formula 1.2-5, zoo 1.8-13, lmtest 0.9-40, statmod 1.5.0;
  - Rdpack 2.6.2 and rbibutils 2.3;
  - dplyr 1.1.4, plus its dependencies cli, generics, glue, rlang, lifecycle,
    magrittr, utf8, vctrs, pillar, R6, fansi, pkgconfig, tibble, withr and
    tidyselect.

  All are from the same snapshot.
- **Running time**: about 80 s inside the verifier, mostly compiling the
  vendored packages.

## What the original package would need

For the authors or for Dataverse:

- replace `setwd("...")` with a relative path or remove it;
- either pin `mlogit < 1.1`, or use the new coefficient names.

The second fix matters because the failure is silent: the table is written,
but it is empty.
