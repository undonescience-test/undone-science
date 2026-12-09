# Reproduce Table 1 of Mauerer (2019) from its deposited replication package

**Paper.** Mauerer, I. (2019). *The Neglected Role and Variability of Party
Intercepts in the Spatial Valence Approach.* Political Analysis.

**Replication package.** [doi:10.7910/DVN/PIV1KX](https://doi.org/10.7910/DVN/PIV1KX),
CC0. It contains `Election_Data.RData`, `Election_Data_Command_File.R`, the
Figure 1 PDFs and `Table1.txt`.

## Background

In [Trisovic et al. (2022)](https://doi.org/10.1038/s41597-022-01143-6), the
authors re-executed the R code of more than 2,000 Harvard Dataverse
replication packages, and most failed. This package's script failed in R 4.0
with *could not find function 'mlogit'*. It also starts with
`setwd("...")`, a placeholder path. The author ran it in R 3.5.1 on
Windows 8.1, with the packages `mlogit` and `ggplot2`.

The deposited `Table1.txt`, copied here as `reference/Table1.txt`, holds the
original results at full precision:

- five conditional logit models, one per reference party, giving party
  intercepts and standard errors;
- sample and estimated vote shares;
- N, logLik, AIC and BIC.

## Task

Make the original analysis run today and regenerate `Table1.txt`.

- **Environment.** The verifier uses `rocker/r-ver:4.4.2`, which has R 4.4.2
  with compilers and the recommended packages, and **no network**.
- **Packages.** Ship every other package the analysis needs (for example
  `mlogit` and its dependencies) as **source tarballs** in `vendor/`, with
  their installation order in `vendor/ORDER`, one file name per line. Take
  them from the CRAN snapshot the image is pinned to,
  `https://p3m.dev/cran/__linux__/noble/2025-02-27`, or from the CRAN
  archive, and say which versions you used.
- **Minimal changes.** Change as little as possible. Fixing paths, package
  versions and API changes is fine. Changing the model, the data or the
  estimation is not.
- **Figures.** Not required. You may drop the figure code if it needs
  packages you would otherwise not need, but say so.

## What a solution looks like

```
solution.yaml
run.R          the repaired script; reads the deposited files from the working
               directory and writes Table1.txt there in the original format
vendor/        source tarballs + ORDER
CHANGES.md     every change to the original script, with its reason, and the
               package versions used
```

The verifier copies the deposited data (`Election_Data.RData`, and the
original script for reference) together with your files into one working
directory, installs `vendor/` offline, runs `Rscript run.R`, and compares the
output with `reference/Table1.txt`:

- same shape and the same missing cells;
- every number within `1e-6 + 1e-4·|original|`;
- footer values (N, logLik, AIC, BIC) within the same tolerance.

## If it cannot be reproduced

Optimiser or package changes might move estimates beyond the tolerance even
with a faithful repair. If so, document the differences:

- on the board, as `DEAD END:` notes;
- in a report: which values differ, by how much, and why.

That is a useful result in its own right. Discuss it with the maintainers
before giving up.

## Licence notes

The deposited data and code are CC0. Vendored packages keep their own
licences: include them unchanged.
