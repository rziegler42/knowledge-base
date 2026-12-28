# Give the key reader its own module, and let a refusal of the citation walk end only the walk

Status: Completed
Created: 2026-12-28
Candidate: none (two corrections left as deferred work by the plans `2026-11-18-add-langsearch-as-a-web-search-source` and `2026-11-18-fix-the-sort-of-the-openalex-citation-walk`)
Specs: population

## Goal

Two small corrections to the crawl that need no decision of the owner's beyond this plan:

1. The key files of the crawl (`urlhaus.key`, `openalex.key`, `langsearch.key`, `github.key`) are read by one function that lives in the
   URLhaus module and raises URLhaus's error, `urlhaus.read_key` and `urlhaus.UrlhausError`. Four callers outside that module use it. When
   the plan is done, the reader, its error and the key rules it shares with URLhaus's own code live in a module of their own,
   `kb/keyfile.py`, with exactly the checks and messages they have today, and every caller uses that module.
2. Today a refusal of OpenAlex during the citation walk turns OpenAlex off for the rest of the UTC day, so a walk that meets one bad HTTP
   answer for the works it asks about (the 400 of the old sort, for example) also ends the day's OpenAlex searches by topic, the open-copy
   lookups and the lookups of requested works. When the plan is done, a walk refusal that is an HTTP status other than 401, 403 and 429 ends
   the walk for the day and leaves the rest of OpenAlex on. **Every other refusal of the walk stays for the day, exactly as today**: a 401,
   a 403, a 429 (by today's rule, which may make it for this refill only), and every refusal with no status, among them the refusals about
   the owner's key (an answer that repeats the key, an address the key may not be sent to, a key file that cannot be used), a request that
   failed and an answer that is not what was expected.

## Scope

- A new module `engine/kb/keyfile.py` holding `read_key`, `KeyFileError` and the key rules `read_key` and `urlhaus.recent` share
  (`_plain_key`, `MIN_KEY_LENGTH`, `MAX_KEY_BYTES`), moved from `engine/kb/urlhaus.py` without a change to any check or message;
  `urlhaus.py` imports them from `keyfile` and keeps no copy; `urlhaus.py`, `crawlrefill.py` and `crawllists.py` call the reader as
  `keyfile.read_key` (through the module, so that one patch of it in a test reaches every call); the tests of the reader move with it.
- The HTTP status carried on `srcopenalex.SourceRefused`, and the walk's handling of a refusal in `engine/kb/discover.py`.
- The texts that say every refusal of a source is for the day or that name the reader: the module and `fill` docstrings of `discover.py`,
  the module and `SourceRefused` docstrings and the 429 comment of `srcopenalex.py`, the `get` docstring of `crawlrefill.py`, and
  `docs/specs/population.md` (the OpenAlex paragraph and the mention of `urlhaus.read_key` in the GitHub paragraph).

## Non-goals

- No change to what a key file must be, to where any key is sent, to the key paragraph of the spec, or to any message a refused key file
  gives; no refusal that concerns the key changes how it is handled.
- No change to how a refusal of OpenAlex's **search** is handled, to the 429 rule (`X-RateLimit-Remaining`), to other sources, or to how the
  open-copy lookup and the lookup of requested works read the day's refusal.
- No retry of a refused walk on the same day, no waiting out a `Retry-After`, and no change to which kept works the walk picks.

## Assumptions and constraints

- The engine edits void the crawl approval (its fingerprint covers the whole `engine/kb/` tree, so the new module is covered). Both
  increments are built in a worktree and copied to `main` together in one sitting while no `crawl-run` is in progress, so the owner runs
  `crawl-approve` once.
- The walk is asked after both search phases of a refill (`discover.fill`), and the open-copy and requested-work lookups run before `fill`,
  so ending the walk changes nothing earlier in the same refill.
- My call, for the owner to correct: only a refusal with a definite HTTP status other than 401, 403 and 429 is narrowed to the walk. A
  refusal with no status is never narrowed, so a refusal that concerns the key, which has none, keeps turning OpenAlex off for the day and
  stops the key being sent again that day, as the spec's key paragraph says.
- The day the walk is off is counted as `source_off:openalex-walk` in the queue's counters. `openalex-walk` is not a name in
  `discover.SOURCES`, so the search does not read it (`off` is built from `SOURCES` only), and `crawl-status` already lists every
  `source_off:` key of the day, so it shows the walk as off with no change. `crawlcopies`, `crawlworks` and `agentworks` read only
  `source_off:openalex`, so after the change a walk refusal of this kind no longer pauses the open-copy lookup, the lookups of requested
  works or the "a source that is off today" state of a request; that is the intent.
- The log line of a walk refusal keeps the source name `openalex` and says the walk in its reason (`walk: status 400`), because the crawl
  report counts a refusal only under a name in its list of discovery's sources; the result's `refused` keeps the key `openalex` too.

## Completion criteria

1. `engine/kb/keyfile.py` holds `read_key`, `KeyFileError`, `_plain_key`, `MIN_KEY_LENGTH` and `MAX_KEY_BYTES`; `urlhaus.py` defines none of
   them and imports them; no caller outside `urlhaus.py` names `urlhaus.read_key` or catches `urlhaus.UrlhausError` for a key file.
2. A walk refusal with a status other than 401, 403 and 429 leaves `source_off:openalex` unwritten, writes `source_off:openalex-walk` for
   the day before the rows found before it are stored, keeps those rows, writes a `refused` line under `openalex` whose reason names the walk,
   and a later refill on the same day still asks OpenAlex's search, writes a `skipped` line for the walk, counts no request for it and does
   not walk.
3. A walk refusal that is a 401, a 403 or a day-ending 429, and every walk refusal with no status (a repeated key, a key file that cannot be
   used, a failed request), writes `source_off:openalex` as today; a 429 for this refill only is handled as today.
4. The docstrings, the comment and the spec passages named in the Scope state the rule as built, and the crawl report counts the walk's
   refusal under OpenAlex.
5. The nearest tests of each increment pass, and `wb run code-work check` and `git diff --check` are clean.

## Increments

### Increment A — The key reader in a module of its own

**Outcome:** `kb/keyfile.py` reads every key file of the crawl, with the same checks and messages as today, and raises `KeyFileError`.
**Dependencies:** none.
**Affected areas:** `engine/kb/keyfile.py` (new), `engine/kb/urlhaus.py`, `engine/kb/crawlrefill.py`, `engine/kb/crawllists.py`,
`engine/tests/test_keyfile.py` (new), `engine/tests/test_urlhaus.py`, `engine/tests/test_crawlrefill.py`, `engine/tests/test_crawllists.py`,
`docs/specs/population.md`.
**Steps:**
1. Write `engine/tests/test_keyfile.py` from every test of `read_key` in `test_urlhaus.py`: the `KeyFile` class, the test of the read bound
   that uses `MAX_KEY_BYTES` and patches `os.read`, and the reader half of the test that mixes the reader and `recent()`, which is split.
   Name `keyfile.read_key`, `keyfile.KeyFileError`, `keyfile.MAX_KEY_BYTES` and `keyfile.os`. See it fail for the missing module.
2. Move `read_key`, `_plain_key`, `MIN_KEY_LENGTH` and `MAX_KEY_BYTES` into `keyfile.py`, with `KeyFileError(KbError)`; keep every check and
   message as it is.
3. In `urlhaus.py`, import the shared rules from `keyfile` for `recent()`, call `keyfile.read_key` through the module and catch
   `keyfile.KeyFileError` where `UrlhausError` from the reader is caught today, so the URLhaus list keeps its behaviour; remove from
   `test_urlhaus.py` the reader tests that moved, and keep its tests of the URLhaus list's handling of a bad key file and the `recent()` half
   of the split test.
4. In `crawlrefill.py` and `crawllists.py`, call `keyfile.read_key` through the module and catch `keyfile.KeyFileError`; change the
   docstring at the key helper of `crawlrefill.py`; point the patches in `test_crawlrefill.py` and `test_crawllists.py` at
   `keyfile.read_key` (the test of a key that changed during a request needs both of its calls, from `crawllists` and from `urlhaus`, to
   reach the one patch).
5. Change the one mention of `urlhaus.read_key` in `docs/specs/population.md` to `keyfile.read_key`.
**Verification:** `KB_CONFIG_DIR=<an empty folder> python3 -B -W error::ResourceWarning -m unittest engine.tests.test_keyfile
engine.tests.test_urlhaus engine.tests.test_crawlrefill engine.tests.test_crawllists`; a search of `engine/` for `read_key`, `_plain_key`,
`UrlhausError` and the two constants shows each defined once, in `keyfile.py` (and `UrlhausError` in `urlhaus.py`), and no key-file use of
`urlhaus.` outside `urlhaus.py`; a few deliberate breaks of `keyfile.py` (the mode check dropped, the link check dropped, the hard-link
check dropped) are each caught; `wb run code-work check` and `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-give-the-key-reader-its-own-module-and-let-a-walk-refusal-end-only-the-walk#A`.

### Increment B — A refusal of the citation walk for an HTTP status ends only the walk

**Outcome:** the rule of the Goal's second point holds, and the texts named in the Scope say so.
**Dependencies:** none (built after A in the same worktree).
**Affected areas:** `engine/kb/srcopenalex.py`, `engine/kb/discover.py`, `engine/kb/crawlrefill.py` (a docstring only),
`engine/tests/test_srcopenalex.py`, `engine/tests/test_discover.py`, `engine/tests/test_crawlreport.py`, `docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail:
   - in `test_srcopenalex.py`, that `SourceRefused` carries the status it was raised for, and `None` for a refusal with no status;
   - in `test_discover.py`, that a walk refused with a 400 and with a 503 keeps its rows, writes `source_off:openalex-walk` (before the rows
     are stored, as the test of the order does today for `source_off:openalex`) and not `source_off:openalex`, writes a `refused` line under
     `openalex` naming the walk, and that a second refill on the same day asks the search, writes a `skipped` line for the walk, counts no
     OpenAlex request for it and calls no `wander`;
   - that a walk refused with a 401, a 403, a day-ending 429, and with no status (the reasons of a repeated key and of a refused key file)
     writes `source_off:openalex` as today;
   - in `test_crawlreport.py`, that the walk's `refused` line is counted under OpenAlex's refusals.
   The existing tests that build `SourceRefused("status 429")` with no status, and the test of a refill-only 429, pass unchanged.
2. Give `SourceRefused` an optional `status` (an int or `None`, `None` by default), set where `_fetch` raises for a status (the 429 and any
   status other than 200).
3. In `discover.fill`, read `source_off:openalex-walk` for the day before the walk; when it is set, write a `skipped` line under `openalex`
   that says the walk is off for the day, count no request and do not call `wander`. In the walk's handler, a refusal whose status is an int
   other than 401, 403 and 429 writes `source_off:openalex-walk` for the day, records the reason under `openalex` in the result and the log
   with the prefix `walk: `, and then stores the rows found before it; every other refusal goes to `refused("openalex", ...)` as today.
4. Change the texts named in the Scope so that each states the rule as built.
**Verification:** `KB_CONFIG_DIR=<an empty folder> python3 -B -W error::ResourceWarning -m unittest engine.tests.test_srcopenalex
engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_crawlreport engine.tests.test_crawlstatus
engine.tests.test_crawlcopies engine.tests.test_crawlworks engine.tests.test_agentworks`; deliberate breaks (the walk-off count not read, a 403
narrowed to the walk, a refusal with no status narrowed to the walk, the status not set, the count written after the rows) are each caught;
`wb run code-work check` and `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-give-the-key-reader-its-own-module-and-let-a-walk-refusal-end-only-the-walk#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless the other changed its inputs. B does not touch the key reader, and A does not touch
discovery, so after both are copied to `main` the two lines are rerun there once, on the copied tree, before the commits. No wider run is
planned: the change reaches the crawl refill and the report's reading of its lines only, and their tests are in the lines above.

## Risks and sensitive actions

- Increment A moves the code that reads the owner's key files. No check changes, but a move can drop one; the moved tests and the deliberate
  breaks are there to show none was. The tests use made-up keys only.
- Increment B narrows how long OpenAlex stays off after some refusals. A refusal that concerns the owner's key has no status and is never
  narrowed, so the key is not sent again on a day it was echoed or its file refused; the tests in B1 pin that.
- Both increments void the crawl approval; the owner runs `crawl-approve` after the commits.
- **The security-review question.** The change touches one surface, the reading of the owner's key files and the refusals that decide
  whether the OpenAlex key is sent again. The owner is asked once, before the plan is approved, whether to run a security review of it with
  the installed module, and the answer is recorded under `## Result` before Increment A is committed. A review runs only on the owner's word;
  if one is asked for, it runs over both increments before either is committed.

## Review record

- **Reviewer agent (read only), one pass over the first draft:** 2 blocking findings and 7 others, all applied.
  - Blocking: the first rule narrowed every walk refusal that was not a 401, 403 or 429, so the refusals about the key, which carry no status,
    would have left OpenAlex on and the key sent again that day; the rule now narrows only a refusal with a definite status, and B1 pins the
    key refusals.
  - Blocking: the crawl report counts a refusal only under a name in its list of sources, so a line under `openalex-walk` would have been
    lost; the line keeps `openalex` and names the walk in its reason, and the report's test is added.
  - Others: the shared key rules move with the reader and `urlhaus` imports them; the reader tests outside the main class are named; the
    reader is called through the module so one patch reaches both calls; every stale text is named in the Scope and in a criterion; the
    readers in `crawlworks` and `agentworks` are named; the skipped walk writes a line and counts no request; a walk refused every day is
    deferred.
- **Peer review** (`wb run review-engine`, model gpt-5.6-terra), 2 rounds of 3: round 1 had one major finding (the plan named a sensitive
  surface but did not ask the owner about a security review), applied; round 2 had no meaningful finding, converged.
- **Left for the owner:** whether to run a security review of the key-file surface, and the approval of the plan.

## Deferred work

- A kept work whose walk is refused every day for its own reason (a status that persists for it) is never marked walked, so the walk picks it
  first again each day and ends at once; this is true today too. Skipping such a work after a number of refusals is left for later, if the
  crawl logs show it happens.

## Result

- **The security-review question** was put to the owner on 2026-12-28 before approval; the owner answered by saying to commit, approve and
  implement both increments, and did not ask for a review. None was run.
- Built in a worktree from `e9d3e24` and copied to `main` once no `crawl-run` was in progress (one had just ended).

### Increment A — The key reader in a module of its own

- **Changed:** `engine/kb/keyfile.py` (new: `read_key`, `KeyFileError(KbError)`, `_plain_key`, `MIN_KEY_LENGTH`, `MAX_KEY_BYTES`, moved from
  `urlhaus.py`); `engine/kb/urlhaus.py` (the reader and the two constants removed; `_plain_key` imported from `keyfile` for `recent()`; the
  source reads the key as `keyfile.read_key` and catches `keyfile.KeyFileError`; its docstring names the reader); `engine/kb/crawlrefill.py`
  (imports `keyfile` and no longer `urlhaus`; three calls and the docstring of the GitHub key helper); `engine/kb/crawllists.py` (one call);
  `engine/tests/test_keyfile.py` (new: the ten tests of the old `KeyFile` class, the read-bound test, the reader half of the short-key test,
  and three more: the error is a `KbError`, the bounds are 16 and 200, the rule of `_plain_key`); `engine/tests/test_urlhaus.py` (those
  tests removed; the `recent()` half of the short-key test kept); `engine/tests/test_crawlrefill.py` and `engine/tests/test_crawllists.py`
  (their patches name `keyfile.read_key`); `docs/specs/population.md` (the one mention, in the GitHub paragraph).
- **Seen failing first:** `test_keyfile` errored for the missing module.
- **The move is exact:** the body of `read_key` and `_plain_key` in `keyfile.py` compared with the removed code, the error's name replaced:
  identical.
- **Verification run** (in the worktree and again in `main`, with the venv of the main checkout, Python 3.15):
  `KB_CONFIG_DIR=<an empty folder> python -B -W error::ResourceWarning -m unittest engine.tests.test_keyfile engine.tests.test_urlhaus
  engine.tests.test_crawlrefill engine.tests.test_crawllists`: 312 tests, OK. Eight deliberate breaks of `keyfile.py` (the mode check, the
  link check by `O_NOFOLLOW`, the hard-link check, the owner check, the folder owner check, the read bound widened, `MIN_KEY_LENGTH` 15, a
  space allowed) were each caught by `test_keyfile`, and the file was restored byte for byte. A search of `engine/` finds the five names
  defined in `keyfile.py` only and no `urlhaus.read_key` or `urlhaus.UrlhausError` outside `urlhaus.py` and its tests. `wb run code-work
  check` and `git diff --check` are clean.
- **Against criterion 1:** `urlhaus.py` imports `_plain_key` only, since it no longer uses the two constants; nothing names
  `urlhaus.MIN_KEY_LENGTH` or `urlhaus.MAX_KEY_BYTES`.
- **Review:** the reviewer agent, one round of 3: no blocking finding; the import of `keyfile` in `crawlrefill.py` was put in alphabetical
  order, as it noted, and the wording of criterion 1 is recorded above.
- **Not run:** the full suite; a security review (above).
- Committed as `6dea560`.

### Increment B — A refusal of the citation walk for an HTTP status ends only the walk

- **Changed:** `engine/kb/srcopenalex.py` (`SourceRefused` takes `status`, an int or `None`, set where `_fetch` raises for the 429 and for any
  other status but 200; the module and class docstrings and the 429 comment state the rule); `engine/kb/discover.py` (`WALK_OFF =
  "source_off:openalex-walk"` and `WALK_WHOLE_SOURCE = (401, 403, 429)`; the walk is skipped with a `skipped` line under `openalex`, "the walk
  is off for the day", and no request counted when the day's count is set; a walk refusal with `for_day` not False and a status outside those
  three writes the count first, records `walk: <reason>` under `openalex` in the result and as a `refused` line, then stores the rows found
  before it; every other refusal goes to `refused` as before; the module and `fill` docstrings); `engine/kb/crawlrefill.py` (the `get`
  docstring says a client failure is a refusal with no status); `engine/tests/test_srcopenalex.py` (one test: the status carried, `None` for
  an answer that is not what was expected); `engine/tests/test_discover.py` (five tests: 400, 404, 500 and 503 end only the walk and keep the
  rows; a later refill of the day searches, writes the skipped line, counts no walk request and does not walk, and the next day walks; the
  count is written before the rows are stored; 401, 403, two day-ending 429s and five refusals with no status, the three about the key among
  them, turn OpenAlex off as before; a refill-only 429 is handled as before); `engine/tests/test_crawlreport.py` (one test: the walk's refusal
  line is counted under OpenAlex); `docs/specs/population.md` (the OpenAlex paragraph: the 429 sentence says "as a refusal of a search does",
  and the walk's rule follows it).
- **Seen failing first:** the new tests of `test_srcopenalex` and `test_discover` errored (26) on the missing `status` argument.
- **Verification run** (in the worktree and again in `main`): `KB_CONFIG_DIR=<an empty folder> python -B -W error::ResourceWarning -m
  unittest engine.tests.test_srcopenalex engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_crawlreport
  engine.tests.test_crawlstatus engine.tests.test_crawlcopies engine.tests.test_crawlworks engine.tests.test_agentworks`: 1385 tests, OK.
  The run prints "unclosed database" ResourceWarnings, 1 from `test_crawlrefill` and 35 from `test_agentworks`; the same counts come from a
  copy of the tree at `e9d3e24`, so they are older than this plan and are left for later, with an invalid escape that `test_crawlrefill` warns about. Six deliberate breaks, each against
  `test_srcopenalex` and `test_discover`, files restored byte for byte: the day's count not read, 403 taken off the whole-source statuses, a
  refusal with no status narrowed, the status not set for a non-200, and the count written after the rows were each caught; the `for_day`
  test taken out of the narrowing condition survived, and is equivalent, since a 429, the only refusal that can say `for_day` False, is
  among the whole-source statuses. `wb run code-work check` and `git diff --check` are clean.
- **Review:** the reviewer agent, one round of 3: no blocking finding. Applied: the spec's 429 sentence still said "as every refusal of a
  source does". Left as it is: the skipped line of a walk that is off is one of the lines a refill caps at 25, so in a busy refill it can be
  counted as left out of the log; `crawl-status` shows the walk as off from the day's count in any case. The reviewer found no way for a
  refusal about the key to reach the narrowed branch: those three are raised with no status, and a redirect with the key on is a client
  failure, also with no status.
- **Not run:** the full suite; a live refill; a security review (above).

### The plan as a whole

- After both increments were copied to `main`, the verification lines of A and B were each run there once on the whole tree: 312 and 1385
  tests, OK.
- The crawl approval is void (the fingerprint covers `engine/kb/`): the owner runs `crawl-approve` before the next crawl run is accepted.
