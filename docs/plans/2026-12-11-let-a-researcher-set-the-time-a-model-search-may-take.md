# Let a researcher set the time a search by meaning may take through the kb helper

Status: Completed
Created: 2026-12-11
Candidate: none (a correction that follows from a finding: the cribbage session's two theme walks were stopped again at the helper's 60-second limit on 2026-12-11, while the crawl was running, and the owner said a timeout should be long or left to the researcher)
Specs: theme-walk

## Goal

An agent that works through the `kb` helper can wait as long as its work needs when the model server is loaded. The commands that read the library alone keep a short limit. The commands that ask the model server (`problem-search` and `theme-walk`) get a long default limit, and the researcher can ask for another one, within a ceiling the helper enforces. When the plan is done, a walk that takes four minutes because `ned` is busy finishes instead of being stopped, and the agent is told how long a call may take before it starts one.

## Scope

- `package/kb/helper/kb`: a limit for each command instead of the one `TIMEOUT = 60`; a `--timeout <seconds>` option of `problem-search` and `theme-walk`, checked by the helper and never passed to the engine; the message of a stopped call names the limit that applied.
- The two skills that call those commands (`walk-from-themes`, `pose-a-problem`), the usage text, `engine/README.md` and the specs lines that name the limit.
- `engine/tests/test_package.py`: the tests that patch or pin the limit and the message, and the tests of the skills' wording.

## Non-goals

- Changing the engine, its model calls or their own limits.
- A longer limit for `search`, `read`, `read-start`, `card-show` or `crawl-topic` (the helper's names of the commands; `card` is `card-show` to the engine): they read local files and keep 60 seconds.
- Making the walk or the problem search faster (the plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk` did that for the vector scan; the wait on the model server is outside it).
- Changing the workbench's `wb run` or the harness's tool timeouts. This plan finds out what they are (Increment A, step 1) and tells the agent in the skills; any change there is the owner's and the workbench's.
- Changing the figure of 60 seconds that `docs/specs/theme.md` records as a measurement against the helper's limit of the time: that line states what was measured then and stays.

## Assumptions and constraints

- The 60 seconds is the helper's: `TIMEOUT = 60` is passed to `run_program` for every command, and the whole process group is killed at it. This was read in the code on 2026-12-11.
- Today the helper's limit is the shorter one: the engine gives one model call the entry's `timeout`, 600 seconds by default (3,600 at most), plus a grace of 15 (`models.py`). So the ceiling of the helper's `--timeout` is 600 seconds, the engine's own default for one model call, and a limit the researcher asks for is then always the shorter one for a single call (the engine ends a call at 615 seconds at the earliest). A longer limit needs a longer per-entry `timeout` in the model config, which is the owner's setting and is outside this plan (see the deferred work).
- The earlier plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk` listed raising the limit as a non-goal. The owner's word of 2026-12-11 replaces that: "if we have a timeout, it should be long (or left up to the researcher to specify)". That plan's text is not changed.
- A long limit must not let one call hold the helper for ever, so the ceiling stays, and the kill of the process group at the limit stays.
- An agent's own shell tool has a time limit of its own, which can be shorter than the helper's. The skills say so; the helper cannot change it.
- The values (a default of 300 seconds and a ceiling of 600, the engine's per-call default, for the two model commands) are a first guess and the builder's call, for the owner to set when approving. The tests use the constants of the helper, not the numbers, except one test of the value one more than the ceiling, built from the constant.
- The skills' rule after a stopped call (the builder's default, for the owner to change when approving): a stop is no longer taken to mean a fault of the setup. The agent may call once more with the same questions and a larger `--timeout` (not above the ceiling), and a second stop is a fault to show the owner, with what the helper said, and not to repeat.
- The message of a stopped call keeps its form with the number of the limit that applied: `kb did not finish in <N> seconds`, with `%d` as it is today. The existing tests that expect `did not finish in 1 seconds` with the limit patched to 1 keep passing.

## Completion criteria

1. `search`, `read`, `read-start`, `card-show` and `crawl-topic` stop a call at 60 seconds as before, with the same message form.
2. `problem-search` and `theme-walk` stop a call at their own default, and at the value of `--timeout` when it is given; a value that is not a whole number of seconds from 1 to the ceiling, a value given twice, or a value with no number is refused before the engine starts.
3. The message of a stopped call is `kb did not finish in <N> seconds` with the limit that applied.
4. `--timeout` is never in the argument list the engine gets, and `theme-walk` still refuses an option it does not know.
5. The two skills say the default, the option and the ceiling, tell the agent to set its shell tool's own timeout at least as long as the one it passes, say the rule after a stopped call as above, and the tests of their wording pass.
6. `python3 -m unittest engine.tests.test_package` passes with `KB_WORKBENCH_CHECKOUT` set.

## Increments

### Increment A — A limit for each command and a `--timeout` for the two model commands

**Outcome:** the helper stops each command at its own limit; `problem-search` and `theme-walk` take `--timeout`; every test that pinned the old constant or message passes against the new helper.
**Dependencies:** none.
**Affected areas:** `package/kb/helper/kb`, `engine/tests/test_package.py` (the three tests that patch `TIMEOUT` at the `problem-search` test near line 299, the `theme-walk` test near line 525 and the `search` test near line 764, and `test_it_says_a_call_stopped_at_the_helpers_limit_is_a_fault_for_the_owner_and_not_to_ask_again`, which parses the helper's `TIMEOUT = ` line and pins its source text and the skill's quoted message), the one line of `walk-from-themes` that quotes the message.
**Steps:**
1. Read `query_engine`, `run_program`, `problem_search`, `theme_walk`, `walk_options`, `options` and `whole_number` (its `NUMBER` pattern allows up to 99999, so the ceiling is enforced by its bounds), the `crawl-topic`, `read` and `card` call sites of `query_engine`, and the tests named above, and say in the Result what each does today. Find out whether `wb run` or the harness puts a time limit on a command (read how `wb run` runs a helper in the workbench checkout, and the harness's own tool timeout), and record what was found and where it was read. If a limit is shorter than the default of 300 seconds, stop and report to the owner before step 4: the values may need to change, or the owner may need to change the limit there.
2. Write the tests first, using the helper's constants: a call of each of the five local commands is stopped at the patched local limit; `problem-search` and `theme-walk` are stopped at their patched default, and at the value of `--timeout` when it is given (the existing tests patch the limit to 1 and use a real one-second hang; the new ones do the same and do not wait longer); `--timeout` of 0, 1.5, -1, `x`, one more than the ceiling, a value with a leading space, a repeated option, an option with no value and an option the command does not take are refused with the engine not started; `theme-walk` refuses an unknown option as before and its refusal text lists `--timeout`; the message of a stopped call has the form `kb did not finish in <N> seconds` with the limit that applied; `--timeout` is not in the argument list the engine gets, for each of the two commands; the `USAGE` text names `--timeout` for the two commands and keeps every substring the tests check today. Change the test that parses `TIMEOUT = ` to read the constants of the helper and to pin the template of the message and the skill's quoted `kb did not finish in <N> seconds`. See them fail.
3. Change the one line of `walk-from-themes` that quotes the message to the form `kb did not finish in <N> seconds` (the guidance around it is Increment B).
4. In the helper: replace `TIMEOUT` by `LOCAL_TIMEOUT = 60`, `MODEL_TIMEOUT = 300` and `MAX_TIMEOUT = 600`; give `query_engine` the limit as a parameter, which each call site passes (a table keyed by the helper's command name is the way, so a `crawl-topic` call and a `read` call keep 60); add `--timeout` to `problem-search` through `options` and to `theme-walk` through `walk_options` (one more single-use name, and its refusal text lists it), checked by `whole_number` against 1 and `MAX_TIMEOUT`, and removed from what goes to the engine; add it to `USAGE`; name the limit in the message of a stopped call.
5. Keep every refusal that exists, and the kill of the whole process group at the limit.
**Verification:** `python3 -m unittest engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set to the workbench checkout. No wider run: nothing outside the helper changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-let-a-researcher-set-the-time-a-model-search-may-take#A`.

### Increment B — Tell the researcher in the skills and the documents

**Outcome:** an agent reading `walk-from-themes` or `pose-a-problem` knows the limits, the option, what to do after a stop and the shell tool's own limit; the documents say what is true now.
**Dependencies:** A.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `package/kb/harness/neutral/skills/pose-a-problem/SKILL.md` (the sentence about a call that runs out of time must agree), `engine/README.md` (the prose that names the helper's 60-second limit near lines 516, 911 and 1432, and the usage lines of the two commands), `docs/specs/theme-walk.md` (the line near 178 that names the limit; it records what is built and changes no direction), `README.md` (the Quick start line near 115 that says numpy makes the theme search fast enough for the helper's 60-second limit: it becomes the 60-second limit of the local reads and the 300-second default, with `--timeout`, of the commands that ask the model server), `engine/tests/test_package.py` (the tests of the skills' wording and their pinned phrases: `did not finish in its time`, `a fault for the owner to see`, `tell the owner what it said`, `do not call again with the same questions` and `a python without numpy`).
**Steps:**
1. Write the tests first: each skill names the default, `--timeout`, the ceiling, that the agent's shell tool needs a timeout at least as long as the one passed, that the ceiling is the engine's own limit for one model call, and the rule after a stopped call (one more call with a larger `--timeout`, a second stop is a fault for the owner to see); the pinned phrases that no longer hold (`do not call again with the same questions`, the reason about a python without numpy) are replaced by the new rule and the test's text is changed with them; the `pose-a-problem` sentence on a call that runs out of time agrees with `walk-from-themes`. See them fail.
2. Update the two skills, the prose and usage lines of `engine/README.md` that name the limit, the walk spec's line and the line of `README.md`.
**Verification:** `python3 -m unittest engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-let-a-researcher-set-the-time-a-model-search-may-take#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands. B's tests run the skills against the helper's source, so `engine.tests.test_package` is rerun after B. No whole-suite run: the engine does not change, so the crawl approval is not affected. The helper reaches a project only when the owner runs `wb rerender` (and, in a project locked to older packages, `wb approve` and `wb upgrade` first); until then the project's agents keep the 60-second helper and its skills.

## Risks and sensitive actions

- A long limit holds a process of the helper, and the engine under it, for up to the ceiling. The ceiling and the kill of the process group bound it. A researcher that asks for the ceiling on every call could keep `ned` busy for a long time; the skills tell it to ask for more time only after a stopped call, not by habit.
- `--timeout` is input from an agent. It is a whole number checked by the helper, never passed on, and never part of a command line; it changes how long a process lives, not what it reads. The reviewer found no concrete risk. Ask the owner whether to run a security review with `security-review` for the helper's input surface; none is planned.
- The helper reaches a project only by the owner's `wb rerender`.

## Review record

**Reviewer agent (`reviewer`), one exchange, whole plan.** Eight findings, three blocking. Applied: the test that parses the helper's `TIMEOUT = ` line and pins the message and the skill's quote moved into Increment A, with the one quoting line of the skill (the guidance around it stays in B); the message of a stopped call is fixed as `kb did not finish in <N> seconds`, which the three existing tests with the limit patched to 1 keep; the skills' rule after a stopped call is stated (one more call with a larger `--timeout`, a second stop is a fault for the owner) and the pinned phrases that no longer hold are named; the tests that pin the limit are named by line; the documents that name the 60 seconds are named; the wait for the owner comes before the values are set (step 1 stops before step 4); `theme-walk` takes the option through `walk_options`, not `options`; a criterion that `--timeout` is never passed to the engine; the commands are named as the helper names them (`card-show`), with a table keyed by command; the claim that the helper's limit is the shorter one was checked against `models.py` and holds only up to 600 seconds. Rejected: none.

**Codex (`wb run review-engine`, plan `plan-ce293ca65ed2dc9c`), 3 rounds of a bound of 3, converged.** Round 1: one finding, applied (the root `README.md` line that ties numpy to the 60-second limit is named in Increment B). Round 2: one finding, applied (the ceiling is 600 seconds, the engine's per-call default, so a limit that the researcher asks for is never longer than the engine allows; a longer ceiling is deferred). Round 3: no findings.

**Left for the owner:** the default of 300 seconds and the ceiling of 600 (the builder's guesses); the rule after a stopped call (one more call with a larger `--timeout`); whether to run a security review of the helper's input surface.

## Deferred work

- The wait itself: if `ned` is often busy for minutes, a walk that sends its questions in parallel or a cache of question vectors would help; not part of this plan.
- A limit in `wb run` or in the harness, if Increment A finds one shorter than the helper's.
- A longer ceiling: it needs a per-entry `timeout` above 600 seconds in the model config (the owner's setting, at most 3,600) and then a higher `MAX_TIMEOUT` in the helper, as a plan of its own.

## Result

**Increment A (built and committed with the trailer `Plan: 2026-12-11-let-a-researcher-set-the-time-a-model-search-may-take#A`).**

*What the helper did before.* `TIMEOUT = 60` was passed by `query_engine` to `run_program` for every command, and the message `kb did not finish in %d seconds` named it. `problem_search` took `--limit` through `options`; `theme_walk` took its options through its own `walk_options`; `whole_number` accepts `^[1-9][0-9]{0,4}$` and checks the bounds, so the ceiling is enforced by the bounds. Three tests patched `TIMEOUT` (`problem-search`, `theme-walk`, `search`), and one skill test parsed the `TIMEOUT = ` line.

*Step 1: the limits outside the helper* (read on 2026-12-11). `wb run kb ...` goes through `commands.py` to `launch.launch`, which calls `subprocess.run` with no timeout (`project-workbench/workbench/launch.py` near line 164); the time-limited `launch_captured` is used by the approval, check and owner-argument paths, not by `wb run`. The harness's shell tool, as described in this session's Bash tool, defaults to 120 seconds and allows 600 per call; that is shorter than the helper default of 300, so the plan's stop applied. The owner was told, and said to keep the recommendation (the default of 300 and the ceiling of 600, with the skills telling the agent to set its shell timeout to match). The cribbage harness's own limit was not read.

*What was built.* `LOCAL_TIMEOUT = 60`, `MODEL_TIMEOUT = 300`, `MAX_TIMEOUT = 600`; `query_engine` takes `timeout` and otherwise uses `MODEL_TIMEOUT` for `problem-search` and `theme-walk` and `LOCAL_TIMEOUT` for every other command; `--timeout` for the two commands (through `options` and `walk_options`), checked by `whole_number` against 1 and `MAX_TIMEOUT`, never in the engine's argument list; the message is `kb did not finish in <N> seconds` with the limit that applied; `USAGE` and the module docstring name the option; the skill's one quoting line is `kb did not finish in <N> seconds`.

*Verification as run.* `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench python3 -m unittest engine.tests.test_package`: 218 tests OK before the reviewer's finding, and the new class `TimeoutTests` failed before the helper change (13 errors and a failure) and passes after. Reviewer agent on the increment: no blocking finding; the three non-blocking ones are applied (this record, two more refusal tests, the `wb run` path confirmed). Codex `review-increment` on A, round 1 of 3, converged with one minor finding, rejected: it asked for every call site to pass its limit, where the built helper picks it in one place (`MODEL_COMMANDS` in `query_engine`); this is a deviation from step 4's wording with the same behaviour, and the tests check each command.

**Increment B (built and committed with the trailer `Plan: 2026-12-11-let-a-researcher-set-the-time-a-model-search-may-take#B`).**

*What was built.* `walk-from-themes` and `pose-a-problem` each have a Time paragraph (300 seconds by default, `--timeout <seconds>` from 1 to 600, 600 being the engine's own limit for one model call, the shell tool's own limit, at least as long as the one passed and at least 300 when none is) and the rule after a stopped call: one more call with the same questions and a larger `--timeout`; a second stop is a fault for the owner to see. The usage lines of the two skills are unchanged, because older tests pin them; the option is named in the Time paragraph. The old reason (a stop may mean a Python without numpy) and the phrase "not a slow answer" are gone from `walk-from-themes`, and the test that pinned the numpy phrase no longer does. `README.md` (the Quick start line), `engine/README.md` (the notes on the helper's limit, the usage of `problem-search` and `theme-walk` through the helper, and the numpy paragraph) and `docs/specs/theme-walk.md` (the line on the helper's limit) say what is true now; `docs/specs/theme.md` keeps its measured "60 s" by the plan's non-goal. New class `TimeLimitSkillTests` reads the numbers from the helper.

*Verification as run.* `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench python3 -m unittest engine.tests.test_package`: 222 tests OK; the new tests failed before the skill edits. Reviewer agent: one blocking finding (`engine/README.md` still gave the old limit and lacked `--timeout` in the `theme-walk` usage), applied, with its non-blocking points (the skill's "call it once" sentence qualified, the retry clause made the same in both skills, the numpy sentence dropped). Codex `review-increment` on B, round 1 of 3, converged with no findings; its paths were the two skills, `README.md`, the walk spec and the tests (`engine/README.md` was reviewed by the reviewer agent only).

**Plan as a whole.** `test_package` 222 OK after B, as the plan requires. Not run: a whole-suite run (the engine does not change, so the crawl approval is untouched). The helper reaches a project only by `wb rerender`; a project locked to older packages needs an upgrade first. The values of 300 and 600 and the rule after a stop were kept as the builder proposed, on the owner's word of 2026-12-11. No security review was run (not asked for).
