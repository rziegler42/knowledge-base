# Place a broad work on a subfield shelf

Status: Completed
Created: 2026-12-29
Candidate: none (the shelves and placement are outside every roadmap; this plan builds the design the owner approved on 2026-12-29 in `shelf.md`, "Placement on a subfield shelf, for a work broader than any topic", after the owner's reading of the books placement leaves on `default`)
Specs: shelf.md, population.md

## Goal

The engine can ask the placement model with a second prompt, `place-2`, that offers three subfields beside the five home shelves; the owner can
answer such a proposal with a subfield and `place-apply` can move the book there; and a command, `place-trial`, measures the new prompt
on two sets of books without writing anything in the library. Everything is as the design in `shelf.md` says: the crawl keeps `place-1`,
proposals of both prompts stay current, and nothing is proposed with `place-2` unless the owner names the books. When the plan is done the
trial has been run once on both sets and its report is ready for the owner to read.

## Scope

- `place-2`: the choice of the three subfields, the prompt, the reader of its answer, the shape of its `placement_proposed` event, and
  `place-propose --prompt place-2`.
- Both prompts current in `placement.is_current`; the shape check `placereview.proposal_ok` takes both shapes.
- `place-review`: the letters A to C, the result kind `subfield`, the path of a subfield; `--accept-picks` leaves out a subfield pick.
- `place-apply`: a move to an offered subfield.
- `place-trial`: the two sets, the report and `--check`.
- `engine/README.md` and the "Built" note in `shelf.md`.

## Non-goals

- Making `place-2` the default of `place-propose`, or the crawl's prompt. The crawl's move (`crawlmove`) is not changed, and nothing the
  crawl does changes; the crawl report, which only reads, learns to name the kind `subfield` instead of calling it unreadable.
- A field or a domain as a target; the shelves the system made in placement; long topic slugs; counts per shelf.
- Proposing `place-2` for any book, or moving any book. The owner decides that after reading the trial's report.

## Assumptions and constraints

- The design is the section of `shelf.md` named above, committed in `bcf57c8`, with two sentences made stricter in the commit that adds
  this plan, after its review: `--prompt place-2` also refuses a run with no book and a crawl book that can still come back to the crawl,
  and the trial's report stays out of the library's own folder too and is cleaned. Where this plan and the design differ, the design wins and
  the plan stops.
- The current code, read at `bcf57c8`: `placement.PROMPT_VERSION` is `place-1`, `ANSWER` reads `[1-5]|none`, `build_prompt` takes exactly
  five shelves, `is_current` checks the prompt (`placement.py:214-221`), and `describe` bounds a prompt by five shelf lines (`:254-257`);
  `placereview.proposal_ok` takes the kinds `shelf`, `none`, `malformed` and `error` and five shelves (`placereview.py:50-72`),
  `_confirmation_ok` takes any slug of the schema (`:78-91`), `_path` calls a slug with no ancestors a custom shelf (`:162-167`), `_ask` reads
  `[1-5]` (`:220`); `placeapply._to_record` and `_judge` require `schema.home` and the five offered (`placeapply.py:120-184`); `crawlmove` asks
  `placement.propose` for one book and moves only a `shelf` answer to a home shelf (`crawlmove.py:170, 231-241`); `crawlreport.PROPOSAL_KINDS`
  calls any other kind unreadable (`crawlreport.py:32, 223-230`); `crawlbooks.live` drops a `crawl_rejected` with a later `crawl_rejudged`
  and a `crawl_held` with a later `crawl_released`, and nothing undoes `crawl_unplaced` or `reshelved` (`crawlbooks.py:88-95`).
- Two existing tests pin that another prompt is not current: `test_placement.py:509` (the value `place-2` among those for which
  `_is_current` is false) and `:528-533` (`test_another_prompt_version_is_not_current`, with `place-2`). Increment A changes them to the
  version `place-0`, as `test_crawlmove.py:525` already uses; every other existing test passes unchanged.
- `shelfmatch.place` gives a subfield ranking of five (`shelfmatch.py:155-156`), and every subfield has a vector; the closeness of a parent
  subfield that is not in those five is its cosine to the book's vector, which A adds as a small function of `shelfmatch`.
- The library is under the store's `bulk_root` (`store.py:58`), apart from the index root; the trial refuses a report path under either.
- The fixed models are unchanged: `qwen3-embedding:4b` and `gemma4:12b`. The trial calls them on the owner's model server, as
  `place-propose` does; `wb run ask-ollama check` is run first.
- Engine edits void the crawl's approval. Each increment is built in a git worktree and committed there, then copied to the main tree
  when no crawl run is under way, under the crawl's run lock, and committed in main through the commit helper. The owner runs
  `crawl-approve` once, after the last engine increment. From the first copy until then the crawl's runs refuse.
- The tests are run from the root of the tree being tested with the main tree's pinned environment and `KB_CONFIG_DIR` set to an empty
  folder: `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.<module> ...`,
  written `PY` below.

## Completion criteria

1. A `place-2` proposal offers the five home shelves and three subfields chosen by the design's rule, and its answer is read strictly.
2. A `place-1` proposal is read, answered and moved exactly as before; the existing tests of the four placement modules, of the crawl's
   move and of the crawl report pass, unchanged but for the two named under Assumptions.
3. The owner can answer a `place-2` proposal with a letter, and `place-apply` moves such a book only to a subfield that its own proposal
   offered; a field, a domain or a slug not offered is refused.
4. `place-propose --prompt place-2` refuses a run that names no book and a crawl book that the crawl has not ended for good (no
   `crawl_unplaced` or `reshelved` in its live events), and `place-review --accept-picks` leaves out a subfield pick.
5. `place-trial` writes one new report at the path given, outside both roots, and nothing in the library: a test shows the library's files
   unchanged.
6. The trial has been run on both sets, and the reports' content hashes and counts, not their paths, are in the Result.

## Increments

### Increment A — The prompt place-2 and its proposals

**Outcome:** `place-propose --prompt place-2` records `place-2` proposals with three subfields; `place-1` stays the default; both prompts are
current; `proposal_ok` takes both shapes.
**Dependencies:** none.
**Affected areas:** `engine/kb/placement.py`, `engine/kb/shelfmatch.py` (the cosine of one shelf), `engine/kb/placereview.py`
(`proposal_ok` only), `engine/kb/crawlreport.py` (`PROPOSAL_KINDS`), `engine/kb/__main__.py` (`place-propose`), `engine/tests/test_placement.py`,
`engine/tests/test_placereview.py`, `engine/tests/test_crawlmove.py`, `engine/tests/test_crawlreport.py`.
**Steps:**
1. Write the tests first: the subfield choice (shared parents first, at most two, a tie to the nearer shelf, a custom shelf with none,
   then the ranking until three, at least one from the ranking, each once, each with its closeness); the prompt's text pinned by example
   with both lists in alphabetical order; the reader (`1`-`5`, `A`-`C`, `none`, each with a reason; anything else malformed); the event's
   `prompt`, `subfields`, `subfield_order` and answer kind `subfield` with its `chosen`; `is_current` true for both prompts and false for
   `place-0`; `proposal_ok` true for a well-formed `place-2` event and false for a subfield not in its list, a field or domain slug, two
   subfields alike, or letters on a `place-1` event; the refusals of `--prompt place-2` with no book named, of a crawl book (any book
   with a `crawl_found` event, a test as broad as the crawl's own `scan_crawl_books` and `_work` or broader) with no terminal event, and of one whose only terminal event is a `crawl_held` or `crawl_rejected` (released or not); a crawl book ended with
   `crawl_unplaced` accepted; `describe` naming the prompt, showing the eight lines and bounding the size by them; a crawl test that the
   crawl's move still asks with `place-1`; the crawl report reading a `subfield` kind as that kind and not as unreadable.
2. Change the two tests named under Assumptions to `place-0`.
3. See the new tests fail, then add `place-2` beside `place-1` in `placement.py` without changing what `place-1` sends or reads.
4. Add `--prompt {place-1,place-2}` to `place-propose`, default `place-1`.
**Verification:** `PY engine.tests.test_placement engine.tests.test_placereview engine.tests.test_crawlmove engine.tests.test_crawlreport engine.tests.test_shelfmatch`.
**Evidence:** the local commit, with the trailer `Plan: 2026-12-29-place-a-broad-work-on-a-subfield-shelf#A`.

### Increment B — The owner's answer to a place-2 proposal

**Outcome:** `place-review` shows the three subfields with their paths and takes `A` to `C`; the answer is recorded with the result kind
`subfield`; `--accept-picks` leaves out a subfield pick under a reason of its own; `place-1` reviews are unchanged.
**Dependencies:** A.
**Affected areas:** `engine/kb/placereview.py`, `engine/tests/test_placereview.py`.
**Steps:**
1. Tests first: the shown lines of a `place-2` book, the subfield path (domain > field > subfield); the letters accepted only on a
   `place-2` proposal; `ok` on a subfield pick; `_confirmation_ok` for the kind `subfield` (a slug of level `subfield`, in its proposal's
   list); `listing` counting subfield answers; `accept_plan` leaving a subfield pick out; the question text for each prompt.
2. See them fail, then make the change.
**Verification:** `PY engine.tests.test_placereview engine.tests.test_placeapply`.
**Evidence:** the local commit, with the trailer `Plan: 2026-12-29-place-a-broad-work-on-a-subfield-shelf#B`.

### Increment C — The move to a subfield

**Outcome:** `place-apply` lists and moves a book answered with a subfield, and finishes a move whose line was not written, only when the
shelf's level is `subfield` and it is in the proposal's own `subfields`; a reason of its own counts any other subfield answer.
**Dependencies:** B.
**Affected areas:** `engine/kb/placeapply.py`, `engine/tests/test_placeapply.py`.
**Steps:**
1. Tests first: a move to an offered subfield, with its preview text and digest; refusals of a subfield not offered, of a field or
   domain slug written into an answer by hand, and of a subfield answer on a `place-1` proposal; the record-only path for a subfield;
   the `place-1` moves unchanged.
2. See them fail, then make the change.
**Verification:** `PY engine.tests.test_placeapply engine.tests.test_placereview engine.tests.test_crawlmove`.
**Evidence:** the local commit, with the trailer `Plan: 2026-12-29-place-a-broad-work-on-a-subfield-shelf#C`.

### Increment D — The trial command

**Outcome:** `place-trial --set none|placed --out PATH [--check]` asks with `place-2` for the books of a set and writes one report, and
nothing in the library.
**Dependencies:** A.
**Affected areas:** a new `engine/kb/placetrial.py`, `engine/kb/__main__.py`, a new `engine/tests/test_placetrial.py`.
**Steps:**
1. Tests first: set `none` (every active book on `default` whose newest answer, to its newest proposal, is `none`, typed and taken by
   `--accept-picks` told apart); set `placed` (100 books drawn with a fixed seed from the active books on a home shelf whose `reshelved`
   move followed a `place-1` proposal to the model's pick, with how each was moved); the report's fields per book, with the seed and the
   size of the population drawn from; every shown text cleaned as `placereview.safe` cleans it (a title or a reason holding an escape
   sequence or a line break); the path refused inside the index root or the `bulk_root`, also through a linked parent folder, when it
   exists, or when it is a link, and the file made new and exclusively; the store opened read only; `--check` sending nothing and naming
   the books it would ask; the library's files, events and shelf fields byte for byte unchanged after a run; the same fixed-model refusals
   as `place-propose`.
2. See them fail, then write the module and the command.
**Verification:** `PY engine.tests.test_placetrial engine.tests.test_placement`.
**Evidence:** the local commit, with the trailer `Plan: 2026-12-29-place-a-broad-work-on-a-subfield-shelf#D`.

### Increment E — The documents, and the trial run

**Outcome:** `engine/README.md` describes `--prompt place-2`, the letters, the subfield move and `place-trial`; `shelf.md`'s design section
carries a "Built" note; the trial has been run on both sets.
**Dependencies:** C, D.
**Affected areas:** `engine/README.md`, `docs/specs/shelf.md` (a "Built" note in the design's section only), this plan's Result.
**Steps:**
1. Write the README sections and the "Built" note.
2. With no crawl run under way, run `wb run ask-ollama check`, then for each set `place-trial --check` and, at once after it,
   `place-trial --set none` and `--set placed`, from the main tree, each writing its report into a folder the owner keeps, outside the
   repository and both roots.
3. Record in the Result the reports' content hashes, the books asked, the counts of picks by kind in each set, and the run's time. The
   reading is the owner's.
**Verification:** read the README and the note against the code of A to D; each report asks the same books, by number and by id, as the
`--check` run just before it named; the counts of picks by kind are read from the reports.
**Evidence:** the local commit, with the trailer `Plan: 2026-12-29-place-a-broad-work-on-a-subfield-shelf#E`.

## Verification for the plan as a whole

Each increment's tests still pass at the end unless a later increment changed their inputs. Increments B to D change modules that A's
tests cover, so after D the tests of `test_placement`, `test_placereview`, `test_placeapply`, `test_crawlmove`, `test_crawlreport`,
`test_shelfmatch` and `test_placetrial` are run once more on the main tree. No wider run is named: the other readers of the changed functions are the crawl's
move and the crawl report, whose tests are among these.

## Risks and sensitive actions

- A wrong gate in `place-apply` could move a book to a shelf the design does not allow. The tests of C name each refusal; a move still
  needs the owner's digest in a terminal.
- A change to `is_current` or `proposal_ok` could make the crawl's move treat a proposal differently. A's crawl tests and the unchanged
  existing tests cover it, and the refusals of A keep a `place-2` proposal off every book the crawl can still work on.
- The trial's report holds untrusted text (titles from the web, model reasons); it is cleaned as `place-review` cleans what it shows.
- The trial sends card texts to the owner's model server in the clear, as `place-propose` does, and takes the server's time while the
  crawl waits for approval.
- The copies to the main tree void the crawl's approval until the owner runs `crawl-approve`.

## Review record

- The plan, before approval, as the owner asked: a reviewer agent (read only) and Codex through the review engine (`gpt-6.1-terra`).
- Codex: 2 rounds of 3. Round 1, three findings, all applied: `--prompt place-2` with no book is refused; the report path is refused under
  the `bulk_root` too and made exclusively; `--check` is compared by the books it names, and pick counts come from the reports. Round 2:
  no findings, converged.
- Reviewer agent: 2 exchanges. Round 1, three blocking and ten other findings, all applied: the two tests that pin another prompt as stale
  are changed to `place-0`; the no-book refusal; a held or rejected crawl book refused too, because it can come back to the crawl; the
  report path and its cleaning; the closeness of a parent subfield; `describe`'s bound; the crawl report's kinds; the order of the final
  run; no untracked path in the Result; `--check` just before each run; citations. Its question on `Candidate: none` is left to the owner.
  Round 2: no blocking findings; three small ones applied (the `shelfmatch` tests run, the crawl report named as only reading, a crawl
  book recognised by any `crawl_found` event).
- Two sentences of the design in `shelf.md` were made stricter to match, and the design says so.

## Deferred work

- Letting the crawl follow subfield picks (the design: a plan of its own).
- The open question of scouts and broad works on a subfield shelf.

## Result

Built in a worktree, one commit per increment, and copied into the main tree under the crawl's run lock with no crawl run under way; each
increment's commit in the main tree holds the same files.

- **Increment A.** `place-propose --prompt place-2`, the subfield choice, `shelfmatch.closeness`, both prompts current, the refusals (no book; a
  crawl book the crawl can still work on, recognised by a `crawl_found` event or, after the review, by `auto_filed` too, since a run that dies
  between filing and recording leaves such a book for the crawl to adopt), the place-2 shape in `proposal_ok`, and the crawl report's kind.
  Verification: `PY engine.tests.test_placement engine.tests.test_placereview engine.tests.test_crawlmove engine.tests.test_crawlreport
  engine.tests.test_shelfmatch`, Ran 489 tests, OK, before and after the review's fixes. The new tests against the code before A: in
  `test_placement` 1 failure and 29 errors, `PlaceTwoShape` 7 errors, the crawl report's test a failure; the crawl's prompt test passes on both,
  as it should (it pins unchanged behaviour). Review: a reviewer agent, 1 round, no blocking findings; applied the `auto_filed` refusal, a stray
  letter on a place-1 answer refused, the refusal tests checking that nothing is sent and that `--check` refuses too, and the module's text.
- **Increment B.** The subfields shown with their paths, letters on place-2 only, `ok` on a subfield pick, `_confirmation_ok` for the kind
  `subfield` (in its proposal's list when given), the counts, and `--accept-picks` leaving a subfield pick out under a reason of its own; the
  place-1 question, lines, accept list and listing are what they were. Verification: `PY engine.tests.test_placereview
  engine.tests.test_placeapply`, Ran 191 tests, OK; A's tests rerun after B, Ran 338 tests, OK. The new class against A's code: 3 failures and
  2 errors. Review: a reviewer agent, 1 round, no blocking findings; applied the `subfield` count of `--list` given only when there is one, and
  the `review` docstring; its note for C (pass the proposal to `_confirmation_ok` in the record-only path) was applied in C.
- **Increment C.** `place-apply` moves a book answered with a subfield only to one of the three its place-2 proposal offered (`_target_ok`),
  for a move and for a record-only line, and counts any other subfield answer under `subfield_refused`; a place-1 list reads as before.
  Verification: `PY engine.tests.test_placeapply engine.tests.test_placereview engine.tests.test_crawlmove`, Ran 289 tests, OK. The new class
  against B's code: 3 errors, 4 passing (they pin refusals that already held). Review: a reviewer agent, 1 round, no blocking findings; applied
  the count of a refused subfield answer under its own reason (it had been counted as unanswered), and a test that named a case the fixture
  cannot build (the fixture schema has three subfields and a proposal offers all three; a subfield not offered is reached through the gate's own
  test and B's answer check).
- **Increment D.** `place-trial`. **The module was written before its tests, against the plan's order**; the tests were then written and run
  against B's code, where they fail at the import, which shows little. Verification: `PY engine.tests.test_placetrial
  engine.tests.test_placement`, Ran 103 tests, OK (the case-spelling test ran: the volume ignores case). Review: a reviewer agent, 2 rounds.
  Round 1, one blocking finding, applied: the report gives each offered shelf's and subfield's closeness and counts the books under 0.45 to
  every shelf, so the design's starting bar can be read from it. Also applied: counts by current answer and by what moved a book, a line per
  book in set `placed` saying whether the pick differs from its shelf; set `none` taken as the newest answer to any proposal of the book, stale
  or not, as the design says; the books left out named and counted by reason; a stop after five failed calls in a row; an unreadable reply's
  line marked as the engine's note; the title as `place-review` shows it; `--check` output cleaned; a damaged move line that no longer stops the
  choice; the report path compared with both roots by device and inode. Round 2, no blocking findings; applied "books to ask" in the head (a
  stopped run's summary says how many were asked) and a refusal when a folder above the path cannot be read. Rejected: a stale shelf answer whose
  shelves a later schema dropped is not read, so an older `none` can stand (answers are judged against the current schema, and it needs a schema
  change in between); and the path `--check` prints is cleaned and can differ in shown form from the real one (display only, the owner's own
  argument).
- **The plan as a whole.** After D, on the main tree: `PY engine.tests.test_placement engine.tests.test_placereview engine.tests.test_placeapply
  engine.tests.test_crawlmove engine.tests.test_crawlreport engine.tests.test_shelfmatch engine.tests.test_placetrial`, Ran 620 tests, OK; the
  main tree's `engine/` was then the same as the worktree's commit of D. The copies voided the crawl's approval, and the owner ran `crawl-approve`
  again, which succeeded. The crawl loop was stopped (`crawl.stop`) for the copies and the trial, on the owner's word.
- **Increment E.** The README's sections "A broad work on a subfield shelf" and "The trial of `place-2`", the count of `place-apply`'s reasons
  (17) and its new reason, and a "Built" note in the design's section of `shelf.md`, which names the builder's choices. Verification: read
  against the code of A to D as committed. The trial, from the main tree at commit `edf4835`, with no crawl run under way: `wb run ask-ollama
  check` (the server on the owner's network, plain http, unauthenticated; the measured models present), then for each set `place-trial --check`
  and at once the run, each report written new into a folder the owner keeps outside the repository and both roots.
  - Set `none`: population 169, one left out with no summary, 168 asked (155 answers taken by `--accept-picks`, 13 typed); the report asked the
    same 168 books, by number and by id, as the `--check` just before it named. Picks by kind, read from the report: subfield 118, shelf 15,
    none 35, malformed 0, error 0. Books under 0.45 to every shelf offered: 22, of which given a subfield: 19. 1,739.7 seconds. Report sha256
    `ef3cc655459052b4fe9fb61547d929831e1742cfabbfdfb57809d05d6b9b65f0`.
  - Set `placed`: population 4,400, 100 drawn with the seed 20261229 (89 moved by the crawl, 11 by `--accept-picks`), none left out; the report
    asked the same 100 books as its `--check` named. Picks by kind: shelf 94, subfield 5, none 1, malformed 0, error 0. Picks that differ from
    the book's shelf: a shelf 7, a subfield 5. Books under 0.45 to every shelf offered: 3, of which given a subfield: 0. 1,151.8 seconds. Report
    sha256 `83286fb0fe9fd6bbe9ed7e2d2cf2aae34bf67891227f3a1ce9992af1c8789380`.
  - The reading is the owner's. Against the design's starting bar, the counts alone say: in set `none`, 19 of the 22 books under 0.45 got a
    subfield, where the bar allows one in five; in set `placed`, 5 of 100 changed from a topic to a subfield, at the bar's limit. Whether each
    subfield pick is right is not in the counts. Until the owner accepts the result, nothing is proposed with `place-2`.
- **Not done.** Nothing is proposed with `place-2` and no book was moved: that waits on the owner's reading of the two reports.
