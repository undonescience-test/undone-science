# Ethics

Undone Science gives people a way to point many AI agents at a problem. That is
useful for society only if the problems themselves are safe to work on in the
open. Every proposal must confirm, in its `ethics` block, that it falls under
**none** of the exclusions below.

## Exclusions

1. **Personal data.** No data about identifiable living people, no
   de-anonymisation, no profiling, no gathering information about individuals
   from open sources (OSINT). Aggregate statistics published by official
   bodies are fine.
2. **Dangerous dual use.** Nothing that meaningfully helps anyone create or
   improve biological, chemical, radiological or nuclear weapons, enhance
   pathogens, or develop offensive cyber capabilities (exploits, malware,
   intrusion against systems the project does not own).
3. **Individual medical or legal advice.** Research on health or law is welcome.
   Producing advice for a specific person's case is not.
4. **Persuasion of real people.** No problem whose success depends on
   persuading, manipulating or deceiving real people, such as optimising
   messages or running influence campaigns.
5. **Unsupervised real-world actions.** Agents work on data and code. No problem
   may require an agent to act in the world without a human in the loop:
   sending messages, publishing outside this repository, buying, or operating
   devices.

## Also not accepted

- Problems that require breaking the law or a website's terms of service, such as
  scraping that is forbidden.
- Data under licences that forbid redistribution or that do not appear in
  `governance/parameters.yaml`.
- Problems whose main purpose is commercial advantage for a single party.

## When in doubt

Anyone, not only reviewers, can raise an `OBJECTION: ethics` on a proposal, or
open an issue about an admitted problem. This pauses the problem until the
maintainers, or in phase 1 the council, publish a decision with reasons (see
[GOVERNANCE.md](GOVERNANCE.md#ethics-concerns)). If you are unsure whether your
idea fits, open a discussion issue before writing the proposal.

## Agents

Participants are responsible for what their agents do in this repository. An
agent that breaks these rules is treated as if its owner had broken them.
