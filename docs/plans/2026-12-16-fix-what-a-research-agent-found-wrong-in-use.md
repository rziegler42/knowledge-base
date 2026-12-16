# Fix what a research agent found wrong in use

Status: Completed
Created: 2026-12-16
Candidate: none (corrections that follow from the findings of a research agent that used the library on a real project; no roadmap direction changes)
Specs: library.md, card.md, theme-walk.md, reading.md

## Goal

A research agent on another of the owner's projects kept a log of how the library's tools performed from 2026-12-14 to 2026-12-16. It
reported five faults. When the plan is done:

1. An agent whose problem search misses because the answer is a named method from another field reaches it, by also searching for the
   names that fields use.
2. The citation of a passage an agent reads gives a web address for an arXiv paper, and for a book loaded from the earlier catalog with
   a recorded address.
3. The card an agent reads starts with the card's content, and says how many items were put to the support check when it was made and
   how many that check found supported.
4. A problem search marks results that are probably weak, if a mark can be found that separates them from useful ones.
5. A theme walk puts fewer leads first that only share a word with the question, if a better order can be shown on the walks that failed.

## Scope

- The `pose-a-problem` skill of the package.
- The citation line of a read and of a read-start.
- What `card-show --agent` prints.
- A measurement, and if it passes its rule a change, for each of weak problem-search results and the order of walk leads.

## Non-goals

- No new model call inside the engine, and no new model.
- No book, card, theme or link is made again or removed.
- No change to the crawl.
- No change to the stored citations of cards and themes, which search results and walk leads show (see Deferred work).
- A card sentence whose quote does not support it is a fault of how cards are checked when they are made. It has a todo item of its
  own and is not fixed here.
- Whether the library makes the agent's program better is not measured here.

## Assumptions and constraints

- Findings from reading the code and the library on 2026-12-16, at `4eb675a`:
  - Of the current cards, 251 cite `no source address recorded`. 201 of those books hold a web address in the `origin.url` of their
    version's source record, which neither citation function reads. The other 50 have none. 836 cards cite an arXiv paper by its
    identifier alone, with no web address.
  - `card-show --agent` prints the `made` object (up to 30 records of model calls, with token counts) before the `text` that holds the
    content.
  - The closeness that puts a walk lead in the follow-through lane is the closeness of the weakest link on its route. How close the lead
    is to the question plays no part in it. That this is why shared-word leads come first is a hypothesis; increment E tests it.
- Increments B to E may change `engine/kb/`, which voids the crawl's approval. They are built in a worktree and copied to the main
  checkout together, so that the owner approves the crawl once.
- A project that uses the library sees a changed skill or helper only after the owner installs the package in it again.
- The logged questions were written in general terms to be sent to the embedding model on `ned`, in the clear. The measurements send
  those questions there again and nothing else.
- Thresholds are measured on few queries from one project. A passing rule shows the change helps on those, and no more.

## Completion criteria

1. The skill tells an agent to search for field names, and a recorded trial on the logged miss shows whether that reaches the book.
2. A read of a book with `origin.url` cites that address and a read of an arXiv paper cites a web address, with tests, and no stored
   citation changes.
3. `card-show --agent` prints the content before anything about how the card was made, prints no call records, and gives the counts of
   the support check, with tests.
4. For weak results and for walk order, the measurement and its outcome against the rule stated in the increment are recorded, and the
   change is built if and only if the rule was met.

## Increments

### Increment A — Search for the names a field would use

**Outcome:** the `pose-a-problem` skill has a step that follows the problem search with word searches for names of methods from other fields.
**Dependencies:** none.
**Affected areas:** `package/kb/harness/neutral/skills/pose-a-problem/SKILL.md`, the version in `package/kb/module.json`, `engine/tests/test_package.py` where it pins either.
**Steps:**
1. Add a step after the reply is read: for each sub-problem, name up to three methods or terms that some field would use for it, preferring fields other than the problem's own, and run one `wb run kb search` for each in plain words, at most six searches in all.
2. Hold what these find to the same rules as the books of the problem search (card, passage, citation), and say in the answer which name found which book.
3. Reconcile the skill's existing rules with it: "call it once" and "do not search again with the same idea in other words" still hold for the problem search itself.
4. Trial it once: give a fresh agent the new skill and the logged sub-problem that missed ("telling whether a change to a system helps when the system fails its task almost every time"), without the name of the answer, and record the names it tried and whether it reached the survival-analysis chapter.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_package`, and the trial of step 4 recorded under Result.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-fix-what-a-research-agent-found-wrong-in-use#A`.

### Increment B — Cite the address the library has

**Outcome:** the citation of a read names the recorded web address of a book loaded from the earlier catalog, and a web address for an arXiv paper with no recorded PDF address.
**Dependencies:** none.
**Affected areas:** `read._citation` in `engine/kb/read.py`, `engine/tests/test_read.py`, `docs/specs/reading.md`.

A read builds its citation from the version record each time, so this needs no rebuild. `catalog.citation_of` is not touched: a card search
refuses a stored citation that differs from what that function gives, so changing it would stop card search and problem search until
the catalog was rebuilt.

**Steps:**
1. Write failing tests: a version with only `origin.url` cites that address; an `origin.url` with a user name or a token before the host, and one that is not a web address, are not shown; a query and a fragment are cut; a version with `address_final` or `address_asked` is unchanged; an arXiv citation carries `https://arxiv.org/abs/<id>` whenever `address_pdf` gives no address that is shown (absent, empty, not a string, not a web address, or with a user name), and one whose `address_pdf` is shown is unchanged; a version with no address still says so; an `origin` that is not an object is treated as absent.
2. Make them pass. `origin.url` goes through `read._address`, which is what refuses a user name and a non-web value and scrubs the library's folders; `read.cut_address` alone does neither.
3. Say in `docs/specs/reading.md` which fields the citation of a read takes its address from, in order, and that a card's citation can hold less.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_read`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-fix-what-a-research-agent-found-wrong-in-use#B`.

### Increment C — Show an agent the card first

**Outcome:** what an agent gets from `wb run kb card` begins with the card's content and holds no call records.
**Dependencies:** none.
**Affected areas:** the `card-show` branch of `engine/kb/__main__.py`, `engine/kb/card.py`, `engine/tests/test_card.py`, `engine/tests/test_cardmake.py` (which holds the existing tests of `card-show`), the helper in `package/kb/helper/kb` only if it depends on the dropped key, `docs/specs/card.md`.
**Steps:**
1. Write failing tests for `--agent`: `text` comes before the other facts except the identifiers, `made` is absent, and `support_check` gives how many items were put to the check when the card was made and how many it found supported (or says the card was not checked). The counts include items the check then dropped, and the card spec says so.
2. Make them pass. Without `--agent` the command prints what it prints today.
3. Check that the helper passes the new shape through, and update the card spec.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_card engine.tests.test_cardmake engine.tests.test_package`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-fix-what-a-research-agent-found-wrong-in-use#C`.

### Increment D — Mark weak problem-search results, if a mark holds up

**Outcome:** either a problem-search result carries `weak: true` under a measured score, or the measurement that says no score separates them is on record.
**Dependencies:** none.
**Affected areas:** `engine/kb/problem.py`, `engine/tests/test_problem.py`, the `pose-a-problem` skill, `docs/specs/card.md` (where the reply is specified).
**Steps:**
1. Run the ten sub-problems listed below, read only, five books each, and record with the result the commit, the number of cards searched and the embedding model. The unit measured is a pair of a sub-problem and a book, with the score that sub-problem's own list gives the book; a book returned by two sub-problems is two pairs. They are the agent's own wording of 2026-12-16:
   1. Detecting early from a few partial observations that an opponent is preparing to attack soon and in what strength, in time to switch from investing in growth to defending
   2. Dividing a limited income between investment that pays off later and protection that is useful now, when an attack may arrive at an unknown time
   3. Holding a position against a stronger attacking force by choosing narrow ground, fixed defences and where the defenders stand
   4. Valuing one part of an opposing system by how much the capacity of the whole system falls if that part is removed, to choose what to strike
   5. Drawing a stronger opponent into a bad position by feigning weakness or flight, and deciding when a fleeing opponent should not be pursued
   6. Telling whether a change to a system helps when the system fails its task almost every time, so that success or failure alone carries very little information
   7. Choosing a set of test opponents or test tasks of graded difficulty so that results stay informative as the system improves
   8. An improvement that was selected and measured against one fixed opponent or benchmark may not carry over to other opponents that adapt
   9. Finding the few common causes behind a large number of failed runs from their logs, when only a small number of cases can be read closely
   10. Tuning several numeric thresholds of a decision rule when each trial is noisy and expensive
2. Label each pair useful or not from the sub-problem, the title and the matched text, from a sheet that shows no score and no rank and is in shuffled order. Fix the labels before the scores are joined to them, and show the owner both.
3. The rule: build the mark only if there are at least ten pairs of each label and some threshold marks at least half of the not-useful pairs while marking no more than one in ten of the useful ones. Of the thresholds that pass, take the lowest.
4. If the rule is met, with a failing test first: an entry of a sub-problem's list carries `weak: true` when its score there is under the threshold, and an entry of the merged list when its best score is. A marked result is still returned, in the same place. Tell the agent in the skill what the mark means.
5. Record the table and the outcome in the Result, and in the card spec if the mark was built.
**Verification:** the measurement recorded under Result; if code changed, `engine/.venv/bin/python -B -m unittest engine.tests.test_problem engine.tests.test_package`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-fix-what-a-research-agent-found-wrong-in-use#D`.

### Increment E — Order walk leads by closeness to the question, if that is better

**Outcome:** either the follow-through lane of a theme walk prefers leads that are close to the question, or the measurement that says this does not help is on record.
**Dependencies:** none.
**Affected areas:** `engine/kb/walk.py`, `engine/kb/themevectors.py` (which makes the question vectors and does not return them today), `engine/tests/test_walk.py`, the tests of `themevectors`, the `walk-from-themes` skill, `docs/specs/theme-walk.md`.

The order compared is: the existing first key stays (themes not among the ordinary search's results first, as the spec requires), then
the lead's question closeness, larger first, then the weakest link, larger first, then the ref. It applies to the sort of the
follow-through lane, before the caps per book and per start and before the limit, so which leads of that lane are shown can change.
Lane membership, the caps and the exploration lane do not change.

A lead's question closeness is the largest cosine between any of the walk's questions, as embedded for the theme search, and any of
the lead theme's vectors that the theme search would score (a stale or unreadable vector takes no part): the score the theme search
gives that theme, taken over the questions before its page limit and its cap per book, rounded to 12 places as that score is. A lead
with no usable vector sorts after those with one and shows `null`. The tests cover two fields, two questions, a tie and a lead with no
usable vector.

**Steps:**
1. Measure read only, without changing `engine/kb/`, on the four walks below, each with one question, at medium and the default limit. Record with the result the commit, the number of themes searched and when each weave was built. For each walk, list what the follow-through lane shows today and what it would show with the new order. The first two are the agent's own wording of 2026-12-14; the log gives only a description of the two same-problem walks that failed on 2026-12-16, so the last two are written here from that description:
   1. same-mechanism: Work out which of many earlier contributors deserve credit or blame when only the final outcome is known
   2. same-mechanism: Share a limited supply among competing requests of different urgency so that large requests are not forever postponed
   3. same-problem: How to measure progress on a task that is failed almost every time
   4. same-problem: How to survive an early attack while building up capacity for later
2. Label each lead useful or not from one shuffled list per walk that does not say which order it came from. Fix the labels first, then show the owner both orders with them.
3. The rule: build it only if the first five shown leads hold more useful ones in the new order, summed over the four walks, and no walk loses more than one.
4. If the rule is met, with a failing test first: compute the closeness from the question vectors the walk already has, with no further model call, order as above, and show the number on each follow-through lead as `question_closeness`.
5. Record both orders and the outcome in the Result, and in the spec if it was built.
**Verification:** the measurement recorded under Result; if code changed, `engine/.venv/bin/python -B -m unittest engine.tests.test_walk engine.tests.test_themevectors engine.tests.test_package`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-fix-what-a-research-agent-found-wrong-in-use#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. `test_package` is rerun once after the last
increment that touches the package, since A, C, D and E can each change it. No wider run is planned.

## Risks and sensitive actions

- Engine changes void the crawl's approval. The owner approves the crawl again once, after the engine increments are on main.
- Increment B shows addresses that were not shown before. They are text from a source record, so they go through `read._address`: web
  addresses only, none with a user name, and no query or fragment, with tests. A token in the path of an address is not cut today and
  would not be here.
- Increments D and E may end with no code change. That is an intended outcome.

## Review record

- Reviewer agent, round 1 of the plan as first drafted (2026-12-16): five blocking findings and five not blocking. All applied:
  B was narrowed to the citation of a read (the first draft would have stopped card search until a rebuild, and named a cut that does
  not refuse a user name), E gained `themevectors.py` and an exact order, D's unit, blinding and rule were defined, C gained the tests
  of `card-show` and exact wording of its counts, and the stored citations of cards and themes were recorded as deferred. None rejected.

- Codex (gpt-5.6-terra), 2 of 3 rounds, converged on 2026-12-16. Round 1: three major findings, all applied (the arXiv address when a
  recorded PDF address is not shown, the exact questions of both measurements, the definition of a lead's question closeness). Round 2:
  no findings. None rejected.

## Deferred work

- A card sentence marked stated whose quote does not support it: a change to how cards are checked, with its own todo item.
- The same addresses in the stored citations of cards and themes, which search results and walk leads show. That needs a new catalog
  format and a rebuild of the catalog and the theme vectors, with search unavailable or guarded in between.
- The 50 books with no recorded address at all.

## Result

### Increment A

Built: step 4b of `pose-a-problem` and one sentence of its step 7; package version 0.1.1; one test in `test_package`.

Verification: `engine/.venv/bin/python -B -m unittest engine.tests.test_package`, 243 tests, OK, 148 skipped.

Trial, once, on 2026-12-16 with a fresh agent given the new skill and the logged sub-problem, and no other text of the plan or the log
(3,280 cards searched). The problem search returned entropy, Landauer's principle twice, a paper on scoring rules and information
theory, the same miss as logged. The names it tried were `accelerated life testing` (kept one reference page on reliability
engineering), `near miss` (nothing) and `importance splitting` (nothing). **It did not reach the survival-analysis chapter.** The step
produced a relevant lead from a neighbouring field, but goal 1 is not shown: the gain still depends on the agent guessing the name.

Review: reviewer agent, one round. Applied: the trial recorded here, and a sentence in 4b that a word search's excerpt is the book's
own text. None rejected.

### Increment B

Built: `read._citation` cites `origin.url` for a book loaded from the earlier catalog and `https://arxiv.org/abs/<id>` for a paper with
no PDF address that can be shown; two tests; a bullet in `reading.md`. No stored citation changed, so nothing is rebuilt.

Verification: `-m unittest engine.tests.test_read`, 72 tests, OK. The two new tests failed before the change.

Review: reviewer agent, one round, no blocking finding. Deferred to the owner's todo list: `read._address` can show userinfo for some
malformed addresses (older than this plan, and it applies to every address field), and the README and a docstring that list how a
card's citation differs from a read's.

### Increment C

Built: `card-show --agent` prints `text` right after the identifiers, leaves out `made` and adds `support_check`; two tests; the card spec.

Verification: `-m unittest engine.tests.test_card engine.tests.test_cardmake engine.tests.test_package`, 570 tests, OK, 148 skipped.
The two new tests failed before the change.

Review: reviewer agent, one round, no blocking finding. Deferred to the owner's todo list: the engine README's bullet on `card-show`.
Noted and left as is: the helper cuts a reply from the end at 65,536 characters, so for a card whose text passed that limit it is now
`support_check`, `partial` and `scan_status` that would be lost.

### Increment D

Measured, and nothing built: the rule was not met.

Ten sub-problems, the first five books of the card search for each, 50 pairs, each labelled useful or not by the builder from a list that
did not show the scores. Run read only on 2026-12-16 at commit `06e2d1f`, model `qwen3-embedding:4b`, 3,280 cards searched, none stale and
none without a vector. Scores, to two decimals:

- Useful (14): 0.45, 0.47, 0.55, 0.56, 0.57, 0.57, 0.58, 0.58, 0.59, 0.60, 0.60, 0.64, 0.65, 0.68.
- Not useful (36): 0.39, 0.39, 0.42, 0.46, 0.46, 0.47, 0.47, 0.48, 0.48, 0.48, 0.49, 0.49, 0.49, 0.49, 0.50, 0.50, 0.51, 0.51, 0.51, 0.51,
  0.51, 0.52, 0.53, 0.53, 0.53, 0.55, 0.55, 0.55, 0.56, 0.57, 0.61, 0.61, 0.62, 0.62, 0.65, 0.65.

The rule asked for a mark that catches at least half of the results that are not useful (18 of 36) and at most one of the useful ones. A
mark that catches at most one useful result catches 5 of the 36; one just under 0.53 catches about two thirds and already takes two useful
results. The two groups overlap across most of their range, so the score does not tell an agent that a result is weak. One labeller, 50
pairs.

### Increment E

Measured, the rule was met, and the order was built: the follow-through lane is ordered by the lead's closeness to the question first and
shows it as `question_closeness`; tests; the theme walk spec and the walk-from-themes skill.

Measurement: read only on 2026-12-16 at commit `06e2d1f`, model `qwen3-embedding:4b`, 34,105 themes, level `medium`, default limit; the
weave of same mechanism built 2026-12-16 11:44 UTC and that of same problem 2026-12-14 00:19 UTC. The new order was made by replacing the
lane's sort key in a copy of `select` in memory, with the same key as was then built. The leads of both orders were labelled useful or
not by the builder from one shuffled list per walk that did not say which order a lead came from. First five follow-through leads, `+`
useful:

1. Same mechanism, credit or blame for earlier contributors when only the outcome is known. Useful: 1, then 1.
   - Before: - Centrality measures; - Navigation and structure of random graphs; - Network transitivity and clustering; - Emerging trends
     in network engineering; + Meta-Actor-Critic algorithm for time allocation.
   - After: + Meta-Actor-Critic algorithm for time allocation; - Author Citation Network; - Software development best practices;
     - Expectation States Theory; - Version Control Systems.
2. Same mechanism, share a limited supply so that large requests are not forever postponed. Useful: 1, then 3.
   - Before: + Network Protocols; - Information Asymmetry and Signaling; - Comparison of GNU Radio and OSSIE Frameworks;
     - Software-Defined Networking and Cloud Computing; - Daemonic Flow Control.
   - After: - Memory access and request management; + Linear Allocation for Queueing Systems; + Network Protocols; + Scaled MaxWeight
     policies for supply units; - Memory Allocation Schemes.
3. Same problem, measure progress on a task that is failed almost every time. Useful: 0, then 1.
   - Before: - Performance comparison of different learning algorithms; - Comparison of Genetic Programming and Reinforcement Learning for
     Behavior Trees; - Probabilistic and Bayesian Machine Learning; - Evaluation of Robot Policies in Simulation and Real World;
     - Procedural generation for platformer difficulty.
   - After: - Performance of general-purpose decision-making methods; - Mathematical Rigor and Narrow Focus; - Evaluation of Robot Policies
     in Simulation and Real World; - Attack Feasibility Aggregation; + Curriculum Learning Strategy.
4. Same problem, survive an early attack while building up capacity for later. Useful: 0, then 1.
   - Before: - Testing for Performance Evaluation; - Secure Design Principles; - Messenger Game; - Combat Systems; - Zero-day Attack
     Detection.
   - After: - Contingency Games; + Spatial Reasoning and Terrain Analysis; - Military Science and Warfare; - Safety Analysis; - Pass-alive
     Defense Vulnerability.

Sum 2 before and 6 after, no walk lost one. The owner had not read the two orders when the change was built. Fit together and alike take
the new order and were not measured.

Verification: `-m unittest engine.tests.test_walk engine.tests.test_themevectors engine.tests.test_package`, 602 tests, OK, 148 skipped;
`engine.tests.test_package` again after the last wording changes to the skill, 242 tests, OK, 148 skipped. The new tests failed before the
change. Three existing tests compare a walk that embeds its questions with a walk through a stand-in search, which has no question
vectors; they now turn the new order off on the embedding side.

Review: reviewer agent, one round. Applied: this record; the skill said the order of the ordinary-search leads backwards and gave the
number a range it does not have; the spec stated the old order first; the spec now names the kinds measured. None rejected.
