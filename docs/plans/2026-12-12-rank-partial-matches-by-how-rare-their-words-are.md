# Rank partial matches by how rare their words are

Status: Completed
Created: 2026-12-12
Candidate: none (too small for a roadmap: one rule of the order of the keyword search, after a failure that a retest by the cribbage session found on 2026-12-12)
Specs: reading

## Goal

When no block holds every word of a query, the results are about what the query is about. Today the blocks that hold the most of the words come first, so common words outvote the subject: `cribbage learn beginners difficult` puts a paper on Go first with no cribbage page in the first five, and `What is known about pegging strategy` returns no block that holds `pegging`, a word of 25 blocks among about 1,000,000.

The new rule, which replaces "the blocks that hold the most words come first" (recorded as agreed in the spec of reading): question words are set aside, and a block weighs what its other words weigh, a rare word far more than a common one.

Measured on the real index on 2026-12-12 with a trial script, read only, engine at commit `761ad0f`, on six queries: the four of criterion 4, which failed, and `cribbage discard crib expected value` and `how do neural networks learn to play card games`, which did not. Setting aside alone did not fix the queries that hold no question word; rarity alone did not fix the question about pegging; both together left a Go paper first for the beginners' query and did not fix the question about the opening lead; rarity squared with the words set aside put cribbage pages at the top of all four and kept the two others sensible; the measure the index gives an OR of the words failed two. The rule was chosen on those six queries, so completion is judged mainly on others, written below before any of them is run.

## Scope

- The order of a partial search: the sum of the squares of the weights of the counted words a block holds.
- A fixed list of question and linking words that have no weight in a partial search.
- What says it: the spec, the skill, the README, the note and the hint of the command.

## Non-goals

- A search in which some block holds every word of the query: its results do not change.
- Plurals and other forms of a word, synonyms, table rows without a bar, and text shared between sites.
- Search by meaning, the search of cards, and `compare`.
- A change to the format of the index or a rebuild.

## Assumptions and constraints

- The weight of a word is the index's own: `idf = ln((N - n + 0.5) / (n + 0.5))`, and `0.000001` where that is zero or less, as for a word that half the blocks hold (the floor of the index's measure and of `spelling.adjustments`), where `N` is the blocks of the index and `n` those that hold the word, or either of its spellings. The floor is applied to `idf`, before it is squared.
- **A change of direction.** The spec of reading records as agreed that in a partial search the blocks that hold the most words come first, and that a heading ranks after every passage that matches. The new order replaces the first and narrows the second, in a partial search, to blocks of the same words. This is the owner's decision (the checkpoint `change-direction`), and approving this plan is asked for as that decision too.
- The words set aside, compared as the index folds them (case and accents), and no others: `a about an and are as at be been by could did does for from had has have how i if in into is its may might must of on or should so than that the their them then there these they this to was we were what when where which why will with would you`. `can`, `do`, `it`, `who` and `not` are left out, each being also a name or a term in the library.
- A set-aside word has no weight, a block that holds only such words is no result, and the excerpt is not cut around it. When every counted word is absent the result is empty. When every word of a query is on the list, all are counted as today.
- What a result says does not change: `match` is `partial` when no block holds every word of the query as written, and `matched` and `missing` name all its distinct words, set aside or not, so `missing` is never empty. The note says how many the first result holds, which under the new order need not be the most any result holds.
- The change is in `engine/kb`, which voids the approval of the crawl. The crawl is running, so the work is built and tested in a worktree and copied to the main checkout in one step, before the review that reads the main checkout; from then until the owner approves the crawl again its runs are refused.
- The skill changes, so the owner approves the package and brings each project that uses it up to it.
- **Builder's choices, for the owner to accept with the approval of the plan:** the new rule of order, which changes what the spec records as agreed; the square of the weight; the list of words; no option to turn either off.

## Completion criteria

1. On a test index made so that a rare word weighs less than two common ones together and its square more than the sum of their squares, the block with the rare word ranks above the block with the two. Among blocks of the same words the order is that of today. A set-aside word, in capitals too, gives a block no weight and no place, and a query of only such words still searches them. A word that half the blocks or more hold weighs the floor, and of two blocks that hold only such words the one with more of them ranks first.
2. A query that some block holds in full returns what it returned before, on the test index and for each such query of the real index below.
3. On the real index, of the queries of the first list, then of the reserve in its order until eight are partial: in each partial one, at least one of the first five results holds its rarest counted word (the counted word that the fewest blocks hold, more than none). Of the first five results of all the partial queries the builder marks each as on the subject of its query or not, from its title and excerpt: more are on the subject after the change than before, and no query that had one before has none after. The Result lists each title with its mark, before and after, for the owner to check.
4. Each of these, which the rule was chosen on and which therefore only show that the change does what the trial did, has among its first five a result of the shelf `cribbage-strategy-and-mathematical-analysis`: `cribbage learn beginners difficult`; `What is known about pegging strategy`; `why is cribbage hard to learn for beginners`; `what is the best opening lead when pegging`.
5. A search of these twenty words, the last of which no block holds, takes less than 10 seconds and gives no note of the time limit, and the Result records its time: `model data system time method results value set function network language problem number state information process control design code zzqxv`.

The first list: `how should the dealer play the first card of pegging`; `mistakes new cribbage players make when counting a hand`; `does keeping a five in the hand pay for the non dealer`; `who invented cribbage and when was it first played`; `what causes vanishing gradients in very deep networks`; `how are opponents modelled in poker playing agents`; `which methods verify hardware state machines formally`; `why do language models invent facts that are false`; `what limits the battery life of wireless sensor nodes`; `how does counterfactual regret scale to very large games`; `ways to schedule independent jobs on parallel machines to minimise the makespan`; `effect of low temperature on the capacity of lithium cells`.

The reserve: `how do compilers allocate registers for tight loops`; `why does a phase locked loop lose lock under noise`; `what makes a proof assistant trust its kernel`; `how are replicas kept consistent when the network splits`.

## Increments

### Increment A — Order a partial search by rarity

**Outcome:** a partial search orders its blocks by the sum of the squared weights of the counted words they hold, summed in one fixed order so that blocks of the same words weigh exactly the same, then by the heading mark, then by the measure as today. The weights are read once for a search, not once for each window. The cap of two per book, the grouping of copies and the filters are as today.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py`, `engine/kb/__main__.py` (the hint of an empty result, which says that none of the words is in the library), `engine/tests/test_search.py`, `engine/tests/test_package.py` (it holds the sentence of the skill on the order), `docs/specs/reading.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. In a worktree, write the tests of criteria 1 and 2 first, then the change. The existing tests that expect the order by number of words are changed to the new rule, and the Result names each.
2. Say it wherever the old rule is said: the sentence of the spec on a partial search and the one on headings; the two sentences of the README; the two of the skill, and the assertion of `test_package.py` with them; the docstring and the comment of `search.py`; the hint of the command; the docstring of the partial tests.
3. On the real index, read only, run every query of criteria 3, 4 and 5 through `search.search` with a limit of 5, with the code of the main checkout and then at once with that of the worktree, so that the crawl changes as little as it can between them. Record under Result what the criteria ask. A query that differs between the two only by a book added in between is run again.
4. Copy the change to the main checkout.
**Verification:** `python3 -m unittest engine.tests.test_search`; `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-rank-partial-matches-by-how-rare-their-words-are#A`.

## Verification for the plan as a whole

That of the one increment. No whole-suite run: of the engine only the keyword search and its command change, and the test files that hold them are run whole.

## Risks and sensitive actions

- A block that holds one rare word of no weight to the question, such as a misspelling or a piece of a contraction, now ranks first.
- A block with one rare word outranks one with several common words that may be the better answer.
- The heading mark now decides only between blocks of the same words, so a heading or a reference entry with a rarer word outranks a passage.
- No new input, permission or network access.

## Review record

- Reviewer agent, one round: blocking findings, all applied: `test_package.py` added; what a result and the note say where a block holds every counted word; the four queries of criterion 4 named. Applied as well: a mark of subject in criterion 3 with a reserve of queries, the shape of the test of criterion 1, the words of criterion 5, the old and new code run together, the excerpt, the hint, every sentence that says the old order, the fixed order of the sum, the list of words and two risks.
- Codex through the review engine (`gpt-5.6-terra`), two rounds: round 1, two findings, that the change of direction was not named and that the floor of a weight had no value, both applied, with no roadmap candidate added; round 2, no findings.
- Increment A, reviewer agent, one round, on the worktree: one blocking finding, that the spec's sentence on headings still said the old rule, applied; applied as well: the command's help, a comment, the skill's sentence on headings and the names and one assertion of the older tests. No security risk found.
- Increment A, codex through the review engine (`gpt-5.6-terra`), round 1: one finding, that the heading mark also decides between two different words that weigh the same. Applied to the wording, which now says blocks that weigh the same, as the order approved here does, with a test; the order was not changed. Round 2 did not run: the engine refused it, the reviewer's reply being larger than it accepts, and no round was spent. Nobody has reviewed the changes made for that finding.

## Deferred work

- None beyond what the owner's list already holds: plurals, table rows without a bar, shared text.

## Result

### Increment A

Built in a worktree at `b101b23` and copied to the main checkout. Four of the six new tests (`RarityOrderTest`) were seen to fail before the change; the other two, the floor and the full match, guard what was not to change. `engine.tests.test_search`, 267 tests, passed on the change as copied; after that a comment of `search.py` changed and one test was added, and the 7 tests of `RarityOrderTest` were run. `engine.tests.test_package`, 242 tests, passed after the last edit.

**Existing tests changed.** No test of the order by number of words failed under the new rule. Two were renamed (`..._the_blocks_holding_some_of_them_are_results_and_are_marked`, `..._the_two_kept_blocks_are_the_two_whose_words_weigh_most`), and the first no longer asserts that the number of words held falls down the list. In `test_package.py` two assertions of the skill's sentences follow the new wording.

**The real index**, read only, old code and then new back to back, limit 5, while the crawl ran:

- All 12 queries of the first list are partial, so the reserve was not needed for criterion 3; it was run as well and all 4 are partial.
- Criterion 2: no query of either list, nor of criterion 4, is a full match, so it rests on the test index.
- Criterion 3: in all 12, one of the five new results holds the rarest counted word (before: 11 of 12; `why do language models invent facts that are false` held no `invent`).
- Criterion 4: all four have a result of the cribbage shelf (before: one of the four).
- Criterion 5: 0.71 s (before 0.47 s), no note of the time limit. The other queries took 0.25 s or less (before up to 2.95 s).

**The builder's marks of subject** (criterion 3), results 1 to 5, `y` on the subject of the query and `n` not; 26 of 60 before and 42 of 60 after, and no query lost its last one. The titles behind each mark are listed under the table.

| Query | Before | After |
|---|---|---|
| dealer, first card of pegging | y n n n y | y y y y y |
| mistakes counting a hand | y y n n n | y y y y y |
| keeping a five, non dealer | n n n n y | y n y y y |
| who invented cribbage | n n y n n | y n n n y |
| vanishing gradients | n y y y n | y y n y y |
| opponents in poker | y y n y y | y y y n y |
| verify hardware state machines | y n n y y | y y y y y |
| models invent facts | n n n n n | n n n n n |
| battery life of sensor nodes | y n n n n | y n n y n |
| counterfactual regret at scale | y y y n y | y y y y y |
| independent jobs, makespan | n y n y n | y y y n n |
| lithium cells, low temperature | y y n y n | n y n y y |

Titles, before then after, in the order of the marks:

- dealer: cribbage: game strategy; Improving Search with Supervised Learning in Trick-taking games; The Hanabi Challenge; Multi-Player Games: Algorithms and Approaches; Cribbage Guide, Help, FAQS. After: Cribbage Guide; Cribbage Card Game: Pegging Your Way to Victory (two); Cribbage Strategy (two).
- mistakes: Cribbage Rules: How to Play and Score; cribbage: game strategy; The Hanabi Challenge; Real-Time Opponent Modelling in Trick-Taking games; A Review of Real-Time Strategy Game AI. After: Cribbage Rules; Development of a Cribbage CPU Player; Pegging Your Way to Victory; Optimal Expected Values for Cribbage Hands; cribbage: game strategy.
- five: Dota 2 with Large Scale Deep Reinforcement Learning; DeepStack; Incomplete SMT Techniques; DeepStack; Cribbage Rules. After: Cribbage Rules; DeepStack; Cribbage Rules; Cribbage Strategy; Multi-Player Games (its example plays a five in cribbage).
- invented: Smart card; Search Techniques in Multi-Player Games; Multi-Player Games (names cribbage); two Elsevier electronics books. After: Multi-Player Games (two); Search Techniques; Industrial engineering; Development of a Cribbage CPU Player.
- gradients: Machine learning and the physical sciences; Deep Residual Learning; Vanishing gradient problem (two); Linking Brain Structure. After: Deep Residual Learning (two); Search; Convolutional neural network; Vanishing gradient problem.
- poker: Robust Strategies and Counter-Strategies; Computer poker: A review; Robust Game Play Against Unknown Opponents; Robust Strategies; Computer poker. After: Bayesian Opponent Exploitation; Robust Strategies; Computer poker (two); Strategy Purification.
- hardware: Formal verification; VeriGen; an untitled page on state transitions; Integrating BDD-Based and SAT-Based; A Survey on Theorem Provers. After: Integrating BDD; Theorem Provers; Model-Checking Detailed Fault-Tolerant Nuclear Power Plant; Formal verification; The Electrical Engineering Handbook.
- invent facts: Chain-of-Thought Prompting; Developments in Speech Synthesis; Measuring the Semantic similarity of cognates; PaLM; a method on theories in psychology. After: How Proper Scoring Rules Shape LLM Forecasting; Language Models are Few-Shot Learners; Trend strength predicts when foundation models; Symbolic artificial intelligence; an untitled page on coded language.
- battery: Systems on Chip for Body Sensor Nodes; Software Defined Radio; DSP for In-Vehicle Systems; an untitled page; Battery Management Systems. After: Body Sensor Nodes; Software Defined Radio; DSP for In-Vehicle Systems; Measurement, Instrumentation and Sensors (power of telemetry); an untitled page.
- regret: Regret Minimization in Games with Incomplete Information; ESCHER; Endgame Solving; Transformer Based Planning; DeepStack. After: RSD-Poker; ESCHER; State-Space Abstractions; Haar-CFR; Discounted regret minimization.
- jobs: Combinatorial optimization; Integer programming; The Electrical Engineering Handbook; Operations Research Transactions; PKind. After: Combinatorial optimization; Integer programming; Operations Research Transactions; Integration of discrete-event dynamics and machining (two).
- lithium: Handbook of Modern Sensors; Batteries in a Portable World (two); Teach Yourself Electricity; Handbook of Modern Sensors. After: Handbook of Modern Sensors; Batteries in a Portable World (two); Teach Yourself Electricity; Handbook of Modern Sensors.
