# Review of docs/plans/2026-12-18-find-another-copy-when-a-page-is-a-bot-check.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 3 of 3 rounds (ceiling 5)
- Rounds in all: 3
- Decisions recorded: 5
- Closed: no

## Rounds

- Round 1, 2026-12-18T14:01:44Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 2, 2026-12-18T14:03:23Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-5.6-terra
- Round 3, 2026-12-18T14:04:21Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-sol

## Decisions

- R1-F1: applied on 2026-12-18T14:02:01Z: The length check comes first in the judge and a short wall would be rejected as too short; the bot-check rule now runs before it and a test covers a short wall.
- R1-F2: applied on 2026-12-18T14:02:05Z: Reopening overwrites the row timestamp, so the summary now takes the first-wall day from the judge event of the stored book, which a reopening never changes; a test covers a reopened row.
- R2-F1: applied on 2026-12-18T14:03:46Z: The summary now counts a wall under the site of the book final address, as the refusal charge does, with an unknown bucket and a resolver test.
- R2-F2: applied on 2026-12-18T14:03:51Z: The cut to the larger sites was on purpose to keep the increment one commit, so the scope, outcome and criterion now say the same: every site with three or more walls, and the rest shown as new.
- R3-F1: applied on 2026-12-18T14:04:40Z: Copy exclusion now reads the stored wall book final site through a function the refill gives crawlcopies, so an older or reopened resolver row also never gets a copy at the repository that walled i...
