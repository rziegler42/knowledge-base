# Review of docs/plans/2026-12-21-tell-a-project-what-became-of-its-requests.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 5 of 5 rounds (ceiling 5)
- Rounds in all: 5
- Decisions recorded: 8
- Closed: no

## Rounds

- Round 1, 2026-12-21T14:22:08Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-5.6-terra
- Round 2, 2026-12-21T14:24:42Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-5.6-terra
- Round 3, 2026-12-21T14:25:23Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol
- Round 4, 2026-12-21T14:27:44Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol
- Round 5, 2026-12-21T14:29:39Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-21T14:22:27Z: read to is now fixed before either store is read, events are filtered against it, and a test covers an event written during the read
- R1-F2: applied on 2026-12-21T14:22:28Z: topics past the cap of 30 now carry not read and the reply counts them, with a test of the over-30 case
- R1-F3: applied on 2026-12-21T14:22:28Z: the plan now asks the owner once before Increment A whether to run a security review of the store and the claimed-name surface, and records the answer
- R2-F1: applied on 2026-12-21T14:24:53Z: the engine now holds the printed reply to a 48000 character budget under the helper limit, left out covers what it omits, and tests use the longest titles in the engine and through the helper
- R3-F1: applied on 2026-12-21T14:25:49Z: changes are now paged oldest first by whole seconds, a cut reply moves read to back and says more, the skills repeat until more is false, and a test pages through every change
- R4-F1: applied on 2026-12-21T14:28:26Z: a cursor of time and a stable key per change replaces the same second exception, every reply holds at least one change, and a test pages through one second larger than a reply
- R5-F1: applied on 2026-12-21T14:30:11Z: read to now stops 300 seconds before the clock, so a write stamped before its commit or in the current second is shown later, with a test
- R5-F2: applied on 2026-12-21T14:30:11Z: the cursor keys are now built from the topic key and request id that the listings already give, so no store interface changes for them, with a test
