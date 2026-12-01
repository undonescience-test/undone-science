"""Generate the data for the synthetic-classification-demo test problem.

Deterministic: running it again produces byte-identical files, including the
hidden archive, so its SHA-256 in problem.yaml stays valid.

    python examples/generate_benchmark_demo.py

In a real benchmark the hidden labels never enter the public repository. Here
they do, because this is a test problem for the verification circuit.
"""

import csv
import gzip
import io
import random
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PID = "synthetic-classification-demo"
PROBLEM = HERE / "problems" / PID
SEED = 20261201
NOISE = 0.04


def rule(x1: float, x2: float) -> int:
    return int(x2 > x1 * x1 - 0.5)


def make(rng: random.Random, n: int):
    rows = []
    for i in range(n):
        x1, x2 = round(rng.uniform(-1.5, 1.5), 4), round(rng.uniform(-1, 2), 4)
        label = rule(x1, x2)
        if rng.random() < NOISE:
            label = 1 - label
        rows.append((f"p{i:04d}", x1, x2, label))
    return rows


def write_csv(path: Path, header, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def deterministic_targz(path: Path, name: str, content: bytes) -> None:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        info = tarfile.TarInfo(name)
        info.size, info.mtime, info.mode, info.uid, info.gid = len(content), 0, 0o644, 0, 0
        info.uname = info.gname = ""
        tar.addfile(info, io.BytesIO(content))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh, gzip.GzipFile(filename="", fileobj=fh, mode="wb", mtime=0) as gz:
        gz.write(raw.getvalue())


def main() -> None:
    rng = random.Random(SEED)
    train, test = make(rng, 400), make(rng, 200)
    write_csv(PROBLEM / "public" / "train.csv", ["id", "x1", "x2", "label"], train)
    write_csv(PROBLEM / "public" / "test_inputs.csv", ["id", "x1", "x2"], [r[:3] for r in test])

    labels = io.StringIO()
    w = csv.writer(labels, lineterminator="\n")
    w.writerow(["id", "label"])
    w.writerows((r[0], r[3]) for r in test)
    deterministic_targz(HERE / "hidden" / f"{PID}.tar.gz", "labels.csv", labels.getvalue().encode())

    write_csv(PROBLEM / "examples" / "failing" / "predictions.csv", ["id", "label"], [(r[0], 0) for r in test])
    demo = HERE / "solutions" / PID / "demo-20261201" / "predictions.csv"
    write_csv(demo, ["id", "label"], [(r[0], rule(r[1], r[2])) for r in test])


if __name__ == "__main__":
    main()
