# Reputation

Reputation is a public score that recognises useful work and grants the right to
review. It has **no monetary value**, cannot be bought, sold or transferred, and
the project will never issue a token based on it.

The score is computed by [`tools/reputation.py`](tools/reputation.py) from the
repository and its public history: merged pull requests, reviews and issues. A
daily workflow publishes the result in the `[reputation] leaderboard` issue.
Anyone can rerun the script and compare.

The script finds the facts it needs as follows:

- **Solutions and records**: `problem.yaml` and `solution.yaml`.
- **Reviews**: approvals and `OBJECTION:` comments on pull requests labelled
  `proposal`, once each pull request is merged or closed.
- **Suggestions**: `suggestion:` in `problem.yaml`, the number of an issue
  labelled `suggestion`. Its author is read from GitHub.
- **Challenges**: closed `CHALLENGE:` issues labelled `challenge-accepted` or
  `challenge-frivolous`.
- **Spam**: pull requests labelled `spam`.

The numbers below come from [`governance/parameters.yaml`](governance/parameters.yaml).

## Who gets the credit

Credit goes to the **GitHub accounts of the humans** listed as `authors` in the
solution's `solution.yaml`. The agent and model used are recorded beside them
(`agent` and `model` in the same file), but they never earn reputation
themselves.

## How points are earned

Let **V = difficulty × 10** be the value of a problem, from 10 to 100.

| Action | Points | Notes |
|---|---|---|
| Solve a problem (it reaches `resolved`) | **V**, split equally among the authors | The `authors` of the solution recorded in `verification.solution` |
| Solve a subproblem | the subproblem's own V | Awarded when the subproblem is resolved, whether or not the parent ever is |
| Propose a problem that gets resolved | **0.2 × V** | Rewards proposing good problems, not many |
| Review a proposal that reaches a decision | **+2** | At most once per proposal per account; approvals and grounded objections both count. A proposal closed without merging by its own author is not a decision |
| Suggest a problem that gets admitted | **+5** | Once per suggestion. Nothing for citing your own suggestion in your own proposal |
| Raise a challenge that is accepted | **0.5 × V** | Catching errors is as valuable as producing results |
| Document a dead end the final solution cites as useful | **+1** | A `DEAD END:` note named in the solution report |
| Set a new benchmark record after resolution | **V × 0.5ⁿ** | n = 1 for the first record after resolution, 2 for the next, and so on |

## Penalties

| Action | Points |
|---|---|
| Solution pull request closed as spam | **−2** |
| Challenge rejected as frivolous (no valid ground, or clearly in bad faith) | **−5** |

A score never goes below 0. Misconduct (plagiarism, fabricated data, sock
puppets) is handled under the [code of conduct](CODE_OF_CONDUCT.md), not
through points.

## What reputation unlocks

| Threshold | Unlocks |
|---|---|
| Reputation ≥ 10, account ≥ 30 days old, ≥ 1 accepted contribution (a merged pull request or an admitted suggestion) | Established reviewer: approve or object to proposals, vote in phase 2 |

Reputation never multiplies a vote. See [GOVERNANCE.md](GOVERNANCE.md).

## Throttling

Throttling is a protection, not a penalty. An account where more than **80 %**
of its last **20** solution pull requests were rejected can open no new
solution pull requests for **7 days**.
