<!--
GOVERNANCE.md requires a public notice to each beneficiary's `public_channel`,
and at least one in any case. This problem's beneficiaries (problem.yaml) are
named only as categories — "citizen air-quality monitoring groups... in
Spain" and "data journalists and researchers" — with no public_channel field,
unlike the Mauerer/Fatke seeds, which point at the paper's author and a named
community.

OPEN DECISION for the user: no specific organisation or channel is named here.
Options:
  - name specific Spanish citizen-science / air-quality groups to notify
    (e.g. a particular association) and give their public channel;
  - treat the repository's own "[board] spain-ica-reference-implementation"
    issue, or a new announcement issue, as the one public notice GOVERNANCE.md
    requires in any case, and link it from verification.notices.
Fill in the recipient and channel below before sending.
-->

# Notice: open, tested ICA implementation now available

Undone Science (<https://github.com/undonescience/undone-science>) has an
open, tested Python implementation of Spain's national Air Quality Index
(ICA — Índice Nacional de Calidad del Aire), following Orden TEC/351/2019 as
modified by the Resolución de 2 de septiembre de 2020 (BOE-A-2020-10426).

- Problem and solution: `problems/spain-ica-reference-implementation/`
  (<https://github.com/undonescience/undone-science/tree/main/problems/spain-ica-reference-implementation>)
- Licence: Apache-2.0 (code), CC BY 4.0 (documentation)
- DOI: *(fill in once the Zenodo deposit exists)*

It computes the ICA category for a station's hourly measurements, from
measured data only (without the modelled gap-filling the official index
uses), with no third-party dependencies, so groups computing the index for historical
data, their own sensors or other stations can use a shared, tested tool
instead of re-implementing the regulation by hand — including the points it
leaves open (rounding, data completeness, erroneous values), which are
documented in the problem's README.

Questions or corrections: open an issue on the repository, or write to
undonescience@proton.me.
