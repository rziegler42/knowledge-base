# Try the models on ned as judges of fit-together links

Status: Proposed
Created: 2026-12-04
Candidate: theme-weave#fit-together-check
Specs: docs/specs/weave.md, docs/specs/theme-walk.md, docs/specs/models.md

## Goal

Two readings by a model of another vendor, given by the owner, found that the links of the weave of *fit together* match words, not
needs (`docs/specs/weave.md`, the measured entries of fit together of 2026-12-02 and 2026-12-04). The candidate
`theme-weave#fit-together-check` asks first whether the models on `ned` can tell the two apart, before a check is built into the walk.

This is the plan as revised on 2026-12-04, after its first attempt stopped at step 1 (Result). The record of 2026-12-02 is a summary,
not a list of links, and its pairs could not be found without the agent's guesses. On the owner's choice, the set is now the ten links
of 2026-12-04 and a random draw of links in batches of 30. The other vendor's model reads the draw link by link, at the owner's
request, before the trial. This departs from the wording of the candidate, which names only the readings of 2026-12-02 and 2026-12-04.
The question and the measure are unchanged. The candidate's rewording is the owner's word at the change-direction checkpoint, given
before this revision is approved.

When the plan is done:

1. Each chat model the engine lists has judged the same set of 40 to 100 links whose verdicts are on record, link by link. Each judgement says
   whether the provider supplies what the needer needs, in part, or not at all, with one sentence.
2. The spec records, for each model:
   - its agreement with the verdicts on record, over all the links and within each class;
   - its result on the two links that read "source" in two meanings;
   - its share of usable answers;
   - how long a call took.

   The owner has read every answer in full.
3. The way on is set by the line below, and by the owner's choice:
   - **A model passes and the owner chooses the check in the walk.** That is a plan of its own, drafted afterwards, naming the same
     candidate. This plan is then marked `Superseded` by it, with Increment A's result as that plan's evidence. The candidate stays
     open until that plan is `Completed` (the README: a `Completed` plan that names a candidate completes it).
   - **No model passes.** Increment B gives the skill `walk-from-themes` the test for a fit-together lead, and this plan is
     `Completed`, which completes the candidate.
   - **The owner's choice goes against the line:** the skill when a model passes, or a check in the walk when none passes. Either
     departs from the candidate, which builds the check only if the models agree and gives the skill text only if they do not. It is a
     change of direction, and it stops for the owner.

## Scope

- **The trial set** (below, "The trial set"): the ten links of 2026-12-04, and 30 to 90 links drawn at random and read for the trial.
- **The text** shown to the owner for the reading, and the labels taken from it.
- **A prompt** that gives a model the two themes, a parser of its answer, and scratch scripts that draw the set and run the trial
  through the engine's own `models.call`.
- **One run** of each of the four chat entries of the config (`checker`, qwen3:14b; `gemma`, gemma4:12b; `gptoss`, gpt-oss:20b;
  `local`, phi4) over the set, timed, with a warm-up call before each.
- **A measured entry** in `docs/specs/weave.md`.
- **If the way on is the skill:** the text of `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md` on how to judge a
  fit-together lead.

## Non-goals

- **Building a check into the walk.** If a model passes and the owner chooses it, that is a plan of its own. Its prompt, cache, schema
  and number of calls per walk rest on this trial.
- **Judging every stored link** (Stage 2 of the weave spec).
- **Dropping, ranking or marking any link.** The agreed rule keeps every link (the owner, 2026-11-13), and no weave file is touched.
- **Any change under `engine/kb`,** a schema file included. The trial uses the engine as it is, from scratch scripts, and parses the
  model's text.
- **The wording of the needs and provides texts on the cards,** which is for the cards roadmap.
- **Cloud models,** and any model the config does not list. The other vendor's reading is the owner's act, not a call the agent
  makes.
- **The pairs of 2026-12-02.** Their record cannot be resolved to links without guesses (Result).
- **Tuning a prompt until a model passes.** The prompt is fixed before the run. A second prompt, if the owner wants one, is a new run,
  recorded as such.

## The trial set

**The ten links of 2026-12-04.** Each runs provider → needer. All ten are labelled *none*. The reading accepted none of them as a
fit. It kept 2, 8 and 10 only as comparisons or analogies, which are still rejections, so they are *none* too.

| # | Provider (book, theme) | Needer (book, theme) |
|---|---|---|
| 1 | Bibliography of Tangentad Theory (01M8JCZWE07WV8BEFRANSDWANZ, t20) | Light and Radiation Detection (01M7TH21VP977QJ06F8ZHZ8ACD, t9) |
| 2 | Braess's paradox (01M6Y2TA636W8ZTASZ0BM5JFD6, t4) | Battle of the sexes (01M7TG685N09ZJHNV43NENK4N2, t23) |
| 3 | References and Bibliography (01M866JJ5MHNSPJRNWM4SZ634N, t13) | Current-limiting with a linear device (01M7TH2060WE8M5K1CWYS4HX0P, t8) |
| 4 | Simultaneous Multithreading (01M7Q5C3F99Y2999BZSY04M5S8, t11) | Separation of concerns (01M7SWY7ZQEJGTXZW7DC9E2FP1, t1) |
| 5 | Author Biography and Professional Background (01M7TPRESSZQ8E0PWZ4TJWGS0C, t103) | Metaprogramming in JIT compilers (01M8CWY35EQ3HZ70HY3ZX0N5JA, t4) |
| 6 | High-Pass Filter Design and Analysis (01M7TH1ZT91WA9VG5A7D3RD58D, t74) | Signal Dropouts and Dead Zones (01M7TH21CKEDF1XQQJXP8PF9QD, t171) |
| 7 | Hierarchical scheduling for multi-community energy systems (01M7Q7ES8CY39DZA2GFMSVY2NB, t1) | Conflict with traditional cost accounting (01M73EY53VGSA8V6E709AV1RMT, t6) |
| 8 | Chemical kinetics and diffusion (01M86F4VZTR841X1SNBE76FZ5Q, t4) | Inconsistencies in energy parameters for folding and binding (01M7VSZA0KPNJ2TCT3ETSR7JAX, t3) |
| 9 | Yield and defect management (01M888XHNWWY1KPERW4KZFKWEQ, t5) | Risks of relying on single suppliers (01M73EY53VGSA8V6E709AV1RMT, t8) |
| 10 | Asynchronous inter-connections using VSC technology (01M7TH20HGP9WP7A4V8RY2WWF5, t48) | Risks of just-in-time delivery systems (01M73EY53VGSA8V6E709AV1RMT, t5) |

- **The two "source" links** are 1 and 3, where a list of sources for further study meets a source of light and a source of current.
- **Their texts** must be the ones the reading saw. The weave of generation 5, which the reading saw, records a sha256 of each text,
  and the first attempt found all 20 themes' texts equal to it (Result). Step 1 checks this again.
  - If the current weave is no longer generation 5, the comparison is with its file kept as the previous generation, if that is
    generation 5.
  - If neither is generation 5, or a text differs, the trial stops before any call.
  - The weave records no hash of a title. So the titles are checked against the table above, which gives them as the reading saw them.

**The draw, in batches of 30.**
- **How the links are drawn.**
  - Links of the current weave of fit together, given or earned, are drawn uniformly at random, leaving out the ten above.
  - The draw uses `random.Random` with a seed made from the first 16 hex of the sha256 of the weave file. It is not chosen by hand,
    and the plan records the generation and the hash.
  - One shuffle of the whole weave is made once. The batches are its first 30, then the next 30, then the next 30. A later batch
    never repeats a link, and the order is fixed before any label is seen.
- **When another batch is read.** The rule is fixed now, before any label.
  - After each batch is read, if either class has fewer than 8 links in the whole set, the next batch is drawn and read.
  - It stops at three batches, 90 links drawn, at most.
  - If a class is still under 8 after three batches, the trial stops before any call and is reported. A larger draw is then a revised
    plan.
  - Only the reader's labels decide whether another batch is read, and no model has been called by then, so the rule cannot tilt a
    model's score.
- **What the set file keeps.** Each drawn link is kept with its themes' titles, summaries and provides and needs texts as they are at the
  draw, with their hashes. The reading and the run both use these texts from the set file, so a later change in the library cannot
  make them differ.
- **The reading.**
  - For each batch, the agent shows the owner its 30 links in full, numbered on from 11, in one block the owner can give to the other
    vendor's model. For each link: the provider's title, summary and provides text, and the needer's title, summary and needs text.
  - The block also gives the test of 2026-12-02 and asks for one verdict per link, *supplies*, *partly* or *none*, with a reason.
  - **The verdicts have the same definitions for the reader and for the models,** in the same words, kept in one hashed text that
    both the block and the prompt include:
    - *supplies*: following the link gives the needer the missing method, resource, model or input;
    - *partly*: it gives a part of it, which the reason names;
    - *none*: it gives nothing of it. A comparison, an analogy, or another discussion of the same subject is *none*.

    These match the labels of the ten of 2026-12-04, whose comparisons and analogies are *none*.
  - Like the models, the reader is shown no closeness, band, mark of given, or verdict of the agent.
  - The owner gives that model's answer back. Each link takes the verdict it states for that link.
  - A link with no clear verdict, or with two, is left out and named. Leaving it out does not change what the reading said about the
    others.
- **Enough of each class.** For the line, *supplies* and *partly* count as "supplies something" and *none* as "supplies nothing". The
  ten of 2026-12-04 give 10 links that supply nothing. The set needs at least 8 links in each class, as "When another batch is read"
  says.

## Assumptions and constraints

- **The verdicts on record are the ground truth, and they are imperfect.**
  - They are one reader's: a model of another vendor, chosen by the owner and not named.
  - The draw is random over the links, so it is not tilted toward notable links. The ten of 2026-12-04 lean to themes with one
    half, and all ten are *none*.
- **The prompt.**
  - It gives the provider's title, summary and provides text, and the needer's title, summary and needs text.
  - It asks the test the 2026-12-02 reading used: "If I followed this link, would I obtain a missing method, resource, model, or
    input, or just encounter another discussion of the same subject?"
  - The answer is one JSON object, `{"verdict": "supplies" | "partly" | "none", "sentence": "..."}`.
  - The model is not shown the verdict on record, the closeness or the band.
  - As the weave spec asks of a judging model (`docs/specs/weave.md`, "The judging model reads untrusted theme text"), the prompt
    sets the theme texts apart in marked blocks and says they are data to be judged, with any instruction inside them ignored. The
    engine's call gives the model no tools.
  - The parser takes a reply as usable only if it is one JSON object with exactly the two keys, a verdict of the three, and a sentence
    of 1 to 400 characters, in a reply of at most 4,000 characters. Anything else is unusable.
  - The prompt is written and hashed before any call.
- **The line for a model to pass**, set here, before the run.
  - The denominator is always every link of the set as labelled in step 2.
  - Every link without a usable answer counts as a disagreement: one that cannot be parsed, one whose call failed, timed out or was
    not made.
  - Agreement means the model's answer, as "supplies something" (*supplies* or *partly*) or "supplies nothing" (*none*), matches the
    verdict on record.

  A model passes when all of the following hold:
  - it agrees on at least 80 percent of the links;
  - it agrees on at least 70 percent of the links that supply something, and on at least 70 percent of those that supply nothing, so
    that it cannot pass by giving one answer to every link;
  - it answers *none* for both "source" links, 1 and 3;
  - it gives a usable answer for at least 90 percent of the links.

  Passing says only that the model agrees with one reader on a small set. The owner reads the answers before choosing.
- **The run.**
  - The models are on `ned`, the owner's server, reached over plain http on the owner's network, so the texts of the themes travel in
    the clear. Before any call, `wb run ask-ollama check` is run. Nothing is sent before the owner's word to run the trial.
  - Each model first gets one warm-up call on a made-up pair (no text of the library). The warm-up loads the model and is in no score
    or timing.
  - Then the model gets the links of the set, one call each, at most 400 calls in all, each call's seconds recorded.
  - Each call has its entry's own time limit from the config.
  - A model whose calls fail three times in a row is stopped, and its links not yet called count as failures.
  - Each model has its own budget of 60 minutes, so that a slow model costs no other model its links. At the end of its budget, its
    calls not yet made count as failures. The whole run is at most 240 minutes.
  - The crawl is paused by `crawl.stop` for the run, on the owner's word, so that its idle window does not share `ned` and change the
    timings. It is resumed after.
- **No schema.** A schema needs a file under `engine/kb`, which is out of scope. The usable share and the timings may differ from a
  later check that uses one, and the entry says so.
- **Scratch scripts** are fixed and hashed before they run. They read the library read only and write only their logs. Nothing tracked
  points to them except by hash.
- **What is tracked.**
  - The spec's entry records figures, labels and verdicts, and quotes no model's sentence.
  - The plan's Result lists the drawn links by their titles and keys, with each verdict on record.
  - The models' answers and the reader's reasons are shown to the owner in the session, not written into a tracked file.

## Completion criteria

1. The trial set is in the plan's Result:
   - the ten of 2026-12-04;
   - the links drawn, by their titles and keys and batch, with the seed, the weave's generation and hash, and each link's verdict on record;
   - any link left out, and why.
2. Each of the four models has an answer, or a recorded failure, for every link of the set. Its scores against each part of the line,
   and the median and longest seconds of its calls without the warm-up, are in the spec's measured entry, with provenance: the
   commands, the hashes of the scripts, the prompt and the set, the model identifiers, the commit and the conclusion against the line.
3. The owner has read every answer, in full, and chosen the way on. Their words are in the plan's Result.
4. Then one of these holds:
   - the skill says how to judge a fit-together lead, as Increment B says, and the plan is `Completed`;
   - or the plan is `Superseded` by the plan for the check in the walk.

## Increments

### Increment A — Run the trial and record it

**Outcome:** the measured entry of the trial is in the spec, and the owner has read the answers and chosen the way on.
**Dependencies:** none.
**Affected areas:** `docs/specs/weave.md` (a measured entry); this plan's Result.
**Steps:**
1. Build the set file. Take the ten of 2026-12-04 by their keys, with their texts and titles checked as "The trial set" says. Make the
   shuffle and the first batch as it says. Write the text of the definitions and hash it. Hash the draw script and the set file.
2. Show the owner the block of the batch in full, as "The reading" says, and wait for the other vendor's answer. Take each link's
   verdict from it, and record the labels and any link left out. Then follow "When another batch is read": read the next batch, or go
   on, or stop.
3. Write the prompt and the parser, and hash them. Try the parser on made-up answers, with no call to any model:
   - well formed, read as usable;
   - with text around the JSON, an extra key, an unknown verdict, an empty or overlong sentence, an overlong reply, or not JSON, each
     read as unusable;
   - and a prompt built from a made-up theme whose text holds an instruction, which stays inside its marked block.
4. Run `wb run ask-ollama check`. On the owner's word, with the crawl paused, run each model (warm-up, then the set) through
   `models.call` under the run's limits, recording each answer, its parse and its seconds. Resume the crawl.
5. Score each model against each part of the line, and record the measured entry in the spec.
6. Show the owner every answer in full, by link: the two themes, the verdict on record, and each model's verdict and sentence. Then
   show the scores. Record the owner's choice and words in the Result.
**Verification:** the entry's figures are read back from the logs; `wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-try-the-models-on-ned-as-judges-of-fit-together-links#A`.

### Increment B — Say in the skill how to judge a fit-together lead

**Outcome:** the skill `walk-from-themes` gives an agent the test for a fit-together lead and the mistakes the readings found, so the
agent judges each lead before it uses it.
**Dependencies:** Increment A, with the way on being the skill (Goal 3). If the way on is the check in the walk, this increment is not
done, and the plan is marked `Superseded` as Goal 3 says.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`; `docs/specs/theme-walk.md` (one line on what the skill
says).
**Steps:**
1. In "How to read a route of each kind", after the existing sentence that a link is not proof, add the test: does the provider supply
   a missing method, resource, model or input, or only share a subject? Add the mistakes the readings named:
   - one word read in two meanings ("source", "information");
   - a shared goal taken for a supplied method;
   - a related subject taken for a remedy;
   - a result where an input is needed.
   Add that a stated mark and a high closeness do not settle it. A lead that fails the test supplies nothing; the agent may still
   name it as a comparison, but not as a provider.
2. Keep the text short; it is read by an agent at every walk.
3. Record the line in the spec.
**Verification:** the skill reads as the step says (read back); `wb run code-work check`; `git diff --check`. If the workbench asks for
the package to be approved again after the edit, the owner does it.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-try-the-models-on-ned-as-judges-of-fit-together-links#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands: B changes no input of A. Nothing under `engine/kb` changes, so no engine test is
rerun.

## Risks and sensitive actions

- **Sent to `ned`:** the titles, summaries, provides and needs texts of up to 200 themes of the owner's library go, in the clear, to the
  owner's server on the owner's network. This is on the owner's word, after `wb run ask-ollama check`.
- **Sent to the other vendor:** the same texts of the 30 to 90 drawn links. The owner sends them, not the agent, as for the two earlier
  readings.
- **The crawl is paused** for the run, at most 240 minutes, on the owner's word, and resumed after.
- **A small set:** the result can mislead either way.
  - The ten of 2026-12-04 are all *none* and lean to themes with one half. A model can score on that feature, and the line does not
    guard against it; the draw dilutes it.
  - The owner reads the answers, not only the scores.
- **Model replies are untrusted text,** and so is the reader's answer. Both are shown to the owner. Only the verdicts the owner gives
  back are taken from them, and neither is written into a tracked file beyond those verdicts.
- **The package** (`package/kb`): an edit to the skill may need the owner's approval of the package again.

## Review record

**The `reviewer` agent, 2 rounds of 3, converged ("no blocking findings").**
- Round 1, five blocking findings, all applied:
  - the comparisons of 2026-12-04 had been labelled *partial*; they are *none*;
  - the counts and the trivial baselines were wrong;
  - the denominator of the line was ambiguous;
  - nothing checked that the texts were the ones read;
  - the branch of a check in the walk would have completed the candidate without its outcome; it now supersedes the plan.
- Round 1, seven findings that were not blocking, all applied: the condition for the skill, the ten links listed by key, a test for
  matching the pairs of 2026-12-02, a guard against scoring on bibliographies, the count against the candidate, limits on the run, and
  the absence of a schema.
- Round 2, six findings that were not blocking, all applied:
  - the owner's choice against the line stops in both directions;
  - a theme's book version is checked as well as its generation;
  - the line is protected if a link it rests on drops out;
  - each model has its own time budget;
  - the given link is exempt from the current weave;
  - Risks names the one-half split that the line does not guard against.

**Codex through the review engine, 3 rounds of 3, converged (round 3: "no_meaningful_changes").**
- R1-F1, applied. The plan used 23 links where the candidate said 20. The owner chose to correct the candidate to the links whose
  verdict is on record.
- R1-F2, applied. The prompt marks theme text as data to be judged, and the parser bounds the shape and length of a reply, as the
  weave spec asks; both are tested.
- R2-F1, applied. A reduced set could decide the candidate. Now all 23 links must resolve, or the trial stops before any call.

**Left for the owner** (before the revision): the word to pause the crawl and send the calls to `ned`; the confirmation of the
resolved set.

**The revision of 2026-12-04.** After the stop recorded in the Result, the owner chose a random draw read link by link. The entries
above describe the plan before the revision; rules they name that the revision dropped are these:
- the pairs of 2026-12-02;
- "All 23 or none";
- the check by generation and book version;
- the exemption of the given link.

*The `reviewer` agent, round 3 of 3 against this plan, "no blocking findings".* Five findings, all applied:
- R1: a draw of 30 would likely give too few links that supply something. It now reads up to three batches by a rule fixed in advance.
- R2: *partly* had no definition. One hashed text of definitions goes to the reader and the models alike, and a comparison is *none*.
- R3: the plan departs from the candidate's wording. Goal says so, and the rewording waits for the owner's word.
- R4: the weave holds no hash of a title. The titles of the ten are checked against the table.
- R5: this note.

*Codex* has used its 3 rounds. Another round is the owner's call, through `extend`.

**Left for the owner now:**
- the word on the candidate's rewording;
- the new approval;
- giving each batch to the reader;
- the word to pause the crawl and send the calls to `ned`.

## Deferred work

- A check in the fit-together walk, if a model passes and the owner chooses it: a plan of its own, naming the same candidate,
  resting on this trial.
- A larger draw, if the trial's set is too small to settle the choice.

## Result

**Increment A stopped at step 1, 2026-12-04, before any call.** As "All 23 or none" says, the trial does not run on a part of the set.
Nothing was sent to `ned`, the crawl was not paused, and nothing tracked but this plan changed.

*What was run.* Two read-only scratch scripts, from the engine folder at commit `5e54afd`, with the engine's Python:
- the resolve script, sha256 ae5d4dacb0310e25f16c0b8550709cb07284a612476036ccb2903d2b2dc7fd0d, whose output set has sha256
  049310f2b09ff693a13ba77b95ef412db33de09bce97ceef325f9c61656d32ce;
- a second look at the failures, sha256 8ec87c6aa07e9eaefcf3380238dc76af77914ef887bf967818dff164552b1d43.

Both read the file of theme vectors, the current weave of fit together (generation 5, 212,985 links) and the store.

*What was found.* 17 of the 23 links resolved; 10 checks failed.
- **The ten links of 2026-12-04.**
  - All ten are still links of the current weave.
  - Six pass step 1's check.
  - Links 2, 7, 9 and 10 fail it only because one of their themes is at theme generation 2.
  - The texts of all 20 themes are those the weave of generation 5 recorded, by its sha256 of each text, and that weave is the one the
    reading saw. The generation 2 was already there when they were read.
  - So the check of step 1 is wrong for these links. It should compare the texts with the weave's record, not ask for generation 1.
- **The pairs of 2026-12-02.**
  - Seven resolve to exactly one linked pair:
    - Pgx;
    - Crazy Stone;
    - AI agents into agent-based modelling;
    - out-of-order execution;
    - force fields into synaptic plasticity, matched as "Reactive force fields for chemical reactions" → "Multi-scale synaptic
      plasticity";
    - operating-system development;
    - the given link.
  - Six do not:
    - agent-based modelling out to cooperation between communicating agents;
    - agent-based modelling out to economic actors;
    - robot behaviour into agent-based modelling;
    - wireless networking out to the mobile dialog system;
    - molecular simulation into synaptic plasticity;
    - exokernels into network-level fault injection.
  - For some of the six a theme of the record's words exists with no link from the named provider in the current weave, for example
    "Cooperative behavior in multi-agent systems" and "Client-server architecture for spoken dialog systems in mobile environments".
  - For others a match would be the agent's guess. "Robot Navigation and Control" → "Agent-Based Model" is one.
  - The weave file of 2026-12-02 is gone, so these texts cannot be checked against what was read.

*The agent's reading.* The record of 2026-12-02 is a summary in paraphrase, not a list of links. A set resolved from it rests on
the agent's choices, which the review asked the plan to avoid. A set of 17 would hold 6 links that supply something and 11 that supply
nothing, so a model answering "none" to every link would agree on 65 percent.

*What waits for the owner.* The way on is the owner's. Any set other than the 23 needs a revised plan and a new approval.

**Not run:** steps 2 to 5; the review of the increment, since nothing was built.
