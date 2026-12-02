<!--
OPEN DECISION for the user: same situation as the Mauerer seed — no
public_channel is named in problem.yaml. Options, not mutually exclusive:
  - contact the article's author directly (not searched here; a judgement
    call for the user, not one to make unasked);
  - comment on the Harvard Dataverse package itself
    (https://doi.org/10.7910/DVN/8DWAZW), if its platform supports public
    comments/contact;
  - notify the Trisovic et al. re-execution study's venue (this package
    also appears in their run log, doi:10.7910/DVN/UZLXSZ);
  - at minimum, this notice itself, posted somewhere public, satisfies
    GOVERNANCE.md's "at least one in any case".
Fill in the recipient, channel and where this was actually sent before
linking it from verification.notices.
-->

# Notice: a working replication package for Fatke's power-law note of caution

Undone Science (<https://github.com/undonescience/undone-science>) has made
the Harvard Dataverse replication package for Fatke's "How to assess power
law behavior... a note of caution" (Political Analysis;
doi:10.7910/DVN/8DWAZW) run again, offline, in a pinned R 4.4.2 environment.

- Problem and solution:
  `problems/reproduce-fatke-2019-power-law-budgets/`
  (<https://github.com/undonescience/undone-science/tree/main/problems/reproduce-fatke-2019-power-law-budgets>)
- Licence: Apache-2.0 (code), CC BY 4.0 (documentation); the deposited data
  and original script keep their CC0-1.0 licence
- DOI: *(fill in once the Zenodo deposit exists)*

Table 1 reproduces identically, character for character, including the
bootstrap standard errors and p values from parallel simulations. Table 2
reproduces identically except a small (0.001–0.002), non-significant
difference in the log-normal comparison for Outlays and Domestic, which we
show does not depend on the poweRlaw package version and is most likely a
numerics difference elsewhere in the R stack. Every change made to the
script is documented, with its reason, in `CHANGES.md`.

We would welcome the author's view on the log-normal discrepancy and on
whether this confirms the published tables.

Questions or corrections: open an issue on the repository, or write to
undonescience@proton.me.
