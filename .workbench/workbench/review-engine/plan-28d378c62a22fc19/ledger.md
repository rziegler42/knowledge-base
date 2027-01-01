# Review of docs/plans/2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill.md

This file is a rendering of state.json for people. It is never read back.

- Kind: plan
- Rounds in this window: 5 of 5 rounds (ceiling 5)
- Rounds in all: 5
- Decisions recorded: 15
- Closed: no

## Rounds

- Round 1, 2027-01-01T19:27:15Z: the reviewer said changes_needed, the engine read changes_needed, 2 findings, model gpt-6.1-terra
- Round 2, 2027-01-01T19:28:37Z: the reviewer said changes_needed, the engine read changes_needed, 1 findings, model gpt-6.1-terra
- Round 3, 2027-01-01T19:29:45Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.2-sol
- Round 4, 2027-01-01T19:42:25Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.2-sol
- Round 5, 2027-01-01T19:48:07Z: the reviewer said changes_needed, the engine read changes_needed, 4 findings, model gpt-6.2-sol

## Decisions

- R1-F1: applied on 2027-01-01T19:28:10Z: Owed seed searches now run past the slots until none is owed, within MAX PICKS and the other bounds; a cut-short refill carries the rest; tests added.
- R1-F2: applied on 2027-01-01T19:28:14Z: The first search of a refill is now always an agent topic when one is outstanding; owed seed searches follow; goal, criteria and tests aligned.
- R2-F1: applied on 2027-01-01T19:29:03Z: The agent has the first search only when the owed seed searches after it fit in MAX PICKS less one; at share 1 every search is the seed as now; tests at 1 and near it.
- R3-F1: applied on 2027-01-01T19:41:19Z: The make-up rule is removed: the seed turn stays as today, so no debt can be left by a later agent search.
- R3-F2: applied on 2027-01-01T19:41:20Z: With the seed turn as today, a share of 1 gives the seed every queue search and the new-topic path is unchanged from the current spec.
- R3-F3: applied on 2027-01-01T19:41:20Z: The plan no longer promises the first search to an agent; goal, criteria and outcome now say one agent search a refill unless the seed is owed it.
- R3-F4: applied on 2027-01-01T19:41:20Z: The one search past the rows is stated in scope, risks and tests, and the spec places on the row limit are named for update.
- R4-F1: applied on 2027-01-01T19:43:17Z: Row storing within a search keeps its stop; the one extra agent search stores at most queue high more rows and no search follows it; tests named.
- R4-F2: applied on 2027-01-01T19:43:18Z: Criterion 1 now follows the rule of criterion 2 and counts every search the refill makes.
- R4-F3: applied on 2027-01-01T19:43:18Z: Stated that the order and its spec words are unchanged, as the specs have read the decision since its acceptance, and that the new-topic search is unchanged.
- R4-F4: applied on 2027-01-01T19:43:18Z: Defined: no row queued and a new row held leaves the streak whatever else was found; a mixed-case test is added.
- R5-F1: applied on 2027-01-01T19:48:49Z: Share 1 gives the seed every search only while it has a topic; with none the agent topic is searched, as today; test added.
- R5-F2: applied on 2027-01-01T19:48:49Z: Later stalled refills now work out the walk part as the first refill does, stated in scope with a test; the condition for walking is unchanged.
- R5-F3: applied on 2027-01-01T19:48:49Z: The agent search that meets the condition is one that counts, a query asked of a source; a pick asking none leaves it unmet; test added.
- R5-F4: applied on 2027-01-01T19:48:50Z: The streak rule is worded as in criterion 4 throughout the plan.
