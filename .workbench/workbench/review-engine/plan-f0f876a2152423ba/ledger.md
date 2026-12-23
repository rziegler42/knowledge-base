# Review of docs/plans/2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 4 of 4 rounds (ceiling 5)
- Rounds in all: 4
- Decisions recorded: 4
- Closed: no

## Rounds

- Round 1, 2026-12-23T13:19:28Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-23T13:21:52Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-5.6-terra
- Round 3, 2026-12-23T13:22:33Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol
- Round 4, 2026-12-23T13:35:37Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-23T13:19:52Z: Validators from a redirected 200 are now dropped when stored, so they are never sent back and a later 304 is not believed; test added to B.
- R1-F2: applied on 2026-12-23T13:19:53Z: Increment C now names acceptance criterion 12 of the spec and revises it to split host lists from URL lists.
- R2-F1: applied on 2026-12-23T13:21:58Z: Increment C now adds the URLhaus host to the exempt set from the urlhaus module, with a test of its request through the list check.
- R3-F1: applied on 2026-12-23T13:22:50Z: The plan now says the pinned hosts keep their existing bypass of the URL lists, narrows criterion 3 and the spec wording to match, and adds a test that pins it.
