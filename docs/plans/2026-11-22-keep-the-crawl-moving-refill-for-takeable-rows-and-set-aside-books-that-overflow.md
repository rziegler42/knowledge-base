# Keep the crawl moving: refill for takeable rows and set aside books that overflow the model's window

Status: Proposed
Created: 2026-11-22
Candidate: none (work too small to need roadmap direction: two corrections that follow from findings in the live crawl of 2026-11-22, built together so that the owner approves the crawl once)
Specs: docs/specs/population.md, docs/specs/theme.md

## Goal

On 2026-11-22 two faults in the engine kept the crawl from doing work, and each was found by reading the log and the code:

1. **The queue stays "full" of rows that cannot be taken.** Discovery refills the queue only when fewer than `queue_low` (100) rows are queued (`discover.py` line 276, `crawlqueue.counts(conn)["queued"]`). 301 rows were queued, 286 of them for `arxiv.org`, a site that is stopped for the day after three refusals every morning. The fetch step skips a stopped site's rows and takes other sites' rows (`crawlstate.reserve`), but there were no other rows, so every window said "nothing is queued that can be taken now" and discovery never ran.
2. **One book that a model cannot take blocks the idle work.** Two books failed every idle window for a day with `vendor_error: context_overflow` (a piece did not fit the window of `gemma4:12b`); the engine keeps only the word `failed`, plans the same books again in the next window (the leave-out set of `crawlidle` is rebuilt for each window) and the window ended after 45 seconds with nothing made: 263 windows that day. They were set to `weeded` by hand on 2026-11-22 so that the loop could go on.

When this plan is done: (1) discovery refills when fewer than `queue_low` rows are **takeable** (queued, due, at a site that is not stopped today and not at its limit of the day), at most once a day on that ground, so that stopped sites' rows stay queued but no longer hold the refill off for good; (2) a book whose theme call overflows the model's window is recorded with its real reason, is not planned again until its version, the model, the prompt or the piece size changes, is not tried a second time, and the idle window goes on to the other books.

## Scope

- Increment A: `engine/kb/crawlstate.py` (the rule of a takeable row, shared with `reserve`), `engine/kb/discover.py` (the trigger of `fill`, its log line and docstring), `engine/kb/crawlrefill.py` (the call and its header), `engine/kb/crawlapprove.py` (`render_summary`: the owner reads the trigger before approving), the comment of `queue_low` in `engine/kb/crawlplan.py` and in `docs/specs/population.md` (line about 72 and the run's step 4, about line 196), and the tests of the state, discovery, the refill and the approval summary.
- Increment B: `engine/kb/models.py` (a typed error for the overflow), `engine/kb/themeextract.py`, `engine/kb/themerun.py`, `engine/kb/crawlidle.py` (and its docstring), `engine/kb/crawlstatus.py` if the log outcome of an overflow is not counted as a failure, a small durable file of the books set aside, `docs/specs/theme.md`, and the tests of each.

## Non-goals

- The cause of the overflow (the estimate of `bytes_per_token`, the piece size `PIECE_BYTES`, the prompt); step 1 of Increment B measures it and records it, and a change of the piece size or the estimate is a later plan.
- Dropping rows from the queue, and keeping a stopped site's candidates out of discovery (they are good candidates tomorrow; the stop resets every day).
- **Pacing discovery's requests at arXiv with the fetch step's gap.** An earlier draft had this as an increment; the review found that it would make each of discovery's own arXiv searches wait the long gap (up to about 16 to 50 minutes a refill) and that the harm it cures is one fetch that follows a discovery request without the long gap, once a refill. It is left out and is on the owner's todo list.
- Any change of the refusal rule (`domain_refusals`), of `min_gap_arxiv_s` or of the owner's plan file; the global gates of `reserve` (`fetches_per_day`, `filed_total`, `batch`) are not part of "takeable", on purpose: they say how much may be taken, not which row can.
- Putting the two weeded books back (`AlphaGo Zero`, `TALES`): a library change that the owner decides after Increment B is in use.

## Assumptions and constraints

- **The engine edits void the crawl's approval, and the owner approves again in a terminal** (`kb crawl-approve --digest ...`; the owner did it twice on 2026-11-22 from the session, as the owner reported). The approval compares a fingerprint of every file under `engine/kb` on disk, so it is voided by the copy of the changed files into `main`'s working tree, even before a commit; a worktree and the tests do not void it. Both increments are built and reviewed in a worktree, **copied to `main` together in one step, and committed at once as two commits by their own paths** (A's files and B's files do not overlap), each with its `Plan:` trailer; the loop is off from the copy to the owner's approval.
- The reading of the engine in this plan is from files, not from a run: step 1 of each increment reads the code again before it is changed, and a difference from what is written here stops the increment.
- A refill adds up to `discover_target` rows within `queued_total` and `queued_per_domain`. How many rows from sites other than arXiv discovery finds for the owner's 118 topics is not known; the plan does not promise more fetches a day, only that discovery runs when the takeable queue is low.
- The model's window and `bytes_per_token` are in the workbench's record of the model, read by the bridge (`wb run ask-ollama check` printed `window=16384` and `bytes_per_token=3` for `gemma4:12b`), not in the engine's config; the engine has the piece size `PIECE_BYTES` (`themeextract.py`).

## Completion criteria

1. A count of takeable rows exists, sharing its rule with `crawlstate.reserve` (the rule is taken out of `reserve` and `reserve` calls it; the tests of `reserve` stand); discovery's trigger is the old one **or** "fewer than `queue_low` rows are takeable and no such refill has been made today" (a counter of the day); `_parts` keeps the real count of queued rows; a test with many rows at a stopped site and few at others shows a refill that the old count would have skipped, a second run of the same **crawl day** that does not repeat it (the day of the plan's timezone, `crawlplan.day_of(now, plan["timezone"])`, as `reserve` and the site stops use it, and not the UTC date that `discover.fill` uses for its own source counters), a refill again after the crawl day's boundary in a non-UTC timezone and not at UTC midnight, and no refill when enough takeable rows are queued; a caller that gives no count function behaves as before.
2. A theme call that fails with the bridge's `context_overflow` raises a typed error, the item's reason is a new fixed kind (`overflow`), the item is final at the first try (not retried after the last book), the outcome neither adds to nor resets the run's streak of failures, no probe of the models follows it, and the log line of the book says `skipped` with the reason `overflow` and is not counted as a failed theme; the book is then left out of the plan (reason `set_aside`, in `REASONS`) while its version, extraction model, prompt version and the piece size are the same, and is planned again when any of them changes or `again` is set; the memory is a file of the index root that is derived and may be deleted (a deleted file only means one more try); any other failure is retried as today; a test shows each.
3. Each new behaviour has a deliberate break that a test catches, and each broken file is restored byte for byte.
4. The tests of the touched areas pass, `wb run code-work check` reports no problem, and the specs and the summary of the approval say what the code does.

## Increments

### Increment A — Refill when too few takeable rows are queued

**Outcome:** criterion 1.
**Dependencies:** none.
**Affected areas:** the files of Increment A under Scope.
**Steps:**
1. Read `crawlstate.reserve` (the rule inlined in its loop: `domain IS NOT NULL`, the site pattern, `next_try` due, the day's counter of the site against `per_domain_per_day`, `crawlguard.site_stopped` with `refusals_today`), `discover.fill` (the trigger at line 276, `_parts`, the log line and docstring), the one caller in `crawlrefill.py` (the plan it has is `crawlplan.discovery_plan`, which holds only the keys of `discover.PLAN`, so the count is made in `crawlrefill` from the full plan and the connection and given to `fill` as a function), `render_summary`, and the tests of each (`test_discover.py` lines about 421 to 428 and 634 rely on the old count). A difference from this plan stops the increment.
2. Tests first, each seen failing for the right reason: 300 rows queued at a stopped site and 10 at others, `queue_low` 100: `fill` adds rows once and not again that day; 150 takeable rows: none are added; rows that wait for `next_try`, or whose site is at the limit of the day, are not takeable; the rows stay queued; `_parts` still uses the queued rows against `queued_total`; with no count function `fill` is as today; `reserve` behaves as before (its own tests); the summary of the approval names the trigger.
3. Take the rule of a takeable row out of `reserve` into one function of `crawlstate` that both `reserve` and the new count use, so that the rule is in one place; add the count; give `fill` an optional function for the trigger, built in `crawlrefill` from the full plan, which also holds the once-a-day guard as a counter keyed by the crawl day of the plan's timezone (not discovery's UTC `key_day`); change the log line (`the queue holds enough`) and the docstring to say which trigger fired.
4. Break each new behaviour on purpose, one change at a time, compile-check each break, see a test fail, restore the file byte for byte.
5. Update the comment of `queue_low`, the two places of the spec, the header of `crawlrefill.py` and the summary of the approval.
**Verification:** `python3 -B -W error::ResourceWarning -m unittest` on the tests of the state, the queue, discovery, the refill, the approval and the crawl steps (names read in step 1); `wb run code-work check`; `git diff --check`. The wider risk, any other caller of `fill`, is covered by the default and by step 1's list.
**Evidence:** the local commit with the trailer `Plan: <plan stem>#A`, after an independent review by the `reviewer` agent.

### Increment B — Set aside a book whose theme call overflows the model's window

**Outcome:** criterion 2.
**Dependencies:** none.
**Affected areas:** the files of Increment B under Scope.
**Steps:**
1. Read how the bridge's error reaches the engine (`.workbench/workbench/ask-ollama/helper/ask-ollama` where `context_overflow` is returned from three places: the size estimate before the request, the server's refusal and a reply that filled the window; `models._check` and `_why_failed`, which make a plain `KbError("the bridge could not answer: vendor_error: context_overflow")`), `themeextract._ask`, `themerun._make`/`_serve` (`fail`: status `waiting` while `attempts <= RETRIES`; `STOP_AFTER` counting `failed` and `unexpected`), `REASON_KINDS` and `_reason_ok`, `REASONS` and the counts of `plan`, `_assess` (called by `plan` and by `crawlidle._eligible`), `_earlier_records` (`RUNS_READ` = 20, and it reads only `done` items), `crawlidle._book_lines` and the model probe `_answers`, `crawlstatus.count_idle`, `themejournal` and how `themereflag` locks, and the tests of each (`test_themerun.py` lines about 928 to 930). **Measure, without running the crawl,** the two books' pieces: the bytes of each piece against `PIECE_BYTES` and the window and `bytes_per_token` that the bridge's record gives, and record in the Result why they overflowed. A difference from this description stops the increment.
2. Tests first: an answer of the bridge with `context_overflow` (the three kinds) raises a typed error of `models` (a subclass of `KbError`, found by the bridge's fixed detail string and keeping no other text of the reply); the item's reason is `overflow`, its status is final at once (no second try), the run's streak of failures is neither added to nor reset, and `crawlidle` does not probe the models for it; the log line of the book is `skipped` with the reason `overflow` and `count_idle` does not count it as a failed theme; `plan` leaves out a book with a record for the same book, version, extraction model, prompt version and `PIECE_BYTES` (reason `set_aside`, added to `REASONS` and to what `plan` and its output print) and plans it when any changes or `again` is set; a deleted record means a retry; every other `KbError` is `failed` and is retried as today; the pieces already answered stay in the journal.
3. Add the typed error in `models.py` where the bridge's reason is made into text; make `_serve` map it to `overflow`; add the file of set-aside books in the index root (written with the safe file functions under a lock of its own, outside `card-runs` so that `_run_names` does not list it), written where the reason is set and read in `_assess`, so that `plan` and `crawlidle._eligible` both leave the book out; change nothing about how any other failure is retried.
4. Break each new behaviour, compile-check, see a test fail, restore byte for byte.
5. Update the spec of the themes (the rule, the file, that it is derived and may be deleted) and the docstring of `crawlidle`.
**Verification:** `python3 -B -W error::ResourceWarning -m unittest` on the tests of the models, the theme extraction, the theme run, the idle window, the status and the crawl steps (names read in step 1); `wb run code-work check`; `git diff --check`. The wider risk: the typed error and `_check` are shared by the embedding path (`models.py`, the vectors); step 1 lists the callers and the tests of the vectors are run.
**Evidence:** the local commit with the trailer `Plan: <plan stem>#B`, after an independent review by the `reviewer` agent.

## Verification for the plan as a whole

Each increment's recorded verification stands unless the other changed its inputs. After the copy, run once the tests of every area named together (the state, the queue, discovery, the refill, the approval, the models, the theme run, the idle window, the status and the crawl steps), because the two increments touch the same steps of one run, and `wb run code-work check`. What the tests cannot show is read from the log after the owner approves the crawl: a refill in the first window, the other books' themes made, and `fetch` lines for sites other than arXiv.

## Risks and sensitive actions

- **The crawl is off until the owner approves it again,** from the copy to `main` to the approval (`kb crawl-approve --digest ...`, which needs a terminal). The plan is built in a worktree and copied once.
- **A refill on takeable rows sends the owner's topic words to outside sources.** Discovery asks OpenAlex, arXiv, Wikipedia and LangSearch as it does today. A queue of stalled sites' rows would otherwise start a refill in every run of the day, asking the same queries of the day each time (the queries are chosen by the day); the plan therefore allows the new trigger **once a day** (a counter of the day) and leaves the old trigger as it is. The yield of one such refill is not known.
- **A set-aside book stays without themes** until its version, the model, the prompt or the piece size changes, or the owner runs the planning with `again`; it stays in the library and in search. A change of the bridge's window or `bytes_per_token` is not seen by the memory (they are not the engine's), so the owner uses `again` or deletes the file after changing them.
- **A wrong count of takeable rows** would refill too often (bounded: once a day on that ground) or too little (as now). The rule is `reserve`'s, in one place.
- The overflow is found by the bridge's fixed detail string and stores no text of a reply.
- No secret, no change to the blacklist, the lists, the topics or the owner's plan file.

## Review record

The first draft of this plan had a third increment (pacing discovery's requests at arXiv) and a longer name; the owner asked for a review by the `reviewer` agent and then by codex. Review of that draft by the `reviewer` agent, 1 exchange (of a cap of 6): one blocking finding, applied; it ran nothing. This file replaces the draft (never committed; the draft's file was deleted before any commit).

- **Applied:** (F1, blocking) giving discovery's policies the arXiv gap would make each of discovery's own arXiv searches wait the long gap, so a refill would take about 16 to 50 minutes; **Increment C is dropped** and the work is in Non-goals and Deferred work. (F2) a stalled queue would refill in every run with the day's same queries; the new trigger fires **once a day** and the old trigger is unchanged (criterion 1, Risks). (F3) `_parts` keeps the real count of queued rows against `queued_total`; only the trigger uses the takeable count. (F4) the rule is taken out of `reserve` into one function both use, `reserve`'s tests stand, and the global gates are left out on purpose. (F5) the overflow is found through a typed error in `models.py` by the bridge's fixed detail string (added to Scope), all three kinds the bridge returns, and the window and `bytes_per_token` are not the engine's so the memory cannot see them (stated; the piece size is in the key). (F6) an overflow is final at the first try, does not add to or reset `STOP_AFTER`, is followed by no model probe, and its log line is `skipped` so that the status does not count it as a failed theme. (F7) the memory is a file of the index root, outside `card-runs`, with a lock of its own and derived, `set_aside` is added to `REASONS`, the check is in `_assess` (used by `plan` and `crawlidle._eligible`). (F8) the approval compares a fingerprint of the files of `engine/kb` on disk, so the copy to `main`'s working tree voids it, not a commit; both increments are copied together and committed at once as two commits by their own paths; `render_summary` is in Scope. (F11) the spec places, the comment of `queue_low`, the docstrings and the tests are named. (F12) the measurement of the two books' pieces is made without running the crawl.
- **Found true:** the three faults as described, that the Pacer does not overwrite a longer turn (a request waits for the latest turn before it records), that discovery's policies reach `export.arxiv.org` through the shared pacer, that `fill` has one caller besides the tests, and no concrete security risk.
- **Could not be checked by the reviewer:** the figures from the log and the owner's plan file, that the approval works from the session, whether `crawlrun` bounds the refill's time, and all behaviour that needs a running program.
- **Codex** (`peer-review`, model reported as gpt-5.6-terra), round 1 of a bound of 3, on this revised plan: reading `changes_needed`, one finding, no blocker. R1-F1 (major) **applied** after I read `discover.py` (its counters use `date_of(now)`, a UTC date, while `reserve` and the site stops use the plan's timezone): the once-a-day guard of the stalled-queue refill is keyed by the crawl day of the plan's timezone, and a test across the day boundary of a non-UTC timezone is part of criterion 1.

## Deferred work

- Pacing discovery's requests at arXiv with the fetch step's gap, in a way that does not make discovery's own searches wait the long gap (for example one hold of the turn after the last request of a refill); the existing todo item.
- Why the two pieces overflowed, and a change of the piece size or of the estimate of `bytes_per_token` (from Increment B's measurement).
- Putting the two weeded books back to `active`, after Increment B is in use.
- Reading `Retry-After` and resting a site for the time it names; resting a site for hours instead of the day.

## Result

Empty until work starts.
