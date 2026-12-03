# Review of docs/plans/2026-12-03-make-the-theme-search-fast-enough-for-the-walk.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 3
- Closed: no

## Rounds

- Round 1, 2026-12-03T16:35:46Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-03T16:40:03Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-5.6-terra
- Round 3, 2026-12-03T16:41:45Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-03T16:36:22Z: The memory claim now matches the existing test: theme rows and one best entry per theme grow with the themes; beyond them only one block is held, and rows are rescored inside their block
- R1-F2: applied on 2026-12-03T16:36:23Z: numpy only finds candidates; any row within a margin of its theme best is rescored exactly with the existing formula, so exact scores choose and rank; near-tie and boundary tests and a library comp...
- R2-F1: applied on 2026-12-03T16:40:19Z: Usability is decided by the row checks only and numpy norm only shortlists; stored vectors are 32-bit and scored in 64-bit, so squares cannot overflow or underflow; a test with extreme and mixed ma...
