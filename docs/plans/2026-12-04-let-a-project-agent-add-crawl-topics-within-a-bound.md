# Let a project agent add crawl topics within a bound, with weights that fall as a field fills

Status: Completed
Created: 2026-12-04
Candidate: library-growth#agent-topics
Specs: docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

Build `docs/specs/crawl-topics.md`, as decided in `docs/decisions/2026-12-04-agents-add-crawl-topics-within-a-bound.md`. When the plan
is done:
- an agent in a project session adds a crawl topic through the package's helper, with no approval by the owner for that topic;
- the topic is in the list the crawl's quota draws from the next day, and is picked on the days the quota gives it;
- the adds are bounded by one global limit per period, set in the crawl plan;
- agent topics take a fixed share of the topic queries and expire unless renewed;
- every topic's weight falls as its field fills, down to a floor;
- the owner sees every topic in `crawl-status` and removes an agent topic by running the engine directly. Agents cannot remove one.

## Scope

- **Measurement first:** novelty by topic, over the books already kept, to set the window, the threshold and the shape of the decay.
- **The store of agent topics** in the index root, outside the approval's digest, with the engine commands `crawl-topic add`,
  `renew`, `remove` and `list`, their checks and the global limit.
- **Changes to the crawl plan and its approval:**
  - new keys for the bound;
  - the summary's plain words saying that agents may add topics within them;
  - the change from a weight per topic to a fixed share per part (seed and agent);
  - expiry;
  - the strict reading of the store by the crawl;
  - the day's topics fixed at its first refill.
- **The decay:** computed once a day, recorded, applied with a floor, in whole numbers.
- **Shown to the owner:** `crawl-status` lists every topic, and `crawl-discover --check` (the dry run of `discover.check`) shows the agent topics it would use.
- **The package:** the helper passes `add`, `renew` and `list` and refuses `remove`. The module declares them, and the skill
  `suggest-topics` is rewritten so an agent adds a topic instead of proposing a line for the owner.
- **The specs:** `population.md` changes where it says the topics are only the owner's.

## Non-goals

- Retiring a topic, or setting a weight, by an agent (the decision, item 3).
- New kinds of source (`library-growth#more-source-kinds`).
- Shelves and scouts (`shelf.md`).
- Changing the owner's 118 seed topics or their file format.

## Assumptions and constraints

- **The crawl runs unattended from `main`.** The approval's fingerprint hashes every file of `engine/kb` on disk, so any edit there
  stops every run until the owner approves again. Increments B to E change `engine/kb` and are built in a second checkout
  (`git worktree add`, from `main` at the commit of increment A, so that it holds A's measured entry):
  - Each increment is built, verified and reviewed there.
  - Its diff against the state before it is saved in a lasting folder outside the repository (`~/.local/share/knowledge-base/plans/`,
    not the session scratchpad, which a reboot can clear) and recorded in the plan by its sha256 only. The commit helper works in
    the project's main checkout, so the commits are made there at the copy.
  - At the copy, after E is reviewed:
    1. the owner is told that the copy voids the approval;
    2. the crawl is stopped with the stop file;
    3. `main` is checked for changes to the same files since the worktree was made, and any conflict stops the copy;
    4. the four diffs are applied to `main` in order, each committed through the helper as its own increment, and the tests of B
       to E are run once on `main`;
    5. the new approval summary is printed for the owner, who approves at a terminal, and the stop file is removed on the owner's
       word.
- **Measurement sends nothing out.** Increment A reads the library's events and vectors; it calls no model and no service.
- **Every number** in `crawl-topics.md` marked as a guess stays a guess until the owner sets it in the crawl plan: the limit of 5 in 7
  days, the share of 0.2, the expiry of 30 days, the floor of a quarter and the agent topics' starting weight. Increment A gives
  evidence for the decay's numbers only.
- **The approval keeps refusing a changed seed file**, as `population.md` says.
- **The new keys of the plan** take names that do not clash with the existing keys of `kb/crawlplan.py` (`PLAN` is one flat
  dictionary, and `window` is already the breaker's). C adds the bound's keys, for example `agent_topics_per_period`,
  `agent_topics_period_days`, `agent_topics_share`, `agent_topics_expiry_days` and `agent_topics_weight`. D adds the decay's keys,
  for example `decay_window`, `decay_threshold` and `decay_floor`. All of them are plan keys, so the owner changes them by editing
  the plan and approving it, not by a change of engine code.
- **A day** for the topics (tomorrow's list, the period of the limit, expiry) is the day discovery already uses: the UTC date
  (`discover.date_of`). Tests near midnight use that date.
- **`list` through the helper shows each topic's text and dates only**, not the project or the reason of another project's entry.
  The owner's `crawl-status` and the engine's own `list` show everything.

## Completion criteria

1. The acceptance criteria 1 to 8 of `docs/specs/crawl-topics.md` hold, each shown by a test named in the increment that builds it:
   - 1 and 4 (the crawl's part) in C and E;
   - 2 and 4 (the command's part) in B;
   - 3 and 5 in C;
   - 6 in D;
   - 7 in B and E;
   - 8 in C.
2. `crawl-approve` without a digest prints the bound's keys and the plain words about agent topics.
3. `population.md` and `crawl-topics.md` agree with the code. The measured numbers of increment A are recorded in `crawl-topics.md`
   with a provenance line.
4. The skill `suggest-topics` tells an agent to add a topic through the helper, within the bound, in general words.

## Increments

### Increment A — Measure novelty by topic on the books already kept

**Outcome:** `crawl-topics.md` records how novelty behaves on the library's kept books. It covers, by topic:
- the kept books;
- the share close to an earlier book at a few thresholds;
- the trend over time;
- vector coverage, and the kept books with no topic (found by following citations);
- the time and memory the measure takes.

The owner then sets the window, the threshold and the factor of the decay. If the owner chooses the spec's fallback of a target
count instead, increment D as written does not build it: D is rewritten for the target count, and the plan is approved again before
D starts.

**Dependencies:** none.
**Affected areas:** `docs/specs/crawl-topics.md` (a measured entry); a script in the session scratchpad, cited by hash. No engine
file changes.
**Steps:**
1. For each kept book, read:
   - the topic of its `crawl_found` event, or none;
   - its filing date;
   - its vectors for the three neutral fields.
2. Choose the closeness of two books: the closest of their three fields, and, for comparison, the problem field alone. Report how many
   kept books lack vectors.
3. For each topic, take its books in filing order. For each book, compute its highest closeness to any book filed before it, books
   with no topic included.
4. Report:
   - by topic, the share of books over each of three thresholds, in windows of 10 and 25 books;
   - the topics with the most books;
   - the run's time and peak memory.
5. Record the result, its provenance and its limits in `crawl-topics.md`. Stop for the owner to choose the decay's numbers.
**Verification:** the script reruns to the same output on the same inputs; a spot check of five pairs over the highest threshold,
read by title; `wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound#A`.

### Increment B — The store of agent topics and the engine commands that add, renew, remove and list them

**Outcome:** `python3 -m kb crawl-topic add --topic TEXT --reason TEXT --project NAME`, `renew`, `remove` and `list` work on a store in
the index root, with:
- the checks of the topic, the reason and the project;
- the global limit read from the crawl plan, over a rolling period: the adds and renewals whose UTC timestamps fall in the last
  `agent_topics_period_days` days before now, counted from a history that removal does not erase, so a removal frees no slot;
- renewal of a live topic at most once a period, which sets its expiry to the time of the renewal plus `agent_topics_expiry_days`;
  an expired topic cannot be renewed, and adding it again counts as an add;
- the record of project, reason, the time added, each renewal and the expiry.

The check of the limit and the write are one operation under one lock, so two adds at once cannot both take the last slot.

The crawl does not read the store yet.

**Dependencies:** A (only for order: B does not use its numbers).
**Affected areas:** a new module under `engine/kb`; the command line in `engine/kb/__main__.py`; new tests; `engine/README.md`. Built
in the second checkout.
**Steps:**
1. Write the tests first:
   - each refusal of the topic: too long, an address, a path, an e-mail, a line break, a repeat of a seed topic, a live agent
     topic or an agent topic the owner removed, compared without case or spacing;
   - an expired topic can be added again: the add takes a slot of the limit and gives it a new expiry;
   - each refusal of the reason and the project: too long, a line break, a control character;
   - the limit: an add over it is refused with the next allowed time, and nothing is stored;
   - the rolling period at its edge: an add counted at exactly the period's length before now, and just inside it;
   - two processes adding at once when one slot is left: one succeeds and one is refused;
   - a renew counts against the limit, and a second renew of the same topic in one period is refused;
   - a renewed topic is live after its first expiry and not after its new one; an expired topic cannot be renewed;
   - `remove` takes a topic out of the list of live topics, keeps its record, and frees no slot of the limit;
   - `list` prints the store's text as literal text;
   - a store written by two processes at once stays whole.
2. Build the store and the commands. Writes go under a lock, and the file is written so that a crash leaves it whole.
3. Document the commands in the README, with `remove` as the owner's.
**Verification:** the new tests and `tests.test_crawltopics`, from `engine/`, in the second checkout.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound#B`.

### Increment C — The bound in the crawl plan, the fixed share, expiry, and the crawl reading agent topics

**Outcome:**
- The crawl plan takes the bound's keys, each with a default and a refusal of a bad value.
- `crawl-approve` prints them with the plain words about agent topics.
- The refill reads the seed file and the store, and takes the unexpired agent topics as of the day's first refill.
  - It reads the store strictly and applies the text checks again.
  - It drops, with a log note, any entry that fails them, goes over the limit, or was written after the day's first refill.
- Each part (seed and agent) gets its share of the day's topic queries, split within the part by weight.
- A queue row found from an agent topic carries it, as a seed topic's does.
- The dry run of discovery (`discover.check`, under `crawl-discover`) finds the store from the index root and shows the agent topics it would use.
- The `crawl-topic` command reads its bound (limit, period, expiry) from the approved crawl plan, as the crawl does, in place of B's
  defaults. It compares a new topic against the approved seed topics, not the copy in the config folder, so the command and the crawl
  agree. With no approved plan, `add` and `renew` are refused. (Added on the owner's word after the review of B.)
- Each line the query model gives, and each cached query, passes the same checks as an agent topic before it is sent; a line that
  fails is dropped. (Added on the owner's word after the security review of C.)

**Dependencies:** B.
**Affected areas:**
- `engine/kb/__main__.py` (the `crawl-topic` command) and `engine/kb/agenttopics.py`, if the bound's reading needs it;
- `engine/kb/crawlplan.py` (`PLAN`, `parse_plan`);
- `engine/kb/crawltopics.py` (`shares`, `quota`);
- `engine/kb/crawlrefill.py` (where the topics are read);
- `engine/kb/discover.py` (`fill`, `_picks`, `check`);
- `engine/kb/crawlapprove.py` (the summary);
- `engine/kb/crawlqueries.py` (the reader of the model's lines);
- their tests;
- `docs/specs/population.md`;
- `engine/README.md`.

Built in the second checkout.
**Steps:**
1. Write the tests first:
   - with agent topics present, their combined share of the picks over many days equals the plan's share within rounding, for 1, 5
     and 50 agent topics;
   - with none, the seed gets every pick, and the quota is the same as before for the same seed;
   - a topic added today is in tomorrow's list and not today's, and a second refill on one day makes the same picks as the first;
   - an expired topic, a removed one, an entry that fails the checks and an entry over the limit get no picks, and are noted;
   - a bad value of each key is refused, and no new key clashes with an old one;
   - the summary names the keys;
   - a change to the seed file still changes the digest, while a change to the store does not;
   - the `crawl-topic` command takes its bound from the approved plan, and the crawl's re-check uses the same bound;
   - its seed is the approved seed;
   - with no approved plan, it refuses `add` and `renew`;
   - a model line or a cached query holding an address, a path, an e-mail address or a key is dropped.
2. Change the share rule, the plan reader, the refill, the dry run of discovery, the `crawl-topic` command and the reader of the
   model's lines. The digest stays over the plan, seed and allow files.
3. Rewrite the passage of `population.md` on the topics, and the README.
**Verification:** `tests.test_crawltopics`, `tests.test_crawlplan`, `tests.test_crawlrefill`, `tests.test_discover`,
`tests.test_crawlapprove`, `tests.test_crawlqueries` and the tests of B (`tests.test_agenttopics`), run as `engine.tests.*` from the
root of the second checkout (these modules import `engine.tests`). Then, as the owner
decided after B, a security review by the `security-reviewer` agent, on a copy, of the agent text that goes out: the command's checks
and the crawl's re-check of the store.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound#C`.

### Increment D — The decay of weights with a floor

**Outcome:** once a day, at the day's first refill, each topic's weight is computed from its novelty, as the owner set it after
increment A.
- The weights are scaled to whole numbers and never go under the floor.
- The measure is increment A's method: active books at their current version, in filing order, the topic of their `crawl_found`
  event, closeness the highest cosine over the neutral fields both books have, a book's score its highest closeness to any earlier
  book, and the window a topic's last measured books.
- The record keeps each topic's novelty and book count for the UTC day; each weight is worked out from it and the approved plan's
  numbers when it is read, never under the floor and never over the starting weight.
- The day's quota uses the decayed weights. A queue row keeps its topic's starting weight, so the fetch order is unchanged (the
  owner's choice after C: the decay changes the queries only).
- The decay's settings (`decay_window` 10, `decay_threshold` 0.85, `decay_floor` 0.25) are crawl plan keys, and the approval summary
  states them. Without numpy, or with a record that cannot be read, the starting weights are used and a log line says so.

**Dependencies:** A (the owner's numbers), C.
**Affected areas:** a module under `engine/kb` for the measure and the record; `engine/kb/crawlplan.py` (the decay keys);
`engine/kb/crawlapprove.py` (the summary); `engine/kb/crawlrefill.py`; `engine/kb/discover.py`; tests;
`docs/specs/crawl-topics.md` (the owner's numbers, the choice that rows keep the starting weight, and the sentence that a day's
agent topics are fixed at the start of the UTC day, not at its first refill); `engine/README.md`. Built in the second checkout.
(Amended on the owner's word before D began.)
**Steps:**
1. Write the tests first:
   - falling novelty lowers the next day's weight;
   - no weight goes under the floor, and every weight is a whole number of at least 1;
   - a topic with fewer books in its window than the window size keeps its full weight;
   - a kept book with no vector yet is left out of the window;
   - the weights of a day do not change within it;
   - a lost or unreadable record, or no numpy, falls back to the starting weights and says so;
   - a planted record cannot set a weight under the floor or over the starting weight;
   - a queue row carries its topic's starting weight;
   - a bad value of each decay key is refused, and the summary states the three values.
2. Build the measure, the record and its use, with the costs of increment A as the bound on its time.
3. Write the owner's numbers and the two sentences above into the spec.
**Verification:** the new tests, `tests.test_discover`, `tests.test_crawlrefill`, `tests.test_crawlplan`, `tests.test_crawlapprove`
and `tests.test_crawltopics`, run as `engine.tests.*` from the root of the second checkout.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound#D`.

### Increment E — `crawl-status` lists every topic; the helper, the module and the skill let an agent add one

**Outcome:**
- `crawl-status` lists every topic as one list, marked `seed` or `agent`, as literal text, with:
  - its starting and current weight, novelty and books kept;
  - for an agent topic, its project, reason, dates and expiry;
  - how much of the limit is used.
- The helper `package/kb/helper/kb` passes `crawl-topic add`, `renew` and `list` to the engine and refuses `remove`. Its docstring says
  that `add` and `renew` write, and that their text is sent out.
- The module declares them.
- The skill `suggest-topics` tells an agent to add a topic through the helper, within the bound, in general words that name no
  project, person or anything private, and to renew rather than add again.

**Dependencies:** B, C, D.
**Affected areas:** `engine/kb/crawlstatus.py`; its tests; `package/kb/helper/kb`; `package/kb/module.json`;
`package/kb/harness/neutral/skills/suggest-topics/SKILL.md`; `tests.test_package`; `engine/README.md`. Built in the second checkout.
**Steps:**
1. Write the tests first:
   - the status of a library with seed and agent topics, an expired one, a removed one and a used limit, with control characters
     in a reason;
   - through the helper, `add` stores a topic that the next day's list holds, `list` prints its text and dates and no project or reason, and `remove` is refused;
   - the package tests for the module's commands and the skill's text.
2. Build the status part, the helper's commands and the package changes.
3. Do the copy to `main` as "Assumptions and constraints" says.
**Verification:** `tests.test_crawlstatus` and `tests.test_package`, from `engine/`, in the second checkout. After the copy, on `main`,
the tests of B to E once, since the copy is new input there.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands, except that the tests of B to E are run once on `main` after the copy. Nothing wider
is planned. Before any wider run, the owner is told what could break outside these modules.

## Risks and sensitive actions

- **The crawl approval is voided** when the engine files reach `main`. The crawl is stopped before the copy, and does not run until
  the owner approves at a terminal with the new keys. The owner is told before the copy.
- **A copy could overwrite other work** on `main`'s engine files made while B to E were built. The copy checks first and stops on any
  conflict.
- **Untrusted input to an outside service.** Agent text becomes query text for the model on `ned` and search words for OpenAlex,
  arXiv, Wikipedia and LangSearch. Reason and project text reach the owner's terminal.
  - The command's checks, the crawl's re-check of the store, literal printing and the words of the skill bound it.
  - The store is outside the digest, so anything that can write the index root can write it. The crawl's re-check and the limit
    applied at reading are the defence.
  - This is a surface for a security review, which the owner is asked about once, when B is reviewed.
- **The day sequence of the crawl changes by design.** The first agent topic shrinks the seed's picks, and the decay changes seed
  weights daily. C's test keeps the sequence the same only when there are no agent topics and no decay. The rest is intended.
- **The package** (`package/kb`): the owner approves and re-renders it in the project that installs it, after E.

## Review record

- **The plan, before approval, by the `reviewer` agent** (model not reported): 2 rounds of 3.
  - Round 1: blocking findings, all applied:
    - the helper that agents call was missing;
    - `remove` would have been open to agents;
    - "the next day's queries include it" had no test and does not hold, since refills skip days and make few picks.
  - Round 1, not blocking, all applied:
    - weights are whole numbers, so the decay scales them;
    - the day's topics are fixed at its first refill;
    - the plan reader, the refill and their tests are named;
    - the steps of the worktree copy, with the crawl stopped;
    - vectors are per field and lag behind new cards;
    - the crawl re-checks the store when it reads it;
    - renewal at most once a period, and a fixed starting weight;
    - the day sequence changes by design.
  - Round 2: no blocking findings. Applied:
    - the worktree is made after A's commit;
    - the dry run is `crawl-discover --check`;
    - the diffs are kept in a lasting folder, not the scratchpad;
    - the spec's closeness follows the fields, and its list of keys matches the plan's;
    - through the helper, `list` shows text and dates only;
    - a day is the UTC date.
  - Round 2, not acted on: splitting increment C. It stays one outcome, the crawl reading agent topics under the bound.
- **The plan, by Codex** through the review engine: 3 rounds of 3, converged at round 3 with no meaningful findings.
  - Round 1, all applied:
    - the rolling period and the locked check-and-write of the limit;
    - the fallback of a target count sends D back for a new approval;
    - the effect of a renewal on expiry.
  - Round 2, applied: an expired topic can be added again, while a removed one cannot.
- **Left for the owner:**
  - the security review of the agent text that goes out, asked about once, when B is reviewed;
  - the decay's numbers, after A;
  - the crawl approval and the package re-render, after E.
- **Increment A, by the `reviewer` agent** (model not reported): 2 rounds of 3, outcome "no blocking findings".
  - Round 1: one blocking finding, applied. The set of books was "not weeded" rather than `active` as the engine reads it. The rerun
    found 1 duplicate with no vector and no removed books, so no number changed.
  - Round 1, not blocking, all applied:
    - only each book's current version is used;
    - unmeasured books are counted and left out;
    - pairs between 0.85 and 0.90 were read before 0.85 is suggested;
    - every topic is counted, not the 25 largest;
    - the bases of the coverage figures;
    - tool versions;
    - the memory figure without an unsupported extrapolation.
  - Round 2, applied: a missing pair in the list; the memory split marked as an estimate.
  - Round 2, not acted on:
    - the spot-check script's docstring still describes only the first sample. The script is untracked and cited by hash, and a
      change would change its hash without changing what it does.
    - A book with neither a `filed` event nor an `added` time would sort first. All five books without a `filed` event fall back to
      `added`, and the case is likely zero.
- **Increment B, by the `reviewer` agent** (model not reported): 2 rounds of 3, outcome "no blocking findings" at round 2.
  - Round 1, blocking: no increment made the `crawl-topic` command read its bound from the crawl plan. On the owner's word, C was
    amended to own it, and to compare against the approved seed. The plan was approved again.
  - Round 1, not blocking, applied:
    - a process race for the last slot;
    - a test that adding an expired topic again takes a slot;
    - more tests: a removed topic matched without case, a control character in the project, a naive time, a planted control
      character printed escaped;
    - fewer false refusals;
    - more addresses refused, with compatibility forms folded first;
    - a store that is not SQLite, or holds a value of the wrong type, refused;
    - the README no longer overclaims.
  - Round 1, kept as built: an add exactly a period old no longer counts. The code, the test and the next-allowed time agree.
  - Round 1, left to C and to the owner's security review after C: the approved seed, and the fact that the patterns cannot stop
    every private word.
  - Round 2, all applied:
    - a host name with a capital is refused;
    - standards, times, metrics such as `recall@k` and lists of words with slashes pass;
    - a Windows drive with a forward slash and a path from a system folder are refused;
    - the test guard moved to the end of the file;
    - a null kind is refused.
  - The patterns of rounds 1 and 2 were written before their tests, so those tests did not fail first.
- **Increment C, by the `reviewer` agent** (model not reported): 2 rounds of 3, outcome "no blocking findings" in both.
  - Round 1, applied:
    - a removal now counts from the next UTC day, as the spec says;
    - a refill test of the plan's bound;
    - a topic row with no add is dropped with a note;
    - the summary names the five keys;
    - the replay of the limit no longer grows with the square of the store;
    - the notes are written only when a refill asks the sources;
    - the dry run's help text, and a dry run that shows no agent topic, with the reason, when the full plan cannot be read;
    - a lower limit drops topics added within the old one: tested and documented.
  - Round 1, rejected: noting expired and removed topics. The spec asks for notes only on entries that fail the checks or go over the
    limit, and a note on each expired topic at every refill would be noise.
  - Rounds 1 and 2, left open: the day's topics are fixed at the start of the UTC day, not at its first refill, so a topic that expires
    during a day keeps its place until the day ends. The plan's own test (added today, not in today's list) needs this reading. The
    spec's sentence is to be corrected in Increment D, which edits the spec; the owner's list holds it.
  - Round 1, left to E: `crawl-topic list` shows the store as written, and can call `live` a topic the crawl leaves out. The README
    says so; the owner's list holds it.
  - Round 2, applied:
    - the key pattern no longer refuses model and product names (`text-embedding-3-large`, `ASIA-PACIFIC`, `sk-learn`);
    - IPv6 addresses that start with `::` are refused;
    - the key folding sets aside Latin accents only, so kana that differ by voicing stay distinct;
    - a row with only renewals is noted;
    - the docstring of `remove`.
  - Round 2, not changed:
    - the owner and mode check on reading the store: the index root is on the owner's APFS drive, where a store made by the command
      is the owner's at mode 600;
    - the notes inside the refill's `try`: they pass through `log.safe`;
    - `Ada::Containers` is refused as an IPv6 address: rare in a topic.
  - The fixes of round 2 were not reviewed again.
- **Increment C, by the `security-reviewer` agent**, on a copy (the tree's hash was the same before and after), with fakes for the
  model and the sources and no request sent.
  - High, fixed: a topic with no letter or digit made every refill fail while it lived, with a log line that named neither. It is
    refused by `check_topic`, which the crawl also runs, and discovery skips such a query before asking. A broad catch of a source's
    error was tried first and dropped, because an existing test holds that any other error of a source ends the refill.
  - Medium, fixed: more forms are refused: keys and tokens, home-network host names, IPv6, a host after `_` or a letter outside ASCII,
    and an ideographic full stop. On the owner's word (the plan was amended and approved again), each model line and each cached query
    passes the same checks.
  - Low, fixed: a store whose `id` columns are not keys is refused, a store others can write is not used, and near-spellings of a
    removed topic are the same topic.
  - Left as known limits:
    - private words in plain prose cannot be caught by patterns; the skill of Increment E is the guard;
    - a host in capitals (`ACME.COM`) passes, so that names like `ASP.NET` do;
    - anything that can write the index root can undo a removal, and the engine's `remove` does not check who runs it. This is on the
      owner's list for a decision.
- **Increment D, by the `reviewer` agent** (model not reported): 2 rounds of 3. Round 1: one blocking finding; round 2: "no blocking
  findings".
  - Applied, round 1:
    - blocking: a record lost after the day's measure, or one that could not be written, made the next refill measure again, so the
      weights could change within a day. A counter of the day in the queue now marks that the measure ran; after it, a missing
      record, or one that cannot be written, gives the starting weights for the rest of the day;
    - the measure was over the cost of increment A (2.2 s, 0.86 GB against 1.4 s, 0.45 GB). Each book is now compared only with the
      books before it, in blocks, and the vectors are read straight into numpy;
    - an error of the measure other than the engine's own (out of memory, a permission error) could end the crawl run; any error now
      gives the starting weights;
    - the record held the window, not the number of a topic's measured books;
    - the note for a record that cannot be read was written on every refill, and the day's note could be lost when the first refill
      failed. One note is now written a day, before the summary line of the first refill that ends well;
    - two spec lines still called the numbers guesses; the README held a cost figure with no provenance;
    - two test assertions could not fail.
  - Applied, round 2: the closeness is computed in 64-bit floats, as increment A's, and the spec names every fallback.
  - Left, not blocking: the two counters of the day show under `other` in `crawl-status`, and the `crawlstate` module text still says
    it alone writes the counters; Increment E edits `crawl-status`. The test of blocked against whole scores compares the function
    with itself at two block sizes; values set by hand are tested separately.
  - The fixes of round 2 were not reviewed again.
- **Increment E, steps 1 and 2, by the `reviewer` agent** (model not reported): 2 rounds of 3, outcome "no blocking findings" in both.
  - Applied, round 1:
    - the status opened the store of agent topics read-write; it now reads it once, read-only, refusing a link or a store others can
      write, as the crawl does, and names such a store while the seed list stands;
    - the status read the record of the decay without the crawl's check; a record the crawl would refuse now shows the starting
      weights with the reason;
    - the helper now passes each text as one argument (`--topic=TEXT`), so a text that starts with a dash is not taken for an option;
    - the period is counted exactly as the command counts it; the helper's module text names `crawl-topic`; blank lines between
      classes.
  - The owner's choice on a security finding of round 1 (2026-12-04, "Hide it"): through the helper, `list` shows a removed topic with
    its status and dates and no text, so that a topic removed because its text leaked something is not read by other projects. The
    engine already refuses it if it is added again. The skill says so.
  - Applied, round 2: a test that the status's rows are those of the engine's `list`, since the status now reads the store itself.
  - Left, not blocking:
    - the project an agent gives is its own claim, and a renewal keeps the project of the add (the design of B);
    - text one project's agent writes is read by others' agents through `list`, framed as untrusted data, as the skill says;
    - with a store the crawl would not use, the status shows no agent topic and no limit, only the reason; the engine's own `list`
      still shows the store;
    - the second argument of `topicdecay._check` is not used.
  - The change made for the owner's choice was not reviewed again.

## Deferred work

- The more-source-kinds candidate of the same roadmap.

## Result

- **Increment A, 2026-12-04, done.**
  - Changes: `docs/specs/crawl-topics.md` gains the measured entry "Measured: novelty by topic on the library, 2026-12-04". No engine
    file changed.
  - Verification:
    - the measure ran twice with the same output apart from its time line;
    - spot checks of 5 pairs over 0.90 and 8 between 0.85 and 0.90 were read by title;
    - `wb run code-work check` reported no problems;
    - `git diff --check` was clean.
  - Found along the way, not fixed: two pairs of active books hold the same work. This went to the owner's list.
  - Next: the owner sets the window, the threshold and the factor of the decay, or chooses the fallback (then D is rewritten and the
    plan approved again). Increment B can start before that, since it does not use those numbers.
  - The owner's choice, 2026-12-04: "accept the decay settings". Those are a threshold of 0.85, a window of a topic's last 10 books,
    and a factor of one minus the share of the window over the threshold, never under the floor. Increment D writes them into the
    spec.
- **Increment B, 2026-12-04, done in the second checkout; not yet on `main`.**
  - Changes, in the worktree `wt-agent-topics` (branch `agent-topics`, from `d8c1597`):
    - `engine/kb/agenttopics.py`, new: the store and its rules;
    - `engine/tests/test_agenttopics.py`, new: 43 tests;
    - `engine/kb/__main__.py`: the `crawl-topic` command with `add`, `renew`, `remove` and `list`;
    - `engine/README.md`: the section "Crawl topics added by agents".
  - Deviation, owner-approved: the command passes the spec's guesses as its bound (5 in 7 days, 30 days). The plan keys are added
    in C, and the amended C wires them.
  - Verification, from `engine/` in the worktree:
    - `python -m unittest tests.test_agenttopics tests.test_crawltopics`: 82 tests OK, with two ResourceWarnings from existing
      `test_crawltopics` code;
    - `crawl-topic --help`, and `crawl-topic list` on the real index, which printed an empty list and made no file;
    - `git diff --check`: clean.
    - The tests were written first and failed on the missing module.
  - The diff against `d8c1597` is kept outside the repository. Its sha256 is
    `0b44d9fa2085652af6ff07f0607a606748de8c70d3d867584af0c237b75bfb82`, and the state after B is git tree
    `9760a5215aa1abd07a8bb55f0f37767c549d2aba`.
  - Not run: nothing on `main`. The crawl is untouched.
- **Increment C, 2026-12-04, done in the second checkout; not yet on `main`.**
  - Changes, in the worktree `wt-agent-topics`, over B's tree:
    - `engine/kb/crawlplan.py`: the `[agents]` keys and `agent_bound`;
    - `engine/kb/discover.py`: `agent_topics_share`, the two parts of the picks, agent topics in `fill` and `check`, and queries with
      no letter or digit skipped;
    - `engine/kb/crawltopics.py`: `day_quota`;
    - `engine/kb/agenttopics.py`: the crawl's strict reading (`for_day`), the command reading the approved plan (`command`), and the
      checks and store rules of the security review;
    - `engine/kb/crawlrefill.py`: the refill reads the store and notes what it leaves out;
    - `engine/kb/crawlqueries.py`: model lines and cached queries pass the topic checks;
    - `engine/kb/crawlapprove.py`: the line on agent topics in the summary;
    - `engine/kb/__main__.py`: `crawl-topic` and `crawl-discover`;
    - `docs/specs/population.md`, `engine/README.md`;
    - tests in `test_crawltopics`, `test_agenttopics`, `test_crawlplan`, `test_discover`, `test_crawlrefill`, `test_crawlapprove` and
      `test_crawlqueries`, including two existing tests that list every default key.
  - Verification, from the root of the worktree: the seven modules of the current verification line, run as `engine.tests.*`:
    571 tests OK, with two ResourceWarnings from existing `test_crawltopics` code. `git diff --check`: clean. The tests were written
    first and failed, except the second form of the discovery test of letterless queries, which was not run before its fix.
  - Not run: the other engine test modules (among them `test_crawlsteps`, `test_crawlrun`, `test_crawlchain` and `test_crawlstatus`),
    which read the plan's defaults or the refill. Nothing on `main`; the crawl is untouched.
  - Then, on the owner's word, twelve modules that read the plan's defaults or the refill, run as `engine.tests.*` from the worktree
    root: `test_crawlcards`, `test_crawlbooks`, `test_crawlfetch`, `test_crawljudge`, `test_crawlguard`, `test_crawlidle`,
    `test_crawllists`, `test_crawlmove`, `test_crawlstate`, `test_crawlstatus`, `test_crawlsteps` and `test_placereview`: 1374 tests OK.
  - The diff against B's tree is kept outside the repository, sha256
    `f60a986189160da06ba4a3c560f79037d053ecd5db608e5f076d31c8279c4db1`, and the state after C is git tree
    `06d607ad6908931e3e3d6b404fd2239c575c53c9`.
- **Increment D, 2026-12-04, done in the second checkout; not yet on `main`.**
  - Changes, in the worktree `wt-agent-topics`, over C's tree:
    - `engine/kb/topicdecay.py`, new: the measure, the weights and the day's record;
    - `engine/kb/crawlrefill.py`: the day's weights go to the quota, with one log note a day;
    - `engine/kb/discover.py`: the quota takes the day's weights; queued rows keep the starting weight (the owner's choice);
    - `engine/kb/crawlplan.py`: the `[decay]` keys; `engine/kb/crawlapprove.py`: the decay line of the summary;
    - `docs/specs/crawl-topics.md`: the owner's numbers, the choice on rows, the UTC day, the record and its fallbacks;
    - `engine/README.md`: the decay;
    - tests in `test_topicdecay` (new), `test_crawlplan`, `test_crawlapprove`, `test_discover` and `test_crawlrefill`.
  - Verification, from the root of the worktree, as `engine.tests.*`: `test_topicdecay`, `test_crawlplan`, `test_crawlapprove`,
    `test_discover`, `test_crawlrefill` and `test_crawltopics`: 487 tests OK. `git diff --check`: clean. The tests were written first
    and failed, except one, that a vector not finite or all zeros is left out, which passed at once on the new reader.
  - Evidence of cost: the measure run read-only on the real library (the store opened without writing, the vectors file read-only, no
    record written) by a script outside the repository, sha256
    `1d44a404d3031a09f3b8551aaf52026de42cfbadefc9e9ee765e9d1f7024ca99`, with Python 3.15.0 and numpy 2.5.4, over the worktree's
    engine at C's commit with D's changes: 1.2 s and 0.30 GB at its peak; 98 topics, 75 with a full window; under 0.8 only Formal
    verification of hardware (0.4) and Thermodynamics and statistical mechanics (0.7), the figures of increment A. So the measure is
    within A's cost.
  - Not run: the other engine test modules, among them `test_agenttopics`, `test_crawlqueries` and the twelve run for C, which read
    the refill. The refill with the real config has not run; the crawl is untouched.
  - The diff against C's tree is kept outside the repository, sha256
    `7b8439f525239532ff12609e2962f3b9734723369026014ec71191fc9e4a00e3`, and the state after D is git tree
    `b72e46cac1b70c0d80620c649157170ae28b7324`.
- **Increment E, steps 1 and 2, 2026-12-04, done in the second checkout; step 3, the copy to `main`, not begun.**
  - Changes, in the worktree `wt-agent-topics`, over D's tree:
    - `engine/kb/crawlstatus.py`: the part `topics` (every topic as one list, with weights, novelty, books, an agent topic's project,
      reason, dates and whether the crawl uses it today, the limit used), and the decay's two counters named in discovery's;
    - `package/kb/helper/kb`: `crawl-topic add`, `renew` and `list`, `remove` refused, `list` with text, status and dates only;
    - `package/kb/module.json`: the argument `crawl-topic`;
    - `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`: rewritten to add a topic through the helper;
    - `engine/README.md`;
    - tests in `test_crawlstatus` and `test_package`, among them one where the helper runs the worktree's real engine against a plan
      approved in a temporary home, and an add is in the next day's list of the crawl.
  - Verification, from the root of the worktree as `engine.tests.*`, with `KB_WORKBENCH_CHECKOUT` naming the workbench checkout (the
    helper's tests skip without it): `test_crawlstatus` and `test_package`: 550 tests OK (534 before E). `git diff --check`: clean.
    The new tests were written first and failed, except the test that the status's rows equal the engine's `list`, which guards a
    copy of that reading and passed at once.
  - Also run, read only, `crawl-status` from the worktree's engine on the real index: 118 seed topics, no agent topic, the limit at 0
    of 5, no record of the decay.
  - Not run: the other engine test modules. The package has not been installed again in the workbench.
  - The diff against D's tree is kept outside the repository, sha256
    `b28fe252157ae79492a0d3b81ae27eced010d74066715d5426adabdaa96b443d`, and the state after E is git tree
    `fcb6adc64d3e215dc646718135892aba15ffadc7`.
- **Increment E, step 3, the copy to `main`, 2026-12-04, on the owner's word.**
  - The owner was told that the copy voids the approval; the stop file was made, and the run that held the lock ended about 20
    seconds later.
  - `main` held no change to the 26 copied files since the worktree's base `d8c1597` (only this plan had changed), and the four diffs
    matched their recorded sha256.
  - The diffs were applied in order and committed through the helper: B `c22a90b`, C `e9cd5ac`, D `28e2f3e`, E `3a317f2`. After E,
    `main` differs from E's reviewed tree in this plan file alone.
  - The tests of B to E, once on `main`, as `engine.tests.*` from the root with `KB_WORKBENCH_CHECKOUT` set: `test_agenttopics`,
    `test_crawltopics`, `test_crawlplan`, `test_crawlapprove`, `test_discover`, `test_crawlrefill`, `test_crawlqueries`,
    `test_topicdecay`, `test_crawlstatus` and `test_package`: 1157 tests OK.
  - The new approval summary was printed for the owner (digest `dbd84082a0dc453b2aeac8a9c4792288`, fingerprint `60a0c595e5a5`). The
    approval, the removal of the stop file and the new install of the package are the owner's.
  - The owner approved the crawl at a terminal with that digest, and `crawl-status` then read the plan as approved under
    `dbd84082a0dc`, with 118 topics and the agents' limit at 0 of 5. On the owner's word the stop file was removed. The new install
    of the package in the workbench is still the owner's.
