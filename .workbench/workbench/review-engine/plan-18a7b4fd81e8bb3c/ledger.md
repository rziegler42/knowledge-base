# Review of docs/plans/2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 5 of 5 rounds (ceiling 5)
- Rounds in all: 5
- Decisions recorded: 18
- Closed: no

## Rounds

- Round 1, 2026-12-30T16:39:01Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.1-terra
- Round 2, 2026-12-30T16:41:05Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 3, 2026-12-30T16:43:05Z: the reviewer said changes_needed, the engine read changes_needed, 5 findings, model gpt-6.2-sol
- Round 4, 2026-12-30T16:46:46Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.2-sol
- Round 5, 2026-12-30T16:48:42Z: the reviewer said changes_needed, the engine read changes_needed, 3 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2026-12-30T16:40:29Z: A drifted row is now never served, which is what makes the skip safe whatever caused the mismatch; a removed row vetoes by both its stored and its new form, so it cannot weaken; tests cover a hand-...
- R1-F2: applied on 2026-12-30T16:40:29Z: One answer is not definite; an ending answer now ends a request only at the second try in a row with the control succeeding each time, else it is a failed try
- R1-F3: applied on 2026-12-30T16:40:29Z: A private-only name is now an ending answer under the same rule as a missing name in every case, the failing control included, with a table test that both kinds give equal results
- R1-F4: applied on 2026-12-30T16:40:29Z: The copies of A and B now recheck the request store and the new hosts while holding the run lock and copy nothing if a check fails; the earlier check is only a warning
- R2-F1: applied on 2026-12-30T16:42:10Z: Request writes are single BEGIN IMMEDIATE transactions, so the copy of A and B now holds such a transaction on the live store from before the check to after the replace, writing nothing
- R2-F2: applied on 2026-12-30T16:42:10Z: A lookup failure while the control fails now gives its try back, and so does a first ending answer, so a long outage ends no request and two answers fit even at one retry; tests cover retries at 1
- R3-F1: applied on 2026-12-30T16:44:40Z: The DOI is read as before with nothing collapsed; only a decoded path with dot segments is refused, and tests compare repeated slashes and escaped printable characters with the direct DOI
- R3-F2: applied on 2026-12-30T16:44:41Z: The owner removal finds a skipped request by its id, crawl-status names the ids, and the removed row then vetoes and its queue row ends at the next requests step, with tests
- R3-F3: applied on 2026-12-30T16:44:41Z: The shared client resolver deadline now raises a lookup timeout text of its own with its own reason, and only lookup failures give a try back; tests cover a lookup and a response deadline
- R3-F4: applied on 2026-12-30T16:44:41Z: The copy search already knows when only PDF copies remain; it now records a lasting mark for that case, which the request step reads while PDFs are off; a usable PMC copy moves the link and is served
- R3-F5: applied on 2026-12-30T16:44:42Z: The risks now name which faults still refuse the store and say that lookups given back are not bounded by retries
- R4-F1: applied on 2026-12-30T16:47:49Z: Confirmed in make get: the client error is flattened; a cause-free subclass now marks a network failure through the live path, a test goes through make get, and the goal names the holds that remain
- R4-F2: applied on 2026-12-30T16:47:50Z: The PDF-only mark is now for its day only, as fresh as the copy search, and only a mark of today ends a request; a later search finding a PMC copy is tested
- R4-F3: applied on 2026-12-30T16:47:50Z: Coordinating every writer from admission is not needed: after the drift skip lands a stale row is skipped and shown; the plan states the residual window and adds a read with main code after the cop...
- R4-F4: applied on 2026-12-30T16:47:50Z: The second ending answer makes the queue row rejected in that run and the next requests step ends the request, as the spec already says; the plan now states that timing
- R5-F1: applied on 2026-12-30T16:49:30Z: The stored form now includes routing: an address row that would now route to another kind is drifted, skipped and shown, with a test of a mirror address written by the old code after the copy
- R5-F2: applied on 2026-12-30T16:49:30Z: Confirmed that Refused subclasses FetchError; the client now gives each error a category of refused, transport or answer, only transport marks a network failure, and three tests use the live path
- R5-F3: applied on 2026-12-30T16:49:30Z: A landing row is set apart only when no open request links it, so an address request for that page keeps its row; a test covers both requests at once
