# Review of docs/plans/2027-01-01-keep-the-theme-vectors-current-in-every-idle-window.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 7
- Closed: no

## Rounds

- Round 1, 2027-01-01T13:11:12Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.1-terra
- Round 2, 2027-01-01T13:21:22Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 3, 2027-01-01T13:23:55Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2027-01-01T13:11:44Z: Equivalence now names the one exception, copied vectors are checked, and a test covers a bad vector of the right length
- R1-F2: applied on 2027-01-01T13:11:44Z: Kept vector bytes are read before any delete, with a test of a text reused from a removed theme
- R1-F3: applied on 2027-01-01T13:11:45Z: The file identity and built time are noted at the read and checked under the lock, with a test of another writer
- R1-F4: applied on 2027-01-01T13:11:45Z: The wording was wrong: a bounded rewrite keeps its bound as it does now; scope and outcome say so, with a test
- R2-F1: applied on 2027-01-01T13:21:42Z: The vectors share is now 0.25 with its arithmetic, the themes keep at least 105 seconds, a test pins it, and a stop is set if the measurement breaks it
- R3-F1: applied on 2027-01-01T13:24:10Z: The stop is now looked at after the last call, under the lock and before the rename, with tests of each
- R3-F2: applied on 2027-01-01T13:24:11Z: The cost a text now subtracts the old path fixed part, and the patch measurement sets only the fixed constant
