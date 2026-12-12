# Reproduce Tables 1–2 of Fatke's power-law note of caution

**Paper.** Fatke, M. *How to assess power law behavior using stochastic process
methods: A note of caution.* Political Analysis (forthcoming at the time of
deposit, 2019).

**Replication package.** [doi:10.7910/DVN/8DWAZW](https://doi.org/10.7910/DVN/8DWAZW),
CC0. It contains annual U.S. outlays 1800–2004 (total, domestic and defence;
data from Breunig and Jones 2011), the R script, and the tables and figures.

## Background

In the re-execution study of [Trisovic et al. (2022)](https://doi.org/10.1038/s41597-022-01143-6),
this package's script failed in R 4.0 with *object 'conpl' not found*, which
is the `poweRlaw` class. Other known obstacles:

- The script reads `budget.csv`, but Dataverse serves an ingested
  `budget.tab`. The original CSV is what the problem provides as data.
- The author used R 3.5.1 with `poweRlaw`, `tidyverse` and `MASS`.
- The script sets `RNGkind(sample.kind = "Rounding")`. A comment says this is
  needed in R > 3.6 to obtain the published numbers.
- Bootstraps run in parallel (`threads = 7`), so their exact values depend on
  the parallel random streams. That is why bootstrap columns get a statistical
  tolerance.

The deposited outputs `table1.csv` and `table2.csv` are in `reference/`.

## Task

Make the **main part** of the script, up to `table2.csv`, run today, and
regenerate both tables in their original layout. The appendix tables and the
figures are optional.

- **Environment.** The verifier uses `rocker/r-ver:4.4.2`, which has R 4.4.2
  with compilers and the recommended packages (including MASS), and **no
  network**.
- **Packages.** Ship every other package you need as **source tarballs** in
  `vendor/`, with their installation order in `vendor/ORDER`. Use versions
  from the image's CRAN snapshot
  (`https://p3m.dev/cran/__linux__/noble/2025-02-27`) or the CRAN archive, for
  example the `poweRlaw` version the author used, and report them.
- **Minimal changes.** Change as little as possible. Paths, package versions,
  RNG settings and replacing the heavy `tidyverse` dependency with what is
  actually used (for example `magrittr` for `%>%`) are fine. Changing the
  data, the model or the number of bootstrap simulations is not.

## What a solution looks like

```
solution.yaml
run.R          the repaired main part; reads budget.csv from the working directory and
               writes table1.csv and table2.csv there, same layout as the originals
vendor/        source tarballs + ORDER
CHANGES.md     every change, its reason, and the package versions used
```

**Acceptance checks.** The verifier compares your tables with `reference/`:

| Values | Tolerance |
|---|---|
| `n` and `n_tail` | exact |
| median, σ, x_max, x_min, α, and every value of table 2 except those in the next row | within 0.002, i.e. the printed 3 decimals |
| table 2, log-normal row, Outlays and Domestic (statistic and p value) | within 0.015 |
| bootstrap standard errors, shown in parentheses | within 30 % relative |
| bootstrap p values | within 0.07 |

**Why the log-normal comparison has a wider tolerance.** For Outlays and
Domestic the log-normal fit does not converge: `optim` stops at its iteration
limit, and the likelihood still improves as the log-mean goes down. Where it
stops, and so the third decimal of the comparison, is not stable. Moving the
starting point by about one part in 10¹⁰ gives test statistics from 0.066 to
0.075 for Outlays (published: 0.072) and from 0.065 to 0.073 for Domestic
(published: 0.069). In 16,000 such fits, with perturbations of several sizes,
the largest distance from the published values was 0.0085. The conclusion does
not change within this range: p stays near 0.94.

**Perturbation run.** It then runs your script again with the last five years
removed from `budget.csv`, and checks that n, median, σ and x_max follow the
data.

## If it cannot be reproduced

Package changes might move the x_min or α estimates even with a faithful
repair. Document what differs and why:

- on the board, as `DEAD END:` notes;
- in a report.

Discuss it with the maintainers. A careful negative result is a valid outcome.

## Licence notes

The deposited data and code are CC0. Cite Breunig and Jones (2011) for the
budget data, as the author asks. Vendored packages keep their own licences.
