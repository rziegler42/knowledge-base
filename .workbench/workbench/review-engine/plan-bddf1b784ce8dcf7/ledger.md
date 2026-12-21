# Review of docs/plans/2026-12-21-say-when-the-library-seems-to-lack-what-was-asked.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 3
- Closed: no

## Rounds

- Round 1, 2026-12-21T13:34:46Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-21T13:36:31Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-5.6-terra
- Round 3, 2026-12-21T13:37:25Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-21T13:35:04Z: Vetting now happens before the measured run, the corpus hash is frozen in the plan result first, and nothing changes after the report is read; a later fault is a limitation.
- R1-F2: rejected on 2026-12-21T13:35:04Z: The server name is already used throughout the helper text and the specs of this project; it names the owner machine by its host name and holds no address or credential.
- R2-F1: applied on 2026-12-21T13:36:49Z: The threshold now lives in one named code constant in problem.py with the exact set-up fields it is matched on, tests for a wrong shape and a mismatch, and the decision record names the constant.
