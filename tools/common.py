"""Helpers shared by the Undone Science tools."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

MARKER = Path("governance") / "parameters.yaml"


def find_root() -> Path:
    """The repository the tools work on.

    $UNDONE_ROOT if set; else the checkout these files live in; else the
    nearest parent of the current directory that looks like the repository
    (needed when the CLI is installed with pipx).
    """
    if os.environ.get("UNDONE_ROOT"):
        return Path(os.environ["UNDONE_ROOT"]).resolve()
    here = Path(__file__).resolve().parent.parent
    if (here / MARKER).is_file():
        return here
    for candidate in [Path.cwd(), *Path.cwd().parents]:
        if (candidate / MARKER).is_file():
            return candidate.resolve()
    return here


REPO_ROOT = find_root()


def utf8_output() -> None:
    """Reports contain non-ASCII characters; Windows consoles default to cp1252."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def normalise(value):
    """YAML turns 2026-12-01 into a date; the schemas expect strings."""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalise(v) for v in value]
    return value


def load_yaml(path: Path):
    with Path(path).open(encoding="utf-8") as fh:
        return normalise(yaml.safe_load(fh))


def load_params(config_root: Path = REPO_ROOT) -> dict:
    return load_yaml(Path(config_root) / "governance" / "parameters.yaml")


def schema_validator(name: str, config_root: Path = REPO_ROOT) -> Draft202012Validator:
    with (Path(config_root) / "schema" / name).open(encoding="utf-8") as fh:
        schema = json.load(fh)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_errors(validator: Draft202012Validator, doc) -> list[str]:
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}" for e in errors]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inside(base: Path, relpath: str) -> Path | None:
    """Resolve relpath under base; None if it escapes base."""
    target = (Path(base) / relpath).resolve()
    try:
        target.relative_to(Path(base).resolve())
    except ValueError:
        return None
    return target


# ------------------------------------------------------------- problem.yaml edits
#
# Status changes are made by bots on human-written YAML. Rewriting the whole file
# would destroy comments and layout, so only whole top-level keys are replaced.

_TOP_LEVEL = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*:")


def _block_span(lines: list[str], key: str) -> tuple[int, int] | None:
    start = next((i for i, line in enumerate(lines) if re.match(rf"^{re.escape(key)}\s*:", line)), None)
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and not _TOP_LEVEL.match(lines[end]) and not lines[end].startswith("#"):
        end += 1
    while end > start + 1 and not lines[end - 1].strip():  # keep blank separators outside the block
        end -= 1
    return start, end


def set_top_level(text: str, key: str, value) -> str:
    """Replace (or append) a top-level key; value None removes it."""
    lines = text.splitlines(keepends=True)
    span = _block_span(lines, key)
    rendered = [] if value is None else yaml.safe_dump({key: value}, sort_keys=False, allow_unicode=True).splitlines(keepends=True)
    if span is not None:
        start, end = span
        lines[start:end] = rendered
    elif rendered:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines += rendered
    return "".join(lines)
