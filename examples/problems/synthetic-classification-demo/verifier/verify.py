"""Verifier for synthetic-classification-demo (benchmark).

Without hidden data ($US_HIDDEN empty) it checks the format only and returns
pass = null. With hidden data it computes accuracy against the threshold.
"""

import csv
import json
import os
from pathlib import Path

THRESHOLD = 0.90

PROBLEM = Path(os.environ.get("US_PROBLEM", "/problem"))
SUBMISSION = Path(os.environ.get("US_SUBMISSION", "/submission"))
HIDDEN = os.environ.get("US_HIDDEN", "")
OUT = Path(os.environ.get("US_OUT", "/out"))


def verdict(passed, summary, score=None):
    OUT.joinpath("verdict.json").write_text(
        json.dumps({"schema_version": 1, "pass": passed, "score": score, "summary": summary}), encoding="utf-8"
    )


def read_ids(path):
    with path.open(encoding="utf-8") as fh:
        return [row["id"] for row in csv.DictReader(fh)]


def main():
    expected_ids = read_ids(PROBLEM / "public" / "test_inputs.csv")
    path = SUBMISSION / "predictions.csv"
    if not path.is_file():
        return verdict(False, "predictions.csv not found in the submission")
    try:
        with path.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        preds = {}
        for row in rows:
            if row["id"] in preds:
                return verdict(False, f"duplicate id {row['id']!r}")
            if row["label"] not in ("0", "1"):
                return verdict(False, f"label for {row['id']!r} must be 0 or 1")
            preds[row["id"]] = row["label"]
    except (KeyError, csv.Error, UnicodeDecodeError) as exc:
        return verdict(False, f"predictions.csv must have columns id,label: {exc}")
    missing = set(expected_ids) - set(preds)
    extra = set(preds) - set(expected_ids)
    if missing or extra:
        return verdict(False, f"{len(missing)} test ids missing, {len(extra)} unknown ids")

    if not HIDDEN:
        return verdict(None, f"format OK ({len(preds)} predictions); not scored without hidden data")

    with Path(HIDDEN, "labels.csv").open(encoding="utf-8") as fh:
        labels = {row["id"]: row["label"] for row in csv.DictReader(fh)}
    accuracy = sum(preds[i] == labels[i] for i in labels) / len(labels)
    verdict(accuracy >= THRESHOLD, f"accuracy {accuracy:.3f} (threshold {THRESHOLD})", accuracy)


if __name__ == "__main__":
    main()
