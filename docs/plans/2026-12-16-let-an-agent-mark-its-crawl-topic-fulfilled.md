# Let an agent mark its crawl topic fulfilled

Status: Completed
Created: 2026-12-16
Candidate: none (a correction that follows from a finding: agent topics almost never become loaded, so they hold their places until they expire; the owner asked for this plan)
Specs: crawl-topics.md

## Goal

A research agent that got what it asked for can say so, and its topic stops counting against the bound on new topics at once.

Today a topic stops being outstanding when the crawl finds it loaded or unserved. Loaded needs all five of its test questions answered by
a card at closeness 0.70. On 2026-12-16 all 11 live agent topics were outstanding, and none had more than 2 of its 5 questions answered,
including one whose paper had arrived and been used. With the default rate of 5 topics a day and the horizon of 3 days, the 16th
outstanding topic is refused, so a few weeks of requests fill the bound.

## Scope

- A third state that ends a request, `fulfilled`, beside `loaded` and `unserved`, set by the agent that asked.
- `kb crawl-topic fulfill --topic <text> --project <name> --reason <text>`, in the engine and through the package's helper.
- The state shown wherever a topic's state is shown: `crawl-topic list`, `crawl-topic books` and `crawl-status`.
- When an agent should use it, in the `suggest-topics` skill.

## Non-goals

- No change to how loaded or unserved are decided, to `loaded_closeness` or to the test questions. They stay as the backstop.
- No change to any limit: `backlog_days`, `start_rate`, `max_outstanding` and `max_per_project` keep their values.
- **No agent's word makes a shelf.** The decision of 2026-12-06 makes a shelf for a topic that ends loaded, unserved or expired, and a shelf
  is never deleted. `fulfilled` is not one of those ends: the books of a fulfilled topic get their shelf as they would have if it had
  stayed outstanding, at the latest when it expires. `shelfmake` does not change.
- No retiring of a topic by an agent. The decision of 2026-12-04 and the spec's non-goal stand: a fulfilled topic stays live, keeps its
  books, its record, its queued rows and its searches on the seed side until it expires, as a loaded one does. Removing stays the owner's.
- No closing of a topic on the agent's behalf, and none of the 11 current topics is marked by this plan.

## Assumptions and constraints

- That an agent may say its own request is served is a change to what the spec says about when a topic is served. It is the owner's
  direction, given on 2026-12-16 in the request for this plan, and the spec records it as the owner's with that date. It adds a state
  beside those of the decision of 2026-12-05 and leaves what that decision says loaded means as it is, so no decision is superseded.
- A fulfilled topic is not outstanding, is searched on the seed side at its weight, and is made outstanding again by `renew`, which is
  checked against the bound.
- A fulfillment does **not** count in the rate the backlog is computed from. That rate measures how fast the crawl serves, and if an
  agent's own word raised it, an agent could widen its own bound.
- Fulfillments are limited to `max_outstanding` in any 24 hours, over all projects. Without a limit, add, fulfill, add would let an agent
  turn over any number of topics. The existing key is reused, so the crawl plan gets no new key.
- The crawl keeps at most `max_live` live topics, finished ones most recent first. Fulfilled topics are kept **after** every loaded and
  unserved one, so that agents closing topics cannot push out what the crawl finished.
- `--project` must match the project the topic was last added under. The name is the agent's own claim, so this stops one project
  closing another's topic by mistake and is not access control. An unknown topic, a removed one and another project's get one and the
  same refusal, so the command does not tell who added a topic, which `list` hides.
- The store's `finishes` table allows only two states, so fulfillments go in a new table and the store's format becomes 3. A store of
  format 1 or 2 is upgraded by the first write, and the readers that do not upgrade read both as they are, with no fulfillments.
- The engine code changes, so the crawl approval is void from the moment the change is on main. Both increments are built in a worktree
  and copied over together, and the owner approves the crawl once.

## Completion criteria

1. After `fulfill`, an outstanding topic is shown as `fulfilled`, and an add that the bound refused before is accepted.
2. A fulfillment leaves the backlog's rate unchanged, both where an add is checked and where `crawl-status` reports it.
3. `fulfill` is refused for a topic that is not live, not outstanding, or added under another project, and past the limit of 24 hours.
4. A renewal of a fulfilled topic makes it outstanding again when the bound has room, and is refused when it has none.
5. A fulfilled topic with books is not reported as ended to the shelf step.
6. An agent in a project can do it with `wb run kb crawl-topic fulfill`.

## Increments

### Increment A — The fulfilled state in the engine

**Outcome:** the owner's engine can mark a topic fulfilled, and everything that reads a topic's state understands it.
**Dependencies:** none.
**Affected areas:** `engine/kb/agenttopics.py`, `engine/kb/__main__.py`, `engine/kb/crawlstatus.py`, `engine/kb/crawlapprove.py` (the
summary the owner reads when approving), any other reader of the store's shape that a test shows needs it; their tests;
`engine/README.md`; `docs/specs/crawl-topics.md`.
**Steps:**
1. Write the failing tests: completion criteria 1 to 5; the upgrade of a store of format 1 and of format 2 with its rows intact; each
   reader that does not upgrade (`report`, `list`, `books`, the fetch order, `shelfmake.ended_topics`, `topickeep`) on a format 2 store; a
   renewal in the second of a fulfillment; a crawl `finish` after a fulfillment (refused, nothing changed, and `finish` still accepts only
   loaded and unserved); the order in which `max_live` drops finished topics.
2. Add the table of fulfillments, format 3: the topic, the time, the project and the reason, the two texts checked as an add's are.
3. Count a fulfillment as ending a request in every place a state is worked out, which includes the two queries of `finishes` that
   `renew` and `finish` make themselves, `_state`, `_since`, the listing and the refill's read. Leave it out of both calls of `_rate`, and
   out of the set `shelfmake` asks for.
4. Add `agenttopics.fulfill` with the refusals and the limit, in one immediate transaction, and the `crawl-topic fulfill` command. It
   takes the bound from the approved crawl plan, as `add` and `renew` do.
5. Show the state and the reason in `crawl-status`, and say in the approval summary, in plain words, that agents can mark their own
   topics fulfilled and that `max_outstanding` also limits how many in 24 hours.
6. Write the state and its rules into the spec: the non-goals, "The bound", "Serving a request" and "What the owner sees and does", with
   an acceptance criterion.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_agenttopics engine.tests.test_crawlrefill
engine.tests.test_crawlstatus engine.tests.test_topicloaded engine.tests.test_crawltopics engine.tests.test_crawlapprove
engine.tests.test_shelfmake_inputs engine.tests.test_crawlfetch`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-let-an-agent-mark-its-crawl-topic-fulfilled#A`.

### Increment B — The helper and the skill

**Outcome:** a project agent can mark its own topic fulfilled and knows when to.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb`, `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`, `package/kb/module.json` (version
0.1.2), `engine/tests/test_package.py`, `docs/specs/crawl-topics.md`, `README.md` (the states and the list of commands that write).
**Steps:**
1. Write the failing helper tests: the three options pass as single arguments, a missing or extra option is refused, `list` and `books`
   accept the new state, and `list` still shows no project and no reason.
2. Add the action to the helper, its usage text and its module text, which names the commands that write.
3. Add to the skill: after using a crawl topic's books, mark the topic fulfilled if they answer the gap it was added for, with a reason
   that names what answered it, and not merely because books arrived. Only for a topic this project added: `list` does not show the
   project, so go by the project's own notes or record of having added it, and if the command refuses, leave the topic alone and do not
   try other project names. If the gap comes back, renew.
4. Update the spec's sentence on what the helper passes to the engine, and the README.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-let-an-agent-mark-its-crawl-topic-fulfilled#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands. `test_package` is run once more on main after both are copied over. After the owner has
approved the crawl again, `crawl-status` is read once to confirm that the existing store opens and shows the same topics in the same
states. No topic on the owner's store is marked fulfilled as a test.

## Risks and sensitive actions

- This gives project agents a new write to the owner's store, through the helper. The reason is agent text that is stored and shown to
  the owner, and is sent nowhere. An agent that guesses another project's name can end that project's request early; the request loses
  its priority and comes back with a renewal. A security review of this surface is offered to the owner, and runs only on their word.
- The store's format changes. After the upgrade an older engine refuses the store.
- A project still on kb 0.1.1 cannot fulfill, and its helper refuses the whole reply of `crawl-topic books` for a topic that any project
  has fulfilled. Every project that uses crawl topics should take 0.1.2.
- The crawl needs the owner's approval again.

## Review record

- Reviewer agent, one round, 2026-12-16: blocking findings. Applied: the shelf trigger is kept out (the plan had it in, against the
  decision of 2026-12-06) and the direction is stated as the owner's; the reads in `renew` and `finish` and both calls of `_rate` named;
  format 3 readers and upgrades from 1 and 2; the approval summary, the README and the spec sections added; the effect on projects still
  on 0.1.1 stated; how the skill knows its own topics; the verification modules named; one refusal for unknown, removed and other-project
  topics; fulfilled topics last in `max_live`. Also the daily limit made a rolling 24 hours. None rejected.
- Codex (`gpt-5.6-terra`) through the review engine, round 1 of 3, 2026-12-16: converged, no findings.

## Deferred work

- Raising how many topics may be outstanding at once. That is a change to `backlog_days` or `start_rate` in the owner's crawl plan, and is
  worth deciding after seeing whether fulfillment frees enough room.
- A loaded rule that can be reached without an agent's word.

## Result

### Increment A

Built: the `fulfilled` state, its table (store format 3), `crawl-topic fulfill`, the state and reason in `crawl-status`, the sentence in the
approval summary, the spec and the engine README. `shelfmake` is unchanged.

Verification: the eight test modules the increment names, 1,054 tests, OK. The new tests failed before the code, and the tests for the
review findings failed before their fixes. Nothing was run against the owner's store.

Review: reviewer agent, one round, no blocking finding. Applied: a crawl run that took its time before a fulfillment can no longer finish
the topic; the project is compared last, so no refusal confirms a guess at it; a renewal after a fulfillment keeps the topic's tries; a
project name with no letter or digit matches nothing; the spec's wording of the comparison; `books` in the format 2 test. Left as is: a
few docstrings and README lines that still list loaded and unserved as the finished states.

### Increment B

Built: `fulfill` in the helper, the state in the helper's `list` and `books`, the instruction in the `suggest-topics` skill, package
version 0.1.2, the README, and one line of the engine README on what the helper passes.

Verification: `test_package` on main with `KB_WORKBENCH_CHECKOUT` set, so the helper's tests ran, 247 tests, OK, none skipped. The new
tests failed before the change.

Review: reviewer agent, one round, one blocking finding, applied: the skill had the agent name a book or passage in a quoted shell
argument, and titles and passages are outside text; it now has the agent write the reason in its own plain words and never paste either.
Also applied: what a fulfilled topic means to another agent, the skill's last step, the test of `list` and `books` with the new state, and
the engine README's line on what the helper writes. None rejected.
