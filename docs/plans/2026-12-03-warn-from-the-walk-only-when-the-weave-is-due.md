# Warn from the walk only when the weave is due

Status: Completed
Created: 2026-12-03
Candidate: none (a correction that follows from a finding: the walk's warning is on almost every call, so it no longer tells a reader anything)
Specs: docs/specs/theme-walk.md, docs/specs/weave.md

## Goal

`theme-walk` and `theme-links show` say that a weave is behind only when the weave's own rule says it needs work: a repair is due, or
a full build is needed. This is the rule `theme-links status` and the idle window already use. Between repairs, the walk says how many
themes are waiting, and, where it matters to the answer, which of the themes the search found are not linked yet.

Today both commands call the weave out of date whenever the file of theme vectors was built after the weave was made from it. The crawl
rebuilds that file whenever new themes get vectors, and the weave is repaired only when 5 percent of its themes are waiting or the oldest
waiting book is 30 days old. So the warning is on almost every call, though a few hundred waiting themes in a weave of about 20,000 change
little. When the plan is done the warning is null on such a call, and is there, with the reason and the command, when a repair is due or
a full build is needed.

## Scope

- `engine/kb/weave.py`: the decision of `_inspect` (the new, changed, gone and left-out themes, `repair_due`, `full_build_needed`, their
  reasons and `next`) made callable from the weave already read, a connection to the file of vectors still open, the rows already read,
  the library and the time, so that `_inspect`, `show` and the walk use one rule; `show`'s warning and its `weave` block from that rule;
  `show` given the library and the time; its docstring.
- `engine/kb/walk.py`: the warning and the header's `weave` block from that rule, the connection to the file of vectors kept open until
  the rule is worked out; `theme_walk` given the library and the time; `starting_themes` given the themes that wait and those left out,
  so that a search result not in the weave is counted apart from one in the weave with no link; the hints.
- `engine/kb/__main__.py`: `theme-links show` and `theme-walk` open the library read only (`Store.open(write=False)`, as `status` does)
  and pass it.
- Tests in `engine/tests/test_walk.py` and `engine/tests/test_weave.py`.
- The text of `docs/specs/theme-walk.md`, `docs/specs/weave.md` and `engine/README.md` that says when the weave is out of date, or names
  `current`, and a `[measured]` entry for the cost.

## Non-goals

- When a repair is due: `REPAIR_SHARE` and `REPAIR_DAYS` are not changed, and neither is when the idle window repairs.
- How the walk chooses its starting themes, its leads or its order. A theme not in the weave still cannot start a walk; it is only
  counted and named apart.
- The problem search, the theme search and `theme-links status`, whose output is unchanged.
- Any change to the weave files or what a repair or build writes.

## Assumptions and constraints

- **The rule is the weave's, my call.** The walk and `show` take the weave's own `repair_due` and `full_build_needed`, with their
  reasons and its `next`, rather than a rule of their own: one rule, already tested, already what the idle window acts on. The owner may
  prefer another threshold for a reader than for a repair; that is a question for the review of this plan.
- **The rule is the exact one, at its cost.** A theme not in the weave is waiting only if it has a usable vector of every field of the
  kind (`_has_usable_vectors`); otherwise it is left out and never waits. The left-out themes are 7 to 8 percent of the weaves of same
  problem and fit together (`docs/specs/weave.md`), more than the 5 percent that makes a repair due, so a cheaper split that counted them
  as waiting would make a repair "due" on every call. The split reads the vectors of each theme not in the weave, one query each, on the
  connection the command already has open; the 30-day part reads the date each waiting book was added from the library. No numpy, and
  neither file is opened a second time. **Measured before this plan,** at commit `8bb74cb` on 2026-12-03 (Python 3.15.0, numpy 2.5.4;
  `weave._inspect` run read only in one process on the owner's library, each part timed by wrapping it, the crawl running): of the 6.8,
  7.7 and 8.6 seconds of the three kinds, opening the file of vectors and reading its rows took 5.8 to 6.1 seconds and reading the weave
  0.8 to 1.8; the vector checks of the themes not in the weave (1,043, 1,948 and 1,834 of them) took 0.21, 0.69 and 0.66 seconds, the
  ages 0.01 or less, and the comparison of the themes of the weave 0.04 to 0.11. The rule itself is under 1 second; the rest is reading
  that the walk and `show` already do. A measures it again on its own code before the commit, with a stop at 3 seconds.
- **The header's `weave` block, my call.** `current` (true only when the stamps match) is replaced by `waiting` (new and changed
  themes not yet linked), `left_out`, `repair_due` and `full_build_needed`. The generation, `built` and `vectors_built` stay. `show`'s
  `weave` block changes the same way, and its `note` is the warning.
- **A theme found but not in the weave, my call.** For each question the header counts three kinds of passed-over result apart:
  `skipped_without_link` (in the weave with no link, as today), `skipped_not_yet_linked` (waiting) and `skipped_left_out` (no usable
  vectors, which no repair links). The waiting ones are named by ref, at most the 5 best ranked, so an agent can see that a close theme
  was missed for being new. The hint follows the rule's `next`: `repair --now` when a repair would be accepted, the build command when a
  full build is needed. The hint `no_starting_theme_has_a_link` is reworded to agree.
- **`starting_themes` keeps its call.** It gains two optional sets, the waiting and the left-out themes; without them it counts as
  today, so its direct-call tests and every existing result are unchanged.
- The walk's spec is `Draft`, every rule in it the drafter's call; the paragraph of `docs/specs/weave.md` that this plan changes is
  `[proposed]`. No `[agreed]` text changes.
- `engine/kb` changes, so the crawl approval is void until the owner approves again. The code is built and tested in a worktree, copied
  to the main tree on the owner's word, and committed with the documents, so the owner approves once.
- The walk sends each question to the embedding model on the owner's network; a measured walk is checked first with
  `wb run ask-ollama check`. Nothing is sent to a theme model.

## Completion criteria

1. With the file of vectors built after the weave and no repair due and no full build needed, the walk's and `show`'s `warning` is null,
   and their `weave` block gives the numbers waiting and left out.
2. With a repair due (the share or the age) or a full build needed (another model, or more than 5 percent changed or gone), the warning
   gives the weave's reasons and the command its `next` gives, in both commands, for each kind `show` takes.
3. Left-out themes are never counted as waiting: a weave whose left-out share alone is above 5 percent has no repair due.
4. A search result that waits, one left out and one in the weave with no link are each counted in its own field; the waiting ones are
   named; the hint names the command the rule's `next` gives.
5. The leads of the walk are unchanged on the walk's existing tests; only the warning, the `weave` block, the new counts and the hint
   differ.
6. The time the rule takes in the walk and in `show` is measured on the owner's library before A is committed, apart from reading
   the two files and from the call to the embedding model, and is at most 3 seconds for each kind.
7. The specs and the engine README say the new rule, with the measurement's provenance.

## Increments

### Increment A — One rule for when the weave is behind, in the walk and in `show`

**Outcome:** the walk and `show` warn only when a repair is due or a full build is needed, say how many themes are waiting and left
out, and the walk counts the themes the search found that are not in the weave by why.
**Dependencies:** none.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/walk.py`, `engine/kb/__main__.py`; `engine/tests/test_walk.py`,
`engine/tests/test_weave.py`; `docs/specs/theme-walk.md`, `docs/specs/weave.md`, `engine/README.md`.
**Steps:**
1. In a worktree from the plan's commit, the tests first, each seen to fail on the code of that commit, with the time given so that no
   test depends on the real date:
   - the walk and `show` (each of the three kinds) over a weave whose file of vectors was built later, with a few themes waiting and
     nothing due: the warning is null, and the `weave` block gives `waiting`, `left_out`, `repair_due` false and `full_build_needed`
     false;
   - a repair due by the share, and one due by the age of the oldest waiting book: the warning gives the reason and the repair command;
   - a full build needed (vectors of another model; more than 5 percent changed or gone; a weave with no edges or median): the warning
     gives the reason and the build command;
   - nothing waiting: the warning is null and `waiting` is 0;
   - left-out themes above 5 percent of the weave and nothing else: no repair due, the warning null, `left_out` counted;
   - a changed theme counted among the waiting;
   - the walk with a question whose best results hold a waiting theme, a left-out theme and a theme in the weave with no link: each
     counted in its own field, the waiting one named by ref, at most 5, and the hint naming `repair --now`; with a full build needed,
     the hint naming the build command;
   - the rule worked out by the walk and by `show` gives the same numbers and reasons as `theme-links status` on the same files, with a
     fixture that holds new, changed, gone and left-out themes.
2. The decision of `_inspect` made callable as the Scope says, `_inspect` changed to use it, and its output unchanged: the tests of
   `theme-links status` and `repair` in `engine/tests/test_weave.py` pass as they are.
3. `show`, the walk and `__main__.py` changed as the Scope says. The existing assertions on `current` and on the old warning
   (`engine/tests/test_walk.py` and `engine/tests/test_weave.py`) are changed to the new rule, each named in the Result.
4. Deliberate breaks, each in one line, the cached bytecode deleted and the tests run with `-B`, the file restored and checked by hash:
   the walk's warning back on the stamps; `show`'s warning back on the stamps; the share part of the rule left out; the age part left
   out; the full-build reasons left out; left-out themes counted as new; changed themes left out of `waiting`; a waiting result counted
   as without a link; a left-out result counted as waiting; the hint fixed on `repair --now`; the named refs not cut at 5.
5. The texts: `docs/specs/theme-walk.md` (the assumption on the weave, the header, the output, criterion 10), the paragraph "Built" of
   `docs/specs/weave.md` on `show`, and the two paragraphs of `engine/README.md` on `show` and the walk.
6. **The cost, before the commit.** On the owner's library, read only, with the worktree's code: the rule as the walk and `show` work
   it out, timed alone in one process, five times for each kind, apart from reading the two files and from any call to a model; the
   sha256 of the file of vectors read before and after each run, and a run repeated when it changed. Recorded: the times and their
   median, the numbers waiting and left out, and that they equal `theme-links status` on the same file. If the median for any kind is
   above 3 seconds, stop and report to the owner; nothing is copied or committed until the owner decides.
7. The `reviewer` agent; its findings judged and the review recorded.
8. On the owner's word: the engine files copied into the main tree, the verification run there, the commit; the owner approves the
   crawl again in a terminal.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_walk engine.tests.test_weave engine.tests.test_crawlidle`
in the worktree, and `engine/.venv/bin/python -m unittest engine.tests.test_walk engine.tests.test_weave engine.tests.test_crawlidle`
in the main tree before the commit. `test_crawlidle` because the idle window is the one reader of `weave.status` outside the module;
its tests drive a stand-in, so the guard of `status` itself is its tests in `test_weave`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-warn-from-the-walk-only-when-the-weave-is-due#A`.

### Increment B — What the walk and `show` say on the owner's library

**Outcome:** the warning, the `weave` block and the new counts are seen on the owner's library as a reader sees them, the leads are
unchanged, and A's measured cost is recorded in the specs.
**Dependencies:** A.
**Affected areas:** `docs/specs/weave.md` (a `[measured]` entry), `docs/specs/theme-walk.md` (one sentence), the plan's Result.
**Steps:**
1. **The commands as a reader runs them.** `wb run ask-ollama check`; if the embedding model does not answer, stop and report to the
   owner. Then the same three questions, chosen from the owner's earlier walks recorded in the plans, by `theme-walk` from a worktree at
   A's parent and from the main tree at A, run in pairs (before, then after), and `theme-links show` for one theme of each kind the same
   way, under `/usr/bin/time -l`. The sha256 of the file of vectors and of the weave is read before and after each pair, and a pair is
   run again when either changed. Recorded: the warning and the `weave` block as each gives them, the new counts, and the leads of each
   pair compared by ref and in order. The whole times are recorded as seen; they include the embedding call and are not the measure of
   the cost.
2. A `[measured]` entry in `docs/specs/weave.md`, with A's measurement of the cost (step 6 of A) and this one, and the sentence in
   `docs/specs/theme-walk.md`, with Python and numpy versions, the commits and the hashes.
3. The `reviewer` agent; its findings judged and the review recorded.
**Verification:** the measurement as recorded; `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-warn-from-the-walk-only-when-the-weave-is-due#B`.

## Verification for the plan as a whole

A's recorded verification stands: B changes only documents. Nothing is rerun unless B's measurement leads to a change of code, which
would be a new increment.

## Risks and sensitive actions

- **An agent reading the old fields.** `current` leaves both outputs. Nothing in the repository's code reads it but the tests; the
  engine README and `show`'s docstring name it and are changed. An agent prompt outside the repository that reads it would see the field
  gone. The walk's output is for an agent to read as it is given.
- **A warning missed.** If the rule were wrong, a reader would not be told of a weave that is far behind. The tests cover each reason, and
  the rule is checked against `theme-links status` on the same files.
- **The library opened by two more commands.** `show` and the walk open it read only, as `status` does.
- **The crawl approval.** Void from A's copy into the main tree until the owner approves again.
- Questions go to the embedding model on the owner's network in B, as every walk sends them.

## Review record

**The `reviewer` agent, 1 round** (3 blocking findings, 3 not blocking). All applied:
- F1, blocking: a cheap split by hash would count left-out themes as waiting, and they are 7 to 8 percent of two of the weaves, so a
  repair would be "due" on every call. The plan now takes the exact split (`_has_usable_vectors`) and says why.
- F2, blocking: the age part needs the library, in `show` as well as the walk. `__main__.py` is now in scope for both commands, which
  open the library read only, and the time is given to both so the tests need no real date.
- F3, blocking: the measurement could not tell the change from noise (two runs of the unchanged status differed by 5 s, more than the
  3-second stop), and the crawl could change the library between before and after. The cost is now the rule alone, timed apart from
  the reads and the model call, with the hash of the vectors file read around each run; the whole-command runs are in pairs with the
  hashes checked, and are not the measure of the cost.
- F4: `crawl-status` does not read `weave.status`; the one reader outside the module is the idle window. The verification now runs
  `test_crawlidle`, and says the guard of `status` itself is its tests in `test_weave`.
- F5: a result left out of the weave would have been called "not yet linked" with a hint to repair, which never links it, and the hint
  named `repair --now` even when a repair is refused for a full build. Left-out results are now counted apart, the hint follows the
  rule's `next`, and the old hint is worded to agree.
- F6: no test or break covered left-out themes counted as waiting or changed themes left out. Both are now tested and broken, with a
  fixture whose left-out share alone is above 5 percent.
- Minor: how `starting_themes` learns the sets (two optional arguments, today's counts without them), and `show`'s docstring, which
  names `current`.

**Codex, through the review engine** (profile `standard`, model gpt-5.6-terra), 2 rounds of 3, converged:
- R1-F1, applied: the 3-second bound sat beside a status time of 7 to 12 seconds and nothing split it. The status was split by part on
  the owner's library (recorded under the cost assumption): the rule itself is under 1 second. The measurement of the rule alone, with
  its stop, now comes in A before the copy and the commit.
- R2-F1, not meaningful by the engine's reading, applied: the full-build test now includes a weave with no edges or median.

Also changed: B's step 1 skipped the readers' runs if the embedding model did not answer; it now stops and reports.

## Deferred work

None yet.

## Result

### Increment A

Approved on 2026-12-03 (digest 3c8bb9554dd2cdd2b6b8bc49a2b8f6c9), on the owner's word "commit, approve, implement". Built in a worktree from `f71457d`.

**Step 1, the tests,** each seen to fail on the code of `f71457d` (19 new tests; on that code 12 of `test_weave` and 7 of `test_walk` failed or
erred):
- `engine/tests/test_weave.py`: `ShowWarnsOnlyWhenDueTest` (nothing waiting; a repair due by the share; a changed theme waiting; more than
  5 percent changed; vectors of another model; a weave with no edges or median), `ShowBelowTheShareTest` (one theme waiting below the share
  with the stamps differing is no warning; 29 days 23 hours is none and 30 days is one), `ShowLeftOutTest` (two left-out themes, 11 percent,
  never make a repair due, checked with the share set to 10 percent), `TheRuleIsTheRuleOfStatusTest` (new, changed, gone and left-out
  themes at once, `show` against `status`), and `ProblemShowWarnsOnlyWhenDueTest` and `FitShowWarnsOnlyWhenDueTest` (the other two kinds:
  the stamps differing with nothing waiting is no warning; vectors of another model name the build command of the kind). The helper
  `stamps_differ` sets the weave's stamp back, since the builds of a test fall in one second, the stamp's grain.
- `engine/tests/test_walk.py`: two tests of `starting_themes` (a result passed over counted by why when the sets are given; the waiting
  results named at most five, the best ranked first), and `WalkWarnsOnlyWhenDueTest` over two books added after the weave, one waiting and
  one left out (a repair due by the share; below the share no warning, and 30 days a warning; the counts by why, the waiting one named, and
  the hint naming `repair --now`; with a full build needed, the warning and the hint naming the build; the numbers those of `status`).

**Step 2.** `weave.judge` holds the rule of `_inspect`, worked out from what a caller has read; `_inspect` calls it. `warning_of`,
`standing` and `link_hint` give the warning, the numbers and the command. The tests of `status` and `repair` passed as they were.

**Step 3.** `show` takes the library as its third argument (as `status` does) and `now`; `theme_walk` takes it as its third and `now`, keeps
the file of vectors open until the rule is worked out, and gives `starting_themes` the new and left-out themes. `starting_themes` gains
`waiting` and `left_out`, optional, and without them counts as before. The hint `no_starting_theme_has_a_link` is reworded and a note
`found_not_yet_linked` added, whose hint follows the rule. `__main__.py` opens the library read only for `theme-links show` and
`theme-walk`. Every test call of `show` and `theme_walk` passes the library (`OnlyReads` around the test's store). The assertions changed to
the new rule: in `test_weave.py`, `test_the_weave_says_what_it_is_and_that_it_is_current` (now `..._and_that_nothing_is_waiting`) and
`test_a_weave_made_from_an_older_build_of_the_vectors_is_said_to_be_out_of_date_with_the_command_to_run` (now `..._with_nothing_waiting_is_no_warning`);
in `test_walk.py`, the `current` assertion of `test_the_output_has_a_warning_first_the_header_and_the_two_lanes` and
`test_a_weave_made_from_an_older_build_is_said_to_be_out_of_date_first` (now `..._with_nothing_waiting_is_no_warning`). Not changed: `show`'s
refusal of a theme not yet linked still says to build again, which links it too.

**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_walk engine.tests.test_weave engine.tests.test_crawlidle` in the
worktree, the cached bytecode deleted first: 495 tests, OK.

**Step 4, the breaks,** by a script outside the repository (sha256 2ef43ae89c61bf1c7e2cdd565aeef14271b32f8faca6aea440fdea8b37922a9e), over 18 test classes of `show`, `status`, the rule and the walk; each one line,
the bytecode deleted, `-B`, the file restored and checked by hash. **All 11 caught:** the walk's warning back on the stamps (5 tests);
`show`'s (11); the share part left out (6); the age part left out (3); the full-build reasons left out of the warning (5); left-out themes
counted as new (6); changed themes left out of waiting (3); a waiting result counted as without a link (4); a left-out result counted as
waiting (2); the hint fixed on `repair --now` (1); the named refs not cut at five (1).

**Step 5, the texts:** `docs/specs/theme-walk.md` (the assumption on the weave, the header, the output, criterion 10), the sentence on
`show` in "Built" of `docs/specs/weave.md`, and the paragraphs of `engine/README.md` on `show` and on the walk (and what the walk reads).

**Step 6, the cost,** on 2026-12-03 with the worktree's code (base `f71457d`, `engine/kb/weave.py` sha256
81ccb849aa7883d052a18139648347bf711f1a681df8a060db1958d354c65a77, unchanged by the review's fixes), Python 3.15.0, numpy 2.5.4, read only,
the crawl running; by a script outside the repository (sha256 b10af5918f4753e4262d30fd53cfd3ee28ea18e77a691b9bba7b4cbfac3e99e4): `weave.judge` timed alone in one process, five times for
each kind, after the two files were read, the sha256 of the file of vectors read before and after each run (no run had to be repeated:
cf5e29d9887dbbd0718e7ecbba0ca5a8cfac209d7d3d7465e50970dd8cde9113 throughout), then `weave.status` on the same file:
- same mechanism: 0.241 to 0.250 s, **median 0.245 s**; 21,889 themes in the weave, 0 waiting, 1,043 left out, no warning;
- same problem: 0.700 to 0.797 s, **median 0.721 s**; 20,984 in the weave, 283 waiting, 1,665 left out, no warning;
- fit together: 0.701 to 0.745 s, **median 0.718 s**; 21,098 in the weave, 276 waiting, 1,558 left out, no warning.
- Every run gave the numbers, reasons and `next` of `status`. All three medians are under the 3-second stop.

**Step 7, the review.** The `reviewer` agent, 1 round of 3. Recommendation: no blocking findings. It found the rule of `judge` to be the
body of `_inspect` unchanged, `status` and `repair` unchanged, the library only read, and the walk's leads and old counts unchanged without
the new sets. Applied:
- F2: the walk was compared with `status` only on new and left-out themes: a test now compares it with changed, gone, new and left-out
  themes at once.
- F3: the other two kinds were tested only with nothing waiting and with a full build: each now has a theme waiting below the share with
  no warning, 30 days a warning, and the real share a warning, each naming `theme-links repair --kind <kind>`.
- F4: a changed theme with no link, which a repair links again, was counted as without a link: the walk now gives the changed themes to
  `starting_themes` with the new ones (`walk.py`), with a test that the walk passes them and a unit test of the count. Putting the old line
  back fails the first test.
- F5: the reworded hint promised that `questions_found` says what links the themes; it now says a hint of their own names the command.
- F7: three test classes came after the main guard of `test_weave.py`, and a decorator was doubled in `test_walk.py`: both put right.
- F8: the hash of the measured code was cut and the scripts had none: the full hash and the scripts' hashes are now given.
Deferred, with an item on the owner's list each:
- F1: the `walk-from-themes` skill, which an agent reads, still describes the old warning and counts; it is outside the plan's scope, and a
  test pins its phrase and the package must be installed again.
- The reviewer's security note: the header's `waiting` and `left_out` count the whole library, not the visible set that the walk spec asks
  every header number to be over; the visible set is the whole library today, so nothing is exposed until guests exist.
Answered:
- F6: the edited bullet of `docs/specs/theme-walk.md` sits under the owner's confirmation of 2026-11-14; the approved plan names the edit
  (step 5), and the spec is `Draft`.
- The age read from the library: a book that cannot be read has no age, so the 30-day trigger is then not seen. That is the behaviour of
  `status`, unchanged and tested (`test_a_book_that_cannot_be_read_has_no_age_and_does_not_stop_the_status`).

**Verification after the review:** the same line in the worktree, the bytecode deleted first: 500 tests, OK. The breaks were not run again:
the review's fixes changed `walk.py` on the line F4 names and in one hint, and tests; the F4 line was broken once, as above.

**Step 8, the copy (2026-12-03), on the owner's word "yes".** The nine files were copied from the worktree into the main tree, byte for
byte, and committed through the git helper. **Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_walk
engine.tests.test_weave engine.tests.test_crawlidle` in the main tree, before the commit: 500 tests, OK. **Left for the owner:** the
approval of the crawl in a terminal, which the changed engine needs before the next run begins. The owner approved it afterwards
(`crawl-status`: approved).

### Increment B

Started on the owner's word "yes", after the crawl was approved.

**Step 1.** `wb run ask-ollama check`: the embedding model on `ned` answered (plain HTTP on the owner's network). A worktree at `f71457d`
(inside the project, since the bridge to the model runs only there) and the main tree at `fef8f6d`, both run with the main tree's Python
3.15.0 and numpy 2.5.4, read only, the crawl running; by a script outside the repository (sha256
d2fa3c69ab5a83f584b2ca703c92406550a5efd2b5e8a5d0233ada8c3563d69b). Three questions in general terms, one for each of the owner's problems
1, 2 and 5 of 2026-11-14 (plan `2026-11-14-try-the-walk-on-the-owners-problems`), fixed before any call and hashed together (sha256
0d642e643839dc52a7222cfd8e481733d8860dbabf2990f1daf7cb143d31a723): six walks, so six questions sent to `qwen3-embedding:4b` in the clear.
`show` for the first linked theme of each kind. The hashes of the file of vectors and the three weaves did not change around any pair, so
no pair was run again; the file of vectors was cf5e29d9887dbbd0718e7ecbba0ca5a8cfac209d7d3d7465e50970dd8cde9113 throughout.
- The walk, three questions: no warning before or after (the weave of same mechanism, which the walk reads, was repaired at 00:11:57Z
  from the build of the vectors of 00:10:08Z, so the stamps agreed). After: the `weave` block gives 0 waiting, 1,043 left out, no repair
  due, no full build needed. Each question found 50 themes and passed over none, so the new counts are all 0 and no
  `found_not_yet_linked` note was given. The 12 leads of each question were the same, by ref and in order, before and after.
  Whole times 66.8 to 70.1 seconds, most of it the call to the model.
- `show`, same mechanism: no warning before or after; 0 waiting. Same problem and fit together: before, "out of date", the vectors built
  at 00:10:08Z after the weaves were made from the build of 23:54:05Z; after, no warning, 283 and 276 waiting, no repair due. The output
  apart from `warning` and `weave` was identical (10, 10 and 17 links). Whole times 6.8 to 7.9 seconds.
- Each call ran under `/usr/bin/time -l`; only its whole time was kept, not the memory footprint. Whole times before then after: walks
  68.92/67.78, 68.12/66.81, 67.09/70.08 seconds; `show` 7.16/6.89, 6.75/7.21, 7.35/7.86. The weaves throughout, sha256 by their first 16
  characters as the script printed them: same mechanism 30e2a2b6ab056ef6, same problem 86ab5affaf6304c9, fit together 6759b9cc582b1e6a.
- **Departure from the step:** the step names questions from the owner's earlier walks recorded in the plans. The questions of the trial
  of 2026-11-14 are held only outside the repository, so three were written anew for this run from the owner's problems as that plan
  records them. They were fixed and hashed before any call.

**Step 2.** A `[measured]` entry in `docs/specs/weave.md` with step 6 of A and step 1 of B, and a sentence in `docs/specs/theme-walk.md`
under the assumption on the weave. The sentence points to the entry for the versions, commits and hashes rather than repeating them.

**Step 3, the review.** The `reviewer` agent, 1 round of 3. Recommendation: no blocking findings. It found the numbers of the entry, the
sentence and the Result in agreement, and the text in agreement with the code of `fef8f6d`. Applied:
- F1: the entry gave a time for reading the two files that neither measurement here records; the sentence is removed.
- F2: "about the same time before and after" was not traceable; the times are now given before and after, here and in the entry.
- F3: the hashes of the weaves were not recorded and the model was not named in the entry; both are now given.
- F4: the use of `/usr/bin/time -l` and the questions written anew were not named; both are named above.
- F5: the sentence of the walk spec carries no provenance of its own; named under step 2.

**Verification:** the measurement as recorded above; `wb run code-work check`.
