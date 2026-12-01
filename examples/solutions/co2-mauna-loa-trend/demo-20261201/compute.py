import csv
import json
import os
from pathlib import Path

data = Path(os.environ["US_DATA"]) / "co2-annmean-mlo.csv"
with data.open(encoding="utf-8") as fh:
    points = [(int(r["Year"]), float(r["Mean"])) for r in csv.DictReader(fh)]
points = [(y, m) for y, m in points if 1960 <= y <= 2020]

n = len(points)
mean_year = sum(y for y, _ in points) / n
mean_co2 = sum(m for _, m in points) / n
slope = sum((y - mean_year) * (m - mean_co2) for y, m in points) / sum((y - mean_year) ** 2 for y, _ in points)

Path(os.environ["US_RESULT"], "result.json").write_text(json.dumps({"value": slope}))
