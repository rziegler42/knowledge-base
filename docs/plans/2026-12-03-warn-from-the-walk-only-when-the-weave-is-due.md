# Warn from the walk only when the weave is due

Status: Proposed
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

Empty until work starts.
