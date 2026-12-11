# Review of docs/plans/2026-12-11-improve-the-keyword-search-results.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 5 of 5 rounds (ceiling 5)
- Rounds in all: 5
- Decisions recorded: 8
- Closed: no

## Rounds

- Round 1, 2026-12-11T11:44:57Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-5.6-terra
- Round 2, 2026-12-11T11:47:22Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-5.6-terra
- Round 3, 2026-12-11T11:48:13Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol
- Round 4, 2026-12-11T11:50:45Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol
- Round 5, 2026-12-11T12:16:12Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-11T11:45:32Z: Count of matched words is now made exactly in SQL before any cut, with a test of a high-rank one-word hit hiding a two-word hit.
- R1-F2: applied on 2026-12-11T11:45:32Z: Grouping now pages through ranked rows until the limit of distinct groups is found or rows run out, within the time bound, with a test of many duplicates ahead.
- R1-F3: applied on 2026-12-11T11:45:33Z: Title is no longer a grouping key; copies are grouped by content hash and recorded same-work links, as the book spec keeps same-title books apart. Step 1 checks the real duplicates and stops if nei...
- R2-F1: applied on 2026-12-11T11:47:41Z: The all-words test now requires match all on every result, in line with the outcome and criterion 1.
- R2-F2: rejected on 2026-12-11T11:47:41Z: A row is at most the piece size of 2000 characters, as the index cuts longer blocks into pieces, so the scan limit of 100000 never cuts a row; the display needs no change.
- R2-F3: applied on 2026-12-11T11:47:41Z: Increment C gains a step that updates the reading spec line on grouping by book to the grouping of copies of a work.
- R2-F4: applied on 2026-12-11T11:47:42Z: Grouping is now the connected components of hash equality joined with same-work links, with a test of a hash and link chain that must give one result.
- R3-F1: applied on 2026-12-11T11:48:22Z: Matched and missing words now come from the per-word membership used for the count, not from a substring test, with a test of a word found only inside a longer word.
