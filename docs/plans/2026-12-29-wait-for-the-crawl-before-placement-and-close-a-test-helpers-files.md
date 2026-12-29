# Wait for the crawl before placement, and close a test helper's files

Status: Completed
Created: 2026-12-29
Candidate: none (two small corrections that follow from findings of earlier reviews and test runs)
Specs: population.md

## Goal

The order of steps that the engine README gives for placing many books waits until a crawl run already under way has ended before
the first placement command, as its section on making `engine/.venv` again already does. A test of `test_agenttopics.py` closes
the files it reads, so the six crawl test modules that run under `-W error::ResourceWarning` print no unclosed-file note.

## Scope

- `engine/README.md`, the paragraph on accepting the model's pick for every unanswered book (`place-review --accept-picks`): its
  order of steps for a library with many proposals.
- `engine/tests/test_agenttopics.py`, the helper `digest` inside
  `test_nothing_is_written_and_an_old_store_is_not_upgraded`.

## Non-goals

- No change under `engine/kb/`, so the code the crawl's approval is bound to is unchanged and no `crawl-approve` is needed.
- No change to what `crawl-status` reports, or to how the runner looks at the stop file.
- No other README section and no other test module.

## Assumptions and constraints

- `crawl-status` says `stopped` as soon as `crawl.stop` exists, while a run already under way finishes its step; `"running": false`
  is what says no run is under way. The README's section on making `engine/.venv` again with copies says so and is the wording
  to follow.
- On the main tree at `336f96b`, `engine/.venv/bin/python -W error::ResourceWarning -X tracemalloc=8 -m unittest
  engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_crawlguard engine.tests.test_crawllists
  engine.tests.test_crawlstate engine.tests.test_agenttopics`, with `KB_CONFIG_DIR` set to an empty folder, ran 988 tests, OK, with
  4 unclosed-file notes. Each names `agent-topics.sqlite` or `candidates.sqlite`, and each traceback ends at line 1732 of
  `test_agenttopics.py`, in `digest`, which reads each file with `open(p, "rb").read()` and never closes it. They are file reads,
  not SQLite connections.
- The tests are run from the repository's root with the main tree's pinned environment, as `engine/README.md` documents. Below,
  `engine/.venv/bin/python -W error::ResourceWarning -X tracemalloc=8 -m unittest` is written `PY`.

## Completion criteria

1. The README's order of steps for many proposals says to create `crawl.stop` and wait until `crawl-status` shows
   `"running": false` before `place-propose`.
2. `PY` over the six modules above prints no `unclosed` line and ends OK.

## Increments

### Increment A — Wait for the crawl in the placement steps, and close the files of the digest helper

**Outcome:** both completion criteria hold.
**Dependencies:** none.
**Affected areas:** `engine/README.md`; `engine/tests/test_agenttopics.py`.
**Steps:**
1. In `engine/README.md`, in the sentence that begins "The order for a library with many proposals", change "stop the crawl loop
   (create `crawl.stop` in the index folder)" so that it also says to wait until `python3 -m kb crawl-status` (from `engine/`) shows
   `"running": false`, because its `state` says `stopped` as soon as the file exists while a run under way finishes its step.
2. In `test_agenttopics.py`, make `digest` read each file inside a `with` block, so the file is closed. The test's assertions do not
   change.
3. Run the verification below and count the `unclosed` lines.
**Verification:** `PY engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_crawlguard
engine.tests.test_crawllists engine.tests.test_crawlstate engine.tests.test_agenttopics`, with `KB_CONFIG_DIR` set to an empty folder:
OK, with no line holding `unclosed`; the README change is read in the diff. A test that fails first is not meaningful here: the
fault is a warning that the run before the change already shows (4 notes).
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-29-wait-for-the-crawl-before-placement-and-close-a-test-helpers-files#A`.

## Verification for the plan as a whole

The plan has one increment; its recorded verification is the plan's. Nothing wider is run: no engine code changes, and the test change
is inside one test.

## Risks and sensitive actions

None identified. The README change is a correction of a documented step; the test change only closes files.

## Review record

- Increment A: the project's `reviewer` agent (read only; model not reported), 1 round of 3, 1 exchange of 6. Outcome: no blocking
  finding.
- Not blocking, deferred: `crawl-status` shows `"running": false` also when it cannot tell whether the run lock is held (`lock_state`
  gives `held: None`, or the lock file is not a plain file), with the fault listed under `faults` (`kb/crawlstatus.py`, `state`). The
  new step and the section on making `engine/.venv` again both say only to wait for `"running": false`. Changing the second section is
  a non-goal of this plan, so both are left for a later change that adds "and its `faults` is empty" to each.
- Left for the owner: nothing.

## Deferred work

None.

## Result

- Increment A, in the main tree (no file under `engine/kb/` changes): the README's order of steps for many proposals now says to
  create `crawl.stop` and wait until `crawl-status` shows `"running": false`, with the reason; `digest` in
  `test_agenttopics.py` reads each file inside a `with` block.
- Verification, from the repository root with `KB_CONFIG_DIR` set to an empty folder: `PY engine.tests.test_crawlstatus
  engine.tests.test_crawlreport engine.tests.test_crawlguard engine.tests.test_crawllists engine.tests.test_crawlstate
  engine.tests.test_agenttopics`: 988 tests, OK, 0 lines holding `unclosed` (988, OK and 4 unclosed-file notes before the change, on
  `336f96b`). `python3 -m kb crawl-status` afterwards reports the code covered by the crawl approval.
- Not run: any other test module; no test was seen to fail first, as the plan says.
- Deferred: the `faults` wording above, in both stop steps of the README.
- The plan as a whole: its one increment's verification is the plan's, and nothing changed after it.
