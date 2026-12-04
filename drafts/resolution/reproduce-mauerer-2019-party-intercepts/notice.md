<!--
DECIDED 2026-12-04 (nothing sent yet). Send only after the problem is verified
and the 14-day challenge window has closed.
  1. Public notice (the minimum GOVERNANCE.md asks for): an issue in
     undonescience/undone-science with the text below.
  2. Also: a message to the article's author, through the Dataverse contact
     button (doi:10.7910/DVN/PIV1KX) or their institutional page. No contact
     details have been searched yet.
Fill in where it was actually sent, then link it from verification.notices.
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
