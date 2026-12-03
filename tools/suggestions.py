#!/usr/bin/env python3
"""Problems suggested in plain words: GitHub issues labelled "suggestion".

A maintainer reads each one and labels it (CONTRIBUTING.md, "Suggestions").
Only labelled suggestions are listed, so that nothing nobody has read is shown
on the website; the rest are only counted.

Usage (with GH_TOKEN set):
    python tools/suggestions.py [--repo OWNER/NAME]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
from common import REPO_ROOT, load_params, utf8_output  # noqa: E402


def collect(root: Path, repo: str) -> dict:
    """{"listed": [{number, title, state}], "waiting": open suggestions not labelled yet}."""
    labels = load_params(root)["suggestions"]
    issues = gh.run_json(["issue", "list", "--repo", repo, "--label", labels["label"], "--state", "all",
                          "--limit", "1000", "--json", "number,title,state,labels"]) or []
    listed, waiting = [], 0
    for issue in sorted(issues, key=lambda i: i["number"], reverse=True):
        names = {label["name"] for label in issue["labels"]}
        is_open = issue["state"] == "OPEN"
        if labels["declined_label"] in names:
            state = "declined"
        elif labels["proposed_label"] in names:
            state = "proposed"
        elif labels["ready_label"] in names:
            if not is_open:
                continue
            state = "ready"
        else:
            waiting += is_open
            continue
        listed.append({"number": issue["number"], "title": issue["title"], "state": state})
    return {"listed": listed, "waiting": waiting}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo")
    args = parser.parse_args(argv)
    utf8_output()
    repo = args.repo or load_params(REPO_ROOT)["project"]["repository"]
    print(json.dumps(collect(REPO_ROOT, repo), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
