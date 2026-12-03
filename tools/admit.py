#!/usr/bin/env python3
"""Execute admissions whose conditions are met (GOVERNANCE.md, "Admitting a problem").

Usage (admit workflow, with the project's GitHub App token in GH_TOKEN):
    python tools/admit.py run [--repo R] [--dry-run]

Candidates:
  - open pull requests labelled 'proposal' that add exactly one proposals/<id>/;
  - open issues labelled 'admission' titled "Admission: <id>" for proposals
    already on main (the seed problems).

A candidate is admitted when:
  - it has been open for at least admission.min_open_days;
  - no objection is open: no comment or review starts with "OBJECTION:", unless
    a maintainer has ruled on all of them and added the 'objections-resolved'
    label;
  - approvals suffice: a review that approves, or a comment starting with
    "APPROVE:". Approvals by the proposer do not count, except for the seed
    exception. In phase 0 one maintainer approval suffices; otherwise
    min_approvals established reviewers are needed (1 for a subproblem);
  - at least one approval suggests a difficulty ("difficulty: N"). The
    admitted difficulty is the median of the suggestions.

Founder exception (GOVERNANCE.md, "Founder proposals while there are no
reviewers"): a maintainer's own proposal pull request that cannot be approved
the normal way may be admitted on their own approval, under stricter
conditions, until there are enough established reviewers.

An "APPROVE:" from anyone who is neither a maintainer nor an established
reviewer is ignored altogether.

Admission: the proposal pull request, if any, is merged; then a pull request
moves proposals/<id>/ to problems/<id>/ with status open and the difficulty,
and auto-merges once its checks pass. People decide (approvals, objections,
rulings); this script only carries out the outcome.
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
import re
import statistics
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402
import validate_problem  # noqa: E402
from common import REPO_ROOT, load_params, load_yaml, set_top_level, utf8_output  # noqa: E402

import yaml  # noqa: E402

DIFFICULTY = re.compile(r"difficulty\s*[:=]\s*(\d{1,2})\b", re.IGNORECASE)
COMMIT = re.compile(r"commit\s*[:=]\s*([0-9a-f]{7,40})\b", re.IGNORECASE)
NO_DIFFICULTY_MARK = "<!-- admit:no-difficulty -->"
PROBE = re.compile(r"^PROBE:[ \t]*\S", re.MULTILINE)
UNREVIEWED_KEY = "admitted_without_review"   # set in problem.yaml under the founder exception


@dataclass
class Entry:
    author: str
    body: str
    approved_review: bool = False
    commit: str | None = None      # the commit a review was given on (reviews only)

    def approves_commit(self, head: str) -> bool:
        """An approval of a pull request counts for the commit it names: a review is bound to the
        commit it was given on, a comment must say 'commit: <sha>' (7 or more hex digits)."""
        if self.commit:
            return self.commit == head
        m = COMMIT.search(self.body)
        return bool(m) and head.lower().startswith(m.group(1).lower())

    @property
    def is_objection(self) -> bool:
        return self.body.lstrip().startswith("OBJECTION:")

    @property
    def is_approval(self) -> bool:
        return self.approved_review or self.body.lstrip().startswith("APPROVE:")


@dataclass
class Candidate:
    kind: str                      # "pr" or "issue"
    number: int
    pid: str
    proposer: str
    opened: dt.datetime
    labels: set[str] = field(default_factory=set)
    entries: list[Entry] = field(default_factory=list)
    parent: str | None = None
    author: str | None = None      # who opened the pull request
    head: str | None = None        # the commit of the pull request that was read and is judged
    stray: list[str] = field(default_factory=list)  # changed paths outside proposals/<id>/


@dataclass
class Decision:
    admit: bool
    reasons: list[str]
    difficulty: int | None = None
    approvers: list[str] = field(default_factory=list)
    founder: bool = False          # decided under the founder exception


@dataclass
class FounderContext:
    """What the founder exception depends on beyond the proposal itself."""
    established: int               # established reviewers who are not maintainers
    unresolved: int                # problems admitted under the exception and not yet resolved or closed


def founder_candidate(c: Candidate, params: dict, maintainers: set[str]) -> bool:
    """Whether the founder exception could apply to this candidate at all."""
    exc = params["admission"].get("founder_exception") or {}
    return bool(exc.get("enabled")
                and params["governance"]["phase"] == 0
                and c.kind == "pr"
                and c.pid not in params["admission"].get("seed_exception_ids", [])
                and c.proposer.lower() in {m.lower() for m in maintainers})


def decide(c: Candidate, params: dict, now: dt.datetime, maintainers: set[str], is_reviewer,
           founder: FounderContext | None = None) -> Decision:
    """Pure decision. is_reviewer(handle) -> bool says whether a handle is an established reviewer.
    Without a FounderContext the founder exception is not available."""
    adm, labels = params["admission"], params["project"]["labels"]
    reasons: list[str] = []

    if c.stray:
        reasons.append("the pull request also changes files outside proposals/" + c.pid + "/: "
                       + ", ".join(c.stray[:5]) + (" ..." if len(c.stray) > 5 else ""))
    if c.kind == "pr" and (c.author or "").lower() != c.proposer.lower():
        reasons.append(f"the pull request is by {c.author}, but problem.yaml names {c.proposer} as proposer")

    seed = c.pid in adm.get("seed_exception_ids", [])
    maintainers_l = {m.lower() for m in maintainers}
    eligible = []
    stale = 0
    for e in c.entries:
        if not e.is_approval:
            continue
        if c.kind == "pr" and not e.approves_commit(c.head or ""):
            stale += 1
            continue
        own = e.author.lower() == c.proposer.lower()
        if own and not (seed and e.author.lower() in maintainers_l):
            continue
        eligible.append(e)
    # Anyone can write "APPROVE:". Only a maintainer or an established reviewer is an approver,
    # and only their suggestions set the difficulty (GOVERNANCE.md, "Roles").
    reviewers = {a for a in {e.author for e in eligible} if is_reviewer(a)}
    eligible = [e for e in eligible if e.author in reviewers or e.author.lower() in maintainers_l]
    approvers = sorted({e.author for e in eligible}, key=str.lower)

    phase = params["governance"]["phase"]
    needed = adm["subproblem_min_approvals"] if c.parent else adm["min_approvals"]
    reviewer_approvals = [a for a in approvers if a in reviewers]
    by_maintainer = any(a.lower() in maintainers_l for a in approvers)
    approved = (phase == 0 and by_maintainer) or len(reviewer_approvals) >= needed

    # The normal route comes first; the exception is only a fallback.
    exception = (not approved and founder is not None and founder_candidate(c, params, maintainers)
                 and founder.established < adm["min_approvals"])
    exc = adm.get("founder_exception") or {}
    if exception:
        own = [e for e in c.entries if e.is_approval and e.author.lower() in maintainers_l
               and e.approves_commit(c.head or "")]
        eligible += [e for e in own if e not in eligible]
        approvers = sorted({e.author for e in eligible}, key=str.lower)
        if not own:
            reasons.append("founder exception: no maintainer approval")
        elif not any(PROBE.search(e.body) for e in own):
            reasons.append("founder exception: the maintainer's approval has no 'PROBE:' line")
        if founder.unresolved >= exc["max_unresolved"]:
            reasons.append(f"founder exception: {founder.unresolved} of {exc['max_unresolved']} "
                           "unreviewed problems are still unresolved")
    elif not approved:
        reasons.append(f"approvals: {len(reviewer_approvals)} from established reviewers, {needed} needed"
                       + (" (or one maintainer approval in phase 0)" if phase == 0 else ""))

    min_days = exc["min_open_days"] if exception else adm["min_open_days"]
    open_for = now - c.opened
    if open_for < dt.timedelta(days=min_days):
        reasons.append(f"open {open_for.days} of {min_days} days")

    objections = [e for e in c.entries if e.is_objection]
    if objections and exception:
        # Nobody rules on objections to their own proposal.
        reasons.append(f"{len(objections)} objection(s): under the founder exception only their author can withdraw them")
    elif objections and labels["objections_resolved"] not in c.labels:
        reasons.append(f"{len(objections)} objection(s) without a maintainer ruling (label '{labels['objections_resolved']}')")

    if stale:
        reasons.append(f"{stale} approval(s) do not name the current commit {(c.head or '')[:7]} of the pull request "
                       "(add 'commit: <sha>' to an APPROVE comment, or review again)")

    lo, hi = params["contracts"]["difficulty_min"], params["contracts"]["difficulty_max"]
    suggested = [int(m.group(1)) for e in eligible for m in [DIFFICULTY.search(e.body)] if m and lo <= int(m.group(1)) <= hi]
    difficulty = math.floor(statistics.median(suggested) + 0.5) if suggested else None
    if difficulty is None:
        reasons.append("no approval suggests a difficulty ('difficulty: N')")

    return Decision(not reasons, reasons, difficulty, approvers, exception)


def admitted_text(text: str, difficulty: int, founder: bool = False) -> str:
    text = set_top_level(text, "status", "open")
    text = set_top_level(text, "difficulty", difficulty)
    return set_top_level(text, UNREVIEWED_KEY, True) if founder else text


def count_unreviewed(root: Path) -> int:
    docs = (load_yaml(p) for p in (root / "problems").glob("*/problem.yaml"))
    return sum(1 for d in docs if d.get(UNREVIEWED_KEY) and d["status"] not in ("resolved", "closed"))


# ----------------------------------------------------------------- GitHub side

def _time(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def _login(obj) -> str:
    return ((obj or {}).get("author") or {}).get("login") or "ghost"


def maintainers(repo: str) -> set[str]:
    found = {repo.split("/")[0]}
    try:
        for c in gh.run_json(["api", f"repos/{repo}/collaborators", "--paginate"]) or []:
            if (c.get("permissions") or {}).get("admin"):
                found.add(c["login"])
    except gh.GhError:
        pass  # the owner of a personal repository is always a maintainer
    return found


def issue_candidates(repo: str, root: Path, params: dict) -> list[Candidate]:
    label = params["project"]["labels"]["admission"]
    out = []
    for issue in gh.run_json(["issue", "list", "--repo", repo, "--label", label, "--state", "open", "--limit", "200",
                              "--json", "number,title,createdAt,labels"]) or []:
        m = re.match(r"^Admission:\s*(\S+)", issue["title"])
        if not m:
            continue
        # After admission the proposal has moved to problems/; the issue is still
        # a candidate so that run() can close it.
        path = next((p for p in (root / "proposals" / m.group(1) / "problem.yaml",
                                 root / "problems" / m.group(1) / "problem.yaml") if p.is_file()), None)
        if path is None:
            continue
        doc = load_yaml(path)
        data = gh.run_json(["issue", "view", str(issue["number"]), "--repo", repo, "--json", "comments"]) or {}
        out.append(Candidate(
            "issue", issue["number"], m.group(1), doc["proposer"], _time(issue["createdAt"]),
            {lab["name"] for lab in issue.get("labels", [])},
            [Entry(_login(c), c.get("body") or "") for c in data.get("comments", [])], doc.get("parent")))
    return out


def pr_candidates(repo: str, params: dict) -> list[Candidate]:
    label = params["project"]["labels"]["proposal"]
    out = []
    for pr in gh.run_json(["pr", "list", "--repo", repo, "--label", label, "--state", "open", "--limit", "200",
                           "--json", "number,createdAt,labels,headRefOid,author"]) or []:
        # The whole list of changed files, not the first 100 that `pr list --json files` returns.
        files: list[str] = []
        for page in gh.run_json(["api", "--paginate", "--slurp", f"repos/{repo}/pulls/{pr['number']}/files"]) or []:
            for f in page:
                files += [f["filename"]] + ([f["previous_filename"]] if f.get("previous_filename") else [])
        pids = {Path(f).parts[1] for f in files if f.startswith("proposals/") and len(Path(f).parts) > 2}
        if len(pids) != 1:
            continue
        pid = pids.pop()
        stray = sorted(f for f in set(files) if not f.startswith(f"proposals/{pid}/"))
        raw = gh.run(["api", f"repos/{repo}/contents/proposals/{pid}/problem.yaml?ref={pr['headRefOid']}",
                      "-H", "Accept: application/vnd.github.raw"])
        doc = yaml.safe_load(raw)
        data = gh.run_json(["pr", "view", str(pr["number"]), "--repo", repo, "--json", "reviews,comments"]) or {}
        entries = [Entry(_login(r), r.get("body") or "", r.get("state") == "APPROVED", (r.get("commit") or {}).get("oid"))
                   for r in data.get("reviews", [])]
        entries += [Entry(_login(c), c.get("body") or "") for c in data.get("comments", [])]
        out.append(Candidate("pr", pr["number"], pid, doc["proposer"], _time(pr["createdAt"]),
                             {lab["name"] for lab in pr.get("labels", [])}, entries, doc.get("parent"),
                             _login(pr), pr["headRefOid"], stray))
    return out


def reviewer_checker(repo: str, root: Path, params: dict):
    cache: dict[str, bool] = {}
    totals: dict | None = None

    def check(handle: str) -> bool:
        nonlocal totals
        if handle not in cache:
            import reputation
            if totals is None:
                totals = reputation.compute(root, reputation.collect(repo, root, params), params).totals()
            checks = reputation.reviewer_status(handle, repo, totals, params, dt.date.today())
            cache[handle] = all(ok for ok, _ in checks)
        return cache[handle]
    return check


def count_established(repo: str, root: Path, params: dict, exclude: set[str], is_reviewer) -> int:
    """Established reviewers other than the maintainers. Only accounts with enough
    reputation can qualify, so only those are checked."""
    import reputation
    totals = reputation.compute(root, reputation.collect(repo, root, params), params).totals()
    skip = {h.lower() for h in exclude}
    return sum(1 for handle, points in totals.items()
               if points >= params["reviewer"]["min_reputation"] and handle not in skip and is_reviewer(handle))


def git(*args: str, root: Path) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def open_admission_pr(repo: str, root: Path, c: Candidate, d: Decision) -> str:
    branch = f"admit/{c.pid}"
    git("fetch", "origin", "main", root=root)
    git("switch", "-C", branch, "origin/main", root=root)
    git("mv", f"proposals/{c.pid}", f"problems/{c.pid}", root=root)
    path = root / "problems" / c.pid / "problem.yaml"
    path.write_text(admitted_text(path.read_text(encoding="utf-8"), d.difficulty, d.founder), encoding="utf-8")
    report = validate_problem.run(root, [root / "problems" / c.pid])
    if not report.ok:
        raise RuntimeError("admitted problem does not validate: " + "; ".join(m for _, m in report.errors))
    git("add", "-A", "proposals", "problems", root=root)
    git("commit", "-m", f"Admit {c.pid} (difficulty {d.difficulty})", root=root)
    git("push", "--force", "origin", branch, root=root)
    source = f"#{c.number}"
    body = (f"Admits `{c.pid}`: conditions met in {source} (approved by {', '.join('@' + a for a in d.approvers)}; "
            f"difficulty {d.difficulty}, median of the suggestions; no open objection).\n\n"
            + ("**Admitted without independent review**, under the founder exception (GOVERNANCE.md).\n\n"
               if d.founder else "") +
            "Opened by the admit workflow (tools/admit.py); merges automatically when the checks pass.")
    url = gh.run(["pr", "create", "--repo", repo, "--base", "main", "--head", branch,
                  "--title", f"Admit {c.pid}", "--body", body]).strip()
    gh.run(["pr", "merge", url, "--repo", repo, "--auto", "--merge"])
    return url


FAILED = "admission failed:"


def run(repo: str, root: Path, dry_run: bool) -> list[str]:
    params = load_params(root)
    now = dt.datetime.now(dt.timezone.utc)
    report = []
    mtn = maintainers(repo)
    is_reviewer = reviewer_checker(repo, root, params)
    candidates = pr_candidates(repo, params) + issue_candidates(repo, root, params)

    # Seed issues whose problem is already on main: admission is complete.
    for c in [c for c in candidates if c.kind == "issue" and (root / "problems" / c.pid).is_dir()]:
        report.append(f"{c.pid}: admitted, closing #{c.number}")
        if not dry_run:
            gh.run(["issue", "close", str(c.number), "--repo", repo, "--comment",
                    f"Admitted: `problems/{c.pid}/` is on main. Its collaboration board is opened by the board workflow."])
        candidates.remove(c)

    # Read before the loop: opening an admission pull request switches the working tree.
    context = None
    if any(founder_candidate(c, params, mtn) for c in candidates):
        context = FounderContext(count_established(repo, root, params, mtn, is_reviewer), count_unreviewed(root))

    for c in candidates:
        try:
            if gh.run_json(["pr", "list", "--repo", repo, "--head", f"admit/{c.pid}", "--state", "open", "--json", "number"]):
                report.append(f"{c.pid}: admission pull request already open")
                continue
            d = decide(c, params, now, mtn, is_reviewer, context)
            if d.admit and d.founder:
                context.unresolved += 1
            if not d.admit:
                report.append(f"{c.pid} (#{c.number}): not yet: " + "; ".join(d.reasons))
                if (not dry_run and any("difficulty" in r for r in d.reasons) and len(d.reasons) == 1
                        and not any(NO_DIFFICULTY_MARK in e.body for e in c.entries)):
                    gh.run(["issue", "comment", str(c.number), "--repo", repo, "--body",
                            f"{NO_DIFFICULTY_MARK}All admission conditions are met except one: no approval suggests a "
                            "difficulty. An approving reviewer, please add a comment with `difficulty: N` (1-10)."])
                continue
            report.append(f"{c.pid} (#{c.number}): admissible, difficulty {d.difficulty}, approved by {', '.join(d.approvers)}"
                          + (" (founder exception)" if d.founder else ""))
            if dry_run:
                continue
            if c.kind == "pr":
                # Pinned to the commit that was read and approved: refused if the pull request changed since.
                gh.run(["pr", "merge", str(c.number), "--repo", repo, "--merge", "--match-head-commit", c.head])
            url = open_admission_pr(repo, root, c, d)
            gh.run(["issue", "comment", str(c.number), "--repo", repo, "--body",
                    f"Admission conditions met (approved by {', '.join('@' + a for a in d.approvers)}; difficulty "
                    f"{d.difficulty}). Admission pull request: {url}"])
            report.append(f"{c.pid}: admission pull request {url}")
        except Exception as exc:  # one candidate must not keep the others waiting
            report.append(f"{c.pid} (#{c.number}): {FAILED} {exc}")
            if not dry_run:
                # Half-made changes must not reach the next candidate's commit.
                git("restore", "--source=HEAD", "--staged", "--worktree", "proposals", "problems", root=root)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--repo")
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    utf8_output()
    repo = args.repo or load_params(REPO_ROOT)["project"]["repository"]
    report = run(repo, REPO_ROOT, args.dry_run)
    for line in report:
        print(line)
    return 1 if any(FAILED in line for line in report) else 0


if __name__ == "__main__":
    sys.exit(main())
