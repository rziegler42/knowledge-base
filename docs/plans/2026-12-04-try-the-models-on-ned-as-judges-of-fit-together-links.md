# Try the models on ned as judges of fit-together links

Status: Completed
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

**Increment A, the `reviewer` agent, 2 rounds of 3, converged ("no blocking findings").**
- Round 1, three blocking findings, all applied:
  - the Result quoted the reader's own text, which the plan keeps out of tracked files; it is now in paraphrase;
  - nothing recorded the owner's reading of the answers; the owner's answer is now recorded;
  - the drawn links were not listed; the Result now has all 90 by title, key, batch and verdict.
- Round 1, four findings that were not blocking, all applied:
  - the reason gpt-oss fails was understated;
  - the entry's provenance lacked the tool version, two scripts, the commands, the logs and the full identifier of phi4;
  - the Limits lacked the timings and the reader's later change to link 40;
  - figures from outside the line were not labelled.
- Round 2, three findings that were not blocking, all applied:
  - the agent's description of the owner's answer is marked as the agent's;
  - the spec says where the 100 links are listed;
  - it says how the labelling and the report scripts ran.
- Round 2, noted for the owner: the Result now publishes about 180 theme titles and book keys of the library in the plan, as the
  approved plan requires.

**Increment B, the `reviewer` agent, 1 round of 3, "no blocking findings".** Six findings that were not blocking:
- applied: the share of one in ten now says the draw was across all closeness;
- applied: the mistakes are credited to the earlier readings;
- applied: a sentence asking which part of the need a lead supplies was removed. Step 1 does not name it, and the candidate gives that
  sentence to the branch with a model check;
- applied: the spec sentence now gives both reasons, the trial and the owner's choice, and the following "It" is now "The command";
- applied: the plan's record and status;
- for the owner: the package's approval in the project that installs it.

**Left for the owner now:** the package's approval and re-render in the project that installs it, in a terminal.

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

**The revised Increment A, step 1, 2026-12-04, done; nothing sent anywhere.**
- *What was run:* the draw script, sha256 581627a710498c04e093bbbb68afe1b2ecb18b88854f94639922fa407b9aaa4c, from the engine folder at
  commit `a9e5ba2`, read only.
- *The definitions* shared by the reader's block and the prompt: sha256 73477a7216938858d85de8c760e9581349911453e1e57897fcfdb5e4aa54947a.
- *The weave:* generation 5, file sha256 9e0625568d121782620904d2b7edb3df00961f2543b21343271afa88f398b50f, seed 9e0625568d121782, a
  pool of 212,975 links (the ten left out).
- *The ten of 2026-12-04:* texts equal to the weave's record and titles equal to the table.
- *The draw:* 90 links in three batches. The set file has sha256 dfee08d94cef15d5a2d9f74fb5397d2ef8228dd7370d1890c2b7d92f3d9e634a,
  and the block of batch 1 sha256 86e3946360a849cf19e66b56536cf8057febca976d06ab2fca62cfb114540871.
- *A fault found and fixed before anything was shown to a reader.* The first version of the script read the provides and needs texts
  from the wrong place in a theme, and the block it wrote had them empty. The script now takes them as the weave embeds them, and it
  stops on an empty text. The draw itself did not change.

**Step 2, batch 1 (links 11 to 40), read by the other vendor's model and given back by the owner, 2026-12-04.**
- *The verdicts, link by link:* *supplies* 38; *partly* 17, 21, 30, 40; *none* the other 25. No link was left out.
- *The reader's own closing tally* gave one more *partly* and one fewer *none* than its verdicts link by link. The plan takes each link's
  own verdict.
- *The set so far:* 40 links, 5 that supply something and 35 that supply nothing. That is under 8 in a class, so batch 2 is read, as
  "When another batch is read" says.
- *The batch 1 links that supply something:*
  - 38, Layered Network Architectures → Impact of Layered Frameworks on Industrial Systems;
  - 17, DRAM Architecture and Refresh Mechanism → Three-State Latches and Flip-Flops;
  - 21, Transformer Principles and Applications → Power Transmission and Measurement;
  - 30, Scripting and Automation → Integration of Computational Tools in Education;
  - 40, Multivibrator types and behaviors → Stack Pointer and Memory Management.
- *What was run:* the label script, sha256 71ff0c69bf3b79ebd109bb8c855c87a383b6e6690b0f28c5ad717fa05f127d58. The set file is now
  sha256 2fb2eae994606f8b6613df9d852e226ee91b8a27a0120590ef8340e8c79a3393, and the block of batch 2 is sha256
  53dac5293b6589c358d5ab6a974e99ed199dcef618ea8fdf194c1abed67b411b.

**Step 2, batch 2 (links 41 to 70), read by the other vendor's model and given back by the owner, 2026-12-04.**
- *The verdicts, link by link:* *supplies* 50 (Audio Oscillators → Phasor notation for sinusoidal time variation) and 57 (Gray Code
  Encoding and Conversion → Gray code generation); *none* the other 28. No link was left out, and the reader's tally matches.
- *The set so far:* 70 links, 7 that supply something and 63 that supply nothing. That is still under 8, so batch 3, the last, is
  read.
- *Files:* the set file is now sha256 3d28ca9627f4bc0eca66a40c72d572c3e4e831c994f89560af28686a78700cf3, and the block of batch 3 is
  sha256 db0e248b07f220adb4ba881d77abb59543e7984e70ef869dd8a62a92a09f2928.

**Step 2, batch 3 (links 71 to 100), read by the other vendor's model and given back by the owner, 2026-12-04.**
- *The verdicts, link by link:* *partly* 94 (Voltage division for biasing → Microcontroller Project Development) and 96
  (Computational methods for transcript quantification and analysis → Role of noncoding RNAs in olfactory training); *none* the other
  28. No link was left out, and the reader's tally matches.
- *The set, complete:* 100 links, 9 that supply something and 91 that supply nothing. Each class has at least 8, so the trial goes on
  to step 3. The set file is sha256 3b534cdda8e12cbffb1467c969c3c5b79fa740929d35d63d5e86c0718e764bf6.
- *What the draw shows of the weave* (the agent's reading, not a measure the plan sets):
  - of 90 links drawn at random, the reader found that 9 supply something, and 3 of those supply fully;
  - a model answering *none* to every link would agree on 91 percent of the set, but on 0 percent of the links that supply something,
    so the floor of 70 percent per class refuses it.

**Step 3, 2026-12-04, done; no model was called.**
- *What was run:* the trial script, sha256 beeaac15d1ead82f387aa409999e94540f2a2af0184886f39b1324df7146d0bf, which holds the prompt,
  the parser, the run and the score. Its prompt template (head and tail) is sha256
  c895b0ebf5795c1a1909cb1a7b936bfa23c1f74b0fceb9995dc449c834beb6d9. The prompt includes the definitions file word for word, and the
  largest prompt of the set is 2,410 bytes.
- *Its self-test passed* on 13 made-up replies:
  - read as usable: a well-formed reply, and a sentence of exactly 400 characters;
  - read as unusable: text before or after the JSON, a code fence, an extra key, an unknown verdict, a blank sentence, a sentence of
    401 characters, an overlong reply, text that is not JSON, a list, and no text.
- *It also checked a prompt built from a made-up theme* whose text holds the block's markers and an instruction. The text stays inside
  its block, and no marker leaks.
- *Two deliberate breaks were caught:* with the guard of the markers removed ("a marker leaked from the text"), and with a parser
  that accepts text around the JSON.
- *`wb run ask-ollama check`:* `ned` answered, listing the four chat models, with the warning that unauthenticated http sends the
  content in the clear.
- *Next:* step 4 waits for the owner's word to pause the crawl and send the calls.

**Steps 4 and 5, 2026-12-04, done.**
- *Before the run:* the owner said "go". The crawl was paused at 17:00 UTC, with `crawl-status` showing it stopped and its lock not
  held. `wb run ask-ollama check` had passed (step 3).
- *The run:* the four models in turn, each a warm-up and then 100 calls, 404 calls in all. It ended at 17:11 UTC, and the runner
  removed `crawl.stop`, so the crawl resumed.
  - Each model's 100 links took 146, 69, 166 and 190 s.
  - No call failed, and no budget or run of failures was reached.
- *The logs,* by sha256:
  - qwen3 b96a259574ace56d97ab9657670025cb95a40f0c1e24cf6250ece6ba6c4045aa;
  - gemma 621ae7800a829e14f84c08789daa17c964c5793e156c68a50bfac85ad4c8b558;
  - gpt-oss 76e9fee9c10b4d80557aa79dcdef42e683efe559cd1a0f29d42453ea3524b1fd;
  - phi4 828ce374476a500a9502ed4319694fee55db588fd51a4ca9a0e49f9d8506fe51.
- *The score,* by the trial script's `score`: **no model passes the line.** The figures are in the spec's measured entry.
- *A read-only report script,* sha256 7bf56f00e8a749e90082070b248748dbf2d0ceb4776278d79fa1c0b34d37ff7a, scored phi4 with its code
  fence removed. That is for information outside the line, and it is recorded as such in the spec. It also wrote every answer by link
  for the owner, sha256 a81d7f30b4812a702c09bfdf0cac218b921c1980c67b345d3f7117104cd81faa.
- *Next:* step 6, the owner's reading and the owner's choice of the way on.

**Step 6, the reading of the answers, 2026-12-04.**
- *How the answers were shown.* The agent gave the owner the path of the answers file in the session. That file holds every answer by
  link, with the two themes and the verdict on record. The agent also gave a summary with the scores and the links on which the models
  differ.
- *Who read them.* The owner gave the file to the other vendor's model and pasted its reading. Asked whether they had also read the
  answers, the owner chose the answer "I read the answers too". The agent had written its description: "the owner read the answers file
  and the other model's reading, then chose".
- *Its reading, in paraphrase.* The plan keeps the reader's own text out of tracked files.
  - qwen3 is the most selective. gemma finds partial links best but accepts more unsupported ones. gpt-oss often takes shared wording
    for a fit. phi4's judgements are close to the others, but its form fails the parser.
  - The scores measure agreement with its own earlier verdicts, not an independent ground truth.
  - No model has shown that it can accept links on its own. Of the links each model accepted, 4 of qwen3's 10 and 8 of gemma's 25
    supply something on the record. qwen3 suits a cautious filter, and gemma a list of candidates for a person to review.
  - Links 15, 90 and 93 were accepted wrongly by qwen3, gemma and gpt-oss, and by phi4's answers with the fence removed. Models agreeing
    would not make a link sound.
- *A correction of its own label.* It said link 40 should be *none*, not *partly*, because its credit rested on a construction the
  card does not give. The labels were fixed before the run, so the line stands as scored and this changes no result of the plan.
  - Rescored with 40 as *none*, outside the line, by the agent: qwen3 90, 4 of 8, 86 of 92; gemma 83, 8 of 8, 75 of 92; gpt-oss 73, 5
    of 8, 68 of 92. No model's result against the line changes: gemma still fails on link 3.
  - With the same correction and phi4's code fence removed (two departures from the line), phi4 would be at 84, 6 of 8 and 78 of 92,
    with *none* on links 1 and 3. That clears every part of the line but the usable share.
- *On the file:* its ✗ marks compare accepting with rejecting, not the three verdicts one by one. The reader asked that this stay
  explicit.

**The trial set, link by link** (completion criterion 1). The ten of 2026-12-04 are in the table of "The trial set", all *none*. The
90 drawn links follow, each provider → needer, with its batch and the verdict on record as the reader first gave it.

| # | Batch | Provider (book, theme) | Needer (book, theme) | Verdict on record |
|---|---|---|---|---|
| 11 | 1 | Public Chance Sampling (PCS) (01M7TPRP0W54EKPT1473BVPTV0, t18) | Comparison of Adaptation Methods (01M6Y2SMV1JHVFNXFXGD8H22RN, t2) | none |
| 12 | 1 | Linear Programming for Humanitarian Aid (01M7VW57MJTN8H004KG9TCJA7H, t11) | Educational Efficiency (01M8BEXGJRZJH2RNG8DFNXH958, t26) | none |
| 13 | 1 | RC servo operation (01M7TH211EA7RW5J2ZQEPY5BDQ, t330) | Oscillator Fundamentals (01M7TH20Y2K6TV19P1NN9K9V4K, t178) | none |
| 14 | 1 | Binary representation of the format (01M6Y39E7Z7GF7375YB2R1AY17, t3) | Design Rationale and Robustness (01M83KPA4YW579WRRYMAPT2QNA, t6) | none |
| 15 | 1 | Strong Typing and Safety (01M8CMQKTFGFNTHS5Z06HTH9FG, t2) | Failure transparency (01M83NGRC2V34BT9BSA6RX40MJ, t8) | none |
| 16 | 1 | Quantized Tensor Approximation (QTT) (01M884F6AN4DGSBCR9A37C274F, t1) | Cover computation for data-aware processes (01M7T42WQXRHGA8CY8SYYN5Q3F, t9) | none |
| 17 | 1 | DRAM Architecture and Refresh Mechanism (01M7TH2140KQ18Y2K3BBRYZTC1, t63) | Three-State Latches and Flip-Flops (01M7TH211EA7RW5J2ZQEPY5BDQ, t325) | partly |
| 18 | 1 | Input Resistance (01M7TH1ZT91WA9VG5A7D3RD58D, t118) | Intermediate Code Generation (01M7WKTBCA3JTGA8RPZ6QQPW8F, t2) | none |
| 19 | 1 | Predictive coding and decision distortions (01M8DB86HQN8PP8Y8VQ96JJQGY, t5) | Sparse coding (01M73EX71EM1N3KJC5A05JMX2M, t9) | none |
| 20 | 1 | Geometric graph theory (01M72S179VTSK44PKHT3BMG4Y0, t3) | Crosstalk and coupling (01M7TH2140KQ18Y2K3BBRYZTC1, t243) | none |
| 21 | 1 | Transformer Principles and Applications (01M7TH2140KQ18Y2K3BBRYZTC1, t177) | Power Transmission and Measurement (01M7TH20Y2K6TV19P1NN9K9V4K, t295) | partly |
| 22 | 1 | Data normalization (01M7QCBNEM1TD3ZWTMDRMX2PGQ, t4) | Comparison of Adaptation Methods (01M6Y2SMV1JHVFNXFXGD8H22RN, t2) | none |
| 23 | 1 | Queuing disciplines and best efforts (01M87EQG1KKXZDTYBA740DXH3N, t43) | Public Goods and Property Rights (01M8VH8260XY14AFGBVMF5CENR, t5) | none |
| 24 | 1 | References for Contextual Probability and Ensemble Fluctuations (01M8F9KRQA18BT24YBKQW1M2H3, t3) | Homology modeling approach (01M8VCNTQTBA2EC5ZY9RJ31E2Y, t1) | none |
| 25 | 1 | Design and Construction of Ceramic Insulators (01M7TH21BG2Q35RNZ19ZBMJ9CG, t194) | Shell and dome design (01M88N3BYFC8A25AMXS5V1ZFZ2, t6) | none |
| 26 | 1 | Logic Simplification Goals and Methods (01M7TH20RZBCR23EJT6G040MME, t75) | Subproblem agreement conditions (01M8KCM27VKPTH6PGFVZP608NM, t46) | none |
| 27 | 1 | Infrastructure and sustainability of language resources (01M8T18TV7S2GQ5RN241HWXN0B, t4) | Computer-aided engineering and simulation (01M844582BGDRF4HDXV25SF25B, t5) | none |
| 28 | 1 | Transistor sizing for delay reduction (01M7TH20MQQ5GCNJR7Y5H2WASZ, t49) | Hybridizing evolutionary methods with other learning techniques (01M7TPRFEQN9ECSZAHTVH24NSZ, t15) | none |
| 29 | 1 | System Diagnostics and Charge State Verification (01M7VP8625TXNPQYC10R0MF8ZZ, t2) | Lockstep protocol in gaming (01M73EW1VTBTY7QXSZWRQYCNXJ, t7) | none |
| 30 | 1 | Scripting and Automation (01M7QD1Z6RSHW8W7RR8GYZHP2G, t3) | Integration of Computational Tools in Education (01M8JA6WPXW3VJFX7QZ0W9WW7P, t7) | partly |
| 31 | 1 | Universal connection between maximum entanglement and zero uncertainty (01M88F9N6TFE0KS1X3TT06S75E, t3) | Resource Theory of Correlation (01M8CG8HRH1BF0SWKQZ3GZHQH0, t3) | none |
| 32 | 1 | Alpha-Beta Branch-and-Bound Pruning (01M7TPREXRDXZ2JYFNK2D1G2CR, t21) | Database Transactions and ACID Properties (01M7QCBNEM1TD3ZWTMDRMX2PGQ, t9) | none |
| 33 | 1 | Deprecation of Userinfo in URIs (01M6SR0CSZ177HZK2FS52EKRGE, t11) | Identity-based encryption and key agreement (01M7R0HZQVGY94AKZSE1TAJ528, t19) | none |
| 34 | 1 | Current steering in logic gates (01M7TH20RZBCR23EJT6G040MME, t11) | Response Flatness and Modeling (01M7TH2047998VR0S0Y7WY70S8, t23) | none |
| 35 | 1 | The transition from S-matrix theory to dual resonance models (01M89M59W7MGZ1SFFXX1AZCNHN, t1) | Predicate logic representation (01M8E8HSSFWPKEJJ28YD1543WA, t56) | none |
| 36 | 1 | Degeneracy and cycling in simplex method (01M86ZXDPFFQ6X9EWAD6GNMF8F, t7) | Sudden-death property (01M7TPRETB3DJTKDQXBHTHSWMF, t60) | none |
| 37 | 1 | Numerical data of environmental factors across various locations (01M7FKD04JA4GS5A2EQ67RK804, t6) | Wave Propagation and Scattering in Random Media (01M8TQ6JYTKNHPFDVJ9NJXCFPZ, t14) | none |
| 38 | 1 | Layered Network Architectures (01M8MYHRK0GB56M28C72DGG4FR, t3) | Impact of Layered Frameworks on Industrial Systems (01M8BCCFFESTHZVDHS8KSPVYQ5, t9) | supplies |
| 39 | 1 | Trunk Size Trade-offs (01M7TPRP0W54EKPT1473BVPTV0, t24) | MoA ONF to Pseudocode Translation (01M8EZGJFKMMS938R3BXB88RNH, t4) | none |
| 40 | 1 | Multivibrator types and behaviors (01M7TH20RZBCR23EJT6G040MME, t76) | Stack Pointer and Memory Management (01M7TH20CPFZ0AS4DSKH2PAB5N, t115) | partly |
| 41 | 2 | Applications of topological data analysis in remote sensing and images (01M83KT7TZAN04BWKXMK50W8F3, t16) | Action Recognition in Videos (01M6SSSX5JZ1CQTYZGKBDW1MF3, t24) | none |
| 42 | 2 | Advantages of vacuum tubes over solid-state components (01M7TH20RH2WVGWTWHC5VA7Y9P, t125) | Audio Amplifier Characteristics (01M7TH20Y2K6TV19P1NN9K9V4K, t173) | none |
| 43 | 2 | Restricted mean models and sandwich covariance matrices (01M7VNTCVXA5BVN5FHXRJZWAB4, t126) | Learned Indexes as CDF Models (01M6Y2SRDJQY2TXTK3S0FS754E, t2) | none |
| 44 | 2 | Null-Balanced Bridge Method (01M7TH21VP977QJ06F8ZHZ8ACD, t98) | Time Dilation and Length Contraction (01M7Q8SJTHGG0S7YSEDH7VYHM8, t8) | none |
| 45 | 2 | The No Cloning Theorem (01M8B9VCR8TGJC2RWGKJ93F9Z3, t17) | Hybrid LLM and Deterministic Verification (01M8AX9TST1D8CAWCMTCCVF18X, t16) | none |
| 46 | 2 | AI Assistant using Monte Carlo Tree Search for game performance (01M82JMEBMDVR5H8HE171YTD71, t1) | Limitations of Equilibrium Strategies (01M7TPREYMTSEXP25TV42ZR635, t33) | none |
| 47 | 2 | Tensor Quantum Programming Paradigm (01M88FH9GAK324P0G1WBVFG841, t1) | Naimark's theorem and ancilla coupling (01M7VSZ9GYAHCPDB3HDZ33DXCE, t1) | none |
| 48 | 2 | Ohm's Law and power calculations (01M7TH208ZHE2YDWJXAMZD3XC7, t24) | Bandwidth estimation for AC-coupled amplifiers (01M7TH1ZT91WA9VG5A7D3RD58D, t47) | none |
| 49 | 2 | Derivative component (01M73ER47KR4KDZXE2ZECTFJES, t3) | Database-based intonation fitting (01M7TH207KVWYCBHG8YF2G71XZ, t36) | none |
| 50 | 2 | Audio Oscillators (01M7TH20Y2K6TV19P1NN9K9V4K, t187) | Phasor notation for sinusoidal time variation (01M7TH2158RRRKPZPF3CBVGGDX, t108) | supplies |
| 51 | 2 | Parametric Design Standardization (01M8ECWNQ9NRCXQAG1VCZQ0JP4, t2) | C++ Standard and Embedded Libraries (01M8MJJAHBNGMBFZSQ9MWCTQCF, t2) | none |
| 52 | 2 | Eliminating linear equality constraints (01M73EXQQMTN8Q5MVRX5AD58G6, t1) | Bounding truncated sum probabilities for heavy-tailed variables (01M8HDEG0YRV1ESZ1F0X4P2KRF, t7) | none |
| 53 | 2 | Automata-based methods for temporal logic (01M8M70J2H236QHKAH48ND2WKF, t14) | Phase transitions and colorability on networks (01M73JR134RB5TFD5D4DJ3EHN5, t33) | none |
| 54 | 2 | Food and biological applications (01M6Y397M66SAWRGRZ7WYAMQP6, t23) | Primary batteries (01M7TH211EA7RW5J2ZQEPY5BDQ, t55) | none |
| 55 | 2 | Source structure effect on signal strength (01M7T8AM2CGJTQDCZ1HTEJKBG7, t7) | Retarded Potentials (01M7TH2158RRRKPZPF3CBVGGDX, t105) | none |
| 56 | 2 | Fusion 360 Gallery Dataset (01M6Y37WF1BK4K9AJY8QDEX016, t1) | Bottom-Up Generation of Verilog Designs for Testing EDA Tools (01M8K85SSMBXEQN3SCE8SDP3MN, t1) | none |
| 57 | 2 | Gray Code Encoding and Conversion (01M7TH1ZR6E8VC8XNVVWJF58T6, t200) | Gray code generation (01M7TH20RZBCR23EJT6G040MME, t65) | supplies |
| 58 | 2 | Assortativity in Cooperation (01M8T89Z6DDT04QFF0E0JACD6S, t45) | Coalition Analysis Method (01M7TPRFZ83Y2JT39ZCRZANET6, t4) | none |
| 59 | 2 | Matrix method for finding coefficients (01M87812F5A48AHCCTK3GHVM5A, t6) | Dynamic programming principle (01M8FNNMF418GPN8A5ZVKMZH3E, t5) | none |
| 60 | 2 | Signal Integrity and Power Distribution (01M7TH2140KQ18Y2K3BBRYZTC1, t7) | Multi-terminal arc-Menger theorem (01M8GZP1270Y80B1J4J54C6AF9, t132) | none |
| 61 | 2 | Distinguishing representations using normalized characters (01M7VNVAXG3E6RXQQT3V804F9S, t9) | K-means clustering (01M8G1PM0AZBWP2K1PQM36ZPK6, t18) | none |
| 62 | 2 | Sources of Parallel Overhead (01M8JJJM9XNWK3Q3GV7YWNVQ0T, t13) | Cybersecurity (01M8JCW4H6MGZJ3E2FAKSAGAT7, t17) | none |
| 63 | 2 | Normal form games (01M7TDN98S0AMWA68EZF37K1X7, t30) | Idempotent Request Methods (01M6SR0CSZ177HZK2FS52EKRGE, t37) | none |
| 64 | 2 | Practical considerations in technology selection (01M7TH2140KQ18Y2K3BBRYZTC1, t248) | CFR+ performance in matrix games (01M7TPRFF8GZJ1WTCXS7YFYMQX, t6) | none |
| 65 | 2 | Properties of the Discrete-Time Fourier Transform (01M7TH212NAG4KV7DJ5JF6K1H8, t96) | Logic Simplification Goals and Methods (01M7TH20RZBCR23EJT6G040MME, t75) | none |
| 66 | 2 | Temporal Consistency in Latent States (01M7TPRG9KS48PCPR7773QPSMC, t5) | Inference tasks in hidden Markov models (01M73ET1KK8F5A3ZJSWAV4RHYV, t1) | none |
| 67 | 2 | Research Methods in Education (01M8BEXGJRZJH2RNG8DFNXH958, t21) | Adjacency matrix for counting walks (01M8GZP1270Y80B1J4J54C6AF9, t33) | none |
| 68 | 2 | Multirate sampling and updating (01M7TH221G1TXR01AHHRR0JJPD, t124) | Betting Round Reduction (01M7TPREYMTSEXP25TV42ZR635, t29) | none |
| 69 | 2 | Meta Monte-Carlo Tree Search (Meta-MCTS) (01M7TPRF30WQZM0NTEK152EPEZ, t9) | Blunder style and identification (01M7TPRGC5C46G2WMG2F6S7T7N, t6) | none |
| 70 | 2 | Timing constraints for data storage elements (01M7TH20RZBCR23EJT6G040MME, t93) | Digital Multiplexing and Hierarchy (01M7TH21CKEDF1XQQJXP8PF9QD, t119) | none |
| 71 | 3 | Game theory in economics and business (01M7W0ZPVV1JYVB9384QBEBGBF, t9) | Query optimization and complexity (01M8V3BEAA3WH1E4NBQJX8QHCZ, t4) | none |
| 72 | 3 | Scale and parasitic effects in interconnects (01M7TH1ZR6E8VC8XNVVWJF58T6, t150) | Transistor Types and Applications (01M7TH211EA7RW5J2ZQEPY5BDQ, t103) | none |
| 73 | 3 | Data placement in distributed memory systems (01M7SXJ0ZASHYDJNHV72BGNYN5, t22) | FlashAttention Forward Pass Algorithm (01M6Y2T36RZ7SSZX84RY4F2DGK, t12) | none |
| 74 | 3 | Flat Spacetime Paradigm (01M7Q8SJTHGG0S7YSEDH7VYHM8, t20) | Recursive program meanings (01M83RZ6BYT25M4MHE66PHGD2F, t1) | none |
| 75 | 3 | Maintenance and Repair Tooling (01M7TH229790XP13SCD6EVZRWT, t130) | Comparison of operational amplifier models (01M7TH20RH2WVGWTWHC5VA7Y9P, t104) | none |
| 76 | 3 | Security and Privacy Challenges (01M87H7RJ512R36FE20YQX1QA1, t12) | Cumulative Storage Calculation (01M7TH227F7V7K6PB01QGKWM5J, t56) | none |
| 77 | 3 | Common Channel Interoffice Signaling (CCIS) (01M7TH21CKEDF1XQQJXP8PF9QD, t26) | Suppression of mode conversion in bent transmission lines (01M7SZZBMFC97YTZGJA2JR5E0P, t11) | none |
| 78 | 3 | Layering Behaviors through Planning (01M7TPREZWVBKWF15N1RKKHRXP, t4) | Hierarchical Macro-Micro Action Structure (01M7TPRFTWWMJSRDK1EG4W705R, t4) | none |
| 79 | 3 | Performance comparison of evolving structures in pole balancing tasks (01M7TPREX5DJD1K6NH4NVADNC9, t7) | MAP-Elites with Sliding Boundaries (MESB) (01M7TPRFX65P7MVDPBC7VRBPFB, t1) | none |
| 80 | 3 | Word shape and reading perception (01M7QCNT9E465RQB0XKH9PPZQS, t3) | Identification and elimination of abnormal cells (01M72S05H2S9BVX0GWD24WZPC3, t19) | none |
| 81 | 3 | Vector Transformation between Coordinate Systems (01M7TH2158RRRKPZPF3CBVGGDX, t12) | Relativity of simultaneity (01M7PZ6YBC01399G3QK9GMMFV7, t9) | none |
| 82 | 3 | Overlap Gap Property (01M8JCW4H6MGZJ3E2FAKSAGAT7, t68) | Quality characteristics of clustering solutions (01M8G1PM0AZBWP2K1PQM36ZPK6, t9) | none |
| 83 | 3 | Type Safety in Frameworks (01M7WAHSMR09F6992VX263DZD9, t16) | Masking regimes for training-time corruption (01M8J7Q1JN8QHDBT0B6T69RB4E, t9) | none |
| 84 | 3 | Tone and Harmony (01M7FKBSQQVZHK7NPJSYFZCDE2, t6) | The Influence of Nature (01M7FKBWW1BGYBARA8SCP181Z0, t37) | none |
| 85 | 3 | Model of the internal language in cubical sets (01M8APC7ZN1ZEYW1S1EFR8MXCT, t11) | Uniform-cost search for infinite or large graphs (01M6Y2V8MPH0JPP46WJPEFRTBH, t3) | none |
| 86 | 3 | Strategic interaction analysis using game theory (01M8M8FS9AHHR0ZQ0DGWQNB2R0, t1) | FPV variants based on search dimensions (01M7TPREXGZA54X98K501YQM2Q, t25) | none |
| 87 | 3 | Scale Jittering (01M6SST7M63M0ENCN76FD3WC28, t7) | Dual Synchronous Buck Converter (01M7TH20CPFZ0AS4DSKH2PAB5N, t71) | none |
| 88 | 3 | Influence of irradiation on measurement accuracy (01M7TH21BG2Q35RNZ19ZBMJ9CG, t41) | OpenSpiel Framework Overview (01M7TPRFY3RSX36HNKH3NYVH6A, t1) | none |
| 89 | 3 | Incident response planning and management (01M8BH5FR78X9QWWASFXXMN0JM, t24) | Static and Dynamic Memory Technologies (01M7TH20RZBCR23EJT6G040MME, t139) | none |
| 90 | 3 | Specialized hardware for artificial intelligence (01M7T9P8BAJP9RG62C2A44NRDG, t1) | Coping with non-linearity (01M7TH221G1TXR01AHHRR0JJPD, t126) | none |
| 91 | 3 | Positional encoding for high-frequency variation (01M6Y3767QQMXW2K4G1FTKHF12, t2) | Fourier transform and characteristic functions (01M845ZZTDPH4QYJKTMH787AX7, t4) | none |
| 92 | 3 | Integrated circuit families and numbering (01M7TH1ZZ13TCM5YNT33TJ48G3, t43) | Inverting Amplifier Operation (01M7TH1ZT91WA9VG5A7D3RD58D, t24) | none |
| 93 | 3 | Distance to the set of matrices with a fixed rank (01M8ESE25M1PQTMYM52RFH2869, t5) | Unstructured Archive Management (01M7TPRFQME8FEZ7H72FJQ268V, t1) | none |
| 94 | 3 | Voltage division for biasing (01M7TH20Y2K6TV19P1NN9K9V4K, t53) | Microcontroller Project Development (01M7TH208ZHE2YDWJXAMZD3XC7, t8) | partly |
| 95 | 3 | High-level language for quantum computing (01M83Y8774T6BAFCXBJ7F6TAXQ, t4) | DIS architecture for LISP (01M8VBPEHCR5GTCK4TRFT69Y3H, t6) | none |
| 96 | 3 | Computational methods for transcript quantification and analysis (01M7T8HTHG759X0A1S91X0BZ6X, t8) | Role of noncoding RNAs in olfactory training (01M7SVW2M3KQSRZWQF21Y0DYK7, t21) | partly |
| 97 | 3 | Design Cycle Optimization (01M8MKQV53PZ5D8GH235YPCV4Q, t1) | Reward shaping for balancing individual and team goals (01M6Y2RTGEE4R7SYERPQNQW7GY, t26) | none |
| 98 | 3 | Quantitative group testing (01M8JCW4H6MGZJ3E2FAKSAGAT7, t70) | Integration Testing (01M8EENFMS2BSCVVA96T2H807S, t6) | none |
| 99 | 3 | Behavioral Data Acquisition and Feature Structuring (01M7SY4P9NZMDFQJZ5ACXARA5J, t2) | Model Card and System Specifications (01M6SST374G52470J579QK6WRQ, t41) | none |
| 100 | 3 | Highpass filters and higher-order topologies (01M7TH2140KQ18Y2K3BBRYZTC1, t175) | Traveling-Wave and Frequency-Independent Structures (01M7TH20B0F9N64XPEQN7WH76M, t4) | none |

**The owner's choice, 2026-12-04.** The agent recommended Increment B, the skill: no check built into the walk, and the skill gives an
agent the test and the mistakes the readings found. The owner answered: "go with your recommendation". So the way on is the skill, as
Goal 3 says when no model passes. Increment B follows, and this plan completes the candidate when B is done.

**Increment B, 2026-12-04, done.**
- *What changed:*
  - `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, in "How to read a route of each kind", after the sentence that a
    link is not proof. It gives the share of links that supplied anything in the random draw, about one in ten, across all closeness.
    It gives the test of a fit-together lead and the four mistakes the earlier readings found. It says a stated mark and a high
    closeness do not settle it, and that a lead which fails supplies nothing and may be named as a comparison, never as a provider.
  - `docs/specs/theme-walk.md`, "Built": what the skill says, and that no model judges the leads, because none passed the trial and the
    owner chose the skill.
- *Verification:*
  - the text was read back;
  - `python -m unittest tests.test_package.WalkSkillTests`: 34 tests, OK, none skipped;
  - the whole of `tests.test_package`: OK, with 108 skipped that need a workbench checkout;
  - `wb run code-work check`: no problems;
  - `git diff --check`: clean.
- *No test was added,* since the affected areas name only the skill and the spec.
- *Not run:* the package's approval and re-render in the project that installs it. That is the owner's, in a terminal. `wb verify`
  here refuses, because the package folder has no `package.json` in this repository.
- *Plan as a whole:* Increment A's recorded verification stands, since B changed none of its inputs. Every completion criterion is met:
  the set, the scores and provenance in the spec, the owner's reading and choice, and the skill. So the plan is `Completed`, which
  completes `theme-weave#fit-together-check`.
