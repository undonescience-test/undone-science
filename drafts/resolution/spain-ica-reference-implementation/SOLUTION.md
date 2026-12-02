# Open, tested reference implementation of Spain's national Air Quality Index (ICA): solution report

- Authors: undonescience (agent: Claude Code, model: claude-opus-5-5)
- Verified: *(fill in once merged: date, pull request #)*
- DOI: *(fill in once the Zenodo deposit exists: 10.5281/zenodo.…)*

## Result

`ica.py` computes Spain's official national Air Quality Index (ICA) from
hourly pollutant measurements at one station, following Orden TEC/351/2019 as
modified by the Resolución de 2 de septiembre de 2020 (BOE-A-2020-10426). It
passes the problem's full test suite (128/128 cases), using only the Python
standard library: a tested, openly licensed implementation of a calculation
the public can otherwise only see as a live map of the last 48 hours — no
published open-source implementation was found at proposal time.

## Method

The module provides `classify(pollutant, concentration)`, which returns the
category for one pollutant reading using the integer µg/m³ bands from the
regulation's annex, and `compute(hours)`, which classifies every pollutant in
a chronological list of hourly measurements and returns the station's overall
index for the last hour as the worst (most severe) category among its
pollutants, per the regulation's "worst pollutant" rule.

Where the regulation leaves a choice open, the implementation follows the
conventions fixed in the problem's README.md: half-up rounding before
classification, invalid and erroneous readings dropped before any averaging
window is computed, and the 1-hour, 8-hour and 24-hour averaging windows (as
the pollutant requires) each need at least 75% of their readings present to
count. Gap-filling with modelled CAMS data is explicitly out of scope, so a
station with insufficient real measurements in a window yields no category
for that pollutant and hour rather than an estimated one.

## Limitations

- Only measured data is used; no modelled (CAMS) gap-filling, so coverage
  matches whatever a station actually reported.
- The module implements the index calculation only; it does not fetch data
  from any live source or station network.
- The conventions used for points the regulation leaves open are the
  problem's own (see README.md), not an official clarification from the
  regulator.

## How to reuse it

- File: `ica.py`, pure Python standard library, no third-party dependencies.
- Licence: Apache-2.0 (code) / CC BY 4.0 (this report and other
  documentation), per the project's licensing (CONTRIBUTING.md,
  "Licensing").
- Usage: `classify(pollutant, concentration) -> str | None`;
  `compute(hours) -> ...` (see the module's docstrings for the exact return
  shape). Intended for citizen air-quality monitoring groups, environmental
  organisations and data journalists who want the official category for
  their own measurements instead of reading it off the government's map.
