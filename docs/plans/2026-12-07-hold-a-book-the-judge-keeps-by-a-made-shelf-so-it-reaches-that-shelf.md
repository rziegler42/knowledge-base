# Hold a book the judge keeps by a made shelf, so that it reaches that shelf

Status: Completed
Created: 2026-12-07
Candidate: none (a correction that follows from a finding: point 2 of the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` is not met for a shelf the system made)
Specs: docs/specs/shelf.md, docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

A crawl book that the judge keeps because a shelf the system made is its best match reaches that shelf, never a shelf of the schema chosen without it. When the plan is done:

- **The judge holds the book.** It puts the book on `holding` and records the verdict with `via` "made-shelf" and the made shelf's slug.
- **The move step leaves it there.** It does so as for any book on `holding`, with a reason that is true for both kinds of held book.
- **The shelf step sends it to the shelf the judge named**, once it has its card, with no new score. If its agent topic has a made shelf of its own, that shelf takes it instead. A book held by a made shelf is never put in a group, so it never founds a shelf.
- **A book whose shelf is gone waits.** If the made shelf named in its verdict is no longer in the file, or the file cannot be used, the book waits on `holding` and is counted there.

## Scope

- `crawljudge.judge_book` (the hold and the verdict), `crawlbooks.record_judged` (`via` "made-shelf"), and `shelfmake.holding_books` with `shelfmake.plan` (the judged shelf of a held book).
- The reason the move step writes for a book on `holding`, and the crawl approval summary.
- The docstrings and the sentences of `shelf.md`, `crawl-topics.md`, `population.md` and `engine/README.md` that say a held book is kept by its topic.

## Non-goals

- Placement (`place-propose`, the move step's proposal) reading the shelves the system made: a book on `default` that the owner places is still offered schema shelves only.
- A new event name: the hold keeps the event `crawl_held_by_topic`, with a reason that names the made shelf.
- Changing `shelf_near` or the threshold.

## Assumptions and constraints

- **The owner's direction (2026-12-07).** Any crawl book kept by a made shelf passes through `holding` on its way to that shelf: an agent topic's book, a seed topic's book, or a book with no topic. Asked after the first review of this plan, the owner chose this over limiting it to agent-topic books. It widens the `[agreed]` sentence of `shelf.md` that allows "one exception" onto `holding`. Such a book never founds a shelf (it is never grouped), so the decision of 2026-12-06 still limits the automatic making of shelves to agent-topic books. **The order is the accepted decision's, not a new choice:** a book of an agent topic that has a made shelf goes to that shelf first, because point 2 of the decision `2026-12-07-a-held-book-goes-to-a-shelf-by-its-own-closeness-and-a-topic-keeps-one-shelf` sends every later book of a topic to its shelf. Only when its topic has none does it go to the shelf its verdict named. A seed-topic or no-topic book never matches the topic route.
- **The finding.** Read at commit `5eb1538` (2026-12-07), by reading the engine's code; no tool was run:
  - The judge ranks the home shelves of the schema and the made shelves together (`crawljudge._best`, through `libshelves.vectors_or_none` and `shelfmatch.place` with `extra`).
  - A book kept that way is recorded with no hold and stays on `default` (`judge_book`, the `if ok:` branch).
  - The move step then proposes with `placement.propose`, which ranks schema home shelves only (`shelfmatch.place` with no `extra`). It refuses a shelf that is not a schema home shelf.
  - So the book goes to a schema shelf it is under the threshold for, or stays unplaced on `default`.
  - No made shelf exists yet, so no book has been judged this way. The first will most likely be made on the next run.
- **Why the judged shelf and not a new score.** The shelf step embeds in batches of 8, while the judge embeds one text a call, and a score can move in its last places between calls. A book at the threshold could miss `shelf_near` at the shelf step and fall into a group, and a seed-topic or no-topic book would then found a shelf with no approval. The judge's verdict already names the shelf, so the shelf step uses it. This also makes the route independent of `shelf_near` and of the threshold.
- **Why `holding` and not a direct move by the judge.** A book moves only once it has its card: a `reshelved` line is terminal, and a book moved before its card would never get one. The shelf step already waits for the card, finishes a stopped move, and keeps one shelf for each topic.
- **My call:**
  - The event stays `crawl_held_by_topic`. Its readers are `shelfmake.holding_books`, `shelfapply.move_book`, `shelfapply.finish` and `_record`, `crawlstatus`, `crawlrejudge` and `crawlbooks`, and a second event name would change them all.
  - The hold's reason names the made shelf.
  - The verdict's `via` "made-shelf" and its `shelf` say why. No reader of `crawl_judged` reads `via` (checked by the review), so the new value breaks none.
- **Crash safety.**
  - The judge sets the shelf, then writes the hold event, then writes the verdict.
  - After a stop before the verdict, the next run judges the book again.
  - If that new verdict is a schema shelf (for example, the file of made shelves can no longer be used), a book on `holding` with no hold event goes back to `default`, as a weeded book does today. Otherwise it would sit on `holding` where no step counts it.
- Any change under `engine/kb` voids the crawl approval: the owner approves once at the end.

## Completion criteria

1. A crawl book whose best match is a made shelf at or over the threshold ends on `holding`, with `crawl_held_by_topic` (its reason naming the made shelf) and a `crawl_judged` verdict `ok`, `via` "made-shelf", `shelf` the slug. This holds for an agent-topic book, a seed-topic book and a book with no topic. A book whose best match is a schema shelf is kept as before (tests that fail before the change).
2. The move step leaves such a book on `holding` with `crawl_unplaced`, asks no model, and its reason does not say "kept by its topic" (a test).
3. The shelf step moves such a book to the shelf of its verdict once it has its card, whatever its new score. A book whose agent topic has a made shelf goes to that shelf instead. Such a book is never in a group and never makes a shelf, and one whose judged shelf is gone waits (tests, one of them with the book's new score under `shelf_near`).
4. A stop between the shelf and the hold event, followed by a verdict on a schema shelf, leaves the book on `default` (a test). A stop between the hold and the verdict leaves it on `holding`, and the next run records the verdict (a test).
5. The crawl approval summary says that a book kept by a made shelf waits on `holding` and then goes to that shelf (a test).
6. The specs, the README and the docstrings say what happens to such a book.

## Increments

### Increment A — The judge holds a book that a made shelf keeps, and the shelf step sends it there

**Outcome:** criteria 1 to 6.
**Dependencies:** none.
**Affected areas:**
- Code: `engine/kb/crawljudge.py`, `engine/kb/crawlbooks.py`, `engine/kb/crawlholding.py` (its docstrings), `engine/kb/shelfmake.py`, `engine/kb/shelfapply.py` (its docstrings), `engine/kb/crawlmove.py` (the reason for a book on `holding`), `engine/kb/crawlapprove.py`.
- Tests: `engine/tests/test_crawljudge.py`, `engine/tests/test_crawlbooks.py`, `engine/tests/test_crawlmove.py`, `engine/tests/test_shelfmake.py`, `engine/tests/test_shelfmake_inputs.py`, `engine/tests/test_crawlshelves.py`, `engine/tests/test_crawlapprove.py`.
- Docs: `docs/specs/shelf.md`, `docs/specs/crawl-topics.md`, `docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. Test first, and see each fail: criteria 1 to 5.
2. `judge_book`, when the verdict is `ok` and the best shelf is not one of the schema:
   - set the book on `holding` under the catalog lock, with the reason "near a shelf the system made" and its slug and score;
   - then record the verdict with `via` "made-shelf";
   - if the book did not end on `holding`, record the verdict as now.
   When the verdict is `ok` on a schema shelf and the book is on `holding` with no hold event, set it back to `default`.
3. `record_judged` takes `via` "made-shelf" with no closeness.
4. `holding_books` gives each row the slug of its newest verdict when that verdict's `via` is "made-shelf". In `plan`, after the topic route, such a book goes to that slug if it is a made shelf (`via` "judged", basis `near-shelf`), and otherwise waits. It is never put in the pool of books to group.
5. The move step's reason for a book on `holding` becomes "the book is on the holding shelf". The approval summary gains the sentence of criterion 5.
6. Change the docstrings, the specs and the README.
**Verification:** test_crawljudge, test_crawlbooks, test_crawlholding, test_crawlmove, test_shelfmake, test_shelfmake_inputs, test_shelfapply, test_crawlshelves, test_crawlrejudge (it reads the hold), test_crawlstatus (it counts `holding` and compares the spec's step list), test_crawlapprove; the reviewer reads the change.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf#A`.

## Verification for the plan as a whole

There is one increment, so its recorded verification is the plan's. The chain and soak tests are not run, because the change is inside the judge's verdict and the shelf step's plan for one kind of book, and those tests have no made shelf.

## Risks and sensitive actions

- **The engine change voids the crawl approval.** The owner approves once after it.
- **A hold that is not by topic carries the topic's event name.** The owner reading a book's log sees `crawl_held_by_topic`; the reason, and the verdict's `via` "made-shelf", say which kind it is.
- **A book whose judged shelf is gone waits on `holding` with no end.** It is counted there by `crawl-status`. This happens only if the file of made shelves is lost or damaged, which is already a fault the shelf step reports.
- **A page written to score near a made shelf reaches `holding` and then that shelf.** That is the same reach it has today through the judge, onto a shelf that exists; it cannot found a shelf.

## Review record

**Round 1 (2026-12-07): the `reviewer` agent and codex (gpt-5.6-terra, review engine round 1 of 3).**

Applied:
- **The new score at the shelf step (agent F1, blocking).** The plan relied on the shelf step's new score reaching `shelf_near`. Batched and single embeddings can differ, and a book just missing the number would be grouped. A seed-topic or no-topic book could then found a shelf. Now the book goes to the shelf its verdict names and is never grouped.
- **Where a seed or no-topic book may go (codex R1-F1; agent F2).** Codex asked whether such a book may reach a made shelf. The owner chose that any crawl book kept by a made shelf passes through `holding`. A seed-topic or no-topic book reaches only the shelf its verdict named, since the topic route never matches it. An agent-topic book goes to its own topic's made shelf if there is one, by point 2 of the decision of 2026-12-07, and otherwise to the shelf its verdict named.
- **A half-written hold (agent F3).** A book half-put on `holding`, whose next verdict is a schema shelf, now goes back to `default`.
- **The move step's reason (agent F4).** The reason for a book on `holding` no longer says "kept by its topic".
- **The readers and the risk (agent F5).** The list of the hold's readers and the risk statement are corrected.
- **Scope, affected areas and texts (agent F6).** These now name `crawlholding`, `population.md`, the docstrings and the "one exception" sentence.
- **The approval summary (agent F7).** It now tells the owner about this route.
- **Provenance (agent F8).** The finding now has a provenance line.

Not applied: none.

**Round 2 (codex, gpt-5.6-terra, round 2 of 3).** One finding, rejected. Codex asked that the shelf the verdict named win over an agent topic's own made shelf. Point 2 of the accepted decision of 2026-12-07 sends every later book of a topic to its shelf, so the topic's shelf comes first for an agent-topic book. The clash came from the wording of the round 1 record, which is corrected, and the plan now states the order and its source.

**Round 3 (codex, gpt-6.1-sol, round 3 of 3).** No meaningful findings; the review converged.

Left for the owner: approval of the plan (given 2026-12-07, region `f0fa96ea`).

**Increment A (2026-12-07): the `reviewer` agent, 2 rounds.**

Round 1, blocking. Applied:
- **F1, blocking: a stop between the hold event and the verdict.** If the next verdict was a schema shelf, the book stayed on `holding` with its event. A seed-topic or no-topic book could then be grouped and found a shelf.
  - Fix: a book that a shelf of the schema keeps and that is still on `holding` goes back to `default`, with or without the hold event.
  - Why this is safe: the judge reaches a kept verdict only for a book with no verdict.
  - This is wider than the condition step 2 names, "with no hold event". It is needed for the Goal's "never founds a shelf", and the owner decides whether it stands.
- **F2: docstrings that named only the topic route.** Corrected in `crawljudge`, `crawlbooks`, `shelfapply` and `crawlmove`.

Round 1, not applied:
- **F3: the plan's list names `test_crawlbooks.py` for the test of `record_judged`.** The test is in `test_crawljudge.py` (`MadeShelvesTest`). Noted here, because the plan's body is not changed after approval.
- **F4: a book the owner put on `holding` by hand, if a schema shelf keeps it, goes back to `default`.** Kept: the weed path already does the same.
- **F5: a stop between `move_book`'s shelf and its `reshelved` line, for a book moved to an existing shelf, is never finished.** It predates this plan and is outside it. Added to the owner's todo list.

Round 2, no blocking findings:
- **F1 is closed.** The reviewer traced every reader of the hold event and found none broken.
- **N2, and an older sentence of the `crawljudge` module docstring that left out the made shelves:** corrected.
- **N1: two stops in a row can leave a book on `default` with a verdict naming a made shelf.** It needs two stops in narrow windows and cannot found a shelf. Added to the todo list.

Left for the owner: whether the wider crash fix of F1 stands, and the commit.

## Deferred work

- Placement and `place-propose` reading the shelves the system made, for books the owner places by hand.

## Result

**The plan is completed (2026-12-07).** Its one increment is the local commit `fe49d94`, with the owner's word on the wider crash fix of F1. Its verification (900 tests, OK) is the plan's, and nothing changed after it. The owner approved the crawl again after the commit. No live run has used the change yet: the stop file stays in place by the owner's instruction.

**Increment A (2026-12-07), committed as `fe49d94`.**

What was done:
- **The judge** (`crawljudge._keep_by_made_shelf`) holds a crawl book whose best match is a made shelf. This applies to any topic, or none.
  - `_best` tells it through its trace that the best match is a made shelf.
  - The hold reason is "near a shelf the system made, <slug> at <score>", and the verdict has `via` "made-shelf".
  - A book that a shelf of the schema keeps and that is left on `holding` goes back to `default` (see the review record, F1).
- **`record_judged`** takes `via` "made-shelf", with a shelf and no closeness.
- **`holding_books`** gives `judged`, the slug of the newest verdict whose `via` is "made-shelf".
- **`plan`**, after the topic route, sends such a book to that slug if it is still a made shelf (`via` "judged", basis `near-shelf`). Otherwise the book waits, and it is never pooled.
- **The move step's reason** is "the book is on the holding shelf".
- **The approval summary** has the line "Books kept by a shelf the system made".
- **Docs:** `shelf.md`, `crawl-topics.md`, `population.md`, `engine/README.md` and the docstrings are updated.

Verification run, with the repository's `engine/.venv` Python on the uncommitted tree over c9c5f78:
- **Command:** `python -B -m unittest` over test_crawljudge, test_crawlbooks, test_crawlholding, test_crawlmove, test_shelfmake, test_shelfmake_inputs, test_shelfapply, test_crawlshelves, test_crawlrejudge, test_crawlstatus and test_crawlapprove.
- **Before the code:** the new tests gave 10 failures and 3 errors. The F1 test failed with 'holding' != 'default' before its fix.
- **After the code:** 900 tests, OK, run again after the last docstring change.

Not run:
- The chain and soak tests (see "Verification for the plan as a whole").
- No live crawl, because the stop file stays in place.

Not done:
- `test_crawlbooks.py` is unchanged; its test is in `test_crawljudge.py`.
- The engine change voids the crawl approval, so the owner must approve the crawl again.
