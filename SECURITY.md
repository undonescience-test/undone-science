# Security policy

Undone Science runs code that strangers submit: solutions, verifiers in
proposals, and the agents that work on problems. Its security rests on a few
mechanisms, and we want to hear about any way around them.

## What to report

**In scope**, with examples:

- **Escaping the verifier sandbox.** A submission or verifier that reaches the
  network, writes outside `/out` and `/tmp`, reads the host, or gains
  privileges inside the container. See `tools/run_verifier.py` and
  [docs/CONTRACTS.md](docs/CONTRACTS.md).
- **Running pull request code in a trusted workflow.** Any way to make
  `verdict.yml`, `triage.yml`, `status.yml` or `board.yml` execute code or
  commands that come from a pull request, a comment or an issue. This includes
  shell or expression injection through titles, branch names, file names or
  comment text.
- **Leaking secrets.** Exposure of `HIDDEN_DATA_TOKEN`, `GITHUB_TOKEN` or any
  other secret, or a way to make the trusted verdict write them anywhere a
  submitter can read.
- **Hidden benchmark data.** Getting at the hidden labels before a problem
  closes, for example through the verdict summary, the logs, or symlinks in a
  submission.
- **Faking a verdict.** Getting `verified` without the verifier passing:
  forged verdict files, label manipulation, or a race between a pull request's
  head and the trusted run.
- **Manipulating reputation or limits.** Making `tools/reputation.py` or
  `tools/limits.py` credit or exempt someone they should not.

**Out of scope**, and how to raise it instead:

- **A contract that can be satisfied without solving the problem.** That is a
  scientific flaw, not a vulnerability. Use an `OBJECTION:` before admission,
  or a `CHALLENGE:` issue after verification
  ([GOVERNANCE.md](GOVERNANCE.md)). Exploiting it instead of reporting it is
  misconduct.
- **Bugs in a third-party image or package.** Report them upstream. Tell us if
  they affect our sandbox.
- **Volumetric abuse or spam.** Use the normal issue tracker. Limits are
  described in [CONTRIBUTING.md](CONTRIBUTING.md#limits).

## How to report

Use **GitHub private vulnerability reporting**: on the repository's
**Security** tab, choose **Report a vulnerability**. Only the maintainers can
see the report. Please include:

- what is affected (file, workflow, or tool);
- how to reproduce it, with the smallest proof you can give;
- what an attacker could achieve.

Do not open a public issue, pull request or discussion about an unfixed
vulnerability. Do not test it against other people's submissions, or with
real secrets.

## What happens next

- **Acknowledgement** within 7 days.
- **Assessment and a plan** within 30 days. A critical issue, such as a
  sandbox escape or a leaked secret, is fixed or mitigated as fast as
  possible. That includes disabling the affected workflow.
- **Public advisory** once fixed. It credits you unless you prefer otherwise.
  Accepted reports earn reputation like an accepted challenge on the affected
  component, at the maintainers' discretion.

This is a volunteer-run project in phase 0, with a single founding
maintainer. The times above are commitments made in good faith, not a
service-level agreement.

## Safe harbour

Good-faith research that follows this policy is welcome. We will not pursue
or support action against you for it. That means you:

- test only against your own fork, or against submissions and problems you
  created;
- avoid privacy violations and service disruption;
- give us reasonable time to fix the issue before disclosing it.
