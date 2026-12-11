# Bring the failing crawl tests on main up to date

Status: Completed
Created: 2026-12-10
Candidate: none (a correction that follows from a finding: five todo items name tests that fail on main, and one failure was found on 2026-12-10 to be caused by the commit `29706ee` of the plan `2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names`)
Specs: none (tests only)

## Goal

Every test of the three modules below passes on `main`: `test_crawlchain`, `test_crawlreport` and `test_crawlsoak`. Five items on the owner's todo list name them, and this plan closes them. A test that fails on `main` hides a real regression the day one arrives: on 2026-12-10 the verification of three increments had to say "except the known failures", and one failure in `test_crawlchain` was not a known one but a regression of `29706ee` that its verification list did not include.

## Scope

- `engine/tests/test_crawlchain.py`: the report test expects the totals of the books part without the key `withdrawn` that `crawlreport.book_facts` now writes (a regression of `29706ee`); and the test of the files a whole run leaves expects the counters `card`, `fetch`, `seed_searches` and `topic_searches` only, while the decay measure now writes `topic_decay_measured` and `topic_decay_noted`.
- `engine/tests/test_crawlreport.py` and its fixture `engine/tests/fixtures/crawlstatus/report/crawl-2026-11-18.jsonl`: the two tests `test_the_fixture_has_every_step_and_outcome_of_the_spec` and `test_the_lines_by_step_and_outcome` fail because the log fixture has no line of the steps `shelf` and `weave-alike`, which `crawlstatus.STEPS` now holds.
- `engine/tests/test_crawlsoak.py`: the class `TheLongSpan` allows a set of crawl files that lacks `topic-decay.json`.

## Non-goals

- No change to an engine file in `engine/kb`. If a test is found to fail because the code is wrong and not the test, that increment stops and says so; it does not fix the code.
- No change to what a test checks beyond the expected values and the fixture that the code made stale. A test is not weakened, loosened or skipped.
- No full-suite run (see the verification of the whole plan).

## Assumptions and constraints

- The failures are as recorded on 2026-12-10 in the main checkout: `test_crawlreport` 162 tests with 2 failures (`BuildTest`), `test_crawlchain` 60 tests with 2 failures, `test_crawlsoak` 15 tests with 1 failure (`TheLongSpan`, about 490 seconds).
- `crawlstatus.DECAY_COUNTERS` names `topic_decay_measured` and `topic_decay_noted` as discovery's counters of the UTC day for the decay (`crawlrefill.MEASURED` and `NOTED`), written by a whole run, so they belong in the expected counters.
- The fixture is a test file, and tests only change, so no engine file changes, the crawl approval stays valid and the crawl need not be stopped. The change is made in the main checkout directly, after `wb run code-work check`, and committed through the commit helper.
- `test_crawlsoak` `TheLongSpan` is slow (about 8 minutes); it is run in Increment C and nowhere else, once, or again only after a stop of C that the owner has answered.

## Completion criteria

1. `python3 -m unittest engine.tests.test_crawlchain` passes.
2. `python3 -m unittest engine.tests.test_crawlreport` passes, with no test skipped or weakened.
3. `python3 -B -W error::ResourceWarning -m unittest engine.tests.test_crawlsoak` passes.
4. No file under `engine/kb` is changed by the plan's commits.
5. The five todo items are dropped, each only after the test it names passes (the items and their tests are listed under the verification of the plan as a whole).

## Increments

### Increment A — The chain tests

**Outcome:** `test_crawlchain` passes: the report test expects the `withdrawn` total of 0, and the files test expects the two decay counters.
**Dependencies:** none.
**Affected areas:** `engine/tests/test_crawlchain.py`.
**Steps:**
1. Read the two failing tests and their failure text again. Confirm that the report totals differ only by the key `withdrawn: 0`, and that the counters differ only by `topic_decay_measured` and `topic_decay_noted`. If either differs in anything else, stop and report.
2. In the report test, add `"withdrawn": 0` to the expected totals of `data["books"]["totals"]`.
3. In the files test, add the two decay counters to the sorted list of counter keys the run leaves, in sorted order between `seed_searches` and `topic_searches`, with a comment that names `crawlstatus.DECAY_COUNTERS` as the reason.
**Verification:** `python3 -m unittest engine.tests.test_crawlchain` (60 tests, about 20 seconds): all pass. The two tests are shown failing first, as recorded on 2026-12-10.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-bring-the-failing-crawl-tests-on-main-up-to-date#A`.

### Increment B — The crawl report fixture

**Outcome:** `test_crawlreport` passes: the log fixture holds lines for every step in `crawlstatus.STEPS`, and the tests that count its lines expect the new counts.
**Dependencies:** none.
**Affected areas:** `engine/tests/fixtures/crawlstatus/report/crawl-2026-11-18.jsonl`, `engine/tests/test_crawlreport.py`. A search of `engine/tests` found that only `test_crawlreport` reads this fixture file; the folder `crawlstatus` also holds fixtures of the tests of `crawlstatus`, so Increment B runs `test_crawlstatus` as well (362 tests, passing on 2026-12-10).
**Steps:**
1. Read `crawlstatus.STEPS` and `OUTCOMES`, the two failing tests, and the fixture's lines of the neighbouring steps (`weave`, `weave-fit-together`, `weave-same-problem`), and write the lines to add: one for the step `shelf` and one for `weave-alike`, each with the fields its neighbours carry, at times between 05:00 and 08:00 of the fixture's day, so the first and last times stay as they are. The `weave-alike` line has the outcome `skipped` with the reason `not due`, as its neighbours `weave-same-problem` and `weave-fit-together` have: `crawlstatus.count_idle` counts an `ok` line of any weave step into `weave_repairs` and `weave_themes_added`, and the test `test_the_idle_windows_of_the_day_are_counted_from_the_log` expects 1 and 14, which are not stale.
2. Add the lines to the fixture. Run the module and read every test that now differs; each expected number that changes (the count of lines, 45 to 47, at the log test with `"lines": 45` and at the test that appends two junk lines and expects 45; and the counts by step and outcome) is changed to the new value only after the cause is read to be the two added lines.
3. If a test differs for any other reason, stop and report.
**Verification:** `python3 -m unittest engine.tests.test_crawlreport` (162 tests): all pass; the two named tests are shown failing first. Then `python3 -m unittest engine.tests.test_crawlstatus`, which must still pass (362 tests): if a test of it moved, the increment stops and says which.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-bring-the-failing-crawl-tests-on-main-up-to-date#B`.

### Increment C — The long-span soak test

**Outcome:** `test_crawlsoak` `TheLongSpan` passes: the set of crawl files it allows holds `topic-decay.json`.
**Dependencies:** none.
**Affected areas:** `engine/tests/test_crawlsoak.py`.
**Steps:**
1. Read the failing assertion in `audit_the_sizes`. Confirm that the only file missing from the allowed set is `topic-decay.json`.
2. Add `topic-decay.json` to the allowed set. The failing assertion stops the run, so the assertions after it (the size bounds of `guard.json` and `breaker.json`, and the counters per day, at most 15, and in all) have not run on today's data, and the two decay counters a day may now exceed the bound of 15. If one of them fails, do not change a bound: stop, report the measured value, and leave the choice to the owner. A second run of about 8 minutes is then expected.
**Verification:** `python3 -B -W error::ResourceWarning -m unittest engine.tests.test_crawlsoak` (the form the README documents for the soak; 15 tests, about 490 seconds): all pass.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-bring-the-failing-crawl-tests-on-main-up-to-date#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands, because the three increments change three separate test files and no engine file. Nothing is rerun after C: the three increments change three separate test files, so the passing run of each stands, and the soak is run once, in C. When C is committed, the five todo items are dropped, each only after the test it names has passed in this plan, with `wb run todo drop <id>` as one simple command each: `test-crawlreport-has-two-failing-buildtest-tests-on-main` and `two-crawl-report-tests-fail-on-main-because-the-log-fixture` (the two `test_crawlreport` BuildTest tests, passing in B); `test-crawlchain-theothermachinesreaders-expects-no-topic-dec` and `chain-test-of-the-files-a-run-leaves-fails-on-the-topic-deca` (the two counter and report tests of `test_crawlchain`, passing in A); and `the-long-span-crawl-soak-test-fails-on-main-topic-decay-json` (`TheLongSpan`, passing in C). The output of each drop is kept in the Result. **A wider run is recommended once, and only the owner decides it:** a search of `engine/tests` for the key `not_filed_by_the_crawl` found only `test_crawlchain` and `test_crawlreport` (`test_shelfapply` has the phrase in a test name), but the regression of `29706ee` shows that a test of another module can read a part of the engine that a change touched; the whole suite would find any other, at a cost of its run time (not measured for this plan). The plan does not run it.

## Risks and sensitive actions

- **A stale expectation that hides a real bug:** a changed expected value could mask a code fault. Each step says to read the cause first, and the plan stops when a failure is not the one recorded.
- **A fixture that is not the log the engine writes:** the lines added to the report fixture are written by hand from the neighbouring lines, so they are only as true as those; the plan does not generate them from a run.
- **The slow soak test:** it runs about 8 minutes and reads every crawl book several times, in a temporary library; it touches nothing of the owner's.
- No secret, no network, no model call, no change to the crawl or its approval.

## Review record

Reviewed on 2026-12-10 by the `reviewer` agent (1 round, no blocking finding) and then by codex through `wb run review-engine review-plan` (model gpt-5.6-terra for rounds 1 and 2, gpt-6.1-sol for round 3; 3 rounds of the bound of 3; converged in round 3 with no findings).

Applied, each checked against the code or the README first:
- Reviewer 1: the added `weave-alike` line has the outcome `skipped` with the reason `not due`, because an `ok` line would change the idle counts that `test_the_idle_windows_of_the_day_are_counted_from_the_log` expects and that are not stale.
- Reviewer 2: the two hard-coded line counts (45 to 47) are named in Increment B.
- Reviewer 3: the two decay counters go in sorted order, between `seed_searches` and `topic_searches`.
- Reviewer 4: Increment C stops, and does not change a bound, if an assertion after the failing one fails on today's data.
- Codex R1-F1: the verification commands use `python3`, and the soak the documented flags `-B -W error::ResourceWarning`; `python3` shows the same two failures as the project's environment.
- Codex R2-F1: no rerun after C, so the soak runs once.
- Codex R2-F2: the five todo items are listed with the test and increment of each, and are dropped after their tests pass.

Rejected: none. Left for the owner: whether to run the whole suite once after the plan (see the verification of the plan as a whole).

## Deferred work

- A whole-suite run, if the owner decides to run one, to find any other test that a change of the engine left stale.

## Result

### Increment A

Done on 2026-12-10, in `engine/tests/test_crawlchain.py` only: the expected totals of the report test now hold `"withdrawn": 0`, and the expected counters of the files test hold `topic_decay_measured` and `topic_decay_noted` between `seed_searches` and `topic_searches`, with a comment that names `crawlstatus.DECAY_COUNTERS`. Step 1 was confirmed first: the two failures differed from the expectation by those keys and nothing else.

Verification as run (`python3`, main checkout): `python3 -m unittest engine.tests.test_crawlchain` gave 60 tests, 2 failures before the change and OK after it.

Review: the `reviewer` agent found nothing, blocking or not; codex (`review-increment`, 1 round of 3) found nothing and converged. Not run: the other modules, which the increment does not touch.

### Increment B

Done on 2026-12-10. The fixture `engine/tests/fixtures/crawlstatus/report/crawl-2026-11-18.jsonl` got two lines: a `shelf` line (`ok`, n 1, 05:01:10Z, after the `move` line) and a `weave-alike` line (`skipped`, reason `not due`, n 1, 07:00:28Z, after `weave-fit-together`), so the first and last times and the idle counts are unchanged. In `engine/tests/test_crawlreport.py` two literals changed, 45 to 47: the `"lines"` of the day-counts test and the count of the bad-lines test. Each of the two was changed only after the failure showed the count of lines as the one difference.

Verification as run (`python3`, main checkout): `python3 -m unittest engine.tests.test_crawlreport` gave 162 tests, with the two named tests failing before. After the two fixture lines only those two named tests passed and exactly two others differed, by 47 against 45. After the two literals it gave 162 OK. `python3 -m unittest engine.tests.test_crawlstatus` gave 362 OK.

Review: the `reviewer` agent found nothing; codex (`review-increment`, 1 round of 3) found nothing and converged.

### Increment C

Done on 2026-12-10. In `engine/tests/test_crawlsoak.py` the set of crawl files that `audit_the_sizes` allows now holds `topic-decay.json`, the file that `topicdecay.FILE` names; the assertion is still a subset check and nothing else changed. Step 1 was confirmed first: that name was the only extra file in the failure.

Verification as run (`python3 -B -W error::ResourceWarning -m unittest engine.tests.test_crawlsoak`, main checkout): 15 tests OK in 477 seconds, where `TheLongSpan` had failed before. The assertions after the old failure (the size bounds of `guard.json` and `breaker.json`, and the counters per day, at most 15, and in all) ran on today's data and passed, so the stop condition of the step did not arise and no bound was changed. The soak ran once.

Review: the `reviewer` agent found nothing; codex (`review-increment`, 1 round of 3) found nothing and converged.

### The plan as a whole

All three increments are committed (A `39121ce`, B `fc81a72`, C in the commit that holds this text). `test_crawlchain` (60), `test_crawlreport` (162) and `test_crawlsoak` (15) pass, and `test_crawlstatus` (362) still passes. No file under `engine/kb` was changed. No whole-suite run was made: it was left to the owner and the owner has not asked for it.

The five todo items were dropped after C was committed, each by `wb run todo drop <id>` and each printed back as dropped: the two `test_crawlreport` items (`test_crawlreport has two failing BuildTest tests on main`, added 2026-12-06; `Two crawl report tests fail on main because the log fixture lacks the weave-alike step`, added 2026-12-08), the two `test_crawlchain` items (`test_crawlchain TheOtherMachinesReaders expects no topic decay counters and fails on main`, added 2026-12-07; `Chain test of the files a run leaves fails on the topic decay counters`, added 2026-12-05) and the soak item (`The long-span crawl soak test fails on main: topic-decay.json is not in its allowed crawl files`, added 2026-12-05). The one deferred entry, a whole-suite run, was added to the todo list as a new item.
