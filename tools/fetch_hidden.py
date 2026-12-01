#!/usr/bin/env python3
"""Fetch a benchmark's hidden data archive, check its SHA-256 and unpack it.

Usage:
    python tools/fetch_hidden.py PROBLEM_DIR --dest DIR --archive FILE
    python tools/fetch_hidden.py PROBLEM_DIR --dest DIR --repo OWNER/REPO   (token in HIDDEN_DATA_TOKEN)

The archive is a .tar.gz named <problem-id>.tar.gz. With --repo it is read
through the GitHub contents API from the custodian's private repository. Only
the trusted verdict workflow runs this with a token; the token is never passed
to the verifier container.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_yaml, sha256_file  # noqa: E402


class HiddenDataError(Exception):
    pass


def _download_from_repo(repo: str, name: str, token: str, target: Path) -> None:
    url = f"https://api.github.com/repos/{repo}/contents/{name}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github.raw",
            "Authorization": f"Bearer {token}",
            "User-Agent": "undone-science-hidden/1",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=120) as response, target.open("wb") as fh:
        shutil.copyfileobj(response, fh)


def unpack(archive: Path, expected_sha256: str, dest: Path) -> None:
    actual = sha256_file(archive)
    if actual != expected_sha256:
        raise HiddenDataError(f"hidden data SHA-256 mismatch (expected {expected_sha256}, got {actual})")
    dest.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(dest, filter="data")  # refuses absolute paths, '..', devices and links outside dest
    except (tarfile.TarError, OSError) as exc:
        raise HiddenDataError(f"could not unpack hidden data: {exc}") from exc


def fetch_hidden(problem_dir: Path, dest: Path, archive: Path | None = None, repo: str | None = None) -> None:
    doc = load_yaml(Path(problem_dir) / "problem.yaml")
    hidden = doc["contract"].get("hidden_data")
    if hidden is None:
        raise HiddenDataError("this problem has no hidden data")
    if archive is not None:
        unpack(archive, hidden["sha256"], dest)
        return
    token = os.environ.get("HIDDEN_DATA_TOKEN")
    if not repo or not token:
        raise HiddenDataError("need --archive, or --repo with HIDDEN_DATA_TOKEN set")
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "hidden.tar.gz"
        try:
            _download_from_repo(repo, f"{doc['id']}.tar.gz", token, staged)
        except OSError as exc:
            raise HiddenDataError(f"could not download hidden data: {exc}") from exc
        unpack(staged, hidden["sha256"], dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("problem_dir", type=Path)
    parser.add_argument("--dest", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--repo")
    args = parser.parse_args(argv)
    try:
        fetch_hidden(args.problem_dir, args.dest, args.archive, args.repo)
    except HiddenDataError as exc:
        print(f"ERROR {exc}")
        return 1
    print("OK hidden data unpacked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
