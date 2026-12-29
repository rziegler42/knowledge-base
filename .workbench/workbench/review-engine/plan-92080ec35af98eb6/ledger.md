# Review of docs/plans/2026-12-29-fix-five-small-crawl-faults-in-one-approval.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 5 of 5 rounds (ceiling 5)
- Rounds in all: 5
- Decisions recorded: 11
- Closed: no

## Rounds

- Round 1, 2026-12-29T15:43:16Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 2, 2026-12-29T15:44:30Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 3, 2026-12-29T16:16:03Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol
- Round 4, 2026-12-29T16:18:29Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol
- Round 5, 2026-12-29T16:20:56Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-29T15:43:52Z: Step 5 now copies by atomic replace and runs the running-crawl check again after the copy; a run that starts mid-copy refuses at its fingerprint check, which precedes every step  crawlrun docstring...
- R1-F2: applied on 2026-12-29T15:43:57Z: Step 2 now opens the write of the old-shape store with the SQLite mode=rw URI, which fails on a missing file instead of making it, and the test removes the file between the existence look and the S...
- R2-F1: applied on 2026-12-29T15:45:14Z: Step 5 now holds the crawl run lock, taken with the main tree crawlguard.acquire run lock, for the whole copy, so a run that starts meanwhile ends at its first check and runs no step; the copy stop...
- R2-F2: applied on 2026-12-29T15:45:15Z: The refill works function now calls end removed itself first and logs its count at once in its own try, before the rest of the requests pass; run no longer calls it, and a test covers a later failure.
- R3-F1: applied on 2026-12-29T16:16:45Z: Step 2 now makes end removed end its rows in one immediate transaction rolled back on error, with a test of a failure after the first row and a later pass that counts every row.
- R3-F2: applied on 2026-12-29T16:16:45Z: Step 3 now gives the refusal the whole error text with no cut of its own, so the log check sees all of it  named secrets over the whole text, shapes past the cut, per crawllog  text , with a test o...
- R3-F3: applied on 2026-12-29T16:16:45Z: Step 5 now runs crawl-status read only in main after the copy and records whether it says the code is covered.
- R4-F1: applied on 2026-12-29T16:19:09Z: Step 2 now has  write, in its no-create form, raise the went-away KbError when  connect returns None, and tests cover removal before the look and between the look and the SQLite open, each expectin...
- R4-F2: applied on 2026-12-29T16:19:09Z: Step 5 now requires disjoint engine files between A and B, copies all engine files under the run lock, then copies the other files of A as its commit holds them and commits A, then those of B and c...
- R4-F3: applied on 2026-12-29T16:19:10Z: Increment A now names the engine README account of withdraw-kept and step 5 corrects it to say a listed book whose row holds another book is skipped.
- R5-F1: applied on 2026-12-29T16:21:11Z: Step 2 now has the no-create  connect tell a file gone between its two looks from one that is not a plain file, raising the went-away error, and the tests cover all three windows.
