# Review of docs/plans/2026-12-31-keep-the-card-steps-rejected-journals-when-a-queue-call-fails-and-give-back-units-when-no-pass-ran.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 4
- Closed: no

## Rounds

- Round 1, 2026-12-31T20:44:07Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 2, 2026-12-31T20:54:19Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 3, 2026-12-31T20:55:20Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-31T20:44:33Z: The look before the first pass reads no budget. A spent budget already gives units back through the cut first call, so the plan drops that case and adds a test that shows it, rather than adding a l...
- R2-F1: applied on 2026-12-31T20:54:36Z: Criterion 3 now tests an error while choosing after a unit was taken, an error after the plan and before the first call, and a release that fails; the scope says the guarded part begins at the firs...
- R3-F1: applied on 2026-12-31T20:55:38Z: The scope now says an unreadable manifest gives back every chosen unit and charges no try, and an error after the left-out books are known keeps their unit and try; the test of that case asserts no...
- R3-F2: applied on 2026-12-31T20:55:38Z: The non-goal now puts the boundary at the completed write after a call: a kill before it loses that call only, earlier calls are kept.
