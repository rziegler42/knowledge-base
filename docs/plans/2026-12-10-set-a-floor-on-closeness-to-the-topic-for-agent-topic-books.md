# Set a floor on closeness to the topic for the books of agent topics

Status: Completed
Created: 2026-12-10
Candidate: none (a correction that follows from a finding: the topic sample of 2026-12-10 found kept books of agent topics that are off topic)
Specs: crawl-topics, population
Decision: 2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic (Proposed)

## Goal

A book that an agent topic brought in is weeded when its closeness to its own topic, or to one of the topic's test questions, is under a floor, even when a shelf of the schema or a shelf the system made would keep it. The floor is a new plan key, `topic_floor_closeness` under `[judge]`, empty by default, and the owner sets it to 0.45.

When the plan is done, with the key empty the judge behaves as it does today and reads and calls nothing more; with the key set, an agent-topic book under the floor is weeded with a reason that names the closeness and the floor, and every other book is judged as before, except that a shelf-kept agent-topic book needs one more embedding call a run for each topic, and is deferred like any book whose embedding fails when that call fails.

## Scope

- The key `topic_floor_closeness` in `[judge]` of the crawl plan: a number from 0 to 1, or empty (off). It is part of the approved plan, so setting it needs the owner's approval of the plan like every other value.
- The judge (`crawljudge.judge_book`) measures the closeness of an agent-topic book to its topic for every book the shelf test would keep, and weeds the book when the closeness is under the floor. The measure is the one `topic_keep_closeness` uses (`topickeep.Keeper.closeness`: the nearest cosine of the book's title and first 1,500 characters to the topic's text and its test questions). The floor covers a book kept by a shelf of the schema, a book kept by a shelf the system made, and a book the topic test would keep.
- The plan summary the owner approves (`crawlapprove`) says whether the floor is on and at what number.
- The spec and the README say what the rule does.

## Non-goals

- Books already kept. The nine kept books under 0.45 in the sample of 2026-12-10 are not moved or weeded by this plan; whether and how to clear them is the owner's question (deferred below).
- Seed topics. A seed row is judged as before; the floor reads only a row of an agent topic.
- `loaded_closeness`, `topic_keep_closeness` and the shelf threshold keep their values and meaning.
- Setting the value in the owner's approved plan, approving the crawl plan and merging to `main`: these are the owner's acts, below.

## Assumptions and constraints

- The owner's instruction of 2026-12-10 is the floor 0.45, on the evidence of the sample (`topic-sample` over 200 of 228 books of 12 topics): under 0.45 the sample held 9 kept books, all off topic, and 9 rejected; from 0.45 to 0.50 it held 6 kept books, most off topic, and one worth keeping.
- `topic_keep_closeness` is 0.5 in the approved crawl plan today, so the keeper exists in every run; the floor must also work with that key empty, which is why the loader takes both numbers.
- The accepted decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` lets a book of an agent topic pass by a shelf alone. A floor changes that, so the plan rests on the new decision `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic`, which supersedes that sentence for agent-topic rows. **No increment begins until that decision is `Accepted`** (the checkpoint `accept-decision`, which the owner's level `ask` governs).
- The failure policy is chosen: with the floor set, a failed embedding of the topic's texts for a shelf-kept agent-topic book defers the book like any failed embedding of the judge (the entry is asked, and the book is charged a try only when it answers). A book is never kept unmeasured, and a shelf verdict is never kept in place of the floor.
- The embedding that measures the closeness is the one the judge already makes for the shelf test (`trace["vector"]`); the topic's own embeddings are made once per run, as now. No new model entry.
- Engine changes are made in a worktree and not on `main`. `main` moves only by fast-forward on the owner's word, with the crawl stopped first. A change to the engine voids the approval of the crawl, so the owner approves the crawl plan again after the merge.

## Completion criteria

1. With `topic_floor_closeness` empty, the judge's outcomes and its calls are those of before the change: the existing tests of the judge, the step, the loader, `rejudge-rejected` and `topic-sample` pass unchanged, except the one list of expected plan keys in `test_crawlplan.py`, which gains the new key. A named test shows it: with the key empty and a keeper present, the number of embedding calls and the outcomes for a shelf-kept book are those of before.
2. With the key set, a book of an agent topic whose closeness is under the floor is weeded with a reason that names its closeness and the floor, whatever shelf would have kept it. Tests cover a book kept by a shelf of the schema, one kept by a made shelf and one the topic test keeps, each under the floor and at it (a closeness equal to the floor is kept), a seed-topic book, a book with no topic, and a book that was on `holding` and is weeded.
3. The plan reads the key as a number from 0 to 1 or empty, and refuses -0.1, 1.1, a word, `nan` and `inf`, as the test of the neighbouring key does.
4. The summary the owner approves states whether the floor is on and at what number, and the sentence of the keys names the new key.
5. The spec and the READMEs describe the rule, and the document check of the project (`wb run code-work check`) passes.

## Increments

### Increment A — The floor in the judge and the plan

**Outcome:** the key `topic_floor_closeness` exists, is checked, is shown in the summary, and the judge weeds an agent-topic book under the floor.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlplan.py` (the table entry of the key, kind `threshold`, range 0 to 1, and `_EMPTY_OK`), `engine/kb/topickeep.py` (`load` and `Keeper`), `engine/kb/crawljudge.py` (`judge_book`), `engine/kb/crawlsteps.py` (the one call of `topickeep.load` in the judge step), `engine/kb/crawlapprove.py` (the summary line and the sentence of the keys), `engine/kb/agenttopics.py` (`_shown_reason`: the reason `crawl-topic books` shows an agent; today any reason holding a fraction is shown as "no shelf of the library was close enough to keep it", which would be false for a book a shelf kept and the floor weeded, so a reason that begins `closeness to its topic` is shown as the fixed, score-free sentence "the book was not close enough to its topic to keep it"), and the tests `test_agenttopics.py` (the shown reason), and `test_crawlplan.py` (the key, and the list of expected keys), `test_topickeep.py`, `test_crawljudge.py`, `test_crawlsteps.py` (the class `TheTopicTestInTheStep`) and `test_crawlapprove.py`. **Not changed, and checked by their tests:** `engine/kb/crawlrejudge.py` and `engine/kb/topicsample.py`, which call `topickeep.load` as `(index_root, cut, now)` and keep doing so.
**Design of the loader.** `load(index_root, cut, now, floor=None)` takes the floor as an optional keyword, so the two callers above are unchanged. `Keeper(cut, topics, floor=None, keeps=True)` still requires a number for `cut` (the existing tests that refuse `None` pass unchanged). The judge step builds the keeper when either the keep number or the floor is set; with only the floor set, `load` builds it with `keeps=False` and `cut` equal to the floor (a valid number, never compared when `keeps` is false), and `judge_book` keeps a book by its topic only when `keeper.keeps` is true and `nearness >= keeper.cut`. **The floor never keeps a book; it only weeds one.** With both numbers empty, `load` returns `(None, None)` and nothing is read or called, as today.
**Steps:**
1. In a worktree, write the tests first: the shown reason of a floor-weeded book in `crawl-topic books` (the fixed sentence, no number, and a seed-style reason with a fraction still shown as before); the key's range and empty value in the plan (the refused values of criterion 3, and the expected-keys list); the loader with the floor set and the keep number empty, with both set and with both empty; the step test with the floor set and the keep number empty (a keeper is given, with `keeps` false), with both empty (no keeper and no store read) and with an unreadable store; the judge tests of criterion 2 with a fake embedding, including one in which the topic embedding fails for a shelf-kept book (the outcome is `model_failed` with `charge=False`, and nothing is written), and a test that with the key empty the embedding calls are those of before; and the summary line. See them fail.
2. Add the key to the plan table and to `_EMPTY_OK`, with its comment in the words of the other judge keys.
3. Change `topickeep.load` and `Keeper` as designed above.
4. In `judge_book`, when a keeper exists, the topic is an agent topic and the vector is in the trace, keep today's condition for a book the shelf test rejects (it is measured for the keep-by-topic test when the keep rule is on), and measure a book the shelf test keeps only when the keeper's floor is set; with the floor empty the calls and outcomes for a shelf-kept book are exactly those of before. When the floor is set and the closeness is under it, weed the book through the same `weed` as a shelf rejection, with the reason `closeness to its topic <n> is under the floor <f>` (numbers only), and return `rejected`; a book that was on `holding` goes back to `default` as `weed` does today. A book at or over the floor goes on as before. The keep-by-topic branch is guarded by `keeper.keeps`. The measure is inside the existing `try`, so a failed embedding is the model failure the judge already handles; with the key set, the topic's texts are embedded once a run for a shelf-kept book as well as for a book no shelf keeps, which is one extra embedding call per topic per run, and that is intended.
5. Show the floor in the plan summary: off, or on at the number, with a sentence of what it does, and add the key to the sentence of the keys.
6. Run the verification; commit.
**Accepted limits, written in the spec in Increment B:** (a) when the store of agent topics cannot be read, the judge step logs its fixed sentence and passes no keeper, so for that run the floor is off and books under it are kept; (b) `rejudge-rejected` moves weeded books to `holding` by its own `--closeness` and does not apply the floor, and a book weeded by the floor has a reason that command does not list, so the floor's weeded books are not offered to it.
**Verification:** run from `engine` with the pinned environment (`engine/.venv/bin/python -m unittest` over these modules): `test_crawlplan`, `test_topickeep`, `test_crawljudge`, `test_crawlsteps`, `test_crawlapprove`, `test_agenttopics`, then `test_crawlrejudge`, `test_crawlrejudged`, `test_topicsample` and `test_crawltopics`, which read the same loader or judge. A wider run is not named: the change reads one new key and adds a branch inside `judge_book`, and the callers of `judge_book` and of `topickeep.load` are the judge step, `rejudge-rejected` and `topic-sample`, whose tests are in the list.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-set-a-floor-on-closeness-to-the-topic-for-agent-topic-books#A`.

### Increment B — The spec, the README and the plan example

**Outcome:** the documents say what the floor does.
**Dependencies:** Increment A.
**Affected areas:** `docs/specs/crawl-topics.md` ("Books kept by their topic, and the shelves made for them"), `docs/specs/population.md` (the plan example near `topic_keep_closeness` and the judgement paragraph), `engine/README.md` ("The plan" bullet of the same section) and `README.md` (the bullet "Books kept by their topic").
**Steps:**
1. Add to the spec a bullet marked `[agreed]` for the floor, citing the owner's instruction of 2026-12-10 and the sample's numbers as evidence with a provenance line (the command, the date, the library figure) and no path to anything untracked.
2. Add the key and its comment to the plan example of `population.md`.
3. Describe the key and the reason it writes in the engine README and in the top README.
3a. State the two accepted limits of Increment A in the spec bullet: an unreadable store of agent topics turns the floor off for that run, and `rejudge-rejected` does not apply the floor. In the `crawl-topic books` contract of `docs/specs/crawl-topics.md` (the bullet that names the reasons an agent sees), add that a book weeded by the floor is shown with the fixed sentence "the book was not close enough to its topic to keep it", with no score.
4. Run `wb run code-work check` and read it.
**Verification:** `wb run code-work check`, read; no engine test is needed because no code changes. The numbers in the bullet are those of the sample and are cited, not worked out again.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-10-set-a-floor-on-closeness-to-the-topic-for-agent-topic-books#B`.

## Verification for the plan as a whole

Increment A's tests stand unless Increment B changes code, which it does not. After both are committed, run the plan, topic-keep, judge, step, approve, rejudge, topic-sample and topics tests once together to show that the pieces agree. No full suite is named: the risk is a judge outcome that changes with the key empty, which the existing tests of the judge cover.

## Risks and sensitive actions

- **Books lost.** A floor weeds a book that is on another topic's ground but useful for its own reasons (a video-game music dataset under a game-difficulty topic scored 0.51 in the sample, over the floor; a book at 0.44 would be lost). The owner chose 0.45 on the sample, where every kept book under it was off topic.
- **The engine changes, so the crawl's approval is void.** The owner stops the crawl with the stop file first, the engine moves to `main` by fast-forward on the owner's word, and the owner approves the crawl plan again at a terminal (`crawl-approve`), with the key set to 0.45 in it. Until then the crawl refuses to run.
- **No new input.** The floor reads the topic text and test questions that the keep rule already reads, and the judge's own vector. No new file, path, command or network call.

## Review record

- **Reviewers:** the `reviewer` agent (one exchange of 6), then codex through the review engine (4 rounds; models `gpt-5.6-terra` for rounds 1 and 2 and `gpt-6.1-sol` for rounds 3 and 4). The engine's bound was 3 rounds; the owner's level for `extend` is `ask`, and it was extended once to 4 (digest `51c02f58b1c52687adf171a8c7e379b1`), after round 3's only finding was applied.
- **Outcome:** converged in round 4 with no meaningful finding. Implementation is conditional on the new decision being `Accepted`.
- **Applied, from the agent:** the two other callers of `topickeep.load` (`crawlrejudge`, `topicsample`) are kept unchanged by an optional `floor` keyword; `Keeper` keeps requiring a number for `cut`, with a `keeps` flag, so the existing tests that refuse `None` pass; the list of expected plan keys in `test_crawlplan.py` gains the key, and criterion 1 says so; `test_crawlsteps.py` (`TheTopicTestInTheStep`), `test_topicsample.py` and `test_agenttopics.py` are in the verification; `_EMPTY_OK` and the sentence of the keys are named; an unreadable store of agent topics, the cost and failure behaviour with the key set, the reason that `rejudge-rejected` does not list, and the bypass through `rejudge-rejected --closeness` are stated; the criteria name their test shapes and refused values.
- **Applied, from codex:** a new proposed decision supersedes the sentence of the 2026-12-06 decision that lets a shelf alone pass an agent-topic book; the failure policy is chosen (a failed topic embedding defers the book, never keeps it unmeasured); the keeper's `cut` equals the floor when only the floor is set, guarded by `keeps`; the reason `crawl-topic books` shows an agent for a floor-weeded book is a fixed sentence with no score, and `agenttopics.py` and its test join the plan; a shelf-kept book is measured only when the floor is set.
- **Rejected:** none.
- **Increment reviews:** see the Result section: the `reviewer` agent and codex converged for Increment A (2 rounds of 3) and Increment B (3 rounds of 3).
- **Left for the owner:** the owner accepted the new decision and approved the plan; what is left is setting the key to 0.45 and approving the crawl plan again, and removing the stop file.

## Deferred work

- Whether to clear the nine books already kept under 0.45 (and the six between 0.45 and 0.50 that the sample lists as mostly off topic), and how: a one-off command like `rejudge-rejected`, run by the owner at a terminal, would list them first. Not part of this plan; the owner decides.
- Whether a topic-specific fix is better than a single floor for the weak books above 0.50 (a teacher-student perceptron paper, a game-music dataset).

## Result

### Increment A — The floor in the judge and the plan (committed with the trailer `Plan: …#A`)

**Done.** Built in the worktree `topic-floor`, then copied to the main checkout with the crawl stopped (the stop file `crawl.stop` was made by the owner's word, and `crawl-status` showed no run and no lock before the copy). Changed: `engine/kb/crawlplan.py` (the key `topic_floor_closeness`, kind `threshold`, 0 to 1, in `_EMPTY_OK`), `engine/kb/topickeep.py` (`load(..., floor=None)`, `Keeper(cut, topics, floor=None, keeps=True)`; with only the floor set `cut` equals the floor and `keeps` is false), `engine/kb/crawljudge.py` (a book a shelf keeps is measured only when the floor is set; a book under the floor is weeded with `closeness to its topic <n> is under the floor <f>`; the keep-by-topic branch is guarded by `keeps`), `engine/kb/crawlsteps.py` (the judge step passes the floor), `engine/kb/crawlapprove.py` (the summary line and the sentence of the keys), `engine/kb/agenttopics.py` (`NOT_NEAR_TOPIC`, the fixed sentence shown for a floor-weeded book), and the tests of the six modules. `crawlrejudge.py` and `topicsample.py` are unchanged.

**Verification as run** (Python from `engine/.venv`, `python -m unittest engine.tests.<module>`; first in the worktree, then again in the main checkout after the copy, ten modules together): `test_topickeep` 16, `test_crawlplan` 75, `test_crawljudge` 146, `test_crawlsteps` 133, `test_crawlapprove` 89, `test_agenttopics` 136, `test_crawlrejudge` 26, `test_crawlrejudged` 21, `test_topicsample` 22, `test_crawltopics` 46: 710 tests, OK. The new tests were written first and failed for the missing floor before the code. Not run: the whole suite, and a real judge run (the crawl stays stopped until the owner approves the crawl plan again). The `ResourceWarning` lines in the output of `test_crawlapprove` and `test_agenttopics` come from older test code that opens files without closing them; not touched.

**Review.** The `reviewer` agent (one exchange): no blocking finding; one not blocking, an untested branch (a book no shelf keeps, under the cut-off, with the floor set above it is weeded with the shelf's reason), for which a test was added; it also read that the floor cannot keep a book the old code weeded, and that with the floor empty the calls and outcomes are those of before. Codex (review engine, kind increment, key `increment-c6246e6bbe7f5617`, 2 of 3 rounds): round 1 read the main checkout before the files were copied, so its one finding (the feature is missing) was about the wrong tree and was rejected with that reason; round 2, on the copied files, found nothing meaningful and converged.

### Increment B — The spec, the README and the plan example (committed with the trailer `Plan: …#B`)

**Done.** `docs/specs/crawl-topics.md` (a bullet marked `[agreed]` for the floor with the sample's figures and a provenance line, a `[builder]` bullet with the two accepted limits, and the exception in the `crawl-topic books` contract for the reason shown to an agent), `docs/specs/population.md` (the key in the plan example and a sentence in the judgement bullet), `engine/README.md` (the plan bullet) and `README.md` (the bullet on books kept by their topic, with the reason the floor writes).

**Verification as run:** `wb run code-work check` (114 plans, no problems), read after each edit. No engine test was needed because no code changed; Increment A's 710 tests were run in the main checkout after the copy and stand, since Increment B changed no code.

**Review.** `reviewer` agent (one exchange): no blocking finding; one not blocking, applied: the floor reason applies to a book a shelf keeps or the keep rule would keep, not to a book nothing keeps (a book that nothing keeps is weeded with the shelf's reason, and unmeasured when the keep rule is off), so the three documents say so. Codex (review engine, kind increment, key `increment-448e191f2a2c5cb2`, 3 of 3 rounds): round 1 asked for the reason in the top README, applied; round 2 asked the top README to name both paths the floor covers, a shelf and the keep rule, applied; round 3 found nothing meaningful and converged.

### Whole plan

Both increments are committed and every completion criterion holds with the evidence above (criterion 1: the existing tests of the judge, step, loader, rejudge and topic-sample pass unchanged except the one list of plan keys, and a named test shows the empty floor makes the calls of before; 2 and 3: the judge and plan tests; 4: the summary test; 5: the documents and the plan check). **Not done, and left to the owner:** setting `topic_floor_closeness = 0.45` in the crawl plan and approving the crawl plan again (the engine changed, so the crawl's approval is void), and removing the stop file. No real judge run has been made with the floor set.
