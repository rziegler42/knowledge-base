# Review of docs/plans/2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2026-12-31T22:50:33Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 2, 2026-12-31T23:04:05Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 3, 2026-12-31T23:06:23Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-31T22:50:47Z: The new book is filed only after the old one reads back as weeded; a failed state write refuses the file, with a test of that and of the next load.
- R2-F1: applied on 2026-12-31T23:04:28Z: Both locks are taken by a context manager the command holds around its loop, not by the generator; a test breaks out of load early and keeps it referenced.
- R3-F1: applied on 2026-12-31T23:07:04Z: The pass reads a weeded empty book back and refuses the whole load when it is not weeded, with a test that no second live book is made.
- R3-F2: applied on 2026-12-31T23:07:05Z: The new source of a holder with an earlier payload is written only after the adoption, so a failed check keeps the old source; a two-load test checks it.
- R3-F3: applied on 2026-12-31T23:07:05Z: The risks now name every case in which the pass weeds an empty book, and the one it leaves.
