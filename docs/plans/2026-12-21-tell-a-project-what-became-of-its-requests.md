# Tell a project what became of its requests

Status: Completed
Created: 2026-12-21
Candidate: useful-sources#tell-when-it-arrives
Specs: crawl-topics.md, knowledge-base.md

## Goal

An agent working in a project learns, at the start of its work with the library and without having to think of looking, what became of
the topics and papers its project asked for since the project last looked: a topic that was loaded, found nothing to serve or expired,
the books a topic brought in, a paper that is now in the library (with its book id), and a request that ended, with its reason.

When the plan is done, `kb news --project NAME` gives one project's changes since its last look, and `kb news --project NAME --seen CURSOR`
records that the project has seen them. The package's skills tell the agent to run the first once before its first library call of a
session, to tell the user what arrived, and then to run the second.

## Scope

- In the engine: a small store of each project's last look, `crawl/request-looks.sqlite` in the index root, under the file and lock
  rules of the agent topic store; a read of the two request stores for one project's changes since that look; and the command
  `request-news --project NAME [--seen CURSOR]`. `agentworks.listing` gains the time a request ended, which the read needs.
- In the package: the helper's command `news --project NAME [--seen CURSOR]`, which passes the reply through checked field by field; one
  step in five skills that use the library; package version 0.1.7.
- The documents: `crawl-topics.md` (a new section), the engine README, `README.md` and `knowledge-base.md` where they list the helper's
  commands and stores.
- **A fourth store that agents write through the helper.** `knowledge-base.md` calls the module a read-only interface and records each
  store the helper writes as an exception the owner allowed. Approving this plan allows the store of looks as the fourth, and Increment
  B records it so.

## Non-goals

- A message outside an agent's session (mail, a notification, a hook the owner registers). The workbench does not install a
  session-start hook for a module, so the skills are where the agent is told to look.
- Finding more copies of a paper, or getting past a paywall or a site's refusal (the candidate's boundary).
- Showing a topic's reason or test questions, or anything of a paper request but what `crawl-work list --project` shows.
- Changing how the crawl serves a topic or a request.

## Assumptions and constraints

- **The window.** A reply covers the changes whose time `x` satisfies `look < x <= read_to`, where `look` is the project's recorded last
  look and `read_to` is fixed before either request store is read, at the whole second 300 seconds before the clock, and given in the
  reply. Every event is filtered against that fixed upper bound. The stores stamp events in whole seconds and stamp a write before it
  commits, so an event still being written, or written while the stores are read, has a time after `read_to` and comes in a later
  reply: a write is far shorter than 300 seconds, as each store's lock bounds it. Changes of the last five minutes are therefore shown
  the next time. This holds only if each event is stamped with the clock when it is written. The crawl's refill read the clock once at
  its start and stamped every topic finish and request end of the refill with that time, which can be many minutes before the write
  (found by the security review of Increment A). So Increment A makes the refill stamp each finish and each end with the clock at the
  write. A project with no look recorded, or one whose look is older than 180 days, has `look = read_to - 30 days`.
- **What counts as a change, for a topic.** For each of the project's own agent topics that is not removed: a finish (loaded or
  unserved) or an expiry inside the window. `fulfilled` is the agent's own act and is not news. A topic loaded and then renewed inside
  the window shows only as outstanding, because `listing` gives a topic's latest state; that is a known limit, stated in the spec.
- **Books a topic brought in.** For each such topic with a finish or an expiry inside the window, or still live: the number of its
  books with outcome kept and state active whose `added` time is inside the window, read with `agenttopics.books(..., since=<the
  date of look>, limit=MAX_BOOKS)` and filtered to the second by each book's `added`. A book with no usable date is not counted. When
  `books` leaves some out, the count is given as a lower bound (`at_least: true`). When `books` refuses because the crawl queue is busy,
  that topic's count is `null` with `busy: true` and the rest of the reply stands. A book added before the look but released from
  holding after it is not counted; the spec says so. At most 30 topics are read this way (the bound's `max_outstanding`), newest first
  by their latest change; any other topic in the reply has its count `null` with `not_read: true`, and the reply gives
  `books_not_read`, the number of such topics.
- **What counts as a change, for a paper.** For each of the project's own paper requests that the owner has not removed: an end inside
  the window, either available (with the book id) or ended (with its reason from the fixed list in `agentworks.py`). A request still
  open, and a topic still outstanding, are counted, not listed.
- **The size of a reply, and paging.** At most 50 changes are listed, and the engine also holds the printed reply to a budget of 48,000
  characters. Each change has a stable key within its second, built from fields the two listings already give, so that neither store's
  interface changes for it: `topic:<state>:<the topic's key>` for a finish, `expiry:<the topic's key>` for an expiry, and
  `work:<request id>` for a paper request. A topic's key is `agenttopics.key_of` of its text, unique in the store; a topic cannot
  finish twice in one second, since `renew` refuses a renewal in the second of a finish. Changes are ordered by time, then by that key, and the window is every change after the
  recorded look `(time, key)` and at or before `read_to`. Changes are taken oldest first while both limits hold; a single change always
  fits, since the longest text the engine accepts is far below the budget, so every reply lists at least one. When a limit stops the
  list, the reply gives `more: true` and a `cursor`, the `(time, key)` of the last change listed; marking the cursor seen keeps every
  change not yet listed inside the next window, including the rest of the same second, so the agent runs the command again for the rest
  and nothing is lost. When `more` is false the cursor is `read_to` itself. The book counts of a topic are given in the reply that
  lists the topic's own change, or, for a live topic with no change, in the reply whose `more` is false. The budget leaves room under the helper's `MAX_TEXT` (65,536) for its framing and for the escaping of
  characters, so that a reply is never cut short; a test fills 50 changes with titles of the longest length the engine accepts.
- **Seen is a second step.** `request-news` without `--seen` reads and writes nothing. `--seen CURSOR` records the look as the cursor a
  reply gave, a UTC time stamp optionally followed by `/` and a change's key, and is refused when it is malformed, after the time it is
  given or not after the recorded look. So a reply that fails, is cut short or times out loses nothing:
  the agent runs the command again. Whichever session of a project marks a look first takes the news for that project.
- **A project's own requests** are found as the stores group projects (`agenttopics.key_of`), the same rule `crawl-work list --project`
  uses. A name is a claim, as for the used notes and as decision `2026-12-17-agents-ask-for-a-specific-work-within-a-bound` says of a
  paper request. Giving another project's name shows that project's paper requests, which `crawl-work list --project` already shows,
  and **which topics are that project's**, which nothing else shows to an agent: `crawl-topic list` gives every topic's text with no
  project. Approving this plan accepts that link being shown for a claimed name. It can also mark another project's look, which makes that
  project miss one round of news.
- **The store's limits:** at most one row per project key; at most 1,000 rows, and when full a new project's look is not recorded (it
  is refused with a message, and that project sees 30 days again), so that no caller can evict a real project's look; at most 50 new
  project keys a day; rows older than 180 days dropped on a write; mode 600, no link, `BEGIN IMMEDIATE`, every row checked when read,
  as `agentworks.py` does.
- **Read only, but for the looks.** The command reads the two request stores without upgrading them (`agenttopics.listing(...,
  upgrade=False)`), reads the library with `Store(cfg, write=False)`, writes only the store of looks and only with `--seen`, and calls
  no model and no network.
- **The crawl approval.** The approval's digest covers a fingerprint of every file under `engine/kb/`, so Increment A voids it once it
  is copied to the main checkout. The engine change is built in a worktree, the owner is told before the copy, and the owner approves
  the crawl again in a terminal.

## Completion criteria

1. `request-news --project NAME` prints a project's topic and paper changes in its window, with `read_to`, and writes nothing;
   `--seen CURSOR` records the look; a project with no look sees the last 30 days.
2. `kb news --project NAME [--seen CURSOR]` through the helper gives the same reply, checked field by field, and refuses any other option.
3. Each of the five skills tells the agent to run `kb news` once before its first library call of a session, to tell the user what
   arrived, and then to mark it seen.
4. The specs and READMEs describe the command and the store as built.

## Increments

### Increment A — The engine shows one project's changes since its last look

**Outcome:** `python3 -m kb request-news --project NAME [--seen CURSOR]` prints, as one JSON object, the project's changes in its window
and `read_to`, and with `--seen` records the look.
**Dependencies:** none.
**Affected areas:** a new `engine/kb/requestnews.py`; `engine/kb/agentworks.py` (`listing` gains `ended_at`); `engine/kb/__main__.py`;
a new `engine/tests/test_requestnews.py`; `engine/tests/test_agentworks.py`; `engine/README.md`; `docs/specs/crawl-topics.md`;
`engine/kb/crawlrefill.py` and `engine/kb/crawlworks.py` (a finish and an end stamped at the write), with `engine/tests/test_crawlrefill.py`
and `engine/tests/test_crawlworks.py`.
**Steps:**
1. Write the failing tests first, on a temporary index root:
   - a topic finished or expired inside the window is listed; one at `look` exactly is not, and one at `read_to` exactly is;
   - kept, active books added inside the window are counted, and books before it, weeded books and undated books are not;
   - a busy queue gives that topic `busy: true` and the rest of the reply stands;
   - with more than 30 topics to count, the 31st and later have `not_read: true` and `books_not_read` counts them;
   - an event written after `read_to` was fixed but while the stores were read is not in this reply and is in the next, after
     `--seen <cursor>`;
   - a request that finishes after its store was read, in the same second as the clock when `read_to` was fixed, is delivered by a
     later reply after the earlier one is marked seen; an event of the last 300 seconds is not listed yet;
   - the keys of a cursor are built from the listings' own fields, and two changes of one second order the same way on every read;
   - a paper request that became available is listed with its book id, and one that ended is listed with its reason;
   - a request the owner removed is not listed, even if it had ended, and a removed topic is not listed and its text never shown;
   - a fulfilled topic is not listed;
   - open requests and outstanding topics are counted and not listed;
   - another project's requests never appear;
   - more than 50 changes give the oldest 50, `more: true` and a cursor; marking the cursor seen and asking again gives the rest, until
     every change has been listed exactly once and `more` is false;
   - 50 changes whose titles are of the longest length the engine accepts give a printed reply within 48,000 characters, and paging
     through them by `--seen` lists every one;
   - more changes in one second than one reply holds, by count and by the character budget, are paged through by the cursor with none
     lost and none listed twice;
   - a project with no look, and one whose look is older than 180 days, see 30 days;
   - without `--seen` the store of looks is not made or changed;
   - `--seen` records the look, and refuses a time in the future or older than the recorded look;
   - the store refuses a link and a wrong mode, holds one row per project key, refuses a new project when it holds 1,000 rows, refuses
     the 51st new key in a day, and drops rows older than 180 days on a write;
   - `agentworks.listing` gives `ended_at` (null for an open or removed request).
2. Add `ended_at` to the rows of `agentworks.listing`, as a stamp or null.
3. Write `requestnews.py`: the store of looks, modelled on `agentworks.py`, and `news(index_root, cfg, *, project, now)` and
   `seen(index_root, *, project, at, now)`. It reads the two stores through `agenttopics.listing(..., upgrade=False)`,
   `agenttopics.books` and `agentworks.listing`, not their files directly.
4. Add the subcommand to `__main__.py`, reading the library with `Store(cfg, write=False)` as `used` does.
5. Write the reply's shape in the engine README, beside "Used notes". Write the behaviour in `crawl-topics.md`, as statements marked
   `[builder]`, in a new section "What a project learns of its requests". Include the known limits (a renewed topic, a book released
   from holding) and that a project name is a claim that shows which topics are that project's.
6. Make the refill stamp at the write. Today `crawlrefill._settle` passes the refill's start time to `agenttopics.finish`; it will
   pass the context's clock read at that call. `crawlworks.run` takes the clock as well and stamps each `agentworks.finish` with it, read
   at the call. Nothing else the refill does with its start time changes. Write the tests first:
   - in `test_crawlrefill`, a clock that moves on during a refill gives a topic finish the later time;
   - in `test_crawlworks`, the same for a request's end.
   A topic that expires between the refill's start and its finish is refused its finish, as `agenttopics.finish` refuses any topic that
   is not live. Its expiry is then the news, and a test shows it.
7. Build it in a worktree. Before copying it to the main checkout, tell the owner that the copy voids the crawl approval.
**Verification:** from the repository root, `engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.test_requestnews
engine.tests.test_agentworks engine.tests.test_agenttopics engine.tests.test_crawlworks engine.tests.test_crawlstatus
engine.tests.test_crawlrefill engine.tests.test_crawlrun`, in the worktree and again on the main checkout after the copy.
`test_crawlworks` and `test_crawlstatus` cover the other callers of `agentworks.listing`. The last two cover the refill and the run
that calls it. `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-tell-a-project-what-became-of-its-requests#A`.

### Increment B — The helper and the skills

**Outcome:** an agent runs `wb run kb news --project '<project>'` once, before its first library call of a session, tells the user what
arrived, and then runs `wb run kb news --project '<project>' --seen <cursor>`.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb`; `package/kb/module.json` (version 0.1.7, `news` in `arguments`, the description); the skills
`find-a-passage`, `pose-a-problem`, `walk-from-themes`, `suggest-topics` and `ask-for-a-paper`; `engine/tests/test_package.py`;
`README.md`; `docs/specs/knowledge-base.md`.
**Steps:**
1. Write the failing tests in `test_package.py`:
   - `news` needs `--project`, checks it as `crawl-work list` does, and takes `--seen` with a cursor of the engine's form (a UTC time stamp, optionally `/` and a key
     of one of the three kinds) and nothing else;
   - it passes the reply only when every field is one the engine gives: field names, states, reasons from the fixed list, book ids,
     time stamps, cursors, counts, booleans, and the two free texts (a topic's text and a request's `asked`), checked for length and with
     `plain()` as `worklist` checks `asked`;
   - a row of another project fails the whole reply;
   - the reply of the engine at its 48,000-character budget, with the longest titles, passes the helper whole and is not cut;
   - each of the five skills names the command, says to run it before the first library call, to mark it seen after telling the user,
     and that a refused or failed reply never stops the work;
   - the declaration lists eleven commands and version 0.1.7.
2. Add `news()` to the helper, with a shape function in the manner of `worklist`, and the usage text and the module's docstring.
   `--seen` takes a value, so the helper's `options()` reads it as it reads any option.
3. Add the step to the five skills. Each names both commands and says:
   - tell the user what arrived and what ended, in a sentence or two;
   - read the books that arrived when they bear on the work;
   - mark it seen only after telling the user, and when the reply says `more`, run the command again and repeat;
   - never stop the work for a refused or failed reply.
4. Describe the command in `README.md`. In `knowledge-base.md`, record the store of looks as the fourth store the helper writes,
   allowed by the owner's approval of this plan.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W error::ResourceWarning
-m unittest engine.tests.test_package` from the repository root; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-tell-a-project-what-became-of-its-requests#B`.

### Increment C — The engine takes every cursor it gives

**Outcome:** `request-news --seen` takes the cursor of every change the engine lists, including a topic whose key does not fold to
itself, and the helper passes every change the engine lists, so that a project's paging never stops at such a change.
**Dependencies:** A, B.
**Affected areas:** `engine/kb/requestnews.py` (`_is_key`); `engine/tests/test_requestnews.py`; `package/kb/helper/kb` (`key_letter`);
`engine/tests/test_package.py`; `docs/specs/crawl-topics.md` if its text on cursors needs it.
**Steps:**
1. Write the failing tests first in `test_requestnews.py`:
   - a topic `Game theory` with U+05B4 and U+309B, finished in the window, is listed, and `--seen` takes the cursor of its change;
   - with more changes than one reply holds and the cut falling on that change, paging by `--seen` lists every change once;
   - a key with a space, `:`, `/`, an upper-case letter that case folding changes, a Latin accent (U+0301), a hidden character the engine
     drops (U+3164, U+FE0F) or more than `MAX_TOPIC_KEY` characters is still refused, and so is a stored look holding one;
   - a Cherokee topic, whose key holds capital letters because case folding maps Cherokee to them (the second security look at
     Increment C), is paged through by `--seen` with the cut falling on it;
   - over every code point, alone and between marks, each character of a key `key_of` makes from a topic `check_topic` accepts passes
     the character check.
   And in `test_package.py`: the helper passes a reply that lists a Cherokee change, and takes its cursor.
2. In `_is_key`, check a topic key by its characters (the security look at Increment B, M1): each character a letter or a digit that
   case folding leaves as it is (`c.casefold() == c`), `+`, `#`, or a mark that is not a Latin accent, and none the engine drops as
   hidden. Do not fold the key again. Make the helper's `key_letter` the same rule, in place of its test for upper case.
3. Build it in a worktree. Before copying it to the main checkout, tell the owner that the copy voids the crawl approval.

**Verification:** from the repository root, `engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.test_requestnews`, and
`KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_package`, whose test against the real engine reads the changed check. Both run in the worktree and again on the main
checkout after the copy. `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-tell-a-project-what-became-of-its-requests#C`.

## Verification for the plan as a whole

When B is done, A's tests are confirmed to stand. B changes no file under `engine/kb/`, so they are not rerun. Increment B's
`test_package` run is the last check of B. No wider run is needed: the only function A changes that other code calls is
`agentworks.listing`, whose callers' tests A's verification runs. C changes only `_is_key`, which nothing outside `requestnews.py`
calls, and its verification reruns the two modules that read it.

## Risks and sensitive actions

- **The crawl approval is voided** when Increment A is copied to the main checkout. The owner is told before the copy and approves the
  crawl again in a terminal; until then, runs are refused.
- **A project name is a claim** (above). A claimed name shows which topics are that project's, which `crawl-topic list` hides, and it can
  make that project miss one round of news. Approving the plan accepts both.
- **A new store in the index root** that agents write to, the fourth. It is bounded by rows, by new keys a day and by its file rules,
  and holds only project keys and times.
- **A security review.** The store of looks (a file in the owner's index that the helper writes, with a project name from an agent as its
  key) and the cross-project visibility of a claimed name are surfaces the project's policy names. Before Increment A begins the owner
  is asked once whether to run a security review with the installed `security-review` module, covering the store's file handling, the
  checks of the project key and of `--seen`, and what a claimed name shows and marks. It runs only on the owner's word; the answer is
  recorded in the Result.

## Review record

- **Reviewer agent** (read only), one exchange: 13 findings, one blocking. All applied:
  - F1 (blocking): `agentworks.listing` drops the end time, so it gains `ended_at`, `agentworks.py` joins the affected areas, and A's
    verification runs the crawl-status and crawl-works tests.
  - F2: book counts are defined to the second, as kept and active books only; undated books are not counted; `busy` and `at_least`
    are given.
  - F3: the topic store is read with `upgrade=False`.
  - F4 and F5: the look is marked in a second step (`--seen`), not before printing, and `--peek` is dropped.
  - F6: a claimed name shows which topics are that project's, which nothing else shows; the plan says so for the owner's approval.
  - F7: the two free-text fields are checked, and removed requests and topics are not listed.
  - F8: `--seen` takes a value, as the helper's option reader needs.
  - F9: the store of looks is named as the fourth store the helper writes.
  - F10: a full store refuses a new project rather than evict one; new keys are limited to 50 a day; the window's edges are fixed; the
    known limits are stated.
  - F11: the spec marker is `[builder]`.
  - F12: the whole-plan verification says "no file under `engine/kb/`".
  - F13: `fulfilled` is not news.
- **Codex** (`wb run review-engine review-plan`), 3 rounds of 3:
  - Round 1 (`gpt-5.6-terra`): R1-F1, `read_to` fixed before the stores are read; R1-F2, topics past the cap of 30 marked `not_read`;
    R1-F3, the owner asked about a security review before A. All applied.
  - Round 2 (`gpt-5.6-terra`): R2-F1, a 48,000-character budget enforced by the engine. Applied.
  - Round 3 (`gpt-6.1-sol`): R3-F1, a cut reply would lose the changes it left out once marked seen; changes are now paged oldest
    first, by whole seconds, with `more`. Applied.
  - The owner extended the bound to 4 rounds.
  - Round 4 (`gpt-6.1-sol`): R4-F1, the same-second exception still lost changes; a cursor of time and a stable key replaces it, and
    a test pages through one second larger than a reply. Applied.
  - The owner extended the bound to 5 rounds, the ceiling.
  - Round 5 (`gpt-6.1-sol`): R5-F1, times are whole seconds and stamped before commit, so `read_to` now stops 300 seconds before the
    clock; R5-F2, the cursor's keys are now built from fields the listings already give, so no store's interface changes for them.
    Both applied, with tests.
- **Outcome:** not converged at the ceiling of 5 rounds; the fixes for R5-F1 and R5-F2 have had no round of their own, and no further
  round is possible. Increment A's tests cover both. Whether to approve is the owner's.

## Deferred work

- A session-start hook that runs `kb news` without the agent being told: it needs the workbench to install module hooks, which its
  roadmap leaves out.
- Telling the owner, in `crawl-status`, which projects have not looked at their news for a long time.
- A trial in a real project, by the owner, once the package is upgraded there.

## Result

- **Approval:** 2026-12-21, at level `ask`, region `c3ed55a7d34cded70fd52997b08c704e10ebc39eba7bbc72841c2925be852a40`, digest
  `998f1f7036241103b7348a409c24566f`; the plan and its review committed as `f3cd6e5`.
- **Security review:** asked before Increment A began; the owner said yes. It runs on Increment A's code in the worktree, before the
  copy to the main checkout, as the review needs code to test.
- **Increment A, in progress (worktree, not copied to main, not committed).** Built in a worktree: `requestnews.py`, `ended_at` in
  `agentworks.listing`, the `request-news` subcommand, `test_requestnews.py` (42 tests), the pinned shape in `test_agentworks.py`, the
  engine README and the spec section. The verification line ran in the worktree before the last two fixes: 735 tests, OK; after them,
  `test_requestnews` alone: 42 tests, OK.
  - Reviewer agent, round 1: F1 (book counts went to unchanged topics first) and F2 (a last reply could pass the budget), both
    blocking, applied; F3 (a cut cursor on a long topic key was refused) applied; F4 (book counts shrink across pages) recorded as a known
    limit; F5 (tests missing or weak) applied; F6 (a fulfilled topic's expiry was listed) applied; F7 (the verification not fully
    reported) to be met by the final run.
  - Security reviewer: High, a cursor before 1970 stored a row the store's check refuses, locking every project out: fixed (a cursor
    older than 180 days is refused), with a test. Low: a missing crawl folder gave a raw error, fixed; the shape check's pattern
    escaped, fixed; the spec now says a claimant can mark a look every round, that invented names can fill the store, and that reading
    the queue can make its empty side files. The two output-size and cursor findings were the reviewer's F2 and F3, fixed.
  - Security reviewer, Medium: the crawl's refill stamped a topic's finish and a request's end with the clock read at the start of the
    refill (`crawlrefill._run`), not at the write, so a finish stamped earlier than a look already marked was never shown. The owner
    chose to stamp at the write; the plan was amended (step 6, the affected areas, the verification line) and approved again on
    2026-12-21 at level `ask`, region `0b969464df26bc66a309461baab1128e4d7c02f4015e579fafcee548eb0534e9`, digest
    `c98773b2b051d89805bbe189265140cf`.
  - Step 6 done in the worktree, tests first. The three new tests failed before the change and pass after it. `crawlrefill._settle` stamps
    a finish with `ctx.clock()`, and `crawlworks.run` takes `clock` and stamps every end with it. The verification line, as amended, ran
    in the worktree: 1,022 tests, OK, with 21 ResourceWarnings printed and ignored (the refill and run modules alone print 15 on unchanged
    main). `wb run code-work check` refuses to run in a worktree, so it runs on main after the copy.
  - Reviewer agent, round 2: no blocking findings. Applied: the request-end test now reads a clock that moves at each read; the
    `--seen` help says what it prints. Deferred to the owner's todo list: a stale comment in `agenttopics.finish` (outside the affected
    areas), and a book count that fails for a reason other than a busy queue failing the whole reply (not covered by the plan).
  - Second security look at the fixes: no material finding on the cursor bounds, the reply size, the missing folder, the shape check or
    the stamp at the write (an end committed 4.1 s after its stamp under a held lock, against the 300 s delay). Low, applied: the
    cursor key bound lowered from 18 to 4 times `MAX_TOPIC` (the longest key of one stored character, measured over every code point, is
    3), so the reply of `seen` and a stored look stay small, with a test. Low, recorded as a known limit in the spec: a project refused by
    a full store sees only the first page of its 30 days.
  - The verification line, as amended, after these fixes, in the worktree: 1,023 tests, OK (21 ResourceWarnings printed and ignored,
    as before).
  - The owner was told that the copy voids the crawl approval and said yes. Copied to the main checkout on 2026-12-21. There, the
    verification line ran again: 1,023 tests, OK, 21 ResourceWarnings printed and ignored; `wb run code-work check`: 143 plans checked,
    no problems. The crawl is refused until the owner runs `crawl-approve` in a terminal.
  - The owner approved the crawl again in a terminal on 2026-12-21: digest `d999fc7fc4c3129d18a02e685bd6d2bb`.
- **Increment A, done.** Committed as `80f73e2`.
- **Increment B, in progress (main checkout, not committed).** Tests first: the new package tests failed before the helper and the skills
  had them. Built: the helper's `news`, which checks the project and the cursor before the engine starts, passes each as one
  `--name=value` argument, and passes a reply only when every field is one the engine gives (`newsreply`, `seenreply`); the declaration at
  0.1.7 with eleven commands; the same first section in the five skills; `README.md` and the fourth store in `knowledge-base.md`. The
  verification line ran: 281 tests, OK. The test against the real engine ran (50 replies at its size budget, paged through by `--seen`),
  and `wb run code-work check` found no problems.
  - Reviewer agent, round 1: no blocking findings. Applied: the docstring names `request-news` and the store of looks (F1);
    `knowledge-base.md` says what a look holds, the topic's folded text included (F2); a paper state that is not text fails cleanly (F3);
    the reply's project is bounded and plain, and a cut reply must end at its cursor and show no live topic (F4). Not applied: tying a
    topic key to its text at that round, for fear of a fold the helper does not share; the security look then showed the two folds agree
    on every topic the helper accepts, and it was applied below.
  - Security look at the helper. Medium, M1: a topic text can make the engine build a key that does not fold to itself (two marks left
    out of canonical order, e.g. `Game theory` with U+05B4 and U+309B), and both the helper's reply check and the engine's `_is_key` refused
    it, so a project's news failed while the change was in its window. Fixed in the helper: a key is checked by its characters, and a topic
    change's key must be its head and `project_key` of its topic (L1 too); a reply longer than 60,000 characters is refused, not cut
    (L2). Regression tests, against a fake engine and the real one. **Open, for the owner:** the engine's `_is_key` still refuses such a
    cursor at `--seen`, which can stop paging when a cut reply ends at that change. The fix is in `engine/kb/`, outside Increment B, and
    voids the crawl approval. L3 (an older Python running the helper fails closed on newer characters) recorded, not fixed.
  - The verification line after these fixes: 283 tests, OK.
- **Increment B, done.** The owner chose to commit it and to amend the plan with an Increment C for the engine's key check. Committed as
  `e929569`.
- **Plan amended with Increment C** and approved again on 2026-12-21 at level `ask`, region
  `38d51174b20e9cf76a698883c9e1fbe860fe4dd7d063aa632a898b671805fbc2`, digest `3604492977737029bc26e999bdac1866`.
- **Increment C, in progress (worktree).** Tests first: the paging test failed before the change, with `--seen` refusing the cursor the
  engine gave. `_is_key` now checks a topic key by its characters, using `textutil._hidden` for the hidden characters. Verification in
  the worktree: `test_requestnews` 45 tests OK, `test_package` 283 tests OK.
  - Reviewer agent: no blocking findings. Applied: a test that plants a bad key in a stored look and sees the store refused (F1); the
    engine's own hidden-character rule reused instead of a copy (F2); the test renamed, since the check now takes any key made of the
    allowed characters, not only keys the engine builds (F3; no exposure: such a key only orders a look within one second). F4 (was the
    amended plan approved) answered by the approval above.
  - Second security look at the fix: one Medium finding. The rule refused a letter that is upper case, but case folding maps Cherokee to
    its capitals, so a Cherokee topic's key was refused by the engine at `--seen` (paging stuck) and by the helper (the whole reply
    failed); any agent could add such a topic under another project's name. Its second finding, a row written by the committed engine
    locking the store once the check tightened, cannot occur: no store of looks exists in the owner's index yet. The owner chose to
    amend Increment C to fix both the engine and the helper.
- **Increment C amended** (the helper and its test added, the `casefold` rule, a Cherokee test and an every-code-point test) and approved
  again on 2026-12-21 at level `ask`, region `04764e462832fc02633e9fe2592383ba8ff61faa2e5c1488f89f3c5c7fe8d6c6`, digest
  `26844ead2f283198d6691b71f1a5587e`.
  - Tests first: before the rule change, the engine's Cherokee paging test errored with the engine refusing its own cursor, the
    every-code-point test failed listing U+13A0 onward, and the helper's Cherokee test failed. The engine's `_key_letter` and the
    helper's `key_letter` now take a letter or digit that case folding leaves as it is.
  - Verification in the worktree: `test_requestnews` 47 tests OK, `test_package` 284 tests OK.
  - Review round 2 (reviewer agent): no blocking findings. Applied: a test that the helper and the engine take the same characters on
    every code point (F1), and each character also on its own in the every-code-point test (F2). F3 (the worktree's copy of the plan
    lacks C) noted: the commit takes the plan from the main checkout. F4 (the version stays 0.1.7 while the helper changes) left as
    the plan has it, for the owner. After the fixes: `test_requestnews` 47 tests OK, `test_package` 285 tests OK.
  - Second security look at the new rule: no Critical, High or Medium finding. Tested: every key the engine makes (every code point
    in 12 positions, and 112,325 random topics) passes both rules; the two rules agree on every code point; every key the committed
    engine accepted passes the new rules, so a store it wrote stays readable; the every-code-point test fails for the old rule and is
    not vacuous. Two Low findings, recorded, not fixed:
    - A rollback: the new rule also takes some keys the engine never builds (characters that NFKD changes). If an agent records such a
      look and an older engine then reads the store, it refuses the whole store until the owner moves it aside. Reachable only after a
      rollback. The fix suggested, also requiring a character to be NFKD-stable, changes the rule that step 2 states, so it is left out.
    - The helper on an older Python refuses newer letters (L3, above); the fix does not make it worse.
  - On the owner's word, the four files were copied into the main checkout, which voids the crawl approval until the owner approves
    the crawl again. Verification on the main checkout: `test_requestnews` 47 tests OK, `test_package` 285 tests OK;
    `wb run code-work check`: 143 plans, no problems.
- **Increment C, done.** Committed as `88a01de`.
- **The plan as a whole.** A's verification stands: C changes only `_key_letter` and `_is_key` in `requestnews.py`, which nothing
  outside it calls, and C reran the two modules that read them. Status set to Completed. The three Deferred work entries and the
  undone L3 were added to the owner's todo list (four items).
