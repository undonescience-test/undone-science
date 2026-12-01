#!/usr/bin/env python3
"""Download a problem's input data and check every SHA-256.

Usage:
    python tools/fetch_data.py PROBLEM_DIR --dest DIR [--mirror DIR ...]

Each dataset in problem.yaml lands at DEST/<filename>. A mirror is a directory
of files named by their SHA-256; when a mirror has the file, nothing is
downloaded (used by tests, examples and caches). A file whose hash does not
match is never used.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_yaml, sha256_file  # noqa: E402
from validate_problem import data_filename  # noqa: E402

USER_AGENT = "undone-science-fetch/1"
TIMEOUT_SECONDS = 120


class DataError(Exception):
    pass


def _download(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response, target.open("wb") as fh:
        shutil.copyfileobj(response, fh)


def fetch(problem_dir: Path, dest: Path, mirrors: list[Path] | None = None) -> list[Path]:
    doc = load_yaml(Path(problem_dir) / "problem.yaml")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    fetched = []
    for item in doc.get("data", []):
        expected = item["sha256"]
        target = dest / data_filename(item)
        if target.is_file() and sha256_file(target) == expected:
            fetched.append(target)
            continue

        source = None
        for mirror in mirrors or []:
            candidate = Path(mirror) / expected
            if candidate.is_file() and sha256_file(candidate) == expected:
                source = candidate
                break

        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "download"
            if source is not None:
                shutil.copyfile(source, staged)
            else:
                try:
                    _download(item["url"], staged)
                except OSError as exc:
                    raise DataError(f"{item['name']}: download failed from {item['url']}: {exc}") from exc
            actual = sha256_file(staged)
            if actual != expected:
                raise DataError(f"{item['name']}: SHA-256 mismatch (expected {expected}, got {actual})")
            shutil.move(str(staged), target)
        fetched.append(target)
    return fetched


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("problem_dir", type=Path)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--mirror", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    try:
        files = fetch(args.problem_dir, args.dest, args.mirror)
    except DataError as exc:
        print(f"ERROR {exc}")
        return 1
    for f in files:
        print(f"OK {f.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
