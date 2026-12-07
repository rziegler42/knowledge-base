# Assign a held book to an existing shelf only when the book itself is near it

Status: Completed
Created: 2026-12-07
Candidate: none (a correction that follows from a finding of the first live run of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`)
Specs: docs/specs/shelf.md, docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

A book that the judge kept by its topic, because no shelf was near it, is never sent to a shelf it is not near itself, and a topic never gets a second shelf. When the plan is done:

- the shelf step compares a book on `holding` only with home shelves (the `topic` and `custom` levels of the schema, as the judge does) and the shelves the system made, never with a subfield, field or domain shelf;
- a book goes to a home shelf of the schema, or to a made shelf of another topic, only when that book's own closeness reaches `shelf_near`; a group's mean vector never sends books to such a shelf;
- a book whose topic already has a shelf the system made goes to that shelf, whatever its closeness; with two such shelves, the nearest; a book with no topic never matches one;
- in one pass, a topic makes at most one shelf;
- the two books that the first live run sent to the wrong shelf are back on `holding`, each with a line that says so.

## Scope

- `shelfmake.plan` and `shelfmake.shelf_vectors`, a function of `libshelves` that answers each made shelf's topic, the shelf step's call, and their tests.
- One owner-approved correction of the library: two books moved back to `holding`.
- The sentences of `shelf.md`, `crawl-topics.md`, `population.md`, `engine/README.md` and the docstrings and comments that describe the near-shelf rule.

## Non-goals

- Changing the numbers `shelf_near` (0.45) and `shelf_group_closeness` (0.6), or measuring them.
- An undo command for shelf moves.
- A rename of a shelf.
- Any change to the judge.

## Assumptions and constraints

- **The owner's direction (2026-12-07).** Asked after the reviews of this plan, the owner chose: (1) a held book goes to a shelf of the schema only when the book alone is near it, and a group's mean never sends books there; (2) once the system has made a shelf for an agent topic, any later book of that topic goes to it, whatever its score, the nearest of two if there are two, and a book with no topic never matches. This narrows point 4 of the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` ("a shelf ... that is near the books") and changes the `[agreed]` sentences of `shelf.md` and `crawl-topics.md` that say "a book or a group near a shelf ... goes to that shelf". Its cost, accepted with it: a group of books that together match a dormant topic shelf of the schema, though none alone does, gets a custom shelf of its own instead of activating the dormant one. Whether the decision needs a superseding record is asked of the owner in Increment A, step 4.
- **What happened (2026-12-07, run `20261207T150027Z`).** Three rescued books of the calibration topic (the HandWiki and SAS pages on the Brier score, and the paper on proper scoring rules for LLM forecasting) were on `holding`. The shelf step moved the SAS page and the LLM paper to `financial-distress-and-bankruptcy-prediction`; the third, whose card failed, was counted as waiting. The `shelf` line read `made 0, moved 2, recorded 0, assigned 2, waiting 1`.
- **The cause is inferred, not shown.** The shelf step embeds the same text as the judge (`crawljudge.embedded_text`) with the same entry, and the judge had scored each book from 0.41 to 0.449 against its best home shelf, which is why they were weeded. The log line counts the assignments of step 1 (a book alone) and step 5 (a group's mean) together, and both write the basis `near-shelf`, so it does not say which step took them. The group route fits best: a book counted as waiting can only be one held back from an assignment of its group, and the mean of unit vectors that agree on a direction can be closer to a shelf than each of them. Two other routes are not ruled out: a book alone reaching 0.45 against a subfield, field or domain shelf, which the judge never scores but the shelf step does (`shelf_vectors` takes every shelf of the schema), or a small difference between batched and single embeddings. Increment B's dry run prints, for each of the three books, its nearest shelf, its score and the step that took it, before and after A.
- The comparison of a book's topic with a made shelf's topic uses the same transform as the stored row (`shelfapply._topic_field` of `agenttopics.key_of`), so a long topic matches its own row; the stored value `(no topic)`, and a book with no topic, match nothing. Two topics whose keys agree in their first 200 characters would share a shelf; this is accepted as rare.
- Most held books scored under `shelf_near` against every home shelf when judged, and `shelf_near` equals the judge's threshold, so most will make a shelf of their own topic, which is what the decision intends.
- Any change under `engine/kb` voids the crawl approval. The stop file is in place, the crawl does not run, and the owner approves once at the end.
- **Before the crawl runs again, the owner should set the `shelf-name` entry**: after the change, the next pass will likely make a shelf for the three calibration books, and with no entry it is named from the topic's first six words ("Calibration of predicted win probabilities in"). A shelf has no rename. The entry also voids the approval, so both changes are approved together.

## Completion criteria

1. Three books of one topic, each under `shelf_near` against a home shelf of the schema but with a mean over it, make a shelf of their own and are not assigned to it (a test that fails before the change).
2. A book near only a subfield, field or domain shelf is not assigned to it (a test that fails before the change).
3. A book or group whose topic has a made shelf goes to it at any closeness, to the nearest of two, and makes no second shelf; a book with no topic, and a row whose topic is `(no topic)`, match nothing; a long topic matches its own row (tests).
4. Two clusters of one topic that trigger in the same pass make one shelf (a test).
5. A book near a home shelf alone is still assigned to it (the existing tests).
6. The two misplaced books are on `holding`, active, with one `reshelved` line each that names the correction, and a dry plan assigns neither to a shelf of the schema.
7. The specs, the README and the docstrings say the rule as built.

## Increments

### Increment A — The near rule is a book's own, a topic keeps one shelf

**Outcome:** `plan` compares books only with home shelves and made shelves; a book reaches a shelf of the schema, or a made shelf of another topic, only alone; a book or group of a topic with a made shelf goes to it; a topic makes at most one shelf a pass.
**Dependencies:** none.
**Affected areas:** `engine/kb/shelfmake.py` (`plan`, `shelf_vectors`, the module docstring), `engine/kb/libshelves.py` (a new function that answers `{slug: (vector, topic)}`; `vectors_or_none`, which the judge calls, is not changed), `engine/kb/crawlshelves.py` (passes the topics through), `engine/kb/shelfapply.py` (its docstring; the basis `topic-shelf` for the topic route), `engine/kb/crawlplan.py` (the comment of `shelf_near`), `engine/tests/test_shelfmake.py`, `engine/tests/test_shelfmake_inputs.py`, `engine/tests/test_libshelves.py`, `engine/tests/test_crawlshelves.py`, `docs/specs/shelf.md`, `docs/specs/crawl-topics.md`, `docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. Test first, and see each fail: completion criteria 1 to 4.
2. `shelf_vectors` keeps the home levels of the schema (`shelfmatch.HOME_LEVELS`) and the made shelves, with each made shelf's topic.
3. `plan`: first, a book whose topic matches a made shelf goes to it (the nearest of two; `via` topic); then a book near a shelf alone goes to it; the groups of what is left make shelves, and the groups of one topic that trigger in one pass make one shelf. Step 5 (the group's mean near a shelf) goes.
4. Change the sentences of the specs, the README, the docstrings and the comment, and ask the owner whether the decision of 2026-12-06 needs a superseding record for point 4; write one as `Proposed` only on the owner's word.
**Verification:** test_shelfmake, test_shelfmake_inputs, test_libshelves, test_shelfapply, test_crawlshelves, test_crawljudge (it calls `libshelves`), test_crawlstatus (it compares the log's steps with `population.md`); the reviewer reads the change.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-07-assign-a-held-book-to-an-existing-shelf-only-when-the-book-itself-is-near-it#A`.

### Increment B — Put the two misplaced books back on holding

**Outcome:** the SAS Brier score page (`01M95AMD0FF82P05ECGS9H218X`) and the LLM forecasting paper (`01M949NQ74KHG55H7PPC8849C8`) are on `holding` again.
**Dependencies:** A (so that the next pass does not send them back).
**Affected areas:** the two books' root files and event logs in the library; no code.
**Steps:**
1. Show the owner the two books, their shelf and their last lines, and the exact change: shelf `holding`, read back, then one `reshelved` line `{"from": "financial-distress-and-bankruptcy-prediction", "to": "holding", "action": "move", "basis": "owner-correction", "via": "owner"}`.
2. On the owner's word, make the change with a one-off script that uses the store's own calls (`set_shelf`, `append_event`) under the catalog lock, holding the crawl's run lock (`crawlguard.acquire_run_lock`) for the whole write. It refuses a book that is not active, not `auto_filed`, without a `crawl_found` and a `crawl_held_by_topic` event, or whose log cannot take a line. It is safe to rerun, and decides each book from its current state alone: on `financial-distress-and-bankruptcy-prediction` with no correction line, it sets the shelf and then writes the line; on `holding`, with the crawl's `reshelved` line to that shelf as its newest `reshelved` line and no correction line after it (a run stopped between the two writes), it writes only the line; on `holding` with the correction line, it does nothing; anything else it refuses.
3. Read both books back.
**Verification:** each book is active on `holding`, its newest event is the correction line, and `crawl-status` counts it on `holding`; a dry run of `shelfmake.plan` over the books on `holding`, with the vectors the crawl would use, prints for each calibration book its nearest shelf, its score and the step that took it, and assigns none to a shelf of the schema (it sends the texts to the embedding model on `ned`; it is run only on the owner's word).
**Evidence:** the plan's Result records the two ids, the lines written, the read-back and the content hash of the one-off script. There is no code commit; the plan's Result is committed alone.

## Verification for the plan as a whole

B changes no code, so A's recorded tests stand and are not rerun. The chain and soak tests are not run: the change is inside `plan` and `shelf_vectors`, which they do not exercise with books on `holding`.

## Risks and sensitive actions

- **B writes to the library** (two books' shelves and logs). It is the owner's act on the owner's word, with the exact change shown first. A `reshelved` line is terminal; the two books already have one, so their card and index are unaffected, and the next shelf made for them can move them.
- **The engine change voids the crawl approval**, and so does setting `shelf-name`. The owner approves once after both.
- **More shelves will be made.** Held books of a topic that is near no home shelf alone will get a shelf of their own; their names depend on `shelf-name`.
- **A topic's shelf takes any later book of the topic**, however far, by the owner's choice; a topic that drifts keeps one shelf.

## Review record

**Round 1 (2026-12-07): the `reviewer` agent and codex (gpt-5.6-terra, review engine round 1 of 3).**

Both reviewers asked for changes. Two points needed the owner's word, and the owner gave it the same day.

Applied:
- **The near rule (codex R1-F1; agent F2).** The plan changed an `[agreed]` spec sentence and narrowed the decision without the owner's word. The owner chose the "each book alone" rule. The plan now records that direction, its cost and the question of a superseding decision record.
- **Duplicate shelves for one topic (codex R1-F2; agent F3).** A made shelf took a later group of its topic only when the group's mean was near. The owner chose that any later book of the topic goes to it, and that a topic makes one shelf a pass. Tests for both are now in the criteria.
- **Coarse shelves (agent F1).** The shelf step compared books with 282 subfield, field and domain shelves, which the judge never scores. I checked this in `shelfmake.shelf_vectors` and `crawljudge._best`. The shelf step now compares only home shelves and made shelves.
- **Topic matching (agent F4).** Topics now match through the stored row's transform, and `(no topic)` and no topic match nothing.
- **Affected areas (agent F5).** A new `libshelves` function is added, along with `population.md`, `crawlplan.py`, the docstrings and the judge's tests.
- **The cause (agent F6).** The cause is now stated as inferred, with the other two routes named. B's dry run prints each book's nearest shelf, score and step.
- **The correction's guards (agent F7).** B's guards now include `auto_filed`, `crawl_found` and `crawl_held_by_topic`, and B holds the run lock for the whole write.
- **The plan-wide verification (agent F8).** The self-contradiction is removed.
- **The todo citation (agent F9).** The cited todo is removed.

Not applied: none.

**Round 2 (codex, gpt-5.6-terra, round 2 of 3).** One finding, applied: a correction stopped between setting the shelf and writing the line could not be completed by a rerun. Increment B now decides each book from its current state, so a rerun finishes a half-done book and leaves a finished one alone.

**Round 3 (codex, gpt-6.1-sol, round 3 of 3).** No meaningful findings; the review converged.

Left for the owner: approval of the revised plan, and whether point 4 of the decision of 2026-12-06 needs a superseding record. That second question is asked in A, step 4.

## Deferred work

- Measuring `shelf_near` and `shelf_group_closeness` on real groups, once there are some.
- A rename of a shelf the system made.
- An undo command for shelf moves.

## Result

### Increment A (built 2026-12-07, not yet committed)

**Done.**
- `shelfmake.plan` takes `topics`. Its order is: the shelf of a book's topic (`via` topic, the nearest of two); then a book alone near a shelf (`via` book); then groups, which all make a shelf, with the groups of one topic in a pass merged into one. The group-mean assignment is gone.
- `shelfmake.shelf_vectors` keeps only the home shelves of the schema and the made shelves, and also answers the made shelves' topics.
- `libshelves` gains `topic_field`, `NO_TOPIC` and `shelves_or_none`. `vectors_or_none` is now a wrapper over `shelves_or_none` with the same answers. The plan said it would not change; it changed in form only, and the judge's tests pass.
- `shelfapply` moves a book sent by the topic route with the basis `topic-shelf`.
- `crawlshelves` passes the topics through.
- The specs, the README, the docstrings and the comment of `shelf_near` are changed.

**Verification run.**
- The new and changed tests failed before the code change: 5 failures and 16 errors.
- After it: test_shelfmake, test_shelfmake_inputs, test_libshelves, test_shelfapply, test_crawlshelves, test_crawljudge, test_crawlstatus and test_crawlplan, 734 tests, all OK, with `-W error::ResourceWarning`.
- The step test of a later book of a topic at first passed without the topic route, because the fixture's books sit exactly on the shelf. It was changed, and it now fails when the topics given to `plan` are dropped (checked by a mock).
- After the review fixes, test_shelfapply and test_crawlstatus were rerun: OK.

**Review (`reviewer` agent, 1 round, 1 of 6 exchanges): no blocking findings.**
- Applied: 1, the test helper's default `via` was still `group` (now `book`, and the test is renamed); 5, `shelf.md` now says the topic shelf wins over a near shelf.
- Rejected:
  - 2: criterion 2 is tested where the filter is (`shelf_vectors` answers exactly the home shelves), since `plan` is pure and is given only the shelves it may use.
  - 3: recorded above.
  - 4: `gather`'s answer of `topics` is checked by `test_crawlshelves.Real`.
  - 6: a topic key that is not plain after its cut is accepted as rare, as the plan accepts the collision of the first 200 characters.

**Not run:** the chain and soak tests (as the plan says), anything against the real library or the models on `ned`.

**Open for the owner:** whether point 4 of the decision of 2026-12-06 needs a superseding record (step 4).

Committed as `23e9d93`.

### Increment B (done 2026-12-07, on the owner's word)

**What was run.** A one-off script, outside the repository, with SHA-256 `324f4e6f75b20308d4d34d34a418ef4b2c23a32e2813362f38655cdfa7bb4757`.
- It holds the crawl's run lock for the whole run and the catalog lock for each book.
- It decides each book from its current state: move, write the line only, nothing, or refuse.
- Without `--apply` it only reads.

**Before.** Both books were active, crawl-filed and kept by their topic, on `financial-distress-and-bankruptcy-prediction`. The newest line of each was the crawl's `reshelved` move with basis `near-shelf`, at 15:35:50 UTC. The dry run said `move` for both.

**Written** (`--apply`, with the crawl stopped). For `01M95AMD0FF82P05ECGS9H218X` and `01M949NQ74KHG55H7PPC8849C8`: the shelf was set to `holding` and read back, then one line was appended: `reshelved {"from": "financial-distress-and-bankruptcy-prediction", "to": "holding", "action": "move", "basis": "owner-correction", "via": "owner"}`.

**Read back.**
- Both are active on `holding`, and the newest event of each is the correction line.
- A second dry run says `nothing - already corrected` for both.
- `crawl-status` counts 5 books on `holding`.

**Dry plan (on the owner's word, 2026-12-07, at commit `23e9d93`).**

What was run: `shelfmake.ended_topics`, `shelf_vectors` and `holding_books` (which embeds the 5 books' texts with the `place-embed` entry on `ned`), then `plan`, with the owner's crawl plan (`group_min` 3, `wait_days` 30, `near` 0.45, `group_closeness` 0.6). No shelves of the file exist yet, and nothing was written.

Each book's nearest home shelf and nearest coarse shelf:

| Book | Nearest home shelf | Score | Nearest coarse shelf |
|---|---|---|---|
| SAS Brier page | `financial-distress-and-bankruptcy-prediction` | 0.412 | 0.372 |
| HandWiki Brier page | `financial-distress-and-bankruptcy-prediction` | 0.432 | 0.371 |
| LLM forecasting paper | `artificial-intelligence-in-law` | 0.449 | 0.309 |
| Anytime-valid paper | `advanced-statistical-process-monitoring` | 0.429 | 0.324 |
| e-values page | `statistical-methods-and-bayesian-inference` | 0.423 | 0.366 |

The means of the groups:
- The three calibration books: 0.483 to `financial-distress-and-bankruptcy-prediction`.
- The two anytime-valid books: 0.465 to `statistical-methods-and-bayesian-inference`.

**Conclusion: the misplacement was the group's mean, not a coarse shelf.** No book reached 0.45 alone, and none came near a coarse shelf.

The plan's answer under the new rule:
- It assigns none.
- It makes one shelf (trigger `group`) for the three calibration books.
- The two anytime-valid books wait.

Criterion 6 holds.
