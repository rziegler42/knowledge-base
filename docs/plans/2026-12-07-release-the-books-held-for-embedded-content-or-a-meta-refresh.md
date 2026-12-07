# Release the books held for embedded content or a meta refresh, and stop holding for embedded content

Status: Completed
Created: 2026-12-07
Candidate: none (a correction that follows from a finding: the scan's hold for embedded content keeps ordinary pages out of the search)
Specs: docs/specs/population.md

## Goal

A crawl book that the scan held only for embedded content, a meta refresh or both can be released by the owner, so that it is converted, indexed and judged like any other crawl book. New pages are no longer held for embedded content. When the plan is done:

- **The crawl no longer holds for embedded content.** `embedded_content` leaves the default kinds that hold. A meta refresh still holds by default.
- **A command lists the books that can be released, and writes nothing.** `python3 -m kb release-held` lists every crawl book whose hold in force is only for `embedded_content`, `meta_refresh` or both. Each line gives the book's address, its crawl topic, the kinds and its title, cleaned, and the command prints a digest of the list. It reads no page.
- **With the digest, it releases exactly those books.** `--digest D`, in the owner's terminal, puts each listed book back to work. A list that changed since the preview is refused and nothing is written.
- **A released book goes through the crawl's own steps.** It is converted, indexed (so it can be searched) and judged. Then it is carded, proposed and moved, or weeded by the judge, as any book is. Neither the scan step nor the convert step holds it again for the kinds it was released from, and the day's report no longer counts it as held.

## Scope

- `crawlplan.DEFAULT_HOLD` loses `embedded_content`. The sentence of `population.md` on the scan flags says so.
- A new event, `crawl_released`, with the kinds released.
  - `crawlbooks.live` leaves out a `crawl_held` that has a `crawl_released` after it, as it leaves out a `crawl_rejected` before `crawl_rejudged`.
  - The kinds that hold a book are worked out in one place, which takes away the kinds of the book's `crawl_released`. Every caller uses it: `crawlsteps.scan_and_hold` (for a scan done earlier and for a scan made now) and `crawlsteps.convert_and_index` (which holds a book whose hold was never written).
  - `crawlreport.book_facts` reads holds through `live`, as it reads rejections.
- The new module `kb/crawlrelease.py` and its command `release-held` in the CLI. It is built on the shape of `crawlrejudge`: a preview, a digest of the list, the run lock, and a refusal while a crawl run holds it.
- `engine/README.md`, `population.md` (the command, the event, and the `[agreed]` scan-flags sentence) and the `crawlsteps` module docstring, which says that releasing a held book is not built.

## Non-goals

- Releasing a book held for any other kind (`scan_incomplete`, `encrypted`, `embedded_files`, `external_actions`, a failed or skipped scan and the rest), or a book whose hold names one of those kinds as well as one that may be released. Those stay held.
- Changing whether a meta refresh holds new pages: the owner was asked only about embedded content. A meta-refresh page found later is held, and the command releases it when the owner runs it again.
- A hold that depends on which host a frame points to.
- Any change to what the scan finds, or to `script_elements`, `event_handlers` and `pattern_in_binary_data`, which never hold.

## Assumptions and constraints

- **The owner's direction (2026-12-07), given in answer to two questions after a sample of the holds:**
  - The release covers embedded content and meta refresh.
  - The crawl stops holding for embedded content.
  - This changes the `[proposed]` sentence of `population.md` that lists `embedded_content` among the default kinds suggested by the threat review. It is the owner's word on that direction.
  - **It also qualifies an `[agreed]` sentence:** "A book the scan flags is filed, but not carded or moved, and named in the report." A released meta-refresh book is still flagged, and the release sends it on to be carded and moved. The sentence gains "unless the owner releases it with `release-held`". The owner's request to release these books is taken as that word; the owner confirms it when approving the plan.
- **The finding.** Read at commit `ed33351` (2026-12-07) by a read-only script over the library. No engine code was changed and no model was called.
  - 571 crawl books are weeded with `crawl_held`: 467 for `embedded_content` alone, 77 for `meta_refresh` alone, 4 for both, and 23 for other kinds.
  - Of the 467, 236 embed only Google Tag Manager's `noscript` frame.
  - The other embeds are frames with no source (46 pages), the Web Archive's toolbar (36), WordPress widgets (26) and YouTube (22). The rest are buttons and frames of a few pages each.
  - A seeded sample of 12 pages was all on topic and looked like ordinary pages.
- **How a hold works today** (read at `ed33351`):
  - `crawlbooks.hold` writes `crawl_held` (terminal) and then sets the state `weeded`.
  - `finish_weeds` weeds again any active book with a `crawl_held` in force.
  - The scan step runs for every unfinished crawl book. For a book whose scan is done, it holds it again for the caveats of its version that the plan's `hold_kinds` names (`scan_and_hold`, `_hold_kinds`).
  - **The convert step checks too.** `convert_and_index` works out the kinds again from the version's caveats and holds the book itself, for a scan that died before its hold was written. Without the exemption there, a released meta-refresh book would get a new `crawl_held` after its release, which stays in force, and it could never be listed again (found by the review, `crawlsteps.py` 230-235).
  - So a release needs three things, or the book is held again at the next run:
    - an event that supersedes the hold for every reader that goes through `live`;
    - the state set back to `active`;
    - the exemption for the released kinds wherever the kinds that hold are worked out: the scan step and the convert step.
  - A held book is usually one that was never converted or indexed. One held after it was indexed left the index (`index.forget_inactive`) with its `indexed` stage set back to pending, and the convert step copes with both. The next run's earlier work does what is pending.
  - **The converter does not load what a frame points to.** Read at `ed33351`:
    - `extract_std` skips `iframe`, `object` and `embed`. `frame` and `applet` are not skipped, but they hold no text of their own.
    - `extract_traf` parses with `no_network=True`.
    - `convert_run` runs both tools under the sandbox with no network.
- **The order of the release writes (my call, as in `crawlrejudge`).**
  - The state goes back to `active` first, then `crawl_released` is written.
  - A stop between the two leaves an active book with a hold in force. The next run's `finish_weeds` weeds it again, and the command lists it again after that run.
  - A stop after the event leaves a book that the next run takes through its steps.
- **Which books the command lists, all of these:**
  - the crawl filed it, its state is `weeded`, and it has a `crawl_held` in force whose kinds are a non-empty subset of `{embedded_content, meta_refresh}`;
  - it has no other terminal event in force and no earlier release (a book is released once);
  - its `crawl_found` names a plan digest the crawl approved, since `crawl_books` acts only on those.
- **What the list shows (my call).**
  - Per book: the address, the crawl topic, the kinds, and the title from the book's root file.
  - Each is cleaned of control and escape characters (`textutil.clean`) and cut, because a page chose them.
  - **The command reads no stored page.** Parsing about 548 hostile pages in the engine's own process, outside the sandbox the scan and the converters use, would be a new surface. The hosts of the frames were shown to the owner once, by the sample in the finding, and are not needed to release.
  - The digest is of the book ids and their kinds.
- **Volume.**
  - About 548 books would go back to work at once. The next runs convert and judge them, sending one embedding per book to `ned`, then card them within `cards_per_day` (400).
  - They may take a few days to clear, and they count against no fetch ceiling.
  - The judge will weed some, such as redirect stubs and shop listings.
- Any change under `engine/kb` voids the crawl approval, and the owner approves once at the end.

## Completion criteria

1. With no `hold_kinds` set in the plan, a page whose scan finds only `embedded_content` is not held, and one with `meta_refresh` still is. The approval summary lists the kinds that hold without `embedded_content` (tests).
2. `release-held` with no digest lists exactly the eligible books, as the Assumptions define them, and writes nothing. A book held for another kind, a book held for an allowed kind and another kind, a book released once, and a book that is not weeded are not listed (tests).
3. With the digest of the list, each listed book ends `active` with one `crawl_released` (its kinds). A list that changed since the preview, by even one book, is refused before any book is changed, and nothing is written. The command refuses while a crawl run holds the run lock (tests).
4. After a release:
   - `live` leaves out the superseded `crawl_held`, and `finish_weeds` does not weed the book.
   - Neither the scan step nor the convert step holds it again for the released kinds: a released `meta_refresh` book is converted at the convert step under the default plan.
   - Either step does hold it for a kind not released.
   - The day's report does not list it as held.
   (tests)
5. A stop between the state and the event leaves a book that the next run's scan step weeds again, and that the command lists again after that run. A released meta-refresh book is converted, indexed and judged by the steps of a run (tests, one through the chain of a run with fakes).
6. `population.md`, `engine/README.md` and the `crawlsteps` docstring say what the command does and that embedded content no longer holds.

## Increments

### Increment A — Stop holding for embedded content by default

**Outcome:** criterion 1, and the part of criterion 6 on the default.
**Dependencies:** none.
**Affected areas:**
- Code: `engine/kb/crawlplan.py` (`DEFAULT_HOLD`).
- Tests: `engine/tests/test_crawlplan.py`, `engine/tests/test_crawlsteps.py`, `engine/tests/test_crawlapprove.py`.
- Docs: `docs/specs/population.md` (the `[proposed]` list of default kinds in the scan flags).
**Steps:**
1. Test first, and see it fail: the default kinds without `embedded_content`, a page with only that finding not held, and a page with `meta_refresh` held.
2. Remove `embedded_content` from `DEFAULT_HOLD`.
3. Change the spec sentence.
**Verification:** test_crawlplan, test_crawlsteps, test_crawlapprove; the reviewer reads the change; the `security-reviewer` agent reviews it.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh#A`.

### Increment B — The release command, and a release the crawl honours

**Outcome:** criteria 2 to 5, and the rest of criterion 6.
**Dependencies:** Increment A.
**Affected areas:**
- Code:
  - `engine/kb/crawlbooks.py` (`crawl_released`, `record_released`, `live`);
  - `engine/kb/crawlsteps.py` (the kinds that hold a book, less its released kinds, used by `scan_and_hold` at both of its calls and by `convert_and_index`; the module docstring);
  - `engine/kb/crawlreport.py` (`book_facts` reads holds through `live`);
  - the new `engine/kb/crawlrelease.py`;
  - the CLI module that wires `rejudge-rejected` (`release-held` beside it).
- Tests: `engine/tests/test_crawlbooks.py`, `engine/tests/test_crawlsteps.py`, the new `engine/tests/test_crawlrelease.py`, `engine/tests/test_crawlrejudge.py` (it reads `live`), `engine/tests/test_crawlreport.py` and `engine/tests/test_crawlstatus.py` (they read holds).
- Docs: `docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. Test first, and see each fail: criteria 2 to 5.
2. `record_released(store, book_id, kinds)`:
   - It writes `crawl_released` with the kinds, only for a crawl book whose hold in force has exactly those kinds and that has no release yet.
   - `live` leaves out every `crawl_held` before the last `crawl_released`.
3. One function gives the kinds that hold a book: the plan's kinds among its caveats, less the kinds of its `crawl_released`. `scan_and_hold` (a scan done earlier, and a scan made now) and `convert_and_index` both use it. `crawlreport.book_facts` reads holds through `live`.
4. `crawlrelease.listing` and `crawlrelease.release`:
   - the listing and its digest, from the books' events and root files only, every text cleaned and cut;
   - the run lock, with a refusal while a crawl run holds it;
   - **all or nothing at the check:** with the run lock and the catalog lock held, the whole list is made again from the library and its digest compared with `D` before any book is changed. A digest that differs refuses the release, and nothing is written;
   - only then, for each book, the state `active`, then `record_released`. A failure part way through stops the command; what is written by then is finished by the recovery the Assumptions describe, and the command lists the rest again.
5. The command `release-held [--digest D]`, wired beside `rejudge-rejected`.
6. Change the spec (the command, the event, and the `[agreed]` scan-flags sentence), the README and the `crawlsteps` docstring.
**Verification:** test_crawlbooks, test_crawlsteps, test_crawlrelease, test_crawlrejudge, test_crawlreport, test_crawlstatus, test_crawlchain (the chain of a run, with a released meta-refresh book; one of its tests already fails on main on the topic decay counters, and that failure is reported as found and not fixed here); the reviewer reads the change; the `security-reviewer` agent reviews it, including the cleaning of what the listing prints and the converter's handling of frames (`extract_std`, `extract_traf`, `convert_run`).
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands. Increment B does not change what Increment A tested, so nothing is rerun. The soak test is not run: the change adds one event and one command, and the chain test covers a released book's way through a run. After the owner approves the crawl again and runs the release, `crawl-status` and the log of the next runs show the released books converted and judged; that is an observation, not a test.

## Risks and sensitive actions

- **The release lifts a safety hold.** A released page goes to the HTML converter and the index, and then to the models on `ned` as untrusted text, as every page that was never held does. The library stores the page and converts it to text in a sandbox with no network, and the converter does not load what a frame points to (see the Assumptions). If the security review finds that it does, the plan stops.
- **No longer holding for embedded content** lets every new page with a frame through the same way.
- **A security review runs, at the owner's request (2026-12-07).** These two changes move a boundary the scan was put there for.
  - The `security-reviewer` agent reviews the change before each increment is committed: Increment A for the default, and Increment B for the release command, what it prints, and the converter's handling of frames.
  - It runs on a copy, with fake programs and hostile pages.
  - Its findings are judged as a review's are and recorded in the Result.
- **The engine change voids the crawl approval.** The owner approves once after the last increment.
- **About 548 books go back to work at once.** They add model calls to `ned` over a few days, and the judge weeds some.
- **The release is the owner's act, in a terminal, and is not undone by the command.** A released book that should not have been can be weeded with the existing weeding action.

## Review record

**Round 1 (2026-12-07): the `reviewer` agent and codex (gpt-5.6-terra, review engine round 1 of 3).**

Applied:
- **Agent F1, blocking: the convert step would hold a released book again.** `convert_and_index` works out the kinds again. A released meta-refresh book would get a new hold after its release and could never be listed again. The kinds that hold are now worked out in one place, which every caller uses, less the released kinds, and a test checks the convert step.
- **Codex R1-F1: a release could be partial.** The whole list is now rebuilt under the locks and its digest checked before any write.
- **Agent F2: the report counts a released book as held.** `crawlreport.book_facts` reads holds through `live`.
- **Agent F3: the listing would parse hostile pages outside the sandbox and print what a page chose.** The listing now reads no page. It prints the address, topic, kinds and root title, cleaned and cut.
- **Agent F4: the converter was named by the wrong file.** `extract_std`, `extract_traf` and `convert_run` were read, and the Assumptions record that the converter does not load what a frame points to.
- **Agent F5: an `[agreed]` sentence and the `crawlsteps` docstring were not named.** Both are now in scope, and the `[agreed]` change is stated for the owner.
- **Agent F6: small inaccuracies.** Corrected: a held book may have been indexed, a book is listed again only after the next run, the README does not list the kinds, and `test_scan` is dropped from Increment A.

Not applied: none.

**Round 2 (codex, gpt-5.6-terra, round 2 of 3).** No meaningful findings; the review converged.

Left for the owner: approval of the plan, including the qualified `[agreed]` scan-flags sentence (given 2026-12-07, region `b6feadf6`).

**Increment A (2026-12-07): the `reviewer` agent, 1 round, and the `security-reviewer` agent.**
- **Reviewer: no blocking findings.**
  - Applied: the spec sentence said the converter "skips frames and objects", but `extract_std` skips only `iframe`, `object` and `embed`.
  - Not acted on: a redundant line in the new step test, which states the default plan explicitly. It does no harm.
- **Security review: nothing Critical, High or Medium; one Low.**
  - **What was tested:** hostile pages through both extractors, on a copy, in the engine's sandbox profile and outside it under an audit hook, plus a FIFO test of every frame and entity target.
  - **What was found:** nothing loads, fetches or inlines what a frame, object, embed, entity or DTD points to. The plan's stop condition is not met.
  - **Low, applied in the spec:** `extract_std` keeps the fallback text of `applet`, `frameset` and `noframes` as page text. The plan's Assumptions sentence that `frame` and `applet` "hold no text of their own" is too strong, and the spec now says what is true.
  - **Left to the owner** (added to the owner's todo list): whether to add the three tags to `extract_std.SKIP`, which means approving the tool again.
  - **Informational:** a page whose `data:` frame was held only through `embedded_content` now passes, since `javascript_urls` never held by default. Neither extractor decodes or renders it.

**Increment B (2026-12-07): the `reviewer` agent, 1 round, and the `security-reviewer` agent.**
- **Reviewer: no blocking findings.**
  - Applied, F1: the `crawlbooks` module docstring now names `crawl_rejudged` and `crawl_released` as the events that supersede a terminal event before them.
  - Applied in the Result, F3 and F4: all three test failures that also fail on `2e1b3e5` are recorded, and Increment A is marked committed.
  - Not acted on, F2: if `record_released` raises, the book is left active with its hold in force. This is the recovery the Assumptions describe, and a test covers it; the scan step calls `finish_weeds` first, so the test of `finish_weeds` stands for it.
  - Noted, not a finding: a release exempts the book from its released kinds for good, a later version included, as criterion 4 asks.
- **Security review: nothing Critical, High or Medium; one Low.**
  - **What was tested, on a copy:** a hostile title and topic (an OSC 8 escape, BEL, U+202E, C1 CSI, a zero-width space, CR/LF, more than 400 characters) through the listing and `json.dumps`, which left no control, bidi or zero-width character; the kind checks of `record_released`; the binding of the digest; a released book still held for a kind not released at either step. The listing reads no stored page.
  - **What was read:** only the HTML scanner emits the two kinds; `extract_std` ignores a meta refresh and skips iframe, object and embed; `extract_traf` parses with `no_network`; the converter runs in a sandbox that denies the network; nothing after a release fetches the book's address.
  - **Low, applied:** `live` drops every `crawl_held` before the last release. A log with two holds in force (which no writer makes) could be listed and released, taking the earlier hold out of force too. `record_released` and the listing now require exactly one hold in force, with a test of each, seen to fail first.
  - **Residual, not findings:** the terminal check passes under any pseudo-terminal, as for the other owner commands; the listing prints page and agent text unmarked, though cleaned and cut; between a book's state and its event, the book is active with its hold in force until the next run.
  - **Open question, answered:** a book indexed before its hold and taken out of the index has its `indexed` stage put back to pending by `index.forget_inactive`, so the convert step indexes it again.

## Deferred work

- Whether a meta refresh should keep holding new pages.
- A hold that depends on the hosts a frame points to.
- The 23 books held for other kinds.

## Result

**Increment A (2026-12-07), committed as `2e1b3e5`.**

What was done:
- `crawlplan.DEFAULT_HOLD` no longer has `embedded_content`, with a comment giving the reason.
- The `[proposed]` scan-flags text of `population.md` says so, with what the converter does and does not do with frames.
- New and changed tests:
  - the default kinds (test_crawlplan);
  - a page with only `embedded_content` not held, and one with `meta_refresh` held for that alone (test_crawlsteps);
  - the approval summary's hold line without `embedded_content` (test_crawlapprove).

Verification run, with the repository's `engine/.venv` Python on the uncommitted tree over `21c8c56`:
- **Command:** `python -B -m unittest engine.tests.test_crawlplan engine.tests.test_crawlsteps engine.tests.test_crawlapprove`.
- **Before the code:** the three tests failed.
- **After the code:** 277 tests, OK, run again after the last spec edit.

Not run: the chain and soak tests, which this increment does not touch.

**Increment B (2026-12-07), committed as `9309bd0`.**

What was done:
- `crawlbooks`: the event `crawl_released` and `record_released`, which writes it only for a crawl book with exactly one hold in force whose kinds it names, no other terminal event and no release yet; `live` leaves out each `crawl_held` before the last `crawl_released`; `released_kinds`.
- `crawlsteps`: `_hold_kinds` takes away the released kinds, and the scan step (both calls) and the convert step use it through one function; the module docstring says what a release does.
- `crawlreport.book_facts` reads holds through `live`.
- The new `crawlrelease` (`listing`, `release`, `command`) and the command `release-held [--digest D]` beside `rejudge-rejected`.
- `population.md` (the `[agreed]` sentence gains "unless the owner releases it with `release-held`", and the command and the event are described), a new last section of `engine/README.md`, and the `crawlbooks` docstring.
- Tests: `Releasing` (test_crawlbooks), `Released` (test_crawlsteps), a released book in the report (test_crawlreport), `AReleasedBook` through the chain of two runs (test_crawlchain), and the new test_crawlrelease (listing, release, refusals, the stop between state and event, the terminal, the command line).

Verification run, with the repository's `engine/.venv` Python on the uncommitted tree over `2e1b3e5`:
- **Before the code:** every new test failed (the module missing, `record_released` missing, the report listing a released book as held). The chain test was also seen to fail with `released_kinds` made empty. The two tests of two holds in force failed before the Low fix.
- **Command:** `python -B -W error::ResourceWarning -m unittest engine.tests.test_crawlbooks engine.tests.test_crawlsteps engine.tests.test_crawlrelease engine.tests.test_crawlrejudge engine.tests.test_crawlreport engine.tests.test_crawlstatus engine.tests.test_crawlchain`.
- **After the code and the review fixes:** 797 tests, 3 failures. All three fail the same on a clean checkout of `2e1b3e5`, so they are found and not fixed here: `test_crawlreport.BuildTest.test_the_fixture_has_every_step_and_outcome_of_the_spec` and `test_the_lines_by_step_and_outcome` (the fixture lacks the `shelf` and `weave-alike` steps), and `test_crawlchain.TheOtherMachinesReaders.test_the_files_a_whole_run_leaves_are_in_the_forms_the_readers_expect` (the topic decay counters).

Not run: the soak test, as the plan says.

After the commit, the crawl approval no longer matches the engine: the owner approves it again with `crawl-approve`, and then runs `release-held` in their own terminal.

**The plan as a whole (2026-12-07).** Each increment's recorded verification stands; Increment B changed nothing that Increment A tested, so nothing was rerun. The soak test was not run, as the plan says.

**Observed after the commits, not a test.**
- The owner approved the crawl again (digest `569fe76f…`).
- The listing gave 548 books, digest `b6261af8…`: 467 held for `embedded_content`, 77 for `meta_refresh` and 4 for both. Their titles were empty, since a held book was never converted.
- The first release was refused twice because a crawl run held the run lock. The owner then had the stop file made, waited for the run to end, and released the 548 books in their own terminal. All 548 ended `active` with one `crawl_released`, the listing then gave none, and the stop file was removed.
- 23 books stay held for other kinds: 19 `scan_incomplete`, 2 `encrypted` with `scan_incomplete`, 1 `external_actions` and 1 `embedded_files` with `scan_incomplete`.
- In the first run after the release, read from `crawl-status` and the books' events at 18:32Z, part way through that run: 58 released books were judged in, 81 were weeded at convert as shorter than `min_chars` (mostly redirect stubs), 18 were weeded by the judge for shelf fit, 391 were not yet reached, and none was held again.
