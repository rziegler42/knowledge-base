# Review of docs/plans/2026-12-11-store-the-heading-of-a-block-in-the-index-and-rank-tables-captions-and-boilerplate-lower.md B

This file is a rendering of state.json for people. It is never read back.

- Kind: increment
- Rounds in this window: 4 of 4 rounds (ceiling 5)
- Rounds in all: 4
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2026-12-12T04:13:55Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-12T04:22:01Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 3, 2026-12-12T04:24:38Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-5.6-terra
- Round 4, 2026-12-12T13:05:59Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 1 findings, model gpt-5.6-terra

## Decisions

- R1-F1: rejected on 2026-12-12T04:19:58Z: The plan says each rule is built as far as its measurement allows; 1,538 of 1,539 blocks that start with a caret are notes, and the 40 read of the 127 with no year were all notes, so a year and a m...
- R1-F2: applied on 2026-12-12T04:19:58Z: Counted by eye in the top 30 of four queries on the final scratch index. This found a real miss, a table with a caption after line breaks, which is fixed with a test. Misses outside the four rules ...
- R2-F1: applied on 2026-12-12T04:22:11Z: The README now states the four rules and their cut-offs, as the spec does.
- R2-F2: applied on 2026-12-12T04:22:11Z: Verified: the word before an inner label is now checked for a sentence end after its closing brackets and quotes are stripped; a negative test holds the case.
- R3-F1: applied on 2026-12-12T04:26:16Z: Checked on the library: 487 blocks have a label, a number and a line break, and the 40 read are all captions. The white space after the number may now be any of the four; a test holds the case.
