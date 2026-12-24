# Review of docs/plans/2026-12-24-let-an-agent-ask-for-a-source-by-its-address.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 4
- Closed: no

## Rounds

- Round 1, 2026-12-24T21:42:37Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-24T21:44:55Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 3, 2026-12-24T21:46:02Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-24T21:43:23Z: Every address now passes the add-time checks before it is routed, with tests of a blocked arXiv and DOI address.
- R1-F2: applied on 2026-12-24T21:43:23Z: A trial increment on four real sources, made with the engine as the earlier trial of work requests was, now gates the package increment.
- R2-F1: applied on 2026-12-24T21:45:40Z: A repository root is refused at add when repositories are off, is left for a later try rather than taken as a page when a run turns them off, and the tests and the trial check the book kind and fet...
- R2-F2: applied on 2026-12-24T21:45:40Z: The spec update now closes the open question on nearness for requests by address.
