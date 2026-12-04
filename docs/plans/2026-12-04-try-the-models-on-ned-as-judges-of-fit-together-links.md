# Try the models on ned as judges of fit-together links

Status: Proposed
Created: 2026-12-04
Candidate: theme-weave#fit-together-check
Specs: docs/specs/weave.md, docs/specs/theme-walk.md, docs/specs/models.md

## Goal

Two readings by a model of another vendor, given by the owner, found that the links of the weave of *fit together* match words, not
needs (`docs/specs/weave.md`, the measured entries of fit together of 2026-12-02 and 2026-12-04). The candidate
`theme-weave#fit-together-check` asks first whether the models on `ned` can tell the two apart, before a check is built into the walk.

When the plan is done:

1. Each chat model the engine lists has judged the same set of 23 links whose verdict is already on record: whether the provider
   supplies what the needer needs, in part, or not at all, with one sentence.
2. The spec records, for each model, its agreement with the verdicts on record, its result on the two links that read "source" in two
   meanings, its agreement without the three links whose provider is a bibliography or a biography, its share of usable answers, and
   how long a call took. The owner has read every answer in full.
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

- **The trial set**, all links whose verdict is on record (below, "The trial set"): 23 links in all.
- **A prompt** that gives a model the two themes, a parser of its answer, and scratch scripts that run the trial through the engine's
  own `models.call`.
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
- **Cloud models,** and any model the config does not list.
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
- **The three links whose provider is a bibliography or a biography** are 1, 3 and 5.
- **Where the texts come from.** These pairs are judged on their themes' current texts, by these keys, whether or not the link is
  still in the weave. The crawl's idle window may have rebuilt the weave since generation 5. The texts are the ones the reading saw,
  unless a theme was remade, which step 1 checks.

**The links named by the reading of 2026-12-02** (`docs/plans/2026-12-02-link-what-one-theme-provides-to-what-another-needs.md`, step
4): 13 links.

| Named by the reading | Links | Label |
|---|---|---|
| Pgx and Crazy Stone into the game simulation platform | 2 | *fit* |
| Agent-based modelling out to cooperation between communicating agents and to economic actors | 2 | *fit* |
| AI agents and robot behaviour into agent-based modelling | 2 | *fit* |
| Out-of-order execution into instruction-level parallelism | 1 | *fit* |
| Wireless networking out to the mobile dialog system | 1 | *fit* |
| Molecular simulation and force fields into synaptic plasticity | 2 | *partial* |
| Operating-system development and exokernels into network-level fault injection | 2 | *partial* |
| The given link, thermal printer mechanisms into conductive ink technology | 1 | *none* |

- **The split.** For the line, *fit* and *partial* count as "supplies something" and *none* as "supplies nothing". That gives 12 links
  that supply something and 11 that supply nothing. A model that answered "none" to every link would agree on 48 percent of them, and
  one that answered "supplies" to every link on 52 percent.
- **How the pairs of 2026-12-02 are found.** The record gives paraphrases, not titles, and the weave file it was read in is gone.
  - A pair is kept only if exactly one pair of themes in the current library has titles that match the record's words, joined by a
    link in the stated direction in the current weave of fit together. The given link is exempt from the link in the current weave,
    because its themes are named exactly and a given link depends on what else the weave holds.
  - Its two themes must also pass step 1's check of their texts, so that they are the ones the reading saw.
  - The owner sees the resolved set, every pair with its titles and texts, and confirms it before any call.
- **All 23 or none.** The line and the ways on hold only for the whole set of 23. If any link of either reading fails to resolve or
  fails step 1's check of its texts, the trial stops before any call, and the plan records which links failed and why. Going on with a
  smaller set changes what the candidate's trial is, so it is the owner's direction, given as a new approval of a revised plan.
- **The candidate's set.** The candidate names the links whose verdict is on record (the owner corrected an earlier count of 20 on
  2026-12-04). The two readings name 22 links one by one, and the given link of 2026-12-02 is the 23rd: a rejection on record that is
  not between one-half themes.

## Assumptions and constraints

- **The verdicts on record are the ground truth, and they are imperfect.**
  - They are one reader's.
  - The links named on 2026-12-02 were those that reader found notable, not a random draw.
  - All "supplies something" labels come from links between themes with both halves.
  - Most "none" labels come from links that touch a theme with one half. That half is not shown to a model.
  - The ordinary rejections of 2026-12-02, other than the given link, are not recorded one by one, so they cannot be in the set.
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
- **The line for a model to pass**, set here, before the run. The denominator is always all 23 links of the set as confirmed in step 1,
  and every link without a usable answer counts as a disagreement: one that cannot be parsed, one whose
  call failed, timed out or was not made. A model passes when all of the following hold:
  - it agrees with the verdict on record, as "supplies something" (*supplies* or *partly*) or "supplies nothing" (*none*), on at least
    80 percent of the links;
  - it still agrees on at least 80 percent with links 1, 3 and 5 left out, so that it does not pass by spotting bibliographies and a
    biography;
  - it answers *none* for both "source" links, 1 and 3;
  - it gives a usable answer for at least 90 percent of the links.

  Passing says only that the model agrees with one reader on a small, biased set. The owner reads the answers before choosing.
- **The run.**
  - The models are on `ned`, the owner's server, reached over plain http on the owner's network, so the texts of the themes travel in
    the clear. Before any call, `wb run ask-ollama check` is run. Nothing is sent before the owner's word to run the trial.
  - Each model first gets one warm-up call on a made-up pair (no text of the library). The warm-up loads the model and is in no score
    or timing.
  - Then the model gets the 23 links, one call each, about 96 calls in all, each call's seconds recorded.
  - Each call has its entry's own time limit from the config.
  - A model whose calls fail three times in a row is stopped, and its links not yet called count as failures.
  - Each model has its own budget of 25 minutes, so that a slow model costs no other model its links. At the end of its budget, its
    calls not yet made count as failures. The whole run is at most 100 minutes.
  - The crawl is paused by `crawl.stop` for the run, on the owner's word, so that its idle window does not share `ned` and change the
    timings. It is resumed after.
- **No schema.** A schema needs a file under `engine/kb`, which is out of scope. The usable share and the timings may differ from a
  later check that uses one, and the entry says so.
- **Scratch scripts** are fixed and hashed before they run. They read the library read only and write only their logs. Nothing tracked
  points to them except by hash.
- **What is tracked.** The spec's entry records figures, labels and verdicts, and quotes no model's sentence. The answers are shown to
  the owner in the session, not written into a tracked file.

## Completion criteria

1. The trial set of 23 links as confirmed by the owner, with each pair's label, is in the plan's Result.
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
1. Resolve the trial set:
   - the ten links of 2026-12-04, by the keys above;
   - the pairs of 2026-12-02, as "The trial set" says;
   - check every theme's texts: record its version id, and it passes only if it is at theme generation 1 and its book has no version
     with themes other than that one, so that neither a remade theme nor a new version of the book has changed what the reading saw.

   Write the set to a scratch file, hash it, and show it to the owner in full: titles, summaries, provides and needs, label. Go on
   only when the owner confirms it.
2. Write the prompt and the parser, and hash them. Try the parser on made-up answers, with no call to any model:
   - well formed, read as usable;
   - with text around the JSON, an extra key, an unknown verdict, an empty or overlong sentence, an overlong reply, or not JSON, each
     read as unusable;
   - and a prompt built from a made-up theme whose text holds an instruction, which stays inside its marked block.
3. Run `wb run ask-ollama check`. On the owner's word, with the crawl paused, run each model (warm-up, then the set) through
   `models.call` under the run's limits, recording each answer, its parse and its seconds. Resume the crawl.
4. Score each model against each part of the line, and record the measured entry in the spec.
5. Show the owner every answer in full, by link: the two themes, the verdict on record, and each model's verdict and sentence. Then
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

- **Sent to `ned`:** the titles, summaries, provides and needs texts of up to 46 themes of the owner's library go, in the clear, to the
  owner's server on the owner's network. This is on the owner's word, after `wb run ask-ollama check`.
- **The crawl is paused** for the run, at most 100 minutes, on the owner's word, and resumed after.
- **A small, biased set:** the result can mislead either way.
  - A model can score on surface features. The line's second part guards against one of them, bibliographies and a biography. It
    does not guard against another: with 1, 3 and 5 out, every *none* but one still touches a theme with one half, and every link that
    supplies something joins themes with both halves.
  - The owner reads the answers, not only the scores.
- **Model replies are untrusted text.** They are shown to the owner and not written into a tracked file.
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

**Left for the owner:** the word to pause the crawl and send the calls to `ned`; the confirmation of the resolved set.

## Deferred work

- A check in the fit-together walk, if a model passes and the owner chooses it: a plan of its own, naming the same candidate,
  resting on this trial.
- A trial on a random draw of links, read link by link by a reader of the owner's choosing, if this set's bias matters.

## Result

Empty until work starts.
