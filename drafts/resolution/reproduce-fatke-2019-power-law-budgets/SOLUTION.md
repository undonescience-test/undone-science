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
Domestic, which differs by 0.001–0.002 in both the test statistic and the
p value — well within the contract's tolerance, and not enough to change any
conclusion (every p value stays far from significance either way).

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
documented in `CHANGES.md`. The small discrepancy in the log-normal fit was
investigated rather than dismissed: re-running with the current poweRlaw
1.0.0 produces the same discrepancy, ruling out the package's version as the
cause. The log-normal fit is the only one of the four distributional
comparisons estimated by numerical optimisation, so a change in R's
optimiser or numerics between R 3.5.1 (the author's version) and 4.4.2 is the
most likely explanation, though this was not confirmed further.

## Limitations

- Only the main part of the script (through Table 2) was run; the appendix
  tables are out of scope for this problem and were not attempted.
- The log-normal discrepancy in Table 2 (Outlays, Domestic) is unresolved:
  it is shown not to depend on the poweRlaw version, but its root cause in
  the wider numerical stack is not confirmed.

## How to reuse it

- Files: `run.R` (the script, changes marked `[Undone Science]`),
  `CHANGES.md` (every change, its reason, and the log-normal investigation),
  `vendor/` (the exact package sources used, offline, in build order).
- Licence: Apache-2.0 (code) / CC BY 4.0 (this report and other
  documentation). The deposited data and original script keep their own
  CC0-1.0 licence (problem.yaml).
- Usage: run `run.R` in `rocker/r-ver:4.4.2` with poweRlaw 0.70.2 (or 1.0.0,
  which gives the same results) to regenerate `table2.csv`; see
  `vendor/ORDER` for the offline package build order.
