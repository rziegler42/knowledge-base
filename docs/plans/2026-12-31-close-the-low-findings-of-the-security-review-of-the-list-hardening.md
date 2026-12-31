# Close the Low findings of the security review of the list hardening

Status: Completed
Created: 2026-12-31
Candidate: none (corrections that follow from the findings of a security review of the plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`)
Specs: population

## Goal

The five Low findings of the security review of increments A to C of the plan
`2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval` are closed:

1. A list's attempt record (`<list>.attempt.json`) whose count of attempts in a row is too large to write back cannot stop the lists step at
   every run: the count is bounded when it is read and when it is written.
2. The list step and the status read an attempt record by one rule, one function of `weblists` that both call: the fields and their types
   (`source` and `reason` texts, `status` one of the failed outcomes), the time in its exact form, no repeated key, no non-finite number and a
   bounded count. A record that holds the hour's wait therefore also raises the alert once its count is high enough, and a record that one
   reader refuses the other refuses too.
3. `crawl-list-reset` finds a list's stored files whatever the case of their names, so on a case-insensitive volume it cannot report that
   nothing was stored while a copy stays in use.
4. A reset that stops partway leaves no record: the list's record (`<list>.meta.json`) is removed first.
5. `crawl-status` says whether a list's recorded final host is in use by comparing the record's address with the address the list step
   uses: the plan's address in its canonical form, or the default when the plan gives none.

When the plan is done the crawl runs the corrected code under a new approval by the owner.

## Scope

- `engine/kb/weblists.py`: the reading and writing of attempt records, and `reset_stored`.
- `engine/kb/crawlstatus.py`: `failing_lists` (the same bound on the count) and `public_lists` (`final_host_in_use`).
- Their tests, and the sentences of `docs/specs/population.md` on the attempt record, the alert, the reset and the status.
- A correction of one sentence of the Result of the plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`,
  made in the commit that holds this plan (before its approval, and not in any increment), with that plan's path among the commit's paths:
  its Increment F calls the book a rejected text leaves a defect, but that book is `weeded`, as the spec requires
  of a failed capture ("A failed capture must leave no active book").

## Non-goals

- The list step's own sweep of stray data and temporary files (`Matcher._sweep`) keeps matching names in their exact case. Matching any case
  there would let a name that differs only in case from the copy in use be judged a stray and removed, which on a case-insensitive volume
  removes the copy in use; a stray file left in another case only takes space.
- The residual risks the review named and the earlier plan accepts: the host learnt from a redirect, the incompleteness of the shared-host
  list, the terminal check as an interlock, and the narrow race of the stop file.
- The review's points it could not check (how `crawlrun` handles a non-`KbError` from a step, what a result's final address holds with no
  redirect, other writers of the lists folder).

## Assumptions and constraints

- The engine's code is covered by the crawl's approval, whose fingerprint includes `engine/kb/`. The increments are built in a git worktree;
  their files are copied to main only while no crawl run holds the run lock (`crawlguard.acquire_run_lock`), one increment at a time, and
  committed there through the commit helper; the owner then runs `crawl-approve` in a terminal.
- Before each copy main's HEAD is the expected commit and none of the increment's paths has a change in main, and after it main's diff over
  those paths is the worktree commit's diff.
- `crawlstatus` reads only and writes nothing; it may import `weblists`, which writes nothing when imported, for its `check_plan`.
- An attempt record is written only by the list step, under the run lock. A record that a reader refuses is read as none, which asks the list
  again at the next run: the safe direction, since the record is then written afresh.
- Tests run with a made-up config folder and no network.

## Completion criteria

1. A test shows that an attempt record whose count has 4,300 digits is read as no record by the list step and by `failing_lists`, that the
   run goes on, and that the record written after the next failed download has a count of 1.
2. A test shows that the count written after a failed download is never above `MAX_IN_ROW`.
3. Tests show that a record with a loosely written time, a repeated key, a non-finite number, or a `source` or `reason` that is missing or
   not a text is read as none by both readers.
4. A test shows that `reset_stored` removes a list's record and data file whose names differ from the list's only in case, and that it removes
   the record before the data files.
5. Tests show that `final_host_in_use` is True when the plan writes the list's address in another form of the same address, and when the
   plan leaves the address out and the record's address is the default; and False when the plan names another address.
6. Each increment is committed in main through the helper with its `Plan:` trailer, and `crawl-status` in main shows the code not covered
   until the owner's `crawl-approve`.

## Increments

### Increment A — The attempt record by one rule, with a bounded count

**Outcome:** goals 1 and 2.
**Dependencies:** none.
**Affected areas:** `engine/kb/weblists.py` (`_read_attempt`, `_refresh`, a constant `MAX_IN_ROW`), `engine/kb/crawlstatus.py`
(`failing_lists`), `engine/tests/test_weblists.py`, `engine/tests/test_crawlstatus.py`, the attempt bullet and the alert bullet of
`docs/specs/population.md`.
**Steps:**
1. Write tests that an attempt record whose `in_row` has 4,300 digits is read as none by the list step (the list is asked, the run goes on,
   and the next record has `in_row` 1) and by `failing_lists` (no alert); that a count at `MAX_IN_ROW` stays at it after another failed
   download; and that a record with a `tried` time not in the exact form `YYYY-MM-DDTHH:MM:SSZ`, with a repeated key, with `NaN`, or with a
   `source` or `reason` that is missing or not a text is read as none by both. See them fail.
2. Add `MAX_IN_ROW` (1,000,000) and one function `weblists.attempt_record(data)` that gives the record or None: it refuses a repeated key and
   a non-finite constant, requires `source` and `reason` as texts, `status` as a failed outcome and the time in its exact form, and takes a
   count only from 1 to `MAX_IN_ROW`. `_read_attempt` and `crawlstatus.failing_lists` both read through it (the status still opens the file
   by its own read, which follows no link). Write at most `MAX_IN_ROW`.
3. Correct the two bullets of the spec.
4. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_crawlstatus engine.tests.test_crawlreport
engine.tests.test_crawlchain` from the worktree root, where `PY` is the engine venv's Python with `-W error::ResourceWarning -m unittest`
and a made-up `KB_CONFIG_DIR`: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-31-close-the-low-findings-of-the-security-review-of-the-list-hardening#A`.

### Increment B — The reset in any case, the record first

**Outcome:** goals 3 and 4.
**Dependencies:** A.
**Affected areas:** `engine/kb/weblists.py` (`reset_stored`), `engine/tests/test_weblists.py`, `engine/tests/test_crawlguard.py`, the reset
sentence of `docs/specs/population.md`.
**Steps:**
1. Write tests that `reset_stored` removes a list's record, data file and attempt record when their names differ from the list's only in
   case (made by those names alone, so the test means the same on a case-sensitive volume), that it still leaves another list's files and a
   file of another form, and that the record is removed before the data files (a data file that cannot be removed leaves no record behind).
   See them fail.
2. Match the list's files without regard to case, and remove the record first, then the data files, then the attempt record.
3. Correct the spec's sentence.
4. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_weblists engine.tests.test_crawlguard engine.tests.test_crawllists` from the worktree root: OK, the
new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-31-close-the-low-findings-of-the-security-review-of-the-list-hardening#B`.

### Increment C — The status by the address the list step uses; the copy to main

**Outcome:** goal 5, and completion criterion 6.
**Dependencies:** B.
**Affected areas:** `engine/kb/crawlstatus.py` (`public_lists`), `engine/tests/test_crawlstatus.py`, the status sentence of
`docs/specs/population.md`.
**Steps:**
1. Write tests that `final_host_in_use` is True when the plan writes the list's address with capitals or the default port, and when the plan
   leaves the address out and the record's address is the default; False when the plan names another address; and None when the plan's list
   settings cannot be checked. See them fail.
2. In `public_lists` take the planned address from `weblists.check_plan` of the plan's list settings (with the defaults filled in), and None
   when it refuses them.
3. Correct the spec's sentence. Run the verification and commit in the worktree.
4. Copy A, B and C to main as the constraints say, one increment at a time and each under the run lock, checking each diff, rerunning each
   increment's verification in main and committing each through the helper with exactly its paths.
5. Run `python3 -m kb crawl-status` (read only, from `engine/` in main) and record in the Result whether it says the code is covered by the
   approval; it should say it is not. Tell the owner to run `crawl-approve`.
**Verification:** `PY engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_weblists` from the worktree root, and
again in main after the copy: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-31-close-the-low-findings-of-the-security-review-of-the-list-hardening#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. `test_weblists` and `test_crawlstatus` are run in
more than one increment; their last run counts for the earlier ones. Each increment's tests are run again in main before its commit there.
Nothing wider is run: the changes are in `weblists` and `crawlstatus`, and the lists, status, report, guard and chain tests are their callers'.

## Risks and sensitive actions

- The copy to main voids the crawl's approval: the owner's crawl loop refuses its runs until the owner runs `crawl-approve`. Each copy waits
  for the run lock, so no run is cut by it.
- A stricter reader of the attempt record reads more records as none. The effect is that the list is asked at the next run instead of waiting
  an hour, which is the behaviour before the earlier plan; no list is held stale by it.
- `reset_stored` removes more names (those differing in case). They are only names of that list's own forms in the private lists folder.
- No push: pushing is the owner's word.

## Review record

- Reviewer: the project's review engine through the `ask-codex` bridge, model `gpt-6.1-terra`, profile `standard`.
- Rounds: 2 of a bound of 3; converged (round 2: no meaningful findings).
- Applied, round 1:
  - R1-F1 (major): the two readers of an attempt record did not check the same fields; they now read through one validator of
    `weblists` that checks every field, with tests of missing and wrongly typed fields in both.
  - R1-F2 (minor): the correction of the earlier plan's Result had no place in the work; the scope now puts it in the commit that holds
    this plan.
- Rejected: none.
- Left for the owner: the approval.

## Deferred work

None yet.

## Result


### Increment A

Built in the worktree `lowfix` from 581e23e.

- `weblists.attempt_record(data)` is the one rule: a JSON object with no repeated key and no non-finite number (neither a constant nor a
  literal that overflows, such as `1e999`), `source` and `reason` texts, `status` a failed outcome, `tried` written exactly
  `YYYY-MM-DDTHH:MM:SSZ`, and `in_row` from 1 to `MAX_IN_ROW` (1,000,000). `_read_attempt` reads through it and cleans the reason;
  `_refresh` writes at most `MAX_IN_ROW`. `crawlstatus.failing_lists` reads through it too, opening the file by its own read.
- Spec: the attempt sentence and the alert bullet of `docs/specs/population.md`.

Verification as run: the four new tests errored first (the huge-count test with the `ValueError` of integer string conversion, as the
security review found). The overflowing-number case, added after the review, was checked to be accepted without its new hook. The plan's
line, `PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_crawlstatus engine.tests.test_crawlreport
engine.tests.test_crawlchain` from the worktree root (with `-W error::ResourceWarning` and a made-up `KB_CONFIG_DIR`): 820 tests, OK;
after the review fixes, 820 tests, OK.

Review: the reviewer agent, one exchange, no blocking finding. Applied: an overflowing number is refused (F1); the cases of completion
criterion 3 in both readers' tests (F3); a comment (F4). Recorded: the two readers open the file differently, the status also refusing a
file not the owner's, which only root could place in the owner's private folder (F2, as step 2 allows).

### Increment B

Built in the worktree `lowfix` on A.

- `weblists.reset_stored` takes a list's files whatever the ASCII case of their names (`re.IGNORECASE | re.ASCII`), and removes the record
  first, then the data files, then the attempt record; it still returns the names removed, sorted, and an error names the files removed
  before it in the order they went. `crawlguard.reset_list` and its message are unchanged.
- `Matcher._sweep` stays case-exact, as the Non-goals say.
- Spec: the reset sentence of `docs/specs/population.md`.

Verification as run: both new tests failed first (the case test removed nothing; the order test left the record). The dotless-i case,
added after the review, was seen failing without `re.ASCII`. A long-s name was dropped from that test: on APFS it is the same file as the
name in ASCII case, so the test wrote one file twice. The plan's line, `PY engine.tests.test_weblists engine.tests.test_crawlguard
engine.tests.test_crawllists` from the worktree root: 323 tests, OK; after the review fixes, with C's files set aside, 323 tests, OK.

Review: the reviewer agent, one exchange, no blocking finding. Applied: the case match is ASCII only, so a dotless i or a long s cannot
make another name the list's (F1); the order test also shows the attempt record outlasting a data file that cannot be removed (F2).

### Increment C

Steps 1 to 3, built in the worktree `lowfix` on B.

- `crawlstatus._planned_list_urls` gives the list addresses `weblists.check_plan` makes of a plan's list settings (its defaults filled in,
  its canonical forms), or nothing when they cannot be checked. `_list_settings` takes those settings from the whole approved plan that
  `status` reads, and `public_lists` takes them as `lists` and judges `final_host_in_use` by them; `values`, which holds only the plan
  values the status uses and no list address, is the fallback.
- Spec: the status sentence in the list bullet of `docs/specs/population.md`.

Verification as run: before the code, three of the new direct tests failed (the canonical form, the default address, an http address);
two cases of the cannot-be-checked test passed before it, because their plans name no address. The test through `cs.status`, added
after the review, was seen failing with the list settings not passed. The plan's line, `PY engine.tests.test_crawlstatus
engine.tests.test_crawlreport engine.tests.test_weblists` from the worktree root: 700 tests, OK; after the review fix, 701 tests, OK;
after the docstring, `test_crawlstatus` again: OK.

Review: the reviewer agent, two exchanges. Round 1 had one blocking finding: `status` passed `public_lists` only the plan values it uses,
which hold no list address, so the command always compared with the default address and the direct tests used a dict the command never
builds (F1, applied as above, and closed in the second exchange). Applied: the docstring (N2). Recorded: the direct tests of an unchecked
plan reach a path the command does not, since an approved plan's list settings are checked when it is parsed (F2); with an approved plan
that cannot be read, the status judges by the default addresses while the run refuses, which the status's own note says (N1); the
report and the approval preview do not show this field (F4).

### The copy to main (Increment C, steps 4 and 5)

Each increment was copied from its worktree commit into main under the crawl run lock, main's HEAD and the increment's paths checked
first and main's diff over those paths compared with the worktree commit's (the same each time). The first copy waited for a run of the
card step that held the lock for 82 minutes; the owner allowed the stop file, and the run ended at it. Each increment's verification line
was run again in main before its commit through the helper:

- A: 820 tests, OK; committed `4e0ffa6`.
- B: 323 tests, OK; committed `ee8c461`.
- C: 701 tests, OK; committed with this Result.

The owner ran `crawl-approve` while B and C were being copied. `python3 -m kb crawl-status`, from `engine/` in main after C's copy: the
code not covered ("the engine's code or its model settings have changed since the plan was approved: approve again"). The owner runs
`crawl-approve` again.
