# Review of docs/specs/shelf.md

This file is a rendering of state.json for people. It is never read back.

- Kind: spec
- Rounds in this window: 4 of 4 rounds (ceiling 5)
- Rounds in all: 4
- Decisions recorded: 9
- Closed: no

## Rounds

- Round 1, 2026-11-14T16:32:17Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-5.6-luna
- Round 2, 2026-11-14T16:34:04Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-5.6-luna
- Round 3, 2026-12-29T19:23:48Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 1 findings, model gpt-6-luna
- Round 4, 2026-12-29T19:36:25Z: the reviewer said no_meaningful_changes, the engine read no_meaningful_changes, 0 findings, model gpt-6-luna

## Decisions

- R1-F1: applied on 2026-11-14T16:32:56Z: Fair. A schema revision had no approval path. The spec now says a revision is made as a change to the tracked file through the plan and decision process, and the library takes it into use with a ne...
- R1-F2: applied on 2026-11-14T16:32:57Z: Fair. Placement names a home shelf for counting and now files nothing by itself. The rules of the shelf whose crawl found the candidate decide whether it is filed, a book whose home shelf has no ru...
- R1-F3: rejected on 2026-11-14T16:32:57Z: Not part of this change. The demand-derived external queries, the owner not reviewing wanted-topic text, the admitted limit of the filter, the logged and dismissible queries and the off switch are ...
- R1-F4: applied on 2026-11-14T16:32:57Z: Right that the destination rule was thin, though it predates this change. The spec now allows only http and https, resolves every hop including redirects, refuses private, loopback, link-local, uns...
- R2-F1: applied on 2026-11-14T16:34:40Z: Real gap in my text. A shelf now has two scopes that need not match: the schema sentence for placement and a fetch scope in the rules for the crawler and relevance, starting from the schema sentenc...
- R2-F2: applied on 2026-11-14T16:34:40Z: The gap predates this change, but the claim should be enforceable. Added a proposed statement that a visibility change takes effect at once, because every query uses the visible subset as it is at ...
- R2-F3: applied on 2026-11-14T16:34:40Z: The agreed statement said an edit takes effect only after reapproval but not what runs meanwhile. Added that the host keeps each approved version as a snapshot bound to its digest, the crawler read...
- R2-F4: applied on 2026-11-14T16:34:41Z: My contradiction. Dormant now means no operational rules file and no state, and the archived record of a retired shelf rules is explicitly not operational and does not count, so retiring a shelf re...
- R3-F1: rejected on 2026-12-29T19:23:59Z: Outside the section under review; the statement it names is agreed by the owner and is not changed here
