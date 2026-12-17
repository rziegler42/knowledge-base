# Let an agent ask for one specific paper

Status: Completed
Created: 2026-12-17
Candidate: researcher-experience#ask-for-a-paper
Specs: crawl-topics.md, population.md, knowledge-base.md

## Goal

An agent that knows which work it wants asks the library for it. The request is served ahead of the crawl's own work, and the agent can
see at any time that the paper has arrived, what the request is waiting for, or why it will not come. No time of arrival is promised.

Today it can only add a crawl topic, which is a search. That brought The Art of War in 40 minutes on 2026-12-15, because a search for
the name finds the text. It is no help for one paper among many on its subject: the game bot's agent recorded Stanescu, Barriga and
Buro, "Using Lanchester attrition laws for combat prediction in StarCraft" (AIIDE 2015) as missing, known only from a citation in a page
the crawl had kept.

When the plan is done, the agent names the work by its arXiv id, its DOI or its title, a crawl run looks for an open copy and, within a
daily ceiling, fetches it ahead of everything else, and the agent can list its requests with what became of each.

## Scope

- A store of requests for works, and `crawl-work add` and `crawl-work list` in the engine.
- In the crawl: finding the open copy, queueing it, fetching it first, keeping it, giving it a card, and recording the outcome.
- Bounds on requests, in the crawl plan, approved with it.
- A decision record for the new grant to agents.
- A trial on real works, then the helper, a skill and the package version.

## Non-goals

- Getting past a paywall, a login or a site's refusal. A work with no open copy ends as that.
- An address as a request. An agent gives an id or a title and never says where to fetch from.
- Sources other than arXiv and OpenAlex for finding the copy.
- Following the work's references, or fetching the other works of its authors.
- Reopening a work the crawl has already rejected. The request says that it was.
- Marking crawl topics fulfilled by a request, or changing how topics are searched.

## Assumptions and constraints

- **This is a new grant, so it needs a decision.** The accepted decision of 2026-12-04 lets an agent add a search topic. Naming a work
  to be fetched and kept is more than that, and Increment A puts it to the owner before anything is built.
- **Only the crawl says which queue row serves a request.** The link from a request to a row is written by the crawl into the queue
  itself, by the row's id. Nothing recognises a request by `found_from`, a topic or an address: a search row's `found_from` is the text
  of its query, which an agent can choose by adding a topic. A row the queue already held can be linked, and then has the same priority
  and the same judgement as a new one. When a linked row is refused and the existing copy lookup queues another copy, the link moves to
  the copy.
- **What leaves the machine, and how much.** An arXiv id goes to arXiv. A DOI or a title goes to OpenAlex, with the owner's key, pacing
  and daily switch-off as discovery uses them. Nothing else of the request goes out: not the project and not the reason. No more than
  30 requests are looked up in a day of the plan, whether or not they end in a fetch, so that requests that fail cannot be used to send
  any amount of text out or to spend the key's budget.
- **The input is narrow.** An arXiv id has its form and a length limit. A DOI has its form, is at most 200 characters, is encoded whole
  when it is put in a request address, and resolves only to a work whose own DOI is equal to it. A title is at most 300 characters and
  passes the text checks of a topic (no address, path, e-mail address, secret or line break).
- **A title is matched strictly.** It resolves only when OpenAlex returns exactly one work whose title is equal after case, spacing and
  punctuation are removed. Anything else ends as "no single work has this title", with no fetch: a wrong paper filed under a right title
  is worse than none.
- **A work the library already holds is not fetched again** (`knowledge-base.md`, curation). Before a request is queued it is compared
  with the active books and the queue by everything known of the work: its arXiv id, its DOI, and, once OpenAlex has resolved it, its
  work id, the arXiv id and every open address the answer lists. A title request is first compared with the titles of the active books,
  by the same equality that matches it at OpenAlex, and one active book of that title ends the request as available without a lookup;
  several end it as "no single work has this title". A book that records none of these cannot be recognised, and the plan does not
  claim to catch it.
- **Only the work itself is taken:** the arXiv paper, the article page on PubMed Central, or an address listed as an open copy that
  answers with a PDF. A landing page is not a fallback, because it is often the abstract alone. The address comes from the source's
  answer, and then passes the queue, the blocklists, the site limits, the pacing, the scan and the size limits as any candidate does.
- **A requested work is not judged by its nearness to a shelf or a topic.** The agent has already said it is wanted. The judgement still
  runs and records its score, and only the verdicts of nearness are not applied: every other check that weeds a book (a scan hold, a
  failed conversion, too little text, an error, login or menu page, an empty card) stays. If no shelf is offered for it, it stays on the
  default shelf. It is given its card ahead of other waiting books, within `cards_per_day`.
- **Requests have their own daily ceiling,** `requests_per_day` in the plan, 10 by default, counted in the plan's day. A request's
  fetches are counted apart: they do not use `fetches_per_day` and do not enter the seed share's arithmetic. They do use `batch`,
  `filed_total` and the per-site limits, which are shared with everything else. The owner's crawl uses all 200 of its daily fetches, so
  without a ceiling of their own a request would usually wait a day. At most 30 requests are open at once. All three numbers are under
  the plan's approval.
- **A failed request does not count towards the circuit breaker.** An id that does not exist is well formed, and eight failures in a
  row stop the crawl until the owner clears it, so otherwise an agent's typing could stop everything. A site's refusal of a request is
  still charged to the site.
- **The store is outside the approval,** like the store of agent topics, so a request does not stop the crawl. The crawl checks each
  entry again as it reads it and applies the bounds itself.
- Engine edits stop the crawl until the owner allows it again. B, C and D are built in a worktree and copied to the main tree together.

## Completion criteria

1. With a crawl plan that takes PDF files (`pdf_max_mb` above 0; the owner's takes them up to 10 MB), an agent's request for an open arXiv
   paper within that size ends with a book that has a card and is returned by `search`, with no act of the owner. With PDF files off, or
   a paper over the size, the request ends with that as its reason; requests change neither setting. Both are tested.
2. A request for a DOI or a title with one open copy does the same through OpenAlex. A title that matches no work or several fetches
   nothing.
3. Every request is in one state that `crawl-work list` shows: waiting, fetching, being read in, available with its book id, or ended
   with one reason from a fixed list (no open copy, no single work has this title, no such work at the source, the site refused, the
   address is blocked, the fetch failed, PDF files are not taken, the file is too large, the file could not be used, held for the owner,
   could not be given a card, rejected earlier).
   A waiting request says what for, from a fixed list too: its turn, the day's lookups, the day's request fetches, the site, room in
   the queue or in the library, a source that is off today, or its card.
4. A request for a work that the comparison of the constraints finds among the active books ends as available with that book's id, and
   fetches nothing: tested for a book held under the same arXiv id, one held under another open address of the same DOI, and one found
   by its title. A held book that is not active is never shown as available.
5. Requests past the daily ceiling wait for the next day, and past 30 open an add is refused. Requests take nothing from
   `fetches_per_day` or the seed share; they share the per-site limits, `batch` and `filed_total`.
6. On the trial of Increment E, at least 3 of 5 named works that have an open copy are available as in criterion 1 within a day, and each
   of the other requests shows a reason that is true.
7. An agent in a project that has upgraded the package can make requests and list those of its own project, and `remove` is refused to
   it. Through the helper a list shows no other project's requests, and of each request shown only what was asked for, the date, the
   state, the waiting or ending reason and the book id. The project is the agent's own claim, as when it marks a topic fulfilled, so
   this keeps projects out of each other's way and is not access control. The owner sees all of them in `crawl-status`.

## Increments

### Increment A — Decide whether agents may ask for a work

**Outcome:** the owner has accepted or refused a decision record that states the grant and its bounds.
**Dependencies:** none.
**Affected areas:** `docs/decisions/` (one new record and the index row).
**Steps:**
1. Write the record as `Proposed`: agents may name a work to be fetched and kept, by id or title only; the ceilings; what is sent out; that
   such a work is kept without the shelf or topic judgement; that its failures do not count towards the breaker; that an agent is told
   the id of an active book the library already holds, whoever brought it in; that only the owner removes a request. State the
   alternatives, the owner approving each request among them, and the consequences.
2. Stop for the owner. If it is not accepted as written, the plan stops here.
**Verification:** `wb run code-work check`.
**Evidence:** the one local commit of the accepted record, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#A`.

### Increment B — Take and list requests

**Outcome:** the engine stores a checked request and lists it. Nothing acts on it yet.
**Dependencies:** A, accepted.
**Affected areas:** `engine/kb/agentworks.py` (new), `engine/kb/__main__.py`, `engine/kb/crawlplan.py` (the keys), their tests,
`docs/specs/crawl-topics.md`.
**Steps:**
1. A store in the index root with the file and lock rules of the agent topic store.
2. `crawl-work add` with exactly one of `--arxiv`, `--doi`, `--title`, and `--reason` and `--project`; `list`, which with `--project` gives
   that project's requests only, compared as the topic bound groups projects; and `remove` for the owner.
3. Refuse an id or a title that fails the checks, a request already open, and an add past 30 open.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_agentworks engine.tests.test_crawlplan`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#B`.

### Increment C — Fetch and keep a requested work

**Outcome:** a crawl run turns an open request into a kept book with a card, or an ended request.
**Dependencies:** B.
**Affected areas:** `engine/kb/crawlworks.py` (new), `engine/kb/srcopenalex.py`, `engine/kb/crawlrefill.py`, `engine/kb/crawlqueue.py`,
`engine/kb/crawlstate.py`, `engine/kb/crawlfetch.py`, `engine/kb/crawlcopies.py`, `engine/kb/crawljudge.py`, `engine/kb/crawlbooks.py`,
`engine/kb/crawlcards.py`, `engine/kb/crawlguard.py`, `engine/kb/crawlapprove.py`, their tests, `docs/specs/population.md`.
**Steps:**
1. At each run, before the refill and whether or not the queue needs one, resolve open requests not yet resolved, within the day's
   lookups. A refusal of OpenAlex leaves them waiting.
2. Compare the work with the active books and the queue as the constraints say. Then queue the copy, or find the row that already holds
   it, and link the row to the request. A row that has already ended ends the request with what became of it. A queue at its cap leaves
   the request waiting.
3. Take linked rows before any other, under the ceilings of the constraints. Take from a linked row only what the constraints allow as
   the work itself. Keep a linked row's failures out of the breaker's counts. Move the link with a copy queued after a refusal.
4. Judge a linked row's book without the verdicts of nearness, and give it its card first.
5. State the grant, its ceilings and what goes out in the summary the owner approves.
6. Test, beside each of the above, that a topic whose text imitates a request gets none of it.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_crawlworks engine.tests.test_srcopenalex engine.tests.test_crawlrefill engine.tests.test_crawlqueue engine.tests.test_crawlstate engine.tests.test_crawlfetch engine.tests.test_crawlcopies engine.tests.test_crawljudge engine.tests.test_crawlbooks engine.tests.test_crawlcards engine.tests.test_crawlguard engine.tests.test_crawlapprove`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#C`.

### Increment D — Say what became of each request

**Outcome:** the list and the owner's status show the state or the reason of completion criterion 3.
**Dependencies:** C.
**Affected areas:** `engine/kb/agentworks.py`, `engine/kb/crawlstatus.py`, their tests, `engine/README.md`.
**Steps:**
1. Work the state out from the linked row and the book, with reasons from the fixed list only, so that no text a server or a host chose
   reaches an agent.
2. Show the open requests, the day's count against the ceiling and the ended ones in `crawl-status`.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_agentworks engine.tests.test_crawlstatus`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#D`.

### Increment E — Try it on five real works

**Outcome:** it is known whether named works actually arrive, and how long they take.
**Dependencies:** D, copied to the main tree, and the owner's new approval of the crawl.
**Affected areas:** `docs/specs/population.md`.
**Steps:**
1. Before any request is made, write down five works that have an open copy and how each will be named, among them one arXiv id, one DOI
   and one title, preferring works the two projects wanted or saw cited and the library does not hold. Say how each open copy was known
   of. Add the Stanescu paper as a request of its own whether or not an open copy is known; it counts towards the five only if one is.
2. Make the requests with the engine, let the crawl run, and record for each the state after a day and the time it took.
3. Write the result in the spec with its provenance. If completion criterion 6 is not met, stop and report; Increment F is not started.
**Verification:** the requests themselves, recorded as run. No test run: no code changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#E`.

### Increment F — Give it to the projects

**Outcome:** an upgraded project's agent knows that it can ask for a work, and how.
**Dependencies:** E, with completion criterion 6 met.
**Affected areas:** `package/kb/helper/kb`, `package/kb/harness/neutral/skills/` (a new skill, `ask-for-a-paper`),
`package/kb/module.json`, `engine/tests/test_package.py`, `README.md`, `docs/specs/knowledge-base.md`.
**Steps:**
1. Pass `crawl-work add` and `crawl-work list --project <name>` through the helper, which refuses a list with no project and passes on
   only the fields of criterion 7, each checked; refuse `remove`. Test that another project's request is not shown.
2. A skill: search the library first, ask only for a work that would change what you do, what is sent out, and when to look again.
3. Raise the package version to 0.1.3.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-let-an-agent-ask-for-one-specific-paper#F`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. After the owner has upgraded one project, one
request made from that project reaches a final state.

## Risks and sensitive actions

- An agent gains a way to cause a fetch of a particular work and to have it kept. It cannot choose the address, and the ceilings bound
  how many. A work with hostile text in it enters the library as any crawled book does, behind the same scan and the same untrusted-text
  marking.
- A title or a DOI written by an agent is sent to OpenAlex. It could carry words from the project; the day's lookups bound how much.
- Up to 10 fetches a day are added to the crawl's 200, and they use per-site allowance that topics would otherwise have.
- The crawl stops until the owner approves it again, once, after B to D. The package release and each project's upgrade are the owner's.

## Review record

Before approval, on 2026-12-17, at the owner's request.

`reviewer` agent, one exchange, eight blocking findings, all applied: a request is linked to its queue row by the crawl and never
recognised by text an agent can write; a row already queued can be linked; the ceilings and what they share are stated; the judgement
still runs and only its verdicts of nearness are not applied; the link follows a copy queued after a refusal; a landing page is not
taken; a failed request does not count towards the breaker; and lookups have a bound of their own per day. Its smaller findings were
applied too: the DOI form and encoding, cards first, the plan's day, the fuller list of reasons, and naming in the decision record that
an agent is told the id of an active book already held.

Review engine, three rounds of the bound of three, converged in round 3 with no meaningful findings (`gpt-5.6-terra` in rounds 1 and 2,
`gpt-6.1-sol` in round 3). Applied: no promised time of arrival, with waiting reasons; comparison with held books by every known
identifier before a fetch; a list scoped to the caller's project; disabled and oversize PDF files as ending reasons. None rejected.

## Deferred work

- Reopening a work the crawl rejected earlier, when an agent asks for it by name.
- Finding an open copy from sources other than arXiv and OpenAlex, such as a conference's own site.

## Result

### Increment A

The record `2026-12-17-agents-ask-for-a-specific-work-within-a-bound` was written as `Proposed`, shown to the owner and accepted as
written on 2026-12-17. Verification: `wb run code-work check`, no problems.

### Increment B

Built as planned: `agentworks.py` with its store, the `crawl-work` command and the three plan keys. One choice the plan left open: a work
whose request the owner removed cannot be asked for again by the same name, as with a removed topic. Verification:
`engine/.venv/bin/python -m unittest engine.tests.test_agentworks engine.tests.test_crawlplan`, 120 tests, OK.

Review: `reviewer` agent, two rounds; the second found nothing in the fixes. Applied: a title, reason or project with a hidden character between a letter and its accent was
stored in a form that failed the check on the next read, which made the whole store unusable (reproduced by a test first); a stored time
past the year 9999; a table with no primary key; and the spec's key table, governing decisions and wording about what is applied so far.
Rejected: the secret and address checks on a DOI, because the plan specifies a DOI by its form and a real DOI can hold long mixed runs;
the day's lookups bound what goes out, which is the risk the approved plan states under Risks and sensitive actions. Not done here: a second project that wants a work already asked for cannot follow that request.

### Increment C

Built as planned, in `crawlworks.py` and the modules the increment names. One file outside its affected areas: two lines of `discover.py`,
so that rows queued for requests are not counted as rows the crawl can take, without which waiting requests stop the refill and requests
take from the crawl's own fetches. Verification: the increment's line with `engine.tests.test_discover` added for that change, 1461 tests,
OK. No live crawl run and no live lookup through this code; that is Increment E.

Review: `reviewer` agent, three rounds of three. Applied, each with a test: a request ended as available before its book had a card; a
refused arXiv copy found through a DOI waited forever; a queued landing page was linked in place of the listed PDF, also when the work
listed no copy; waiting request rows suppressed the refill; a copy at a full site was looked up again at every run; an answer to one
request, or a request that could not be sent, switched OpenAlex off for the day; the exemption from nearness outlived a removed request.
Last round: no blocking findings. Not fixed here, deferred: a refused request waits forever while PDF files stay off; the landing page of
a requested work can be kept beside its PDF; existing rows linked to requests still count as takeable; a requested book judged while the
request store cannot be read is weeded; a rejected or held work can be fetched again when a landing page of it is also queued; a short
outage holds requests until the next day.

### Increment D

Built as planned. Two small changes outside its affected areas: the hold of `crawlstate` records whether it was for room, so that the list
can say so, and a test helper of `test_crawlworks` reads the new states. Verification: the increment's line with `engine.tests.test_crawlworks`
and `engine.tests.test_crawlstate` added for those two, 607 tests, OK.

Review: `reviewer` agent, two rounds. Applied, each with a test: a request waiting on its site's daily limit or a stopped site, on a full
library, or on a full queue was listed as waiting for its turn, and a source switched off in the plan was not named. Last round: no blocking
findings. Deferred: near `filed_total` the library's room is counted from the queue and can be named too early.

### Security review, before Increment E

Run on the owner's word after Increment D, by the `security-reviewer` agent on a copy: no critical or high finding, four medium, four low.
The owner asked for the four medium to be fixed, each with a test: a title too long to stand in a search address is refused at the add; no
answer to a request's lookup switches OpenAlex off for the day; an arXiv id and its arXiv DOI are one work and the row of a removed request
is not linked again; a title is matched only against books the crawl did not find or found at arXiv or through OpenAlex. Verification: the
modules of Increments C and D with `test_agentworks` and `test_discover`, 1900 tests, OK. The same agent re-ran its demonstrations: nothing
blocking. Deferred: the four low findings and the narrower cases it named.

### Increment E

The trial set, written on 2026-12-17 at `e33a7db` before any request was made. Each open copy was known from OpenAlex's record of the work,
read without a key; no book of the library has the work's title and no queue row holds the addresses checked.

1. arXiv id `1706.04599`, On Calibration of Modern Neural Networks. Open copy at arXiv. cribbage asked for calibration as a topic.
2. Title, Model-Agnostic Meta-Learning for Fast Adaptation of Deep Networks. Open copies at PMLR and arXiv. cribbage asked for meta-learning.
3. Title, A Distributional Perspective on Reinforcement Learning. Open copies at PMLR and arXiv. cribbage asked for the method.
4. DOI `10.1109/tciaig.2013.2286295`, A Survey of Real-Time Strategy Game AI Research and Competition in StarCraft. Open PDF at HAL, no arXiv copy. For sc2bot.
5. DOI `10.1126/science.aam6960`, DeepStack. Open copy at arXiv. For cribbage, imperfect-information play.

Beside the five: DOI `10.1609/aiide.v11i1.12780`, the Stanescu paper (Using Lanchester Attrition Laws for Combat Prediction in StarCraft), for
sc2bot. It has an open PDF, but the crawl fetched its page before and rejected the book as under the nearest shelf's threshold, so the
expected end is "rejected earlier" without a fetch. It does not count towards the five.

Run: the six requests were made with `crawl-work add` at 14:06 UTC and read with `crawl-work list` 25 minutes later, when all six had ended.
1, 2 and 3 were fetched from arXiv, filed 6, 8 and 10 minutes after the request, and available. 5 was available as a book held since
2026-11-08 under a slightly different title, so it shows the comparison by identifier and no fetch. 4 ended "the file could not be used":
its row was refused as not a PDF, and the same address, read once each way afterwards, gave the PDF to a plain user agent and an HTML page
to the browser user agent the crawl sends. The Stanescu request ended "rejected earlier", as expected. `kb search` returned each of the three fetched books. Time to available was
not measured more closely than the read at 25 minutes. Criterion 6 is met. The result is in `population.md`. No test run: no code changed.

Review: `reviewer` agent, one round, no blocking findings. Applied: the HAL cause is stated as a later observation, "brought in" for
"fetched", the search check, and what was measured of the time.

### Increment F

`crawl-work add` and `crawl-work list --project` through the helper, with `remove` refused; the skill `ask-for-a-paper`; package 0.1.3; README
and `knowledge-base.md`. This closes the security review's low finding about listing and removal for an agent in a project. Also in the helper:
its copy of the engine's fetch reasons gains "no such paper at arXiv", which Increment C added to the engine; until a project upgrades, its
0.1.2 helper fails a `crawl-topic books` reply that holds that reason. Verification: `engine.tests.test_package` with
`KB_WORKBENCH_CHECKOUT` set, so that the helper's tests and the one against the real engine run, 265 tests, OK. Not run: an upgrade of a
project and a request from it, which are the owner's and then the plan's last check.

Review: `reviewer` agent, one round, no blocking findings. Applied: the helper groups project names without the characters the engine drops
as hidden, with a test against the engine, and two sentences of the skill. Deferred: a list of hundreds of requests passes the helper's
output cap, and the skill count in `engine/README.md`.

### The plan as a whole

On 2026-12-17 the owner upgraded sc2bot to package 0.1.3 and had its agent, in a new session, ask for arXiv `1703.10069` (BiCNet), which the
library did not hold. The agent checked the library first, made the request at 18:06:56 UTC and listed that project's requests only. The
request was waiting for its card at 18:17 and was available as book `01MA2K6ZXK3NYJVP5Y5X22V2GK` by 18:21, with no act of the owner after
the request; `kb search` returns the book. An earlier prompt for a paper the library held made no request. No later change invalidated an
increment's recorded verification; nothing was rerun.
