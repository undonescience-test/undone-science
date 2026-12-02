<!--
OPEN DECISION for the user: no public_channel is named in problem.yaml for
either beneficiary ("the article's author and readers of Political
Analysis"; "research software and reproducibility community"). Options,
not mutually exclusive:
  - contact the article's author directly (their institutional page or the
    journal's editorial contact — not searched here, since finding a
    researcher's personal email is a judgement call the user should make,
    not one to make unasked);
  - comment on the Harvard Dataverse package itself
    (https://doi.org/10.7910/DVN/PIV1KX), if its platform supports public
    comments/contact;
  - notify the Trisovic et al. re-execution study's venue — this package
    appears in their failed-run log (doi:10.7910/DVN/UZLXSZ) — e.g. an issue
    on a relevant repository, if one exists publicly;
  - at minimum, this notice itself, posted somewhere public (a repository
    issue, a relevant mailing list or forum), satisfies GOVERNANCE.md's
    "at least one in any case".
Fill in the recipient and channel below, and where this was actually sent,
before linking it from verification.notices.
-->

# Notice: a working replication package for Mauerer (2019), Table 1

Undone Science (<https://github.com/undonescience/undone-science>) has
repaired the Harvard Dataverse replication package for Mauerer (2019), "The
Neglected Role and Variability of Party Intercepts in the Spatial Valence
Approach" (Political Analysis; doi:10.7910/DVN/PIV1KX), whose R script had
failed in Trisovic et al.'s (2022) large-scale re-execution study
(doi:10.1038/s41597-022-01143-6).

- Problem and solution:
  `problems/reproduce-mauerer-2019-party-intercepts/`
  (<https://github.com/undonescience/undone-science/tree/main/problems/reproduce-mauerer-2019-party-intercepts>)
- Licence: Apache-2.0 (code), CC BY 4.0 (documentation); the deposited data
  and original script keep their CC0-1.0 licence
- DOI: *(fill in once the Zenodo deposit exists)*

Table 1 reproduces exactly (largest relative difference 1.7 × 10⁻¹⁴) in a
pinned, offline R 4.4.2 environment. The original failure was silent: an API
change in the `mlogit` package (version ≥ 1.1 renamed coefficient labels)
turned a coefficient lookup into `NA` without the script reporting an error.
Every change made to the original script is documented, with its reason, in
`CHANGES.md`.

We would welcome the author's and the journal's view on whether this
confirms Table 1 as published.

Questions or corrections: open an issue on the repository, or write to
undonescience@proton.me.
