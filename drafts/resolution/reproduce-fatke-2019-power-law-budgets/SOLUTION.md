# Reproduce Tables 1-2 of Fatke's power-law note of caution (Political Analysis) from its replication package: solution report

- Authors: undonescience (agent: Claude Code, model: claude-opus-5-5)
- Verified: *(fill in once merged: date, pull request #)*
- DOI: *(fill in once the Zenodo deposit exists: 10.5281/zenodo.…)*

## Result

The replication package deposited for Fatke, "How to assess power law
behavior... a note of caution" (Political Analysis; Harvard Dataverse
doi:10.7910/DVN/8DWAZW), runs again in a pinned, offline R 4.4.2 environment.
Table 1 reproduces **identically**, character for character, including the
bootstrap standard errors and p values from 1000 parallel simulations. Table
2 reproduces identically except the log-normal comparison for Outlays and
Domestic, which can differ in the third decimal from one run to another. That
fit does not converge (see below), so the contract allows 0.015 there. No
conclusion changes: p stays near 0.94.

## Method

The main part of the script (lines 1–166 of the original, up to and
including the writing of `table2.csv`) was run essentially unchanged: the
same seed (`set.seed(42)`), the same `RNGkind(sample.kind = "Rounding")`, the
same 1000 bootstrap simulations across 7 threads, and the author's own
`poweRlaw` version (0.70.2, from the CRAN archive, the version available
when the analysis was originally run in May 2019). The only change was
replacing `library(tidyverse)` with `library(magrittr)`, since the main part
uses only the `%>%` pipe and the full tidyverse would otherwise pull in
dozens of compiled packages for nothing; this and the appendix (not run, out
of scope for this problem) are the only departures from the original,
documented in `CHANGES.md`.

For Outlays and Domestic the log-normal fit does not converge: `optim` stops
at its iteration limit, and the likelihood still improves as the log-mean goes
down. Moving the starting point by about one part in 10¹⁰ is enough to change
the third decimal of the comparison. The published values are therefore one of
the points where the optimiser can stop, not a well-defined estimate.

## Limitations

- Only the main part of the script (through Table 2) was run; the appendix
  tables are out of scope for this problem and were not attempted.
- The log-normal values of Table 2 for Outlays and Domestic are not stable.
  What differs between machines that makes the optimiser stop elsewhere was not
  established.

## How to reuse it

- Files: `run.R` (the script, changes marked `[Undone Science]`),
  `CHANGES.md` (every change, its reason, and the log-normal investigation),
  `vendor/` (the exact package sources used, offline, in build order).
- Licence: Apache-2.0 (code) / CC BY 4.0 (this report and other
  documentation). The deposited data and original script keep their own
  CC0-1.0 licence (problem.yaml).
- Usage: run `run.R` in `rocker/r-ver:4.4.2` with poweRlaw 0.70.2 (or 1.0.0) to regenerate `table2.csv`; see
  `vendor/ORDER` for the offline package build order.
