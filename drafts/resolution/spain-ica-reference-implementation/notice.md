<!--
DECIDED 2026-12-04 (nothing sent yet). Send only after the problem is verified
and the 14-day challenge window has closed.
  1. Public notice (the minimum GOVERNANCE.md asks for): an issue in
     undonescience/undone-science with the text below.
  2. Also: an email to Ibercivis, adapted from the draft in drafts/captacion/
     to this notice.
Fill in where it was actually sent, then link it from verification.notices.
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
