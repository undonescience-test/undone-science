# Open, tested reference implementation of Spain's national Air Quality Index (ICA)

## Background

Spain's national Air Quality Index (*Índice Nacional de Calidad del Aire*, ICA)
is defined by [Orden TEC/351/2019](https://www.boe.es/buscar/act.php?id=BOE-A-2019-4494).
Its annex was replaced by the
[Resolución de 2 de septiembre de 2020](https://www.boe.es/buscar/doc.php?id=BOE-A-2020-10426).
MITECO publishes the index as a live map. There is no open implementation of
the current methodology.

The regulation fixes these points:

- **Pollutants**: SO2, PM2.5, PM10, O3 and NO2, all in µg/m³.
- **Averaging**:
  - NO2 and SO2: the value of the last hour;
  - O3: the moving mean of the last 8 hours;
  - PM10 and PM2.5: the moving mean of the last 24 hours.
- **Station index**: the worst category of any pollutant. A station is indexed
  if at least one pollutant has a value.
- **Erroneous values**: concentrations above the maximum of the *Extremadamente
  desfavorable* band are erroneous and not used.
- **Bands** (µg/m³, integer bounds, from the annex):

| Category | SO2 | PM2.5 | PM10 | O3 | NO2 |
|---|---|---|---|---|---|
| Buena | 0–100 | 0–10 | 0–20 | 0–50 | 0–40 |
| Razonablemente buena | 101–200 | 11–20 | 21–40 | 51–100 | 41–90 |
| Regular | 201–350 | 21–25 | 41–50 | 101–130 | 91–120 |
| Desfavorable | 351–500 | 26–50 | 51–100 | 131–240 | 121–230 |
| Muy desfavorable | 501–750 | 51–75 | 101–150 | 241–380 | 231–340 |
| Extremadamente desfavorable | 751–1250 | 76–800 | 151–1200 | 381–800 | 341–1000 |

## Conventions where the regulation is silent

The regulation does not say how to treat non-integer values between bands, how
many hours a moving mean needs, or whether erroneous values are discarded
hourly or after averaging. This problem fixes those choices so that results
are comparable. Reviewers may object to them before admission. After
admission they are part of the frozen contract.

1. **Rounding.** A concentration is rounded to the nearest integer, with halves
   rounded up (10.5 → 11), and then classified.
2. **Invalid values.** A value is invalid, and treated as missing, if:
   - it is missing (`None`) or not a number;
   - it is negative;
   - after rounding, it exceeds the maximum of the *Extremadamente
     desfavorable* band (it is erroneous).

   Invalid hourly values are dropped before averaging.
3. **Windows.** For the last hour *h* of the input, the windows are:
   - NO2 and SO2: hour *h* only;
   - O3: hours *h−7…h*;
   - PM10 and PM2.5: hours *h−23…h*.

   If fewer hours are supplied, the window is what is available.
4. **Completeness.** A pollutant's value is computed only with enough valid
   hours in its window, otherwise its category is `None`:
   - NO2 and SO2: 1 valid hour;
   - O3: at least 6 of 8;
   - PM10 and PM2.5: at least 18 of 24.

   That is 75 % coverage. The mean is the mean of the valid hours.
5. **Station index.** The worst category among pollutants that have one. If
   none has one, the index is `"sin datos"`.
6. **Out of scope.** Gap filling with modelled CAMS data, and health messages.

## What a solution looks like

```
solution.yaml
ica.py
```

`ica.py`, Python 3.12, standard library only:

```python
CATEGORIES = ["Buena", "Razonablemente buena", "Regular", "Desfavorable",
              "Muy desfavorable", "Extremadamente desfavorable"]

def classify(pollutant: str, concentration) -> str | None:
    """Category of one (already averaged) concentration. pollutant is one of
    "SO2", "PM2.5", "PM10", "O3", "NO2"; raise ValueError for any other.
    Returns None for an invalid value (convention 2)."""

def compute(hours: list[dict]) -> dict:
    """hours: chronological hourly measurements, e.g. {"NO2": 35.0, "PM2.5": None};
    absent keys mean missing. Returns, for the last hour,
    {"pollutants": {"NO2": ..., "SO2": ..., "O3": ..., "PM10": ..., "PM2.5": ...},
     "index": <worst category> or "sin datos"}."""
```

The acceptance cases are in `tests/cases.json`. A good solution also documents
the conventions in its own README, and could later become a small package.

## Licence notes

There is no input data. Statements and tests are CC BY 4.0, and code
contributions are Apache-2.0.
