# Say when the library seems to lack what was asked

Status: Completed
Created: 2026-12-21
Candidate: useful-sources#say-what-is-missing
Specs: testing.md, card.md, knowledge-base.md

## Goal

When a problem search finds only books that share a word or a loose likeness with what was asked, its reply says that the library seems to
lack the subject, and the agent says so plainly and names how to ask for it, instead of offering the weak matches as an answer.

The signal is the closeness score that `problem-search` already gives. The trial of 2026-11-10 (plan
`2026-11-10-trial-of-cross-field-search`, Result) saw the best problem-search score of its two controls, which no book should answer, at
0.397 and 0.428, below the best of every problem that had an expected book (from 0.51), and said that two controls cannot support a
threshold. The library has grown much since (4,665 books filed by the crawl on 2026-12-21, by `crawl-status`). This plan measures again,
with more cases and harder ones, before anything is built, and the owner chooses the threshold from what the measurement shows.

## Scope

- A second run of the existing problem trial (`kb trial-problems`) on today's library, with the first trial's twelve problems, new
  problems that have an answer, and new controls, and the scores written into `testing.md` with their provenance.
- A decision record of the threshold, which the owner chooses from the scores, or of the finding that no threshold separates them.
- If a threshold is chosen: a field in the reply of `problem-search` that marks a likely gap.
- The skill `pose-a-problem`: what to say when the field is set, and how to ask for the subject.

## Non-goals

- No gap signal for the keyword search (`kb search`) or the theme walk. Their scores are not closeness on one scale. Left as deferred work.
- No hiding of the weak results. The books are still listed, marked as weak, so the agent can read one that matters.
- No request made without the agent: the skill points to `suggest-topics` and `ask-for-a-paper`, and the agent decides.
- No change to the bounds on topics or requests, and no change to how books are ranked.

## Assumptions and constraints

- **The library must hold still during the trial.** `trial-problems` refuses to run when a card has no current vector or a stale one, and
  refuses its result when the catalog, the text index or the vectors change during the run. The crawl files books and makes vectors in
  its idle window, so the agent places the crawl's stop file (`crawl.stop` in the index root, the engine README's way to pause the
  crawl) before the trial, and removes it after. The owner's approval of this plan is the word for that pause. Requests and topics wait
  and are not lost.
- **What is sent out.** As in the first trial, the problem texts and the sub-problems go once each to the embedding model on the owner's
  server `ned`, over plain HTTP on the owner's network, and nowhere else. If a card has no current vector when the crawl is paused,
  `card-vectors` sends those cards' texts to the same model, as the crawl itself does. `wb run ask-ollama check` is run first.
- **Written blind, as `testing.md` requires.** The keyword queries and sub-problems of every new problem and control are written by a
  subagent that has no tools and is given only the problem's text, as the first trial did, and never by the agent that has seen the
  library. The agent writes the problem texts and chooses the expected books.
- **The cases.** The corpus holds:
  - the twelve problems of the first trial, copied unchanged from its corpus (sha256 `f9bdc6268b6b65bdf0c174236f6370c7314d1051a1bd65a63ac9a3f36e91af67`,
    found unchanged on 2026-12-21), two of them controls;
  - at least six new problems with an answer in the library, written in their own field's words without naming the method that answers
    them, at least two of them answered from a distant field;
  - at least ten new controls: at least five far from the library's fields and at least five next to them (a subject a field the library
    holds would neighbour, which the library lacks).
- **The cases are vetted, then frozen, then measured.** Before the measured run, each control is vetted: a keyword search, and one problem
  search of its blind sub-problems, are run and their first five books read; a control that a book answers is moved to the problems with
  an answer, with that book expected, or dropped. A title that matches no book or more than one is given in the full form the catalog
  stores, or dropped from the expected list. Then the corpus is frozen: its content hash is recorded in this plan's result before the
  measured run. Nothing in the corpus is changed after the measured report is read; a case later found to be wrong is recorded as a
  limitation of the run, and a new trial, if one is wanted, is a separate run under a new hash.
- **The measure.** The decision rests on P, the problem search, as built; M is reported beside it. For each case the measure is the best
  score of P. The scores are read by the owner, who chooses the threshold or decides that none is good enough. The agent reports the
  smallest gap between the controls and the problems with an answer, and each case on the wrong side of any threshold the owner names,
  and does not choose the number.
- **The threshold belongs to one embedding set-up.** A score is a closeness under one model, query prefix and document prefix. The engine
  keeps the threshold with those three and gives no gap signal under any other, saying the threshold is not measured for it.
- **A likely gap is a guess.** A subject the library holds under other words can score low, and a weak book can score high. The reply and
  the skill call it a likely gap, never a fact, and say what was searched.
- **A search that covered little says nothing.** When more than a fifth of the cards were not searched (the rule of `pose-a-problem` step
  4), the reply gives no gap signal either way.
- **The engine code changes in Increment C, so the crawl stops being approved from the moment C is on main, until the owner approves it
  again.** C is built and reviewed in a worktree and copied over when it is ready. The owner is told before the copy.

## Completion criteria

1. `testing.md` records the best problem-search scores of every case of the second trial on today's library, with provenance, and the
   smallest gap between the controls and the problems with an answer.
2. A decision record holds the owner's choice: a threshold for the measured set-up, or that none is set.
3. If a threshold is set: the reply of `problem-search` holds, for each sub-problem, its best score, and for the whole search whether it is
   a likely gap; under another set-up, or when the search covered little, the field says why it gives no signal.
4. If a threshold is set: `pose-a-problem` tells the agent, when the search is a likely gap and the word searches of step 4b found nothing
   that fits either, to say plainly that the library seems to lack the subject, to list the weak books as weak, and to name
   `suggest-topics` or `ask-for-a-paper` as the way to ask for it.
5. If no threshold is set: the plan stops after Increment B with the finding recorded.

## Increments

### Increment A — Measure the scores of what the library holds and lacks

**Outcome:** the best problem-search score of every case is known on today's library and recorded.
**Dependencies:** none.
**Affected areas:** `docs/specs/testing.md` (an evidence note under "Evaluation"); this plan's result. The corpus and the report are
outside the repository, beside the first trial's.
**Steps:**
1. Run `wb run ask-ollama check`.
2. Write the new problems and controls, and their expected and home books, outside the repository. Give each new text to a subagent with
   no tools to write one to three keyword queries and two to four sub-problems. Copy the first trial's twelve problems unchanged.
3. Vet each control as the Assumptions say, with a keyword search and one problem search of its sub-problems, and move or drop a control
   that a book answers.
4. Place the crawl's stop file and wait until the crawl's run lock is free. Run `card-index` and `card-vectors` if a card is not indexed or
   has no current vector, then `trial-problems <corpus> <report> --check`, which must report no stale vector and none missing, and every
   title resolved; correct a title it refuses.
5. Freeze the corpus: write its content hash into this plan's result.
6. Run `trial-problems <corpus> <report>`. Remove the stop file once the run has ended, whatever its outcome.
7. List the best P and M score of every case, and the smallest gap between the controls and the problems with an answer. Read the first
   five books of each control; one that a book answers is recorded as a limitation, and the corpus is not changed.
8. Write the evidence into `testing.md`: what was run, the engine commit, the embedding set-up, the content hashes of the corpus and the
   report, the scores, and the cases moved or dropped while vetting and the limitations found after. Draw no conclusion about a threshold
   there.
**Verification:** the best scores are read a second time from the report by a search of it for each case's id; the stop file is confirmed
gone and `crawl-status` shows the crawl running; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-say-when-the-library-seems-to-lack-what-was-asked#A`.

### Increment B — The owner chooses the threshold

**Outcome:** a decision record holds the threshold the owner chose, or that none is set.
**Dependencies:** A.
**Affected areas:** a new record in `docs/decisions/` and its row in `docs/decisions/README.md`.
**Steps:**
1. Show the owner the table of scores in full, with the smallest gap and the cases nearest to it.
2. Write the decision record as `Proposed`, with the owner's choice: the threshold and the set-up it is for, or that none is set and why.
3. Take it through the checkpoint of `accept-decision` at the level that `wb settings` prints.
**Verification:** `wb run code-work check` passes, and the record is `Accepted` before Increment C begins.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-say-when-the-library-seems-to-lack-what-was-asked#B`.

### Increment C — Mark a likely gap in the reply of the problem search

**Outcome:** the reply of `problem-search` says, for each sub-problem, its best score, and for the whole search whether it is a likely gap.
**Dependencies:** B, with a threshold set.
**Affected areas:** `engine/kb/problem.py`, `engine/tests/test_problem.py`, `engine/README.md`, `docs/specs/card.md` (the statement on
`problem-search`).
**Steps:**
1. Write the failing tests: a search whose every sub-problem's best score is under the threshold is a likely gap; one sub-problem at or
   over it is not; a sub-problem with no books counts as under; under another model, dimension, document prefix or query prefix the field
   says the threshold is not measured and marks nothing; a search that covered little marks nothing and says so; a set-up entry of the
   wrong shape is refused when the module loads; the constant holds the threshold and the set-up that the decision record states.
2. Keep the threshold in code, in one constant of `problem.py`, `GAP_THRESHOLDS`: a tuple of entries, each `{"model", "dimension",
   "document_prefix_sha256", "query_prefix_sha256", "threshold", "decision"}`, where the first three are compared with what the vectors
   file records (`vectors._META_KEYS`), the fourth is the SHA-256 of the query prefix of the config's `card-embed` entry (or of the empty
   text when it has none), and `decision` names the record. A change to the threshold is a change to this constant, reviewed as code, with
   a new decision record; there is no file or setting that changes it.
3. Add `best_score` to each entry of `sub_problems`, and `gap` to the reply: `{"likely": true|false|null, "threshold": <n>|null,
   "why_none": <fixed text>|null}`, with `likely` null when no entry matches the set-up or the search covered little.
4. Describe the field in the engine's README and in `card.md`, with the number and the decision record it comes from, and have the
   decision record name the constant as where the number is applied.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_problem`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-say-when-the-library-seems-to-lack-what-was-asked#C`.

### Increment D — Tell the agent what to say and how to ask

**Outcome:** an agent that gets a likely gap, and finds nothing in its word searches either, says so plainly and names how to ask.
**Dependencies:** C.
**Affected areas:** `package/kb/harness/neutral/skills/pose-a-problem/SKILL.md`, `package/kb/module.json` (version 0.1.7),
`engine/tests/test_package.py`, `README.md`.
**Steps:**
1. Write the failing skill tests: step 4 names the field `gap` and its three values; step 7 says to state that the library seems to lack
   the subject only when `likely` is true and the word searches of step 4b found nothing that fits, to list the weak books as weak, and to
   name `suggest-topics` and `ask-for-a-paper`; a `null` is read as no signal, with its reason.
2. Add to step 4 how to read `gap`, and to step 7 what to say for a likely gap, beside what it says now when nothing fits.
3. Raise the package version and say in `README.md` what the skill now does.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set, so the helper's
tests run and are not skipped.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-say-when-the-library-seems-to-lack-what-was-asked#D`.

## Verification for the plan as a whole

Each increment's recorded verification stands. `test_problem` and `test_package` are run once more on main only if a file they cover
changed while it was copied over. After the owner has approved the crawl again, `crawl-status` is read once to confirm that it runs.

## Risks and sensitive actions

- **The threshold may be wrong for the subjects that matter.** The cases are few and the library keeps growing, which changes the scores.
  A wrong threshold either hides a gap or calls a held subject missing. The reply and the skill call it likely, the books stay listed,
  and the owner chooses the number having seen the cases nearest to it.
- **The trial pauses the crawl** for the time of the run, by the stop file, which the agent removes afterwards. If the session ends during
  the run, the stop file stays and the crawl stays paused until it is removed; the owner is told where it is before it is placed.
- **The trial sends the corpus's text to the owner's model server, in the clear on the owner's network.** It holds general problems and
  no private text.
- **The crawl stops between the copy of Increment C to main and the owner's approval.** Requests already made wait and are not lost.

## Review record

Reviewed on 2026-12-21, before approval, on the owner's word.

- **Reviewer agent** (read-only, this harness), one exchange of 6: three blocking findings and nine not blocking, all applied:
  - the trial refuses while the crawl changes the library: the crawl is paused by its stop file, with the vectors brought up to date and
    a `--check` run first, and the send that may make is stated;
  - the controls were not written blind, as `testing.md` requires: queries and sub-problems now come from a subagent with no tools;
  - the cases would tend to show a separation: new problems with an answer stated without the method's name, some from distant fields,
    and controls next to the library's fields as well as far; the owner chooses the threshold, in a decision record (new Increment B);
  - the command is `trial-problems`; the reply is specified in `card.md`, not `reading.md`; the threshold is keyed on the whole embedding
    set-up; a search that covered little gives no signal; duplicate titles and the first corpus's hash are handled; the rule rests on P;
    a gap is reported only when the word searches of step 4b also found nothing.
- **Codex** through the review engine, 3 rounds of 3, converged:
  - Round 1 (`gpt-5.6-terra`): applied, that cases could change after the measured report was read: vetting comes first, the corpus is
    frozen by its hash, and a later fault is a limitation. Rejected, that the server's host name is a personal detail: the project's
    helper text and specs already name it, and it holds no address or credential.
  - Round 2 (`gpt-5.6-terra`): applied, that the engine had no machine-readable source for the threshold: one named constant in
    `problem.py`, matched on the recorded set-up, with tests.
  - Round 3 (`gpt-6.1-sol`): no findings.

Left for the owner: approval.

## Deferred work

- A gap signal for the keyword search and the theme walk.
- Running the measurement again when the library has grown much or the embedding set-up changes, and how to know when that is.
- Using a likely gap to suggest the words of a topic.

## Result

### Increment A — measure (done)

- **Corpus frozen before the measured run** (2026-12-21, its hash written here before the run began at 13:59:57Z): outside the
  repository, mode 600, 36,395 bytes, **sha256 `75099243889d1dd4dc62c83eb61e06cc18d776ae2ea8848e9275ab0ce7d0fd0c`**.
  33 cases: the first trial's 12 (p01 to p12), 8 new positives (n01 to n08; n02 and n07 answered from a distant field), and 13
  new cases written as controls, of which 2 were moved to positives in vetting, leaving 11 new controls (c01 to c06 far from the library's
  fields, c08 to c11 and c14 next to them) and 13 controls in all with p11 and p12.
- **Blind writing:** each new case's keyword queries and sub-problems came from one subagent given only the problem text and steps 1
  and 2 of `pose-a-problem`, told to use no tool and answer once; each used no tool, and no answer was discarded or asked for twice.
- **Vetting of controls** (one keyword search per query and one problem search each): c07 (registers) moved to a positive, since a
  keyword search finds *Basics of Compiler Design*; c12 (merging offline edits) moved to a positive, since the library holds
  *Conflict-free replicated data type*; c13 (reclaiming memory) dropped, since the library holds a garbage-collector paper with no
  title in the catalog, which the trial cannot name; c14 (tempo) written in its place and vetted. c08 (crash recovery) kept as a
  control, a borderline one: its nearest books are on consensus between replicas (Paxos, TiKV), not on recovery after a crash.
- **Deviation from step 2:** the first trial's 12 cases are copied unchanged except one home title of p09, "Mechanism design -
  Wikipedia", removed because it now matches two books in the catalog and the trial refuses an ambiguous title; home titles do
  not enter the best scores. n08's expected title "Monte Carlo tree search" was ambiguous in the same way and was replaced, before
  the freeze, by the two other Monte Carlo tree search books the library holds.
- **Before the run:** `wb run ask-ollama check` answered; `crawl.stop` placed 13:48:31Z, the crawl stopped and its lock free;
  `card-vectors` made 8 vectors; `trial-problems --check` passed with 3,872 cards searched, 0 stale, 0 without a vector.
- **The run** (13:59:57Z, exit 0): report outside the repository, sha256 `fc46dbc2c20c5e320b5c57d291889410a0703464e06cbca6b633dea4afd05e36`,
  147 sentences sent to the embedding server; its corpus hash matches the frozen one. `crawl.stop` removed at 14:00:34Z.
- **Scores:** in `testing.md`, under Evaluation, in full. The highest control is above the lowest case with an answer, in P by 0.167 and in
  M by 0.253 (from unrounded scores); without p11 and p12 by 0.045 in P and 0.132 in M. No threshold separates them on this corpus.
- **Review:** reviewer agent, round 1 of 3, no blocking findings. Applied: F1 (the gaps are stated as computed from unrounded scores;
  0.704181 less 0.537502 is 0.1667), F2 (the query and document prefix hashes added to the evidence; the model server version is not
  recorded), F3 (the p09 change named in the evidence), F4 (the corpus file name removed from this record), F5 (the freeze time stated
  against the run start). F6 (p11 and p12 not vetted) needs no change: it is recorded above as a limitation for the owner in B.
- **Limitations, the corpus unchanged:** p11 and p12, the first trial's controls, are answered by books the library holds (newsvendor
  model; sequential probability ratio test). Step 3 vetted only the new controls, where it named every control; this was missed and
  is recorded here rather than corrected after the run. c03, c08 and c14 are partly answered.

### Increment B — the owner chooses the threshold (done)

- The owner read the table of scores, the gaps and the cases nearest them, and chose to set no threshold, taking the recommendation.
- Record `2026-12-21-the-problem-search-gives-no-gap-signal-for-now`, written `Proposed`, previewed (digest
  `18892260975872349f5cc403e1feeae2`) and accepted at level `ask` by the owner's confirmation of the command; its index row reads
  `Accepted`.

### Increments C and D — not carried out

- With no threshold set, the plan stops after B, as its outcome for B allows: the reply of `problem-search` is unchanged, the skill
  `pose-a-problem` is unchanged, and no engine code changed, so the crawl approval stands.
