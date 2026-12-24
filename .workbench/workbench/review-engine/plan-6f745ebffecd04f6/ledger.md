# Review of docs/plans/2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 4 of 4 rounds (ceiling 5)
- Rounds in all: 4
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2026-12-24T19:07:43Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-24T19:10:12Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 3, 2026-12-24T19:11:18Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol
- Round 4, 2026-12-24T19:20:14Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-24T19:08:34Z: Each fetcher now declares its own limits, applied as the tighter of caller and fetcher; contacts is enforced by the hop check with tests; only needs stays deferred because no fetcher has one yet
- R1-F2: applied on 2026-12-24T19:08:34Z: The two legacy commands now take their fetcher from the registry by name and call it with its hop check; a test holds that they keep their current route, and dispatch by claim stays with the later ...
- R2-F1: rejected on 2026-12-24T19:10:35Z: A plan may build part of a spec; storing the name changes what every book records and what the card source keys read, which is outside a refactor meant to change nothing visible; it is deferred to ...
- R2-F2: applied on 2026-12-24T19:10:35Z: Each fetcher now declares its content types, the caller types are cut to them, and a test holds the declarations equal to what the capture modules set
- R3-F1: applied on 2026-12-24T19:11:32Z: The arxiv source rejection now runs only when the choice falls to the general fetcher, so a repository root keeps its precedence as today, with a regression test
