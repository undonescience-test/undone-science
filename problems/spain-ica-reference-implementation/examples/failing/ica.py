# Trivial submission that must be rejected: everything is "Buena".
CATEGORIES = ["Buena", "Razonablemente buena", "Regular", "Desfavorable",
              "Muy desfavorable", "Extremadamente desfavorable"]


def classify(pollutant, concentration):
    return "Buena"


def compute(hours):
    return {"pollutants": {p: "Buena" for p in ("NO2", "SO2", "O3", "PM10", "PM2.5")}, "index": "Buena"}
