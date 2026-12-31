# Review of docs/plans/2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 4 of 4 rounds (ceiling 5)
- Rounds in all: 4
- Decisions recorded: 10
- Closed: no

## Rounds

- Round 1, 2026-12-31T16:02:40Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.1-terra
- Round 2, 2026-12-31T16:13:17Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 3, 2026-12-31T16:15:05Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol
- Round 4, 2026-12-31T16:46:29Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-31T16:12:39Z: The stop is now looked at again before the second ask of a refused answer, with a test in Increment A.
- R1-F2: applied on 2026-12-31T16:12:39Z: The step now keeps its last 20 queue runs and carries the newest matching journal, with a test where a run in between leaves the book out.
- R1-F3: applied on 2026-12-31T16:12:40Z: A carried journal that fails on replay is now removed and the book made from nothing instead of dropped, with a test in Increment C.
- R2-F1: applied on 2026-12-31T16:13:46Z: Only books still waiting with no call can be not served, so a filed card of any kind keeps its unit; tests added in A and B.
- R3-F1: applied on 2026-12-31T16:15:47Z: The step now looks at the stop file and the budget after each queue call returns and before its first probe, with a test of a last call failing as a stop appears.
- R3-F2: applied on 2026-12-31T16:15:48Z: Recovery no longer touches any other run: the journal of another run is never changed or removed, so a manual run cannot lose work.
- R3-F3: applied on 2026-12-31T16:15:48Z: The step remembers the content hash of a journal that failed on replay and carries no copy with that hash again, with a test of a copy through a run in between.
- R4-F1: applied on 2026-12-31T16:47:11Z: Not served now means no model call made and no new saved call, so a stop inside a book before its first call gives the unit back; a test added.
- R4-F2: applied on 2026-12-31T16:47:11Z: The file is written again after each queue call that reports rejections, in the step finally, with a test that a fresh step reads them from disk.
- R4-F3: applied on 2026-12-31T16:47:12Z: The count cap is gone: a rejection is kept with its run until that run leaves the list of 20, which outlasts every copy, with a test of more than 200.
