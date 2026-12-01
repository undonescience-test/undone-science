"""Thin wrapper around the GitHub CLI (gh). Tests replace `runner`."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Callable

# runner(args) -> stdout. Swappable in tests.
runner: Callable[[list[str]], str] | None = None


class GhError(Exception):
    pass


def available() -> bool:
    return runner is not None or shutil.which("gh") is not None


def run(args: list[str]) -> str:
    if runner is not None:
        return runner(args)
    if shutil.which("gh") is None:
        raise GhError("the GitHub CLI (gh) is not installed: https://cli.github.com/")
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise GhError(f"gh {' '.join(args[:3])}… failed: {proc.stderr.strip()[:500]}")
    return proc.stdout


def run_json(args: list[str]):
    out = run(args)
    return json.loads(out) if out.strip() else None
