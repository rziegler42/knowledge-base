# Let the owner link a paper filed by hand to its request

Status: Completed
Created: 2026-12-28
Candidate: none (a correction that follows from a finding: papers the owner filed by hand for a project's requests are not linked back to them, so the project's agent cannot tell from its requests that they arrived)
Specs: docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

An agent asks for a paper with `crawl-work add`. When the crawl cannot get it, the request ends with a reason (`no open copy`, `the
file could not be used`, `no single work has this title`, `the site refused`). The owner may then find the paper and file it by hand
(`kb capture-file`, `kb capture`). Nothing links that book to the request: the request stays `ended`, `request-news` tells the project
nothing new, and the project's agent reads its request as a paper it cannot have.

On 2026-12-27 the owner filed 16 PDFs by hand for the project `sc2bot` with `kb capture-file`. On 2026-12-28 the project's agent found
them by searching, but its requests did not show them. Of the 11 `sc2bot` requests that ended with a reason and are not removed, two
are now held by those books: request `4cf6d875595b90b0` ("Rock, Paper, StarCraft: Strategy Selection in Real-Time Strategy Games",
ended "the file could not be used") by book `01MAWK9JN5PGKGWCCZC9WPKNKN`, and request `db8d0c6491b6fe8d` ("A particle model for state
estimation in real-time strategy games", ended "the file could not be used") by book `01MAWK9JNPCC8PJ06S29J48GXP`. Both books are
titled by their file name (`13998-61953-2-PB`, `4051-17635-1-PB`) and hold no DOI or arXiv id, so no match by name could find them;
the pairing was read from the first lines of their converted text.

When the plan is done:

1. The owner can link a book to a request with one engine command, `crawl-work link --id <request> --book <book>`. It ends the request
   `available` with that book, whether the request was open or had ended with a reason, at the time of the link.
2. The link is refused, with a fixed reason and changing nothing, for: no request of that id; a request the owner removed; a request
   already `available`; an open request whose row in the crawl's queue is `queued`, `fetching` or `kept` (the crawl is serving it: wait
   for it to end); a book id that is not well formed; a book that is not in the library, cannot be read, is not active, holds no filed
   file or has no card yet. A book must be what the crawl itself would end a request with: active, with a file and a card. Any error
   reading the book or the queue is a refusal, never a traceback and never taken as a pass.
3. The project learns of it as of any other end: `request-news` lists it as a change at the time of the link (in a reply read at
   least five minutes after it, as for every change), and `crawl-work list` shows it `available` with its book.
4. An agent cannot link: the package's helper refuses `crawl-work link` with a message that says it is the owner's (today it refuses
   it only as an unknown action). The `ask-for-a-paper` skill, where it says what to do with a request that ended with a reason, tells
   the agent that it may ask the owner to find and file the paper and link it, naming what it asked for.
5. The two `sc2bot` requests above are linked to their books by the owner, and `request-news --project sc2bot` shows them.

## Scope

- `engine/kb/agentworks.py`: a `link` of one request to one book, under the store's write rules; `command` takes a `book`; the module
  and `command` docstrings and the last refusal ("the action is add, list or remove") name the link.
- `engine/kb/__main__.py`: the `crawl-work link` action, its options and help, and the `crawl-work` description.
- `package/kb/helper/kb`: refuse `crawl-work link` with the owner's message, as it refuses `remove`, and say so in the module docstring.
- `package/kb/harness/neutral/skills/ask-for-a-paper/SKILL.md`: the lines on a request that ended with a reason.
- `package/kb/module.json`: version 0.1.17.
- `docs/specs/crawl-topics.md` ("Requests for a work", "What a project learns of its requests"), `docs/specs/population.md` ("Keeping
  it": the owner's link is a third way a request ends) and `engine/README.md` (the command).
- Tests: `engine/tests/test_agentworks.py`, `engine/tests/test_requestnews.py`, `engine/tests/test_package.py`.

## Non-goals

- Finding the pairing automatically. A book filed by hand is titled by its file name and holds only its hash, so no match by name is
  reliable; the owner names the pair. A later plan may propose pairs (deferred below).
- Giving a book filed by hand its real title (deferred below).
- Changing how the crawl ends a request, or what it fetches. A queued row made for a request that is linked is treated as for any request
  no longer open (`crawlworks.request_rows`: held, not taken).
- Undoing a link. A wrong link can only be withdrawn by removing the request (`crawl-work remove`), and the cost is real: a work whose
  request the owner removed can never be asked for again by the same name (`agentworks.add` refuses it, for the owner too), and a request
  for it by another name ends `held for the owner` where the crawl finds the removed one's row. The command is the owner's alone and
  prints the request and the book's title, so the owner sees what was linked.
- Linking a request by address, or one ended `held for the owner`, differently: every kind is linked the same way.

## Assumptions and constraints

- The store of requests is outside the crawl approval's digest, but `engine/kb` is inside it: Increment A voids the crawl approval. It is
  built in a worktree and copied to main in one sitting while no crawl run is in progress; the owner then approves the crawl again.
- `request-news` reads an end by its `ended_at` (`engine/kb/requestnews.py`), so an end that moves from a reason to a book at a later time
  is a new change in the project's next reply, read at least five minutes after the link (`requestnews.DELAY`). The store's shape is
  fixed and keeps one end per request: the earlier reason and its time are overwritten, and nothing in the store tells an owner's link
  from a crawl's end with a book. That is accepted; the earlier reasons of the two `sc2bot` requests are kept in Increment C's evidence.
- The other readers of the store (`crawlstatus`, `crawlcards`, `crawljudge`, `crawlfetch`) key on the open requests and on `ended_at` and
  `book`, and the store's row check takes a row with no reason and a book, so they need no change. Refusing to link an open request whose
  row the crawl is serving keeps a linked request from leaving a queued row stranded or a second copy filed and judged as an ordinary book.
- The link reads the book before its write and the request inside it; a book weeded between the two is a race the owner alone can make,
  and is accepted.
- The command runs on the owner's machine and writes only `crawl/agent-works.sqlite`; it reads the library read only and calls no model
  and no network.
- Increment C is the owner's: they run the two `crawl-work link` commands in a terminal.

## Completion criteria

1. `crawl-work link` ends an open request and a request ended with a reason as `available` with the book, at the link's time, and refuses
   each case of Goal point 2 with its reason, changing nothing.
2. `request-news` lists a linked request as a change in the reply after it, for a project that had already seen its earlier end.
3. The helper refuses `crawl-work link` with a message that names the owner; the skill says when to ask the owner; the package is 0.1.17.
4. The two `sc2bot` requests are `available` with their books, and `request-news --project sc2bot` lists them.

## Increments

### Increment A — The owner's link of a book to a request

**Outcome:** `crawl-work link --id <request> --book <book>` ends a request as `available` with the book, under the checks of Goal point 2.
**Dependencies:** none.
**Affected areas:** `engine/kb/agentworks.py`, `engine/kb/__main__.py`, `engine/tests/test_agentworks.py`, `engine/tests/test_requestnews.py`,
`docs/specs/crawl-topics.md`, `docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. Write the tests first: a link of an open request with no row and of an ended one, of each kind (the store's row has the book, no
   reason, the link's time); each refusal of Goal point 2, each leaving the row unchanged; the command's JSON output (the request, what
   it asked, the book and its title); and in `test_requestnews`, a project that saw an end with a reason sees the linked end in its next
   reply, read with a `now` at least 300 seconds after the link. See them fail.
2. Add `agentworks.link(index_root, *, request, book, now, store, conn=None)`: check the book id's form, then the book through `store`
   (`read_book`, active, `store.holds_filed_file` directly and not `crawlworks.holds_file`, which passes a book it cannot read, and a card
   as `crawlworks._carded` reads it), each error a fixed refusal; for an open request, read its row in the crawl's queue read only, as
   `_whereabouts` does, and refuse while it is `queued`, `fetching` or `kept`; then in one write check the request again and set
   `ended_at`, `ended` to null and `book`.
3. Add the `link` action to `crawl-work` in `__main__.py`, with `--id` and `--book`, opening the library read only, and pass `book` through
   `command`; its help and the `crawl-work` description say it is the owner's. Update the docstrings and the last refusal of `command`
   and the module docstring of `agentworks.py` ("It ends once").
4. Say it in `crawl-topics.md` ("Requests for a work": how a request ends, the owner's link and its refusals; "What a project learns": a
   linked request is news at the time of the link), in `population.md` ("Keeping it": the third way a request ends) and in
   `engine/README.md` beside `crawl-work remove`.
**Verification:** from the worktree root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_agentworks engine.tests.test_requestnews engine.tests.test_crawlworks`; `git diff --check`. Then the same line in the
main tree after the copy. `test_crawlworks` is run because it reads the same store and its open requests.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request#A`.

### Increment B — The helper refuses the link, and the skill says when to ask

**Outcome:** an agent cannot link, and knows to ask the owner.
**Dependencies:** Increment A.
**Affected areas:** `package/kb/helper/kb`, `package/kb/harness/neutral/skills/ask-for-a-paper/SKILL.md`, `package/kb/module.json`,
`engine/tests/test_package.py`.
**Steps:**
1. Write the tests first: the helper refuses `crawl-work link` with any arguments with the owner's message (it already refuses it as an
   unknown action and calls no engine; the message is what is new), the skill holds the new lines, and the version is 0.1.17. See them fail.
2. Refuse `link` in `crawl_work` as `remove` is refused, and name it in the module docstring beside `crawl-work remove`.
3. Change the skill's lines on a request that ended with a reason ("If the owner has one, the owner can add it", "Tell the owner if it
   matters"): when a paper the project needs ended with a reason, the agent may ask the owner to find and file it and link it to the
   request, naming what the request asked for and when (the helper's list shows no request id).
4. Raise the version to 0.1.17.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_package`; `wb run code-work check`; `git diff --check`. This
changes no file under `engine/kb`, so the crawl approval stands.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request#B`.

### Increment C — Link the two sc2bot papers and see the news

**Outcome:** the two `sc2bot` requests of the Goal are `available` with their books, and the project's news shows them.
**Dependencies:** Increment A. The link does not read the crawl approval, so C need not wait for the crawl to be approved again.
**Affected areas:** `docs/specs/crawl-topics.md` (an evidence entry).
**Steps:**
1. Check, read only, that the two books are still active with a filed file and a card (they were on 2026-12-28) and that the two requests
   are still ended with their reasons; if not, stop and report. Then the owner runs, in a terminal, `crawl-work link --id 4cf6d875595b90b0 --book 01MAWK9JN5PGKGWCCZC9WPKNKN` and `crawl-work link --id
   db8d0c6491b6fe8d --book 01MAWK9JNPCC8PJ06S29J48GXP`.
2. At least five minutes after the links, read `crawl-work list --project sc2bot` and `request-news --project sc2bot` (without `--seen`,
   so the project's look is not moved).
3. Record an evidence entry with its provenance, with the two requests' earlier reasons.
**Verification:** both requests listed `available` with their books, and both in the news; `wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands: B changes only the package and its test, and C changes no code. Each increment is reviewed
by the `reviewer` agent, and its result and review record are written here; each is committed through `wb run safe-git commit` with the
full head it expects, exactly its Affected areas and this plan, and its `Plan:` trailer.

## Risks and sensitive actions

- Increment A changes `engine/kb` and voids the crawl approval until the owner approves again.
- The link writes the owner's store of requests; a wrong pair tells a project that a paper arrived that is not the one it asked for. The
  command is the owner's alone, and the helper refuses it, so no agent can make one.
- The new helper refusal is a change at the boundary between agents and the engine; it only refuses, and adds no input that reaches the
  engine.

## Review record

**The plan, the `reviewer` agent (read only), 2026-12-28.** Recommendation: blocking findings (one). Applied: the way to undo a wrong
link did not work, since a work whose request the owner removed can never be asked for again by the same name (blocking; Non-goals now
states the cost); an open request whose row the crawl is serving would leave a queued row stranded or file a second copy (now a
refusal); Increment C now checks first that the two books still have a file and a card (they did when checked on 2026-12-28);
`request-news` reads only to five minutes before the clock (C waits, and the test's clock is 300 seconds past the link);
`crawlworks.holds_file` passes a book it cannot read (the link calls the store directly, and any error is a refusal); the refusal set
named neither an unknown request nor a malformed book id (both added); `population.md` says how a request ends and was in no Affected
area (added); the docstrings, the description and the skill's lines that the link makes untrue are named; the helper already refuses
the action as unknown, so only its message is new (said); the overwritten earlier reason, and that nothing tells an owner's link from
the crawl's end, are accepted in Assumptions; C does not need the crawl approved again (dropped).

**The plan, peer review through the review engine, 2026-12-28.** Round 1 of 3, model gpt-5.6-terra, after the reviewer's findings were
applied: no meaningful findings; converged. Left for the owner: the approval.

**Increment A, the `reviewer` agent (read only), round 1 of 3, 2026-12-28.** Recommendation: no blocking findings. Applied: the queue is
read before the store's write and outside it, so a crawl run that takes a row for an open request in between is not seen and a second
copy could be filed; the plan's Assumptions name only the book's race, and an approved plan's Assumptions are not edited, so the race is
named in `link`'s docstring, the command's help and `crawl-topics.md`, which say to link an open request while no crawl run is in
progress (an ended request is not served and has no race; both of Increment C's requests are ended); the store's description in the
module docstring still said only the crawl ends a request (now names the link); the spec's bullet "A request is open until the crawl
ends it or the owner removes it" now names the link.

**Increment C, the `reviewer` agent (read only), round 1 of 3, 2026-12-28.** Recommendation: no blocking findings. Applied: the spec's
entry gave the two end dates in the opposite order to the titles and named no request (each date is now paired with its request); it
stated the books' state as observed at the link (now said to rest on the earlier read and on the link's own refusal); the Result named
the checks as "below" with no outcome (now given); the list was read without the five-minute wait step 2 names (said: only the news has
the delay). Its two questions were answered from the runs: Python 3.15.0 is the engine's interpreter, and the list showed no reason.

**Increment B, the `reviewer` agent (read only), rounds 1 and 2 of 3, 2026-12-28.** Round 1: blocking findings (one). Applied: the new
paragraph of the skill sat inside the list of ending reasons, before its last bullet, and split it (blocking; the tests read the text
folded and could not see it; the paragraph now follows the whole list); the docstring of the helper's `crawl_work` named only `remove`
as refused (now names `link` too). Round 2, on the two fixes: both resolved, nothing new; no blocking findings.

## Deferred work

- A book filed by hand is titled by its file name (for example `13998-61953-2-PB`), so searches and cards show that name; giving it the
  title in its text is a separate change.
- Proposing the pairs of hand-filed books and ended requests, for the owner to confirm, once books filed by hand have real titles.

## Result

**Increment A (2026-12-28).** `agentworks.link` ends a request, open or ended with a reason, as available with a book, at the time of the
link, and returns the request, what it asked, the book, its title and the time. Every refusal of Goal point 2 is one of
`agentworks.LINK_REFUSALS` and changes nothing: the book is checked first (`_linkable_book`: its id's form, then `read_book`, active,
`store.holds_filed_file` called directly, and a card as `crawlworks._carded` reads it, any error a refusal), then, for an open request,
the crawl's queue read only (`_served`: a missing queue holds no row, a bad or busy one is a refusal, a linked row `queued`, `fetching` or
`kept` is refused), then the request again inside the store's write. `crawl-work link --id --book` is the command, the library opened read
only; the help and the description say it is the owner's. The specs (`crawl-topics.md`, two bullets in "Requests for a work" and the
news bullet; `population.md`, "Keeping it") and `engine/README.md` say it.

Tests: 10 new (`OwnersLink`, 8, with a `Library` fake; one in `Command`; one in `test_requestnews.WhatIsListed`); no existing test
changed. Verification as run: the new and touched test classes against the old `agentworks.py` and `__main__.py`: 1 failure and 14
errors of 19 tests; seven deliberate breaks (rows the crawl serves not refused, an unreadable queue taken as having no row, an unreadable
book taken as filed, no card check, a removed request linked, the link time not moved, the book not passed by the CLI) each caught. From
the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest engine.tests.test_agentworks
engine.tests.test_requestnews engine.tests.test_crawlworks`: 330 tests, OK, after the review's fixes; `git diff --check` clean. Copied to
the main tree at 16:04 UTC with no crawl run in progress: `engine/.venv/bin/python -B -m unittest engine.tests.test_agentworks
engine.tests.test_requestnews engine.tests.test_crawlworks`, 330 tests, OK; `git diff --check` clean. The crawl approval is void until
the owner approves the crawl again. The owner approved the crawl again on 2026-12-28 (digest
4ae1305c322633e39b25b9ddd3d725e5); the run that started at 16:05:55 UTC passed the check.

**Increment C (2026-12-28).** The owner ran the two links at 16:05:45 and 16:05:50 UTC, before B and before the agent's check of step 1
on the current state; the agent had checked both books (active, a filed file and a card) and both requests (ended "the file could not be
used") earlier the same day, and the command itself refuses a book that is not so, and a request removed or available. Both printed the
request, what it asked, the book and its title (the file names `13998-61953-2-PB` and `4051-17635-1-PB`). Verification as run: `crawl-work
list --project sc2bot` at 16:06:09 showed both `available` with their books; `request-news --project sc2bot`, without `--seen`, at 16:06:09
listed neither (read to 16:01:09) and at 16:11:13 listed both, `available` with their books (read to 16:06:13). Step 2 asks for both
reads five minutes after the links; only the news has that delay (`requestnews.DELAY`), so the list was read at once and the news again
after the wait. The spec records it as an evidence entry with each request's earlier reason and the date it ended. `wb run code-work
check`: no problems, after the plan's status line was corrected from "In progress", which A's commit carried and the check refuses, to
"In Progress"; `git diff --check` clean.

**Increment B (2026-12-28).** The helper refuses `crawl-work link` with its own message (only the owner links a book filed by hand to a
request; tell the owner what the request asked for and when it was added), before any argument is parsed and with nothing sent to the
engine, and its module docstring and `crawl_work`'s say so. The `ask-for-a-paper` skill, at `no open copy` and at `the file could not be
used`, `the site refused`, `the fetch failed`, tells the agent to ask the owner to file the paper and link it to its request, and a
paragraph after the list of ending reasons says to name what the request asked for and when (the list shows no request id), that only
the owner links, and that a linked request is listed as `available` with its book and told in the news. The package is version 0.1.17.
Tests: one new (`test_it_says_to_ask_the_owner_to_file_and_link_a_paper_that_did_not_come`); the refusal test of `crawl-work` gained
three cases of `link`; the asserted version changed on purpose. Verification as run: against the old package files, without a workbench
checkout the skill test and the version test failed, and with `KB_WORKBENCH_CHECKOUT` naming the owner's workbench checkout (and an
empty config folder) the helper's refusal test failed; after the review's fixes, `engine/.venv/bin/python -B -m unittest
engine.tests.test_package`: OK (185 skipped, as on every run without a workbench checkout), and with the checkout: OK, nothing skipped;
`wb run code-work check`: no problems; `git diff --check` clean. This changes no file under `engine/kb`; the crawl approval stands. The
package reaches other projects once the owner approves version 0.1.17 and installs it in them.

**The plan as a whole (2026-12-28).** Each increment's recorded verification stands: B changed only the package and its test, and C no
code. The two deferred entries were added to the owner's todo list when the plan was approved.
