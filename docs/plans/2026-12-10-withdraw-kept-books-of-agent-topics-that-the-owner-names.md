# Withdraw kept books of agent topics that the owner names

Status: Completed
Created: 2026-12-10
Candidate: none (a correction that follows from a finding: the floor on closeness to the topic weeds only the books judged from now on, and the sample of 2026-12-10 found kept books of agent topics that are off topic)
Specs: crawl-topics, population

## Goal

An owner-run command, `withdraw-kept`, puts away kept books of agent topics that the owner names and that are under a closeness to their topic that the owner gives. The books leave the search, the card queue and the placement steps, and stay on disk. The command lists first and moves only on the digest of what was listed, in the owner's terminal, as `rejudge-rejected` does in the other direction. When the plan is done, the owner can put away the 11 off-topic books found on 2026-12-10, and the crawl and the readers of books treat a withdrawn book as put away.

## Scope

- A command `withdraw-kept --book ID [--book ID ...] --below N [--digest D]` (`kb/crawlwithdraw.py`, registered in `kb/__main__.py` beside `rejudge-rejected`). Without `--digest` it lists and writes nothing. With it, and in the owner's terminal, it moves.
- A book is listed only when: the crawl filed it; its state is `active`; its `crawl_found` topic is an agent topic of the store; it has a kept verdict (`crawl_judged` with `ok` true), a terminal event (`reshelved`, which every kept book that has its card and its shelf carries, and which no crawl step acts on: `crawlbooks.crawl_books` leaves a book with a terminal event out of every step) and no rejection in force; it has no `crawl_withdrawn` event, or has one and is still `active` (a book **to finish**, listed as such); its converted text can be read; and its closeness to its topic or to one of the topic's test questions (the number `topicsample.closeness` gives, as the floor measures it) is under `N`. A named book that fails any of these is listed as skipped with the reason, and is never moved.
- A move, for each book, in this order: the event `crawl_withdrawn` (the closeness, the number `N` and a reason that begins `closeness to its topic 0.xxx is under 0.xxx` and ends `withdrawn by the owner`, so that `crawl-topic books` shows its fixed sentence); the queue row of the book from `kept` to `rejected` with the same reason (`crawlstate.reject_kept`, the one way a kept row changes), because `crawl-topic books` and the crawl report read the queue row and not the book's events; and last the state `removed` (the state `index.INACTIVE` already treats as out of the search). A step already done is skipped. A stop at any point leaves an `active` book with the event, which is listed as to finish and which a second run finishes from the step it lacks; the book stays in the search until the state is written, so nothing is hidden before it is recorded.
- The command takes the crawl's run lock for the whole move and refuses while a crawl run holds it. The digest covers the sorted ids and `N`.
- The readers that name a book's outcome show a withdrawn book as put away, not as kept. `crawl-topic books` reads the queue row, which the move sets to `rejected`, so it needs no change; the crawl report has two readers: its count of the judge lines that say `ok` in the log is history and is not rewritten, so it keeps counting the book as judged in on the day it was, and shows the withdrawal as a rejected row of the day it was made (an accepted limit, written in the spec); and `crawlreport.book_facts` lists a book from its `reshelved` event as moved, which is changed in Increment B so that a book with a `crawl_withdrawn` event is listed under its own `withdrawn` list and total and not as moved, in the report of any day; `topic-sample` reads the book's events and its candidates, and is changed in Increment B to leave out a book whose state is not `active`. Increment A checks that this list is complete.
- The spec and README text (Increment C).

## Non-goals

- Choosing which books to put away: the owner names the ids. The command never picks a book by its own measure, and it cannot move a book that is not under `N`.
- Putting away a book of a seed topic, a book with no topic, a book that is not a crawl book, or a book on `holding`. Those are left alone.
- Deleting a file of a book, its card or its events. A withdrawn book can be put back by a later command, which this plan does not build.
- Weeding by the floor automatically after the fact, and the 28 books of the sample that were not examined. The owner can name any of them.
- Any change to the judge, the floor or the plan keys.

## Assumptions and constraints

- Every book the sample found is `active`, with the events `filed`, `crawl_found`, `crawl_judged`, `placement_proposed` and `reshelved` (read on 2026-12-10 for three of the 11: `01M9AGPVYHE1M650TB8G5PXFGP`, `01M9DVS634QZGRAVWFVDV94BYY`, `01M9DHN9X6PWBY23Y2TTXVRQYA`). `reshelved` is terminal, so `crawlbooks.weed` refuses these books; the command writes its own event and does not use it.
- The state `removed` is read by `index.forget_inactive` (the book leaves the search at the next crawl step that calls it) and by every command that walks the active books. Whether a card queued for a removed book is skipped is a check of Increment A, not an assumption.
- The embedding calls go to the server `ned` on the owner's network, in the clear, as `topic-sample` and `rejudge-rejected` already do: one call for each book and one for each topic. `wb run ask-ollama check` is run first.
- The engine changes, so the approval of the crawl is void until the owner approves it again at a terminal. The crawl must be stopped (the stop file) before the engine files are copied into the main checkout.
- Work is built in a worktree and copied to `main` with the crawl stopped; commits go through the commit helper.

## Completion criteria

1. `withdraw-kept` lists the named books that qualify, with their topic, title, extract and closeness, and the books that do not, each with a reason, and writes nothing.
2. With the digest of that list, in a terminal, it writes `crawl_withdrawn` and sets `removed` on exactly the listed books, refuses a changed list, a missing or malformed digest, a held run lock and a call outside a terminal, and moves no book that is not under `N`.
3. A second run on a book that has the event but is still `active` is listed as to finish and finishes it, and a book that is `removed` is not listed again.
4. A withdrawn book is out of the search and of the card queue, and `crawl-topic books` and `topic-sample` do not show it as kept (its queue row is `rejected`). The crawl report keeps its historical judge lines, as said in the Scope.
5. The spec and both READMEs describe the command; `wb run code-work check` finds no problems; the tests named below pass.

## Increments

### Increment A — The listing

**Outcome:** `python3 -m kb withdraw-kept --book ID ... --below N` lists, read only, what a move would do, with a digest, and shows how each reader treats a book in state `removed` with the event.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlwithdraw.py` (new), `engine/kb/__main__.py` (the command), `engine/tests/test_crawlwithdraw.py` (new), and a read of every reader of `crawl_judged` and of the queue row for a removed book (`crawl-topic books`, `topic-sample`, the crawl report, `cards-queue`, the move and shelf steps and the index step).
**Steps:**
1. Write the tests first (a store with kept and weeded and held books, an agent topic, a seed topic, a fake embedding): a qualifying book is listed; a kept book with no terminal event (it is skipped with the reason that it is not yet shelved), a book of a seed topic, one with no topic, a weeded one, one on `holding`, one already withdrawn, one with an unreadable text, one over `N` and one not named are each skipped with their reason or not listed; the digest changes with the ids and with `N`; the listing writes nothing (the book files and events are unchanged, byte for byte); a model failure is refused with nothing written. See them fail.
2. Write `crawlwithdraw.gather`, `listing` and `command` after `crawlrejudge`, reusing `topicsample.closeness`, `topickeep.load` (for the topics only) and `crawljudge.converted_text`. The closeness is the one the floor measures. `--below` must be a number from 0 to 1 and `--book` is 1 to 50 ids of the form the store gives.
3. Register the command in `__main__.py` with its help text, beside `rejudge-rejected`; it needs a model call, so it reads the entry of `place-embed` as `rejudge-rejected` does.
4. Read, and record in the plan's Result, how each reader of `crawl_judged` and of the queue row treats a book with state `removed`, a rejected queue row and a `crawl_withdrawn` event that follows `reshelved`. The reviewer found the readers that require `active` (the card queue, the move and shelf steps, placement) skip it, and `topic-sample` does not. Change nothing in them in this increment.
**Verification:** `python -m unittest engine.tests.test_crawlwithdraw`, then `test_crawlrejudge`, `test_topicsample` and `test_agenttopics` (the modules whose helpers it reuses). The new tests are shown failing first. A real listing on `ned` after `wb run ask-ollama check`, with the ids of the 15 books that `topic-sample --limit 200` printed under 0.50 on 2026-12-10 (the owner names them; the ids are not in a tracked file), shows the 11 off-topic ones.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names#A`.

### Increment B — The move and its readers

**Outcome:** with the digest, in the owner's terminal, the command moves the listed books, and the readers that A found reading a withdrawn book as kept now show it as put away.
**Dependencies:** Increment A.
**Affected areas:** `engine/kb/crawlwithdraw.py`, `engine/kb/crawlbooks.py` (`record_withdrawn`, the event name), `engine/kb/topicsample.py`, `engine/kb/crawlreport.py`, the other readers A named, and their tests.
**Steps:**
1. Write the tests first: the move writes the event, the queue row and then the state for exactly the listed books; a changed list, a missing or malformed digest, a held run lock, no terminal, and a book that changed since the list are each refused or skipped with nothing else written; a stop after the event, and a stop after the queue row, are each finished by a second run, which lists the book as to finish, and in each case a crawl step run in between (the card, propose and move steps) does not act on the book, because it has a terminal event; a withdrawn book is not listed again and is out of the search after `forget_inactive`. See them fail.
2. Write `crawlbooks.record_withdrawn` (one event; false and nothing written for a book that has a rejection in force, has the event already or was not filed by the crawl) and `crawlwithdraw.apply`, which takes the run lock, lists again, compares the digest, and moves as in the Scope; for a book to finish it skips the steps already done (the event, a rejected row) and goes on.
3. Change `topic-sample` to leave out a book whose state is not `active`; change `crawlreport.book_facts` so that a book with `crawl_withdrawn` is added to a `withdrawn` list (and a `withdrawn` total) and not to `moved`, and the report text says how many were withdrawn, with a `test_crawlreport` case that builds the report of the book's original day after a withdrawal; and change each other reader A found reading a withdrawn book as kept, with a test each; leave the others as they are.
**Verification:** `python -m unittest engine.tests.test_crawlwithdraw`, then the modules of the readers changed and of `crawlbooks` and `crawlstate`: `test_crawlbooks`, `test_crawlstate`, `test_crawltopics`, `test_topicsample`, `test_crawlreport` (its two failing BuildTest tests on `main` are on the todo list and are named, not fixed). No full suite; the risk outside the tested area is a reader of the book events that this plan did not find, which A's read is meant to find.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names#B`.

### Increment C — The spec and the READMEs

**Outcome:** the spec and READMEs say what `withdraw-kept` does, its limits and how to run it.
**Dependencies:** Increment B.
**Affected areas:** `docs/specs/crawl-topics.md`, `docs/specs/population.md` (a sentence), `engine/README.md`, `README.md`.
**Steps:**
1. In the spec, add a bullet marked `[agreed]` for the command (the owner's naming of ids, the bound `N`, the owner's terminal and digest) and one marked `[builder]` for the event and the state.
2. In `engine/README.md` and `README.md`, describe the command and how to run it: stop the crawl or wait for the lock, list, read, run with the digest.
**Verification:** `wb run code-work check` after each edit; the reviewer agent reads each statement against the code.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands. After C, the tests of Increments A and B are not rerun, because C changes only documents. The owner's own run is separate: a listing of the 11 books, a read, and the move with the digest in a terminal. Not run by the plan: the whole suite, and a crawl run after the engine change (the owner approves the crawl again first).

## Risks and sensitive actions

- **A mistaken move:** the owner names the ids and reads the list before the digest; the command moves only books under `N`, so a wrong id above it is refused. The state `removed` and the event are written and nothing is deleted; no command that puts a book back is built here, so a mistake needs a small command later (the todo list records it).
- **The model server:** the command sends the text of each named book (its first 1,500 characters) and the topics' texts to `ned` in the clear on the owner's network, as `topic-sample` does.
- **A reader of the events:** a reader that treats `crawl_judged` with `ok` as the whole truth about a book would show a withdrawn book as kept. Increment A reads the readers and B changes the ones that do; one this plan did not find is the residual risk.
- **A hand on the index root:** anything that can write the book's events can write `crawl_withdrawn`; the command trusts the store, as the other owner commands do. No new surface reads a name that an agent picks.
- **A security review:** the command writes to the store and reads ids from the command line. The owner decides whether to ask for one; the plan does not run it.

## Review record

**`reviewer` agent (one exchange).** Two blocking findings, both verified and applied: (1) the recovery order left a half-done book that the plan's own listing rules skipped, so the plan now lists an `active` book with the event as one to finish and writes the event, then the queue row, then the state; (2) the command was to be registered in `kb/cli.py`, which does not exist, and is registered in `kb/__main__.py`. Not blocking, applied: `crawl-topic books` and the crawl report read the queue row, so the move sets it to `rejected` with `crawlstate.reject_kept`, and `topic-sample` is changed to leave out a book that is not `active`; the source of the 15 ids is named. The reviewer confirmed that the readers that require an `active` book (cards, move, shelf steps, placement) skip a removed book, and that `append_event` accepts the new event name.

**Codex (review engine, kind plan, key `plan-bf410d2728a6c3ec`, 3 of 3 rounds).** Round 1: R1-F1 (a crash between the writes could let a crawl step act on the book) was applied by requiring a terminal event in the listing and testing the steps in between; R1-F2 (the crawl report counts historical judge lines) was applied by naming that limit and narrowing criterion 4. Round 2: R2-F1 (`crawlreport.book_facts` lists the book as moved from its `reshelved` event) was applied by giving a withdrawn book its own list and total in the report. Round 3 found nothing meaningful and converged.

**Left for the owner:** approval of the plan, and after the work the owner's own acts: approve the crawl again at a terminal, and run the listing and the move with the ids chosen.

## Deferred work

- A command that puts a withdrawn book back.
- The 28 books of the sample of 2026-12-10 that were not examined, and the books judged since: the owner names any of them with the same command.

## Result

### Increment A — The listing (committed with the trailer `Plan: …#A`)

**Done.** Built in the worktree `withdraw-kept`, copied to the main checkout with the crawl stopped (the stop file was made at the owner's word to implement, and `crawl-status` showed no run and no lock before the copy), and then edited in the main checkout while it stayed stopped. New: `engine/kb/crawlwithdraw.py` (`gather`, `listing`, `command`; the ids are checked with `ids.check_id`) and `engine/tests/test_crawlwithdraw.py` (15 tests). Changed: `engine/kb/__main__.py` (the parser entry and the dispatch of `withdraw-kept --book ID ... --below N`, which opens the store read only). A named book that fails a rule is skipped with a reason: not filed by the crawl, not active, withdrawn already, not of an agent topic, a rejection in force, no kept verdict, not shelved yet, on the holding shelf, text unreadable, or not under the bound.

**Verification as run** (Python from `engine/.venv`, `python -m unittest engine.tests.<module>`): `test_crawlwithdraw` 15 tests OK with `-W error::ResourceWarning`; `test_crawlrejudge`, `test_topicsample` and `test_agenttopics` together 184 tests OK. The new tests were written first and failed because the module did not exist. Not run: the whole suite, and a real listing on `ned` (it needs the ids of the books; the owner names them, and the listing runs once the plan is done and the crawl approved again).

**Step 4, how each reader treats a withdrawn book** (state `removed`, a rejected queue row, `crawl_withdrawn` after `reshelved`), read in the code:
- Skip it, no change: `crawlcards` and `crawlmove` (both go through `crawlbooks.crawl_books`, which needs state `active` and no terminal event), `cardqueue`, `placement`, `shelfmake` and `crawlstatus` (they need `active`); the search and `index.forget_inactive` (`index.INACTIVE` holds `removed`); `crawlsteps._ready_for_the_judge` (only a guard that a verdict exists).
- `crawl-topic books` (`agenttopics.books`) and the crawl report's queue counts read the queue row, which Increment B sets to `rejected`.
- **Reads it as kept, to change in Increment B:** `topicsample.candidates` (it does not look at the state, so a withdrawn book stays in the sample as kept) and `crawlreport.book_facts` (it lists the book as moved from its `reshelved` event). **A correction to the plan's wording for B:** the plan says `topic-sample` leaves out a book "whose state is not `active`"; that would also drop the weeded books the sample takes as rejected, so B leaves out a book that has a `crawl_withdrawn` event, which gives the outcome the plan states.

**Review.** `reviewer` agent (one exchange): no blocking finding. Applied: the ids are checked with the store's own `ids.check_id` (the first regex was looser); a book on `holding` is skipped with its own reason and a test (it was skipped before only incidentally as not shelved). Not applied, noted: the order of the reason checks differs from the plan's list and changes only which reason is shown; `Keeper.closeness` raises `ValueError` when a topic's text and its questions are all empty after cleaning, which `topic-sample` and `rejudge-rejected` share and this increment did not add. Codex (review engine, kind increment, key `increment-5b6f1df5406db0c9`, 2 of 3 rounds): round 1 found that the holding exclusion ran only when the book also lacked `reshelved`, applied by checking the shelf for every book and adding a test; round 2 found nothing meaningful and converged.

### Increment B — The move and its readers (committed with the trailer `Plan: …#B`)

**Done.** Built in the worktree `withdraw-kept` and copied to the main checkout with the crawl still stopped; the last two fixes were made in the main checkout. Changed: `engine/kb/crawlbooks.py` (`WITHDRAWN`, `record_withdrawn`), `engine/kb/crawlwithdraw.py` (`apply`, `command` with `--digest` and the owner's terminal), `engine/kb/__main__.py` (the `--digest` option; the store is opened for writing only with a digest), `engine/kb/crawlreport.py` (`book_facts` gives a withdrawn book its own list and total instead of `moved`; the report prints "Withdrawn by the owner"; the cut-list notice names it), `engine/kb/topicsample.py` (a book with a `crawl_withdrawn` event is left out), and the tests of those modules (`test_crawlwithdraw` 28, `test_crawlbooks` class `Withdrawn`, `test_crawlreport`, `test_topicsample`, `test_agenttopics`). The move writes the event, then moves the queue row to `rejected` with the same reason, then sets the state `removed`; a stop after the event or after the row is finished by a second run, which lists the book as to finish (tested for both). **Two choices that the plan did not spell out:** (1) `topic-sample` leaves out a book with the event rather than one whose state is not `active`, the correction recorded under Increment A; (2) before it writes anything for a book, `apply` reads the book's queue row and skips the book when the row is no longer `kept` (for a book to finish: no longer `kept` or `rejected`; for a book that `rejudge-rejected` rescued: no longer `kept` or `rejected`, because that command leaves the row rejected on purpose), so the row and the book cannot part (codex, tested three ways); (3) a book to finish is finished even if its remeasured closeness has moved to the bound, because its event says it was under the bound when the owner put it away, and stranding it would leave it in the search while the report lists it as withdrawn (the reviewer's finding; tested).

**Verification as run** (Python from `engine/.venv`, `python -m unittest engine.tests.<module>`, in the main checkout): `test_crawlwithdraw` 28, `test_crawlbooks` 60, `test_crawlstate` 90, `test_topicsample` 23, `test_crawltopics` 46, `test_crawlrejudge` 26, `test_agenttopics` 137: all OK. `test_crawlreport` 162 tests, two failures, `test_the_fixture_has_every_step_and_outcome_of_the_spec` and `test_the_lines_by_step_and_outcome` in `BuildTest`, which fail the same way on the main checkout without this change (they are on the owner's todo list). Not run: the whole suite, and a real move on `ned` (the owner names the books and runs it in a terminal once the crawl is approved again).

**Review.** `reviewer` agent (one exchange): no blocking finding. Applied: the stranded to-finish book above, and the cut-list notice now names the withdrawn list (a test each). Codex (review engine, kind increment, key `increment-2a77cf0071bfb2f9`, 3 of 3 rounds): round 1 found that `apply` ignored a queue row that was no longer `kept` and removed the book anyway, applied with two tests; round 2 found that a book rescued by `rejudge-rejected` keeps a `rejected` row and would be skipped, applied with a test (its second claim, that `record_withdrawn` reads historical rejections, is wrong: it reads the live events through `_names`, and a rescued book passes); round 3 found nothing meaningful and converged. Not applied, noted: `record_withdrawn` checks a rejection, a repeat and a book the crawl filed, and relies on `apply` for the state, the shelf and the verdict (it has one caller); a book with the event that is still `active` already shows as withdrawn in the report.

### Increment C — The spec and the READMEs (committed with the trailer `Plan: …#C`)

**Done.** `docs/specs/crawl-topics.md` (an `[agreed]` bullet for the command and a `[builder]` bullet with the listing rules, the order of the three writes, recovery, the readers and the accepted limit that the report keeps the judge line of the day the book was kept; the floor bullet now points to the command for the books kept earlier), `docs/specs/population.md` (one sentence), `engine/README.md` (the bullet "Kept books the owner puts away") and `README.md` (the command form and the list, read, digest sequence).

**Verification as run:** `wb run code-work check` (115 plans, no problems), after each edit. No engine test was needed because no code changed; the tests of Increments A and B stand.

**Review.** `reviewer` agent (one exchange): no blocking finding; three not blocking, applied: the listing rules now name every rule of the code (the crawl filed the book, its text can be read), the how-to sentence became a description, and `crawl-topic books` is said to show a removed book. Codex (review engine, kind increment, key `increment-0b565f9c148bf35c`, 2 of 3 rounds): round 1 asked the root README to give the operating sequence, applied; round 2 found nothing meaningful and converged.

### Whole plan

All three increments are committed, and every completion criterion holds with the evidence above: 1 and 2 by the listing and move tests (`test_crawlwithdraw`, 28 tests), including a move refused for a bad or changed digest, an empty list, a held run lock and no terminal; 3 by the two stop-point tests; 4 by the tests of `crawl-topic books`, `topic-sample` and the report (the report's two failing `BuildTest` tests were failing on the main checkout before this plan and are on the owner's todo list); 5 by the documents and the plan check. **Not done, left to the owner:** approving the crawl again at a terminal (the engine changed, so its approval is void), removing the stop file, and the listing and the move themselves, with the ids the owner names. No real listing or move was run on `ned`.
