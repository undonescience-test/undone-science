# Changes to the original script

**Original.** `replication_noteofcaution_pa.R` from
[doi:10.7910/DVN/8DWAZW](https://doi.org/10.7910/DVN/8DWAZW). The author ran it
in R 3.5.1 in May 2019.

**Repaired.** `run.R` contains lines 1–166 of the original, the main part, up
to and including the writing of `table2.csv`. The appendix (lines 167 and
after) is not run.

| # | Change | Reason |
|---|---|---|
| 1 | `library(tidyverse)` becomes `library(magrittr)` | The main part only uses the `%>%` pipe. The full tidyverse means dozens of compiled packages for nothing. |
| 2 | Lines 167 and after not run | The appendix tables are optional in this problem. |

Nothing else changed. In particular, the following stay as in the original:

- `set.seed(42)`;
- `RNGkind(sample.kind = "Rounding")`;
- the 1000 bootstrap simulations with `threads = 7`;
- reading `budget.csv`, which the problem provides in its original format
  rather than Dataverse's ingested `budget.tab`.

## Result

**Table 1 is identical** to the deposited one, character for character. That
includes the bootstrap standard errors and p values, even though they come
from parallel simulations: with the author's seed and RNG settings, the
parallel streams are still reproducible.

**Table 2 is identical except for the log-normal row:**

| | Outlays | (p) | Domestic | (p) |
|---|---|---|---|---|
| Original | 0.072 | (0.943) | 0.069 | (0.945) |
| Reproduced | 0.074 | (0.941) | 0.070 | (0.944) |

Defense, and the exponential and Weibull comparisons, match exactly.

- **How large the difference is.** It stays within the contract's tolerance
  of 0.002, and it does not change any conclusion: every p value remains far
  from significance.
- **What it is not.** It also appears with the current poweRlaw 1.0.0, so it
  is not caused by the poweRlaw version.
- **Likely cause.** The log-normal fit is the only one estimated by numerical
  optimisation, so the most likely cause is a change in R's optimiser or
  numerics between R 3.5.1 and 4.4.2. This is not confirmed.
- **Also tried.** The run with poweRlaw 1.0.0, the current version, gave the
  same Table 2 log-normal values and passed the same checks.

## Environment

- **R**: 4.4.2, the `rocker/r-ver:4.4.2` image pinned by digest.
- **Packages**: built from source, offline, in the order given in
  `vendor/ORDER`:
  - **poweRlaw 0.70.2**, from the CRAN archive, released January 2019: the
    version available when the author ran the analysis;
  - VGAM 1.1-13, its dependency;
  - magrittr 2.0.3.

  VGAM and magrittr come from the image's CRAN snapshot (P3M 2025-02-27).
- **Running time**: about 8 minutes inside the verifier, which includes
  compiling VGAM and running the analysis twice.

## What the original package would need

For the authors or for Dataverse:

- read `budget.tab` with `read.delim()`, or document that the original CSV
  must be downloaded;
- record the poweRlaw version used.

With those two changes the published Table 1 reproduces exactly.
