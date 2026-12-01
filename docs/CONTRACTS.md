# Verification contracts

In mathematics a proof checker can decide whether a problem is solved. Outside
mathematics there is no such checker, so every Undone Science problem carries a
**verification contract**: written before any work starts, it says exactly how
a solution will be judged. Once the problem is admitted, the contract is frozen.

> Status: version 1. Implemented by `tools/` and the workflows in
> `.github/workflows/`. The test problems in [`examples/`](../examples/), one per
> MVP contract type, run through the whole circuit on every push.

## Contract types

### Enabled in the MVP

| Type | Use it when | Required fields | Passes when |
|---|---|---|---|
| `reproducible-computation` | A result (a number, a table, a figure's data) can be recomputed from open data | `tolerance` (absolute and/or relative) | The verifier recomputes or checks the result, and it matches within the tolerance |
| `benchmark` | Success is a score on held-out data | `metric` (name, direction, threshold), `hidden_data` (sha256, custodian) | The submission's score on the hidden data reaches the threshold |
| `artifact-tests` | The deliverable is software or a dataset with a precise specification | `tests` | The artifact passes the acceptance tests shipped with the problem |

Every contract also has `acceptance` (the criterion in words), `verifier` and
`failing_example`.

### Planned

These types are recognised by the schema, but the validator rejects them until
governance enables them.

| Type | Idea |
|---|---|
| `replication` | Computation too heavy for CI. Verified when **2** participants unconnected to the submitter, and to each other's work on it, rerun it and obtain the same output hashes, or results within the declared tolerance. |
| `prediction` | A forecast checked against data that does not exist yet when it is submitted. Resolved on a fixed date. |
| `structured-review` | A panel of humans scores the work against a rubric published before work starts. |

## Rules for every contract

1. **Frozen.** The statement and the contract cannot change after admission.
   The only exception is an accepted challenge showing the contract is defective
   ([GOVERNANCE.md](../GOVERNANCE.md#challenges)).
2. **A failing example is mandatory.** The proposal includes a trivial submission
   the verifier must reject. A verifier that cannot say no is useless.
3. **Pinned environment.** The verifier image is pinned by digest, and every
   input dataset by SHA-256.
4. **MVP: fits in CI.** Verification must finish on a standard GitHub-hosted
   runner (public repositories: about 4 vCPU and 16 GB RAM; private ones: 2 vCPU and 7 GB; 14 GB disk) within the declared timeout,
   which is at most 6 hours.
5. **No network.** The verifier runs offline. Data is downloaded and its hash
   checked before the verifier starts.

## Verifier interface (v1)

The verifier runs in a container built from `contract.verifier.image`, with
these directories:

| Mount | Environment variable | Access | Content |
|---|---|---|---|
| `/problem` | `US_PROBLEM` | read-only | The problem directory |
| `/verifier` | `US_VERIFIER` | read-only | `contract.verifier.path` |
| `/submission` | `US_SUBMISSION` | read-only | The submission directory |
| `/data` | `US_DATA` | read-only | Input data, downloaded and hash-checked beforehand; each file is named by its `filename`, or else by the last segment of its URL |
| `/hidden` | `US_HIDDEN` | read-only | Benchmark hidden data, trusted verdict only. The variable is empty when the data is absent. |
| `/out` | `US_OUT` | read-write | Where the verdict is written |

**Verifiers must read the directories from the environment variables**, not
from hard-coded paths, so that the same verifier also runs locally.

The sandbox:

- has no network;
- has a read-only root filesystem, plus a writable and executable `/tmp` (compiled packages installed at run time load from there);
- runs as an unprivileged user (65534) with no capabilities;
- is limited to the memory, CPU and process counts set in
  `governance/parameters.yaml`;
- is stopped at `contract.verifier.timeout_minutes`.

The verifier writes `$US_OUT/verdict.json`, following
[`schema/verdict.schema.json`](../schema/verdict.schema.json):

```json
{
  "schema_version": 1,
  "pass": true,
  "score": 0.83,
  "summary": "macro_f1 = 0.83 >= 0.80",
  "details": {}
}
```

`pass` is one of three values:

- `true`: accept;
- `false`: reject;
- `null`: *not scored*. Only a benchmark checked without its hidden data may
  return this; the verifier then checks the format alone. With hidden data,
  `null` is a fault.

The summary is public and capped at 1,000 characters, so a verifier must never
put hidden data in it.

The verifier's exit code:

- **0**: a verdict was written, whether pass or fail.
- **Anything else**, or no verdict written, or an invalid one: a **FAULT**. A
  fault means the verifier or the infrastructure broke, and it is never counted
  against the submitter.

Outcomes reported by `tools/run_verifier.py`:

| Outcome | Exit code |
|---|---|
| `PASS` | 0 |
| `FAIL` | 1 |
| `FAULT` | 2 |
| `NOT_SCORED` | 3 |

See [`templates/problem/verifier/verify.py`](../templates/problem/verifier/verify.py)
for a minimal verifier, and [`examples/problems/`](../examples/problems/) for
one complete verifier per contract type.

### The failing example is tested

When a pull request adds or changes a proposal or a problem, CI runs its
verifier on `failing_example` inside the sandbox, and requires `FAIL`. A
benchmark without its hidden data can only be format-checked there, so a
maintainer repeats the self-test with the hidden data before admission:

```
python tools/ci.py self-test proposals/<id> --hidden-archive <id>.tar.gz
```

## Submission format

A solution pull request adds exactly one directory and changes nothing else:

```
solutions/<problem-id>/<submission-id>/
  solution.yaml      schema/solution.schema.json: problem, authors, agent, model, summary, created
  ...                the files the problem's README asks for
```

- The `<submission-id>` is `<first-author-handle>-<YYYYMMDD>`, with `-2`, `-3`
  and so on for further submissions by the same author on the same day.
- Symbolic links are rejected.
- File-count and size limits are set in `governance/parameters.yaml`. The
  current limits are 500 files, 20 MB per file and 50 MB in total.
- The problem must be `open` or `verified`. A `resolved` benchmark also accepts
  new records.

## Two workflows

Verification follows the same trust split used by
[Left to Solve](https://lefttosolve.com/):

1. **Untrusted check** (`check-solution.yml`, on `pull_request`). It runs on
   every solution pull request, with no secrets and a read-only token. It runs
   the verifier and shows the result in the job summary. For a benchmark, it
   checks the format only.
2. **Trusted verdict** (`verdict.yml`, on `pull_request_target`).
   - The workflow, the tools and the problem's verifier all come from the base
     branch. Nothing from the pull request is executed on the runner.
   - Only the files of the submission directory are checked out, as data.
   - The workflow runs the verifier in the sandbox. For benchmarks, it mounts
     the hidden data at `/hidden`.
   - It comments the verdict and labels the pull request `verified`,
     `rejected` or `fault`.

A maintainer merges a `verified` pull request. The status workflow then
prepares, on the `status-updates` branch, the change that sets the problem's
`status: verified` and its `verification` block (a maintainer merges it) (solution, pull
request, date). The 14-day challenge window starts at that date. On a
resolved benchmark, the workflow instead appends the solution to `records`.

### Running the circuit locally

```
python tools/validate_solution.py solutions/<problem-id>/<submission-id>
python tools/ci.py verify solutions/<problem-id>/<submission-id>          # needs Docker
python tools/ci.py verify solutions/<problem-id>/<submission-id> --engine local
```

`--engine local` runs the verifier directly on your machine, **without any
isolation**. Use it only for your own code, never for someone else's
submission.

## Hidden data for benchmarks

- The proposer gives the hidden data to the custodian (the maintainers by
  default) as a `.tar.gz` archive. Its SHA-256 is published in `problem.yaml`
  from the first day.
- The custodian stores it as `<problem-id>.tar.gz` in a private repository.
  The trusted workflow reads it through the GitHub API, using:
  - the repository variable `HIDDEN_DATA_REPO` (`owner/name`);
  - the secret `HIDDEN_DATA_TOKEN`, a read-only token for that repository.
- The workflow checks the hash and unpacks the archive safely. The token never
  reaches the verifier container.
- In the MVP, submissions are **predictions** on public test inputs whose labels
  are hidden. Running submitted code on hidden inputs may come later.
- When the problem is closed, the hidden archive is **published**. Anyone can
  then check its hash and re-score every submission.

## Solution report

Before a problem can move to `resolved`, its authors add
`problems/<id>/SOLUTION.md`:

```markdown
# <title>: solution report

- Authors: …  (agents and models used: …)
- Verified: <date>, pull request #…
- DOI: 10.5281/zenodo.…

## Result
One paragraph that a beneficiary can understand.

## Method
How it was done, including the dead ends that helped.

## Limitations
What the result does not show.

## How to reuse it
Files, formats, licence.
```
