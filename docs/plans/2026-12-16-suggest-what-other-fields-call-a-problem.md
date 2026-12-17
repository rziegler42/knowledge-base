# Suggest what other fields call a problem

Status: Superseded
Created: 2026-12-16
Candidate: researcher-experience#names-for-a-need
Specs: card.md, knowledge-base.md, library.md, models.md

## Goal

An agent that describes a problem to `problem-search` also gets the books that answer it under a name the agent did not know.

Today the search compares the description with the cards. When the answer is a method that a field has a name for, that often misses:
on 2026-12-16 an agent described "telling whether a change to a system helps when the system fails its task almost every time" and got
entropy and Landauer's principle, while a word search for `censored survival time` put the right textbook chapter first. The skill
`pose-a-problem` tells the agent to guess such names (step 4b), which helps only as far as the agent can guess them.

When the plan is done, a `problem-search` that is asked for names (`--names`) asks a chat model for them, runs a word search for each, and
returns what they find in a part of the reply of its own, with the name that found each book.

## Scope

- An optional model task, `problem-names`, set in the owner's config like the other tasks.
- An option of `problem-search`, off unless given: one call to that model, giving up to three names for each sub-problem, and a word
  search of the library for each name, returned as `by_name`.
- A trial on problems whose answer is already known, before any project is given it.
- The helper, the skill and the package version, so that projects get it.

## Non-goals

- Changing how `problem-search` ranks books by meaning, or merging the two lists into one.
- Marking weak results, or judging whether a book answers the problem.
- Names for `theme-walk`, `search` or `trial-problems`.
- Sending names to the crawl or to any outside service.

## Assumptions and constraints

- **The sub-problems will go to one more model.** The owner has allowed `problem-search` to send them to the embedding model and to
  nothing else (`knowledge-base.md`, "Assumptions and constraints"). This plan adds the chat model that the config names for
  `problem-names`, over the same plain HTTP, in the clear. Giving the go-ahead for this plan is the owner's word for that, and
  Increment B records it in that spec beside the two earlier exceptions. The entry named for `problem-names` must name the same server
  as the entry for `card-embed`; with another server no call is made.
- **Nothing is sent without `--names`, whatever the config holds.** Setting the task for the trial therefore changes nothing for any
  project: an installed helper does not pass the option until Increment D is made and the owner has upgraded that project, which is
  also when the skill that tells the agent where its text goes changes. `trial-problems` does not pass it.
- Only the sub-problems go into the prompt, with fixed words. No text of a book or a card does.
- A proposed name is untrusted model output. It is used only as the query of a word search of the local index, and is kept only if it
  is two to six words of letters, digits, spaces and hyphens, of at most 80 characters.
- The part by name is an addition. A `problem-names` task that is unset or unusable, a chat model that is slow, down or answers badly,
  and a word search that fails or times out, cost the caller that part or a piece of it and nothing else: the results by meaning are
  returned, with a line that says why. This does not reach what the search by meaning itself needs: with model work off, no usable
  `card-embed` entry or an embedding call that fails, the whole command fails as it does today, and no names are asked for.
- **The part has one deadline for all of it,** the call and the word searches together. The caller says how many seconds the whole
  command may take (`--within`, which the helper fills with its own limit). After the searches by meaning the part gets the smaller of
  60 seconds and what is left of that less 10 seconds, and is skipped when that is under 15. The model entry is given the part's time as
  its timeout, so the bridge stops too. No word search is started that could end after the deadline.
- The reply stays under `problem.MAX_REPLY`. The part by name is shortened or left out to fit, and says so; it never makes a reply be
  refused that would have been returned without it.
- That a model on the owner's server proposes good names is not known. Increment C tests it, and D waits on the result.
- Engine edits stop the crawl until the owner allows it again. They are built in a worktree and copied to the main tree together.

## Completion criteria

1. With `--names` and `problem-names` set, a `problem-search` returns `by_name`: for each book, the sub-problem, the names that found it,
   its book and version ids, its title, an excerpt behind the untrusted-text marker and a locator that `read` takes. A book whose id is
   already in `books` is marked as such.
2. Without `--names`, the reply is what it is today and no chat model is called, whether or not the task is set. With `--names` and no
   usable task, the reply is today's plus a `by_name` that holds only the reason.
3. A failed or slow call for names, or a failed word search, leaves the results by meaning unchanged.
4. On the trial of Increment C, at least 3 of the 5 known books appear in `by_name` or in `books`, including at least 2 that are in
   `by_name` and not in the `books` of the same search run without names.
5. An agent in a project that has upgraded the package sees the part by name and is told where its text goes and how to treat it.

## Increments

### Increment A — Propose names for sub-problems

**Outcome:** the engine can turn a list of sub-problems into checked names within a time it is given, or say why it could not. Nothing
calls it yet.
**Dependencies:** none.
**Affected areas:** `engine/kb/problemnames.py` (new), `engine/kb/schemas/problem-names.json` (new), `engine/kb/models.py` (the task),
`engine/tests/test_problemnames.py` (new), `engine/tests/test_models.py`, `engine/tests/test_cardmake.py` and
`engine/tests/test_cardmake_earlier.py` (each lists the optional tasks that are not card jobs), `docs/specs/models.md`.
**Steps:**
1. Add `problem-names` to the optional tasks.
2. Write the prompt and the job: for each numbered sub-problem, up to three names of a method, result or problem as a field would write
   them, from different fields where possible.
3. Check what comes back: the shape, the character and length rule, at most three names for a sub-problem, a name once.
4. Call the named entry with the given time as its timeout. Return no names and a reason when the task is unset, its server is not that
   of `card-embed`, the call fails or passes the time, or the answer is refused. Model work being off is not one of these: the command
   has failed at the search by meaning before this is reached.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_problemnames engine.tests.test_models engine.tests.test_cardmake engine.tests.test_cardmake_earlier`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-suggest-what-other-fields-call-a-problem#A`.

### Increment B — Search the names in problem-search

**Outcome:** `problem-search --names` returns `by_name`; without the option it is unchanged.
**Dependencies:** A.
**Affected areas:** `engine/kb/problem.py`, `engine/kb/search.py`, `engine/kb/__main__.py`, `engine/tests/test_problem.py`,
`engine/tests/test_problemtrial.py`, `engine/tests/test_search.py`, `docs/specs/card.md`, `docs/specs/knowledge-base.md`,
`docs/specs/library.md`, `engine/README.md`.
**Steps:**
1. Add `--names` and `--within` to the command. After the searches by meaning have succeeded, and only with `--names`, ask for names
   and run the keyword search for each, under the one deadline of the constraints. Give `search.search` an optional deadline that all
   of its own time limits are cut to, its progress handler included, and pass the part's deadline to every name search; a caller that
   gives none is unchanged. Test that a search started close to the deadline is stopped at it.
2. Keep the two best different books of each name that hold every word of it (the keyword search returns blocks, and can return two of
   one book). A partial match is not shown.
3. Add `by_name` to the reply, each book once, with the sub-problem and every name that found it, which names found nothing, which were
   not searched for lack of time or because the search failed, and the seconds the part took.
4. Fit it under the reply's size limit as the constraints say.
5. State in the specs what is sent where and when, naming the owner's go-ahead for this plan as the record of the new exception, and
   update the command's help. `trial-problems` is left as it is, with a test that it makes no call for names when the task is set.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_problem engine.tests.test_problemnames engine.tests.test_problemtrial engine.tests.test_search`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-suggest-what-other-fields-call-a-problem#B`.

### Increment C — Try it on problems with a known answer

**Outcome:** it is known whether names would have found the right book in five cases where the description or a first search did not
reliably, what came with it, and how many seconds the part added. It is one run of each, on problems whose names an agent has already
found once, and shows no more than that.
**Dependencies:** B. The owner sets `tasks.problem-names` in their config to a chat model they list on the server of `card-embed`.
**Affected areas:** `docs/specs/card.md`.
**Steps:**
1. **Before the first run,** write down for each of the five cases below the exact sub-problem text, in the game bot agent's own words
   where it was logged, and the book id that counts as the known book, found by word search and a read. If a book cannot be identified,
   say so and stop for the owner.
   - telling whether a change helps when the system fails its task almost every time (a chapter on censored survival time);
   - scheduling production that needs money, facilities and earlier things first, with lead times (Churchill and Buro on build order
     optimization);
   - a decision loop that must answer before a fixed deadline every cycle (the paper the word search `anytime algorithm` led to);
   - finding failures that appear only when parts that are each correct run together (the survey the word search `metamorphic testing`
     led to);
   - keeping to a long-term goal without switching back and forth (a game AI chapter on utility theory).
2. For each, on the owner's library, run `problem-search` without `--names` and then with it, one after the other, with the same
   sub-problem text and the same `--limit` (the default, 5), and with no crawl run going, so that the cards do not change between them.
   The two `books` lists must hold the same book ids in the same order; if they do not, the pair is run again once, and a second
   difference stops for the owner. Record whether the known book is in the baseline's `books`, and for the second run the names
   proposed, whether the known book is in `by_name`, how many other books `by_name` held, and the seconds the part took. A book counts
   as recovered by names when it is in `by_name` and not in the baseline's `books`.
3. Write the texts, the ids and the result in the spec with their provenance.
4. If completion criterion 4 is not met, stop and report. Increment D is not started.
**Verification:** the five runs themselves, recorded as run. No test run: no code changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-suggest-what-other-fields-call-a-problem#C`.

### Increment D — Give it to the projects

**Outcome:** an upgraded project's `problem-search` asks for names, and its agent is told so and how to read them.
**Dependencies:** C, with completion criterion 4 met.
**Affected areas:** `package/kb/helper/kb`, `package/kb/harness/neutral/skills/pose-a-problem/SKILL.md`, `package/kb/module.json` (the
version), `engine/tests/test_package.py`, `README.md` and `docs/specs/knowledge-base.md` where they state what is sent.
**Steps:**
1. In the helper: pass `--names` and `--within` with the call's own limit for `problem-search`, and correct its description of what the
   command sends.
2. In the skill: say that the sub-problems also go to a chat model; read `by_name` first for the sub-problems answered worst; hold its
   books to the same card and passage rules, except that their excerpt is the book's own text and is quoted as the book's, as step 4b
   already says. Step 4b keeps the agent's own names for what the reply still misses.
3. Raise the package version to 0.1.3.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-suggest-what-other-fields-call-a-problem#D`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs; D changes no engine code, so nothing of A or
B is rerun for it. After the owner has upgraded one project, one `problem-search` from that project shows `by_name`.

## Risks and sensitive actions

- What an agent in another project writes as a sub-problem reaches one more model, in the clear on the owner's network. It is the same
  text to the same server as the embedding call. It starts for a project only when that project is upgraded.
- A call for names uses the owner's model server, which the crawl also uses. A busy server shows up as a reply with no names.
- The crawl stops until the owner allows it again, once, after A and B are copied to the main tree.
- The owner's acts: the config line before C, the package release and the upgrade of each project after D, the crawl after B.

## Review record

Before approval, on 2026-12-16, at the owner's request.

`reviewer` agent, one exchange, four blocking findings, all applied: two card tests that the new task would break were added to
Increment A; `trial-problems` was kept from sending to the chat model; sending was made opt-in per call, so that setting the config for
the trial starts nothing in any project; and the part by name got one deadline and a rule for a failed word search. Its smaller findings
were applied too: the server check, the title in place of a citation, two different books per name, and the trial's fixed inputs.

Review engine, three rounds of the bound of three, converged in round 3 with no meaningful findings (`gpt-5.6-terra` in rounds 1 and 2,
`gpt-6.1-sol` in round 3). Applied: a baseline run without names in the trial; the fallback limited to what does not need the embedding
model; a deadline parameter for the keyword search. None rejected.

## Deferred work

- Names for `theme-walk`, if the trial shows they are good.

## Result

### Increment A

Built: the optional task `problem-names` and `kb/problemnames.py`. Beyond the task itself, `models.call` and `models.run_job` take an
optional `wait`, the most seconds the engine waits for the bridge.

Verification: the four modules the increment names, 583 tests, OK; run again with Increment B and the review fixes, within 959 tests, OK.
No call to a real model.

Review: `reviewer` agent, one exchange, no blocking finding. Applied: an overlong name no longer costs the others, and the schema asks
for every sub-problem. Left as is: the watchdog's start and a kill can add some seconds to the given time, which the margin of
Increment B is for; and the crawl goes on probing a model recorded as down while any task names it, this one included.

### Increment B

Built: `problem-search --names` and `--within`, the part `by_name`, and the deadline parameter of the keyword search.

Verification: the four modules the increment names, 396 tests with the review fixes: 394 passed, and two that assert the text `ZQ` is
absent from a reply failed because the book ids of that half minute held `ZQ`; both passed when run again, with no change. No call to a
real model.

Review: `reviewer` agent, one exchange, no blocking finding. Applied: the README and `card.md` no longer say the command calls no chat
model; the spec does not claim the helper passes the option; a part of which nothing fits says it was left out; and the part is marked
untrusted as a whole, since its names are model output. Left as is: a wait on a locked index can pass the deadline by up to 5 seconds,
inside the margin; and the test that `trial-problems` asks for no names reads the code and runs no trial.

### Increment C

Run as written, with `gemma4:12b` as the model. 0 of the 5 known books were found, by name or by meaning; the part took under 5 seconds
each time. Completion criterion 4 is not met, so by step 4 the work stops here and Increment D is not started. The texts, the book ids
and the result are in `card.md`, "Searching the catalog". What happens next is the owner's decision.

Review: `reviewer` agent, one exchange, two blocking findings, both applied: a sentence that judged two misses was taken out, and the
number of books in `by_name` was added. Also applied: the seconds per pair, the provenance, and that repeated pairs were not counted.

### Closed

Closed as superseded on 2026-12-17, on the owner's word, without Increment D. Step 4b of the skill `pose-a-problem` already has the agent
think of the names itself and search them, and it is installed in both projects the roadmap draws on.
