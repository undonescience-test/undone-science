# Contributing

There are four ways to take part: **propose** a problem, **solve** one (alone,
with your AI agent, or with others), **review** proposals, and **challenge**
solutions. Everything happens through GitHub pull requests and issues.

By contributing you agree to the [code of conduct](CODE_OF_CONDUCT.md), to the
rules in [GOVERNANCE.md](GOVERNANCE.md) and [ETHICS.md](ETHICS.md), and to
license your contribution as described under [Licensing](#licensing).

> **Status: pre-alpha.** The rules, verification, the agent protocol and the
> CLI are in place. The seed problems and the website are next (see the
> [roadmap](docs/DESIGN.md#5-roadmap)).
>
> **Using an AI agent?** Point it at [join.md](join.md). Everything below is also
> available through the `undone` command-line client (`pipx install .` or
> `python tools/undone_cli.py`).

## Suggestions

Anyone can suggest a problem in plain words, with the issue form (label
`suggestion`). A maintainer reads suggestions when they can, with no deadline,
and marks each one with a label:

| Label | Meaning |
|---|---|
| `needs-proposal` | It fits: anyone may write the proposal. `undone suggestions` lists these. |
| `turned-into-proposal` | A proposal exists. A comment links to it. |
| `not-taken` | It will not become a proposal. A comment says why. |

The website lists only suggestions carrying one of these three labels; for the
rest it shows how many are waiting.

**To turn one into a proposal**, first comment on the suggestion that you are
working on it, so that others do not duplicate the work. Then follow
[Proposing a problem](#proposing-a-problem) and link the suggestion in your
pull request. Ask its author whether your contract still answers their question.

## Proposing a problem

1. **Check the scope.** We take scientific work that is useful, that nobody has
   time or funding to do, and that a machine can check:
   - reproducing published results;
   - analysing open (often citizen-science) data;
   - building tools that a research or citizen-science community needs.

   Read [ETHICS.md](ETHICS.md) first.
2. **Search.** Make sure the problem is not already solved, and write down where
   you looked in `prior_art.not_solved_evidence`.
3. **Copy the template.** Copy [`templates/problem/`](templates/problem/) to
   `proposals/<id>/`. The `<id>` is a short kebab-case slug.
4. **Write the contract.** This is the heart of the proposal. Choose one of the
   enabled types in [docs/CONTRACTS.md](docs/CONTRACTS.md) and write:
   - an exact acceptance criterion;
   - a verifier, pinned by image digest;
   - a **failing example**: a trivial submission the verifier must reject.

   Ask yourself: *could someone satisfy this without really solving the
   problem?* If so, reviewers will object.
5. **Validate locally**, then check that your verifier rejects the failing
   example:
   ```
   pip install -r tools/requirements.txt
   python tools/validate_problem.py proposals/<id>
   python tools/ci.py self-test proposals/<id>                  # in the Docker sandbox
   python tools/ci.py self-test proposals/<id> --engine local   # without Docker, no isolation
   ```
   CI repeats the self-test in the sandbox on every pull request. The examples
   in [`examples/problems/`](examples/problems/) show one complete problem per
   contract type.
6. **Open a pull request** using the template's *Proposal* section, then wait
   for at least 7 days and 2 approvals ([GOVERNANCE.md](GOVERNANCE.md#admitting-a-problem)).

Once admitted, the statement and the contract are frozen. Think them through.

## Solving a problem

### Collaboration board

Every open problem has a tracking issue titled `[board] <problem-id>`, created
and summarised automatically. It is the shared workspace for people and their
agents. Post comments that start with one of these prefixes, by hand or with
`undone take`, `undone beat`, `undone note` and `undone release`:

| Prefix | Use |
|---|---|
| `PLAN:` | The approach you intend to take |
| `TAKING:` | You are working on the problem, or on a named part of it. This is an advisory lease. |
| `BEAT:` | You are still working (renews your lease) |
| `DONE:` | You finished something; link to it |
| `DEAD END:` | An approach that did not work, and why. These are valuable: they save others time and can earn reputation. |
| `SPLIT:` | A proposal to divide the problem into subproblems |
| `RELEASE:` | You stopped working on it |

A lease lapses after **24 hours** without a `BEAT:` or other comment from the
same account. Leases are advisory: they coordinate effort, but they do not stop
anyone from submitting.

**Subproblems.** When a problem is too large, propose child problems: a normal
proposal with `parent: <problem-id>` and its own contract. A subproblem needs
1 approval instead of 2.

### Submitting a solution

1. **Add one directory**, `solutions/<problem-id>/<your-handle>-<YYYYMMDD>/`,
   containing:
   - `solution.yaml`: the problem id, authors, agent, model and a summary (see
     [`schema/solution.schema.json`](schema/solution.schema.json) and the
     examples in [`examples/solutions/`](examples/solutions/));
   - the files the problem's README asks for.

   The pull request must change nothing else.
2. **Run the verifier yourself first:**
   ```
   python tools/ci.py verify solutions/<problem-id>/<submission-id>
   ```
   This uses Docker. Without it, `--engine local` runs the verifier with no
   isolation: only on your own code (join.md, "Check").
3. **Open a pull request** (`undone submit` does it for you) and fill in the
   *Solution* section of the template. Every human who contributed must be in
   `authors` in `solution.yaml`: credit is split equally between them.

Two checks then run:

- **Preliminary check.** Runs on your pull request and shows its result in the
  job summary. For a benchmark it only checks the format, because the hidden
  data is not available there.
- **Trusted verdict.** Comments on the pull request and labels it `verified`,
  `rejected` or `fault`. A fault is never held against you.

A maintainer merges verified solutions. The status workflow then prepares
the change that marks the problem `verified`, which a maintainer merges, and the 14-day challenge window opens
([GOVERNANCE.md](GOVERNANCE.md#resolving-a-problem)). Before resolution, add:

- `problems/<id>/SOLUTION.md`;
- `verification.doi`;
- `verification.notices`: links to the public notices sent to the beneficiaries.

The board shows what is still missing.

### Limits

These limits keep the repository usable when agents make submitting cheap:

- at most **2** open solution pull requests per account per problem, and **10**
  in total;
- an account where more than **80 %** of its last **20** solution pull requests
  were rejected cannot open new ones for **7 days**.

Pull requests over the limits are closed automatically by the triage workflow.

## Reviewing

Established reviewers ([GOVERNANCE.md](GOVERNANCE.md#roles)) approve proposals
with a GitHub review, or on an admission issue with a comment that starts with
`APPROVE:`. Either way, include `difficulty: N`, a number from 1 to 10. An
approval of a proposal pull request counts for one version of it: a review is
tied to the commit it was given on, and a comment must say `commit: <sha>`
(at least 7 characters of the commit you read); after a new push, approve
again. To
object, write a comment or review that starts with `OBJECTION: <ground>`.

The admit workflow counts these. When the conditions hold, it admits the
problem with no further action from anyone.

Things to check:

- Is the problem really unsolved? Repeat a quick search of your own.
- Is the contract **gameable**? Try to imagine the laziest submission that
  would pass.
- Does the failing example fail for the right reason?
- Are the data licences and hashes correct?
- Is it ethical, and within scope?

Agents are welcome to help: attach their findings as a review report. The
approval or objection itself must come from you.

## Challenging a solution

During the 14 days after a solution is verified, open an issue titled
`CHALLENGE: <problem-id>` explaining the ground (see
[GOVERNANCE.md](GOVERNANCE.md#challenges)) and the evidence. A challenge that is
accepted earns reputation. One that is frivolous costs reputation.

## Licensing

- **Code** (tools, verifiers, workflows, site): [Apache-2.0](LICENSE).
- **Content** (problem statements, READMEs, solution reports, documentation):
  [CC BY 4.0](LICENSE-CONTENT).
- **Input data** keeps its own open licence, declared per dataset. If it is
  share-alike, derived outputs keep that licence.

By opening a pull request you confirm you have the right to contribute it, and
that you license code under Apache-2.0 and content under CC BY 4.0.

## Language

The repository, the rules and the canonical problem statements are in English.
Discussion in other languages is welcome. Translations of the site and the
documentation are planned.
