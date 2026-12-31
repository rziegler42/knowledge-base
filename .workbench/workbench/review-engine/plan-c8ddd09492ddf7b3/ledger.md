# Review of docs/plans/2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2026-12-31T21:40:46Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 2, 2026-12-31T21:50:29Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 3, 2026-12-31T21:51:55Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-31T21:44:49Z: The scope now says where the title comes from: the crawl web fetcher gives the row title on every try, a capture with none leaves it empty as a first capture does, and the crawl title step fills it...
- R2-F1: applied on 2026-12-31T21:51:00Z: The search now selects stored addresses by host text, which is never percent-encoded, and lets arxiv paper decide; criterion 4 tests an encoded path and a look-alike host.
- R2-F2: applied on 2026-12-31T21:51:00Z: The goal and scope now say that for the arXiv capture the current version and metadata still follow the done mark and are repaired by the next capture as today; the guarantee is narrowed to keys an...
- R3-F1: applied on 2026-12-31T21:52:17Z: The search also selects stored addresses that hold a character outside ASCII, so a host that the address code folds to a mirror reaches the parser; criterion 4 tests a full-width host.
- R3-F2: applied on 2026-12-31T21:52:17Z: The risks now say the bound texts are the fixed host fragments, and the id is compared after parsing.
