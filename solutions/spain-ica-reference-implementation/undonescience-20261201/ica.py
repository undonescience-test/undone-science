"""Reference implementation of the Spanish national air quality index (ICA).

Orden TEC/351/2019 as modified by the Resolución de 2 de septiembre de 2020
(BOE-A-2020-10426), plus the conventions fixed in the Undone Science problem
statement where the regulation is silent. Measured data only (no CAMS gap filling).
"""

import math

CATEGORIES = [
    "Buena",
    "Razonablemente buena",
    "Regular",
    "Desfavorable",
    "Muy desfavorable",
    "Extremadamente desfavorable",
]

# Upper bound (inclusive, integer µg/m3) of each category, per pollutant.
UPPER = {
    "SO2": [100, 200, 350, 500, 750, 1250],
    "PM2.5": [10, 20, 25, 50, 75, 800],
    "PM10": [20, 40, 50, 100, 150, 1200],
    "O3": [50, 100, 130, 240, 380, 800],
    "NO2": [40, 90, 120, 230, 340, 1000],
}
WINDOW = {"SO2": 1, "NO2": 1, "O3": 8, "PM10": 24, "PM2.5": 24}
MIN_VALID = {"SO2": 1, "NO2": 1, "O3": 6, "PM10": 18, "PM2.5": 18}
POLLUTANTS = ["NO2", "SO2", "O3", "PM10", "PM2.5"]


def round_half_up(x: float) -> int:
    return math.floor(x + 0.5)


def _valid(pollutant, value):
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if math.isnan(value) or math.isinf(value) or value < 0:
        return False
    return round_half_up(value) <= UPPER[pollutant][-1]


def classify(pollutant, concentration):
    if pollutant not in UPPER:
        raise ValueError(f"unknown pollutant {pollutant!r}")
    if not _valid(pollutant, concentration):
        return None
    c = round_half_up(concentration)
    for name, upper in zip(CATEGORIES, UPPER[pollutant]):
        if c <= upper:
            return name
    return None


def compute(hours):
    result = {}
    for p in POLLUTANTS:
        window = hours[-WINDOW[p]:]
        values = [h.get(p) for h in window]
        valid = [v for v in values if _valid(p, v)]
        if len(valid) < MIN_VALID[p]:
            result[p] = None
            continue
        result[p] = classify(p, sum(valid) / len(valid))
    present = [c for c in result.values() if c is not None]
    index = max(present, key=CATEGORIES.index) if present else "sin datos"
    return {"pollutants": result, "index": index}
