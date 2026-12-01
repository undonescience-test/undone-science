# Public launch checklist

These are the steps that turn the private repository into the public project.
Run them in order, as the `undonescience` account. Several GitHub features
used here (rulesets, private vulnerability reporting) are only available on
public repositories for free accounts, which is why they wait until now.

`R=undonescience/undone-science`, and `gh` is the GitHub CLI logged in as the
project account.

## Before going public

1. **Conduct address.** Done: `undonescience@proton.me`, in
   [GOVERNANCE.md](../GOVERNANCE.md#contact) and
   [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md).
2. **Domain (optional).** Confirm and register it.
3. **CI.** Check it is green on `main`: `gh run list --repo $R --limit 5`.

## Going public

4. **Make the repository public.**
   ```
   gh repo edit $R --visibility public --accept-visibility-change-consequences
   ```
5. **Protect `main`.** Apply the ruleset kept in
   [governance/main-ruleset.json](../governance/main-ruleset.json):
   ```
   gh api -X POST repos/$R/rulesets --input governance/main-ruleset.json
   ```
   - **What it enforces**: pull requests are required, the `validate` and `e2e`
     checks must pass, and force pushes and deletion are blocked.
   - **Who may bypass it**: repository admins only, because in phase 0 the
     single maintainer cannot approve their own pull requests.
   - **Status changes**: no bot bypasses the protection. The `status` workflow
     pushes its changes to the `status-updates` branch, opens a
     `[status] pending updates` issue, and a maintainer merges them through a
     pull request. A bypass for the GitHub Actions app is only possible on
     organisation-owned repositories, and a deploy-key bypass would also cover
     the maintainers' own keys.
   - **Phase 1**: raise `required_approving_review_count` to 1 and remove the
     admin bypass.
6. **Turn on private vulnerability reporting.** [SECURITY.md](../SECURITY.md)
   depends on it.
   ```
   gh api -X PUT repos/$R/private-vulnerability-reporting
   ```
7. **Open the seed comment windows.** On each `Admission: <id>` issue (#1–#4),
   comment that the 7-day window opens today and closes on today + 7 days
   ([GOVERNANCE.md, "Seed problems"](../GOVERNANCE.md#seed-problems-a-one-time-exception)).

## Automation

7a. **Set up the project's GitHub App**, so that admissions, verified
    solutions and status changes merge without manual clicks. The steps are
    in [AUTOMATION.md](AUTOMATION.md).

## After the window

8. **Admit the seeds.** The founding maintainer comments
   `APPROVE: … difficulty: N` on each seed's admission issue. Once the window
   has closed and no objection is open, the admit workflow:
   - opens the admission pull request;
   - merges it;
   - closes the issue.

   The board workflow then creates the `[board]` issue. Without the App, do
   these steps by hand through a pull request.
9. **Submit the seed solutions.** From the `seed-solutions` branch, submit
   each one as its own solution pull request. They go through the trusted
   verdict and the 14-day challenge window like any other, labelled
   `proposer-solution`.
10. **Announce.** Seek partners only after three seeds are resolved
    ([docs/DESIGN.md](DESIGN.md#6-success-criteria)).

## Not needed yet

- **Hidden-data repository** (`HIDDEN_DATA_REPO` variable and
  `HIDDEN_DATA_TOKEN` secret): only needed once a benchmark problem is
  admitted. None of the seeds is a benchmark.
