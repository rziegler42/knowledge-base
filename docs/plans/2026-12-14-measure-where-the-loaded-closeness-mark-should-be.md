# Measure where the loaded closeness mark should be

Status: Completed
Created: 2026-12-14
Candidate: none (the spec already says the mark `loaded_closeness` is a guess to be set from measurements)
Specs: crawl-topics

## Goal

The owner can choose `loaded_closeness` from evidence. An agent topic is loaded when each of its test questions has an available
card at that closeness or more. The mark is 0.70 and was set as a guess. On 2026-12-14 all 12 live agent topics were still
outstanding, with 226 active books between them counted by topic.

When the plan is done there is a table that says, for each mark from 0.50 to 0.80, how often a question counted as answered really
has a card that answers it, how often a question with an answering card among those judged is not counted, and how many topics would load by the closeness rule. (A
topic can also load because its novelty has fallen to the floor; that rule does not use the mark and is not counted.) The spec
holds the result, and the owner has said which mark to use, or that no mark works.

## Scope

- A read-only script outside `engine/kb` that scores every test question of the outstanding agent topics against the available
  cards, writes a worksheet for the owner to judge, and reports the table from the judgements.
- Two ways of scoring, side by side: the one the crawl uses (the fields `neutral_problem` and `neutral_provides`), and the same with
  `neutral_approach` added. The card of the Brier score page, read on 2026-12-14, holds how the score is calculated in
  `neutral_approach`, which the crawl does not compare.
- The owner's judgements and the spec's record of the result.

## Non-goals

- Changing which fields the crawl compares, or anything else in `engine/kb`.
- Setting the mark in the owner's crawl plan or approving the crawl plan: these are the owner's acts.
- Judging whether a book answers a question beyond what its card says.
- The closeness of a book to its topic (`topic_keep_closeness`, `topic_floor_closeness`).

## Assumptions and constraints

- No file under `engine/kb` changes, so the crawl's approval stays valid and the crawl runs on while this is done.
- The script opens the library, the catalog, the card vectors and the store of agent topics for reading only. It sends the test
  questions, and nothing else, to the embedding model on `ned`, as the crawl's refill does (entry `card-embed`, sent as queries).
- The worksheet holds text from cards, which is untrusted and is about another project's topics. It is written to a folder the
  caller names outside the repository, and nothing tracked points to it. The script refuses a folder inside the repository, and
  makes the folder mode 700 and its files mode 600. The spec records counts and scores only.
- The sample is small and from one project: 12 topics of 5 questions, all added by one agent. The result says so.
- A judgement is made from a card's title, summary and three neutral fields, not from the book.
- Only the cards shown are judged. An answering card ranked lower is never seen, so at low marks the share of questions rightly
  counted is understated, which pushes the recommended mark up. A question whose only answering cards are ranked lower is not known
  to be answered, so the count of missed questions is among the cards shown only and is a least figure. The table, the spec and the
  recommendation say both.

## Completion criteria

1. For every test question the script's best closeness over the two fields equals what `topicloaded.best_closeness` over
   `topicloaded.available` gives in the same run.
2. The owner has judged the sample, and the table is reported for both ways of scoring.
3. The spec records the table's figures with a provenance line, and the owner's choice of mark or their statement that none works.

## Increments

### Increment A — The sample and the report

**Outcome:** `engine/tools/loaded_sample.py` writes the worksheet and, given the owner's judgements, prints the table.
**Dependencies:** none.
**Affected areas:** `engine/tools/loaded_sample.py` (new, in a new folder), `engine/tests/test_loadedsample.py` (new),
`engine/README.md` (how to run it).
**Design.**
- The script is run as a file, so it puts `engine` on the import path itself before it imports `kb`.
- `loaded_sample.py sample --out <new folder>`: takes the outstanding agent topics and their questions as the crawl's refill does
  (`agenttopics.for_refill`, without upgrading the store, with the approved crawl plan's bound, seed topics and weight), and passes
  the stored questions through `crawlqueries.checked_questions`. A topic with no question left is named and left out.
- It embeds the questions once, as queries, by the entry `card-embed`, and refuses a reply from another model than the card
  vectors'. For each available book it takes the vectors of the three neutral fields, by the same tests of availability as
  `topicloaded.available`, and scores each question against each book both ways.
- In the same run, with the same question vectors, it compares each two-field best with `topicloaded.best_closeness` over
  `topicloaded.available`. A difference refuses the run, writes nothing, and says to run again (the card vectors may have been
  rebuilt between the two reads).
- It picks 30 of the questions by rank: it orders all of them by the two-field best score and takes them at even steps through
  that list (every second one of 60). Each question has the same chance of being picked, so a range of scores that holds many
  questions gets as many picks in proportion, and the picks run from the lowest to the highest. The report's counts are of this
  sample. For each picked question the worksheet shows the three nearest cards by the two fields and the three
  nearest by the three fields, each card once (at most six). The cards are shown in an order that does not follow their scores, with
  no score, each with its title, summary, `neutral_problem`, `neutral_approach` and `neutral_provides` in full.
- The folder gets `worksheet.txt` (plain text, not Markdown, so that nothing in a card is rendered or fetched; every text from a
  card or a topic is made plain), `answers.txt` (one line per picked question, to be filled in) and `scores.json` (each
  outstanding topic with its questions' best scores both ways, and for each picked question the book behind each card number with
  its two scores). A folder that exists, or one inside the repository, is refused.
- A line of `answers.txt` is the question's label, then the numbers of the cards that answer it, a number followed by `p` for a card
  that answers it in part, or `none`. An example is `Q07: 1 3p`.
- `loaded_sample.py report <folder>`: reads `answers.txt` and `scores.json`, calls no model, and prints for each way of scoring and
  each mark from 0.50 to 0.80 in steps of 0.02: the judged questions counted answered, split into those with an answering card at
  the mark or more (by that way's score), those with only a part answer there, and those with neither; the judged questions that
  have a shown card that answers in full but are not counted (whichever way found the card), printed under a heading that says it
  covers the shown cards only; and the number of outstanding topics whose
  questions would all be counted, which leaves out loading by novelty. An unfilled or malformed line is refused by name.
**Steps:**
1. Write the tests first, on a temporary library with a fake embedding function, and see them fail: the two-field best equals
   `topicloaded.best_closeness` over `topicloaded.available`, and a difference refuses; a reply from another model is refused; a
   book that is not active, is at an old version, has no card or has a stale vector is not offered; the three-field way picks up a
   card that only its `neutral_approach` brings near; a question that fails the checks is not sent; the pick of questions and the
   order of cards are the same on two runs; the worksheet holds no score; a folder that exists or is inside the repository is
   refused; the modes of the folder and files; the report's figures on a worked example; a malformed line; and no file of the
   library, catalog, vectors or store changes.
2. Write the script.
3. Add to `engine/README.md` the two commands, what they read, what they send and where they write.
4. Run the verification; commit.
**Verification:** from the repository, `engine/.venv/bin/python -B -m unittest engine.tests.test_loadedsample`, then
`wb run code-work check`. No existing module changes, so no other test is named.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-14-measure-where-the-loaded-closeness-mark-should-be#A`.

### Increment B — The judgements and the record

**Outcome:** the owner has judged the sample, chosen a mark or none, and the spec says what was found.
**Dependencies:** Increment A.
**Affected areas:** `docs/specs/crawl-topics.md` (the bullet on `loaded_closeness` only; the table of plan keys states the engine's
default, which does not change).
**Steps:**
1. Run `sample` on the real library, with a folder under `~/.local/share/knowledge-base/` that does not exist yet. It checks
   completion criterion 1 itself.
2. Tell the owner where the worksheet is. The owner fills `answers.txt`; their lines are used as written.
3. Run `report` and show the owner the table.
4. Recommend, for the two-field scoring that the crawl uses, the lowest mark that has at least eight judged questions counted
   answered, of which at least four in five have a card that answers them in full, and at which every higher mark with at least
   eight does so too. If there is no such mark, recommend no change, say whether the reason is the share or too few questions, and
   say what the three-field figures show. Say how many topics would load by the closeness rule at the recommended mark, that loading
   by novelty is not in that figure, and that a topic
   loads by that rule only when all its questions do, so the share of topics rightly loaded can be much lower than the share of questions. The
   owner decides.
5. Add the figures and the decision to the spec with a provenance line. If the owner chose another mark, tell them to set
   `loaded_closeness` under `[agents]` in their crawl plan and to run `crawl-approve`.
6. Run `wb run code-work check`; commit.
**Verification:** `wb run code-work check`, read. The spec's figures are compared with the report's output.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-14-measure-where-the-loaded-closeness-mark-should-be#B`.

## Verification for the plan as a whole

Increment A's tests stand unless the script changes afterwards, and then only they are rerun. No wider run is named.

## Risks and sensitive actions

- **A lower mark ends a topic's first place in the fetch order.** Loaded topics are fetched and searched with the seed topics.
  Lowering the mark can load several topics at the next run. The table shows how many before the owner chooses.
- **The result may be that no mark works.** The scores of cards that answer and cards that do not may overlap. The remedy would then
  be another measure, which needs its own plan and a change to the engine.
- **Card text is untrusted** and is written to a plain text file. Nothing reads it but the owner.
- No new input reaches a path or a command. What goes to `ned` is the stored test questions, checked as the crawl checks them.

## Review record

Asked for by the owner on 2026-12-14.

- The `reviewer` agent, one pass, two blocking findings and nine others. All were applied: the recommendation rule needs a minimum
  count and must hold at higher marks; the spec's table of defaults is not edited; both ways of scoring are judged to the same
  depth; the topics, the checks of the questions, the same-run comparison, the files, the folder's place and modes and the plain
  text worksheet are stated; the test command is corrected.
- The review engine, three rounds of three, converged with no meaningful finding in round 3 (`gpt-5.6-terra`, then
  `gpt-6.1-sol`).
  - R1-F1 rejected: the picks are at even steps through the rank order, not the score range, so each question has the same chance.
    The wording says so now.
  - R1-F2 applied: the topic count is named as the closeness rule only.
  - R2-F1 applied: the count of missed questions is among the cards shown only.

## Deferred work

- Comparing `neutral_approach` in the crawl, if the three-field figures are better. It changes the engine and the spec, so it needs
  its own plan and a new crawl approval.
- A second measurement with topics from another project, when there are some.

## Result

### Increment A (2026-12-14)

- Added `engine/tools/loaded_sample.py`, `engine/tests/test_loadedsample.py` and a bullet in `engine/README.md`.
- Verification run: `engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_loadedsample`, 15 tests, OK;
  `wb run code-work check`, no problems. The tests were seen to fail first (the module was missing). No other test was run.
- Review: the `reviewer` agent, no blocking findings. Applied: the README's report command is written in full; a database error on
  the vectors read and a wrong-shaped `scores.json` are refusals; the tolerance of the same-run comparison (2e-6) has its comment.
  Left as they are: the bullet's place in the README, and the test of unchanged files, which covers the temporary index while the
  library and the topic store are opened read-only and are not on disk in the test.
- Correction after the commit `69b586f`: the first run on the real library failed before any question was sent, because `sample`
  opened the library through the wrong module. No test ran that path. A test of the `sample` command was added, seen to fail, and
  passes with the fix (16 tests, OK). This is a second commit for increment A.

### Increment B, step 1 (2026-12-14)

- `sample` ran on the real library and its same-run comparison held: 30 of 60 questions of 12 topics picked. One further
  outstanding topic has no test question yet and was left out. Waiting for the owner's answers.

### Increment B, steps 2 to 4 (2026-12-14)

- Departure from the plan: the judgements are not the owner's own reading. On the owner's choice another language model, standing
  in for the research agent, judged the sample and its lines were put in `answers.txt`. Its name and version are not recorded.
- `report` ran. Of the 30 judged questions, 14 have a shown card that answers in full. Two fields: at 0.60, 16 counted, 13 full
  (81%); at 0.64, 8 counted, 6 full (75%); at 0.70, 4 counted, 4 full, 10 answered questions missed. Three fields: at 0.64, 10
  counted, 8 full (80%). No topic has all its questions counted at any mark from 0.58 up by the two fields.
- By the plan's rule no mark qualifies for the two fields, because 0.64 is under four in five, by one question. The same rule on
  the three fields' figures gives 0.64. That is no clear gain: near 80% the two fields count more of the answered questions, while
  at 0.70 the three count 7, all rightly, against 4. Recommendation: no change.

### Increment B, steps 5 and 6 (2026-12-14)

- The owner accepted the other model's judgements and keeps 0.70. No crawl plan changes. The spec holds the table and the decision.
- Review: the `reviewer` agent, one blocking finding (the sentence on `neutral_approach` left out that at 0.70 the three fields
  count more, all rightly) and four others. All were applied.
- Verification run: `wb run code-work check`; the spec's figures against the report's output.
