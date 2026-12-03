# Let an agent walk the alike weave on request

Status: Completed
Created: 2026-12-03
Candidate: theme-weave#walk-alike
Specs: docs/specs/theme-walk.md, docs/specs/weave.md

## Goal

An agent in its home field asks the walk for `--kind alike` and gets the themes of a similar subject one step from its starting themes,
in the walk's usual output. Same mechanism stays the default. The skill `walk-from-themes` says when to take alike: for the neighbourhood
of its own field, not for leads from distant fields. A short run on the owner's library shows how the walk's lanes and its ordinary set
sort the alike links, so that the owner can decide whether either needs a rule of its own for this kind.

## Why

At `aebea2e` the alike weave is built and kept current by the idle window, but only the owner can read it, through
`theme-links show --kind alike`. The walk refuses the kind: `walk.KINDS` names the other three, and the `kb` helper's `WALK_KINDS` and the
skill follow it (`engine/tests/test_package.py` keeps them equal). The roadmap meant alike as a reference for an agent in its home field
(theme-weave#theme-links-alike), and the weave spec had said it would not be walked *by default*, which leaves walking it on request.

## Scope

- **The engine.**
  - `engine/kb/walk.py` takes `alike` as a fourth kind, in its own list `walk.KINDS`, with the rules of the choices below: one step at
    every level, `why` showing the two summaries, and nothing else that differs from same mechanism. Its texts that speak of three kinds
    or of the levels' steps without the exception are corrected: the module docstring (the levels), the comment on `KINDS`, and the
    docstring of `build_graph` ("a kind outside the three").
  - `engine/kb/__main__.py`: the `theme-links` help (which says alike is "not walked"), and the `theme-walk` help of `--kind`, `--level`
    ("narrow (1 step), medium (2), wide (3 ...)") and `--steps`, each with alike's one step.
  - `engine/kb/weave.py`: the text `ABOUT_ALIKE`, which `theme-links show --kind alike` prints as `about` and which every alike lead's
    `explain` points to, says the kind "is not walked"; and the comment on `ALIKE`. Both say instead that it is walked on request, one
    step. No behaviour of the weave changes.
- **The helper.** `package/kb/helper/kb`: `WALK_KINDS`, and both usage texts (the module docstring and `USAGE`), name `alike`. The helper
  keeps checking `--steps` from 1 to 3 for every kind; the engine refuses more than 1 for alike.
- **The skill.** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`: when to take alike, that it walks one step, and that its
  leads are of the agent's own field; the sentence that alike is not walked goes.
- **The tests** that pin the refusal are turned round:
  - `engine/tests/test_walk.py`: `WalkKindsOfItsOwnTest`; the command test that expects "invalid choice" for `--kind alike`; the tests that
    expect `build_graph` and `select` to refuse alike; and the test of `theme_walk` that raises today only because the fixture has no alike
    weave file, which is rewritten to refuse for the reason its name gives (a kind outside the walk's list, with a stand-in kind).
  - `engine/tests/test_package.py`: the helper's good and refused kinds; the `USAGE` literal; the skill's literal command line; the check
    that every kind of `walk.KINDS` appears in backticks in the skill; the skill's `[--kind <WALK_KINDS>]`; and the phrases the skill must
    hold ("the alike kind", "is not walked" go, the new ones come).
  - `engine/tests/test_weave.py`: `test_the_help_names_the_fourth_kind`, which asserts "not walked" in the help, and a test that
    `ABOUT_ALIKE` no longer says it.
- **The texts.**
  - `docs/specs/theme-walk.md`: its Scope (the kinds), the non-goal on kinds, the command's synopsis, the table of levels (alike's one
    step), the behavior, the output and the criteria.
  - `docs/specs/weave.md`: the `[proposed]` entry "Built, the weave of *alike*", which says the kind is not walked and that the idle
    window repairs it "after the three walked weaves".
  - `engine/README.md`: the alike section ("`theme-walk --kind alike` is refused"), and the walk's paragraph ("a kind outside the three",
    "a `--kind` that is not one of the three words", the engine's synopsis and the helper's `[--steps 1-3]`).
  - `README.md`: the line that says alike is not walked.
  - Rewriting the walk spec's non-goal and the weave spec's "not walked" is within the candidate's boundary ("the kind in the walk, the
    helper and the skill"), so this plan's approval covers that change of the specs' direction.
- **A run on the owner's library,** read only: the questions of the earlier walk run's three problems, walked at alike.
- **The roadmap.** The candidate `theme-weave#walk-alike`, added on the owner's word on 2026-12-03, is committed with this plan, before A.

## Non-goals

- A route that mixes kinds, or a call that walks several kinds.
- Changing the alike weave: its bands, its slots, its floor or its third band (the owner's todo on the third band stays open).
- A command that shows a theme's links outside the walk.
- Tuning the lane threshold, the caps, the levels or the rule of the ordinary set, for alike or any kind. Increment B measures; a change
  is a later plan the owner decides on.
- Walking alike more than one step. A later plan, if B and the owner's use show it is wanted.
- Installing the package in the owner's projects. That stays with the owner.
- The roadmap's other candidates. `walk-other-kinds` says alike is not walked; it is left as written, since it records that candidate's
  boundary.

## Assumptions and constraints

### Choices made by the drafter, which the owner confirms with the approval

1. **Never the default.** A call without `--kind` walks same mechanism, as now, and its output does not change. Alike is walked only
   when the agent names it.
2. **One step, at every level.** A walk of alike follows the links of its starting themes and stops. Two steps chain one likeness onto
   another (A like B, B like C) and drift, and at the weave's third band, which sits just under the nearest band's edge, a second step
   mostly lands on links that the owner's reading of 2026-12-03 found unhelpful.
   - The steps of alike run from 1 to 1. A call with `--steps 2` or more and `--kind alike` is refused, with a message that names the
     kind and its one step.
   - With no `--steps`, a walk of alike takes 1, and `defaults_used` lists `steps` as for any kind.
   - `reached_by_level` counts each level at one step for alike, so the header never reports a reach the walk cannot offer.
3. **What the levels do at one step.** Alike has links only in the third and the nearest band. At one step:
   - `narrow` and `medium` give the same leads: each takes a theme's 3 strongest links, and narrow's bands (2 and 3) are all of alike's.
   - `wide` takes all of a theme's links, at most 6.
   The plan states this and a test pins it, rather than giving alike levels of its own.
4. **What a lead shows.**
   - A step shows its closeness and its band, and nothing more, as for same mechanism: an alike link carries no extra number.
   - `why` shows the **summaries** of the theme before the lead and of the lead, the texts the link matched. Today the walk's fallback
     branch shows the methods, which would be wrong for alike.
   - `explain` carries `--kind alike`. The header's starting themes carry no `matched`, which stays a mark of fit together.
5. **"Linked" is as for the symmetric weaves.** A theme is linked when it has a link in the weave.
6. **Lanes, caps, the threshold and the ordinary set are unchanged.**
   - A lead goes to follow through when its one link is at 0.66 or more, and to exploration otherwise. In the alike weave the median of
     the nearest band is 0.6626, so about half of those links reach follow through, and the exploration lane holds the rest of the
     nearest band and the third band.
   - The walk sorts a lead that an ordinary search of the question also returns after one that it does not, and notes when everything
     reached is in that set. That suits leads from other fields; for the home field the ordinary search may return many of the same
     themes. The earlier run of the three walked kinds had none of 108 leads in the ordinary set.
   - **The order of the exploration lane.** The lane sorts its leads farthest band first (`last_band` ascending), after the ordinary-set
     mark. At one step, every third-band lead of alike therefore comes before every nearest-band lead under 0.66, though the third band
     is the part the owner's reading found mostly unhelpful. The plan keeps this order, which is the same for every kind; the owner
     weighs it with the approval, and B counts what it puts in the lane.
   - B measures all three, and a rule for alike would be the owner's, later.
7. **The lists.** `walk.KINDS` becomes the four kinds, alike last, and stays a list of its own: a kind the weave learns later is still not
   walked until this list names it, and the test of that keeps a stand-in fifth kind. The helper's `WALK_KINDS` is the same four, which
   `test_package` checks.

### What the code holds (at `aebea2e`)

- `walk._kind` refuses a word outside `walk.KINDS` before `weave._kind`; `build_graph`, `select` and `theme_walk` call it.
- `walk._check(level, steps, limit)` takes the most steps from `LEVELS[level]["steps"]` and knows no kind; `select` computes
  `reached_by_level` with each level's full steps; `routes` caps the depth at the level's steps.
- Branches by kind: `_step_extra`, `_why` and `_route_step` test `same-problem` and `weave.FIT`; `select` (`weakest_given`) and
  `_start_shown` test `weave.FIT`; `_lead_shown` tests `weave.FIT` and, for `explain`, `weave.KIND`. Anything else falls to same
  mechanism's form. `_why`'s fallback shows the methods. `build_graph` treats every kind but fit together as symmetric. An alike link
  carries no extra number (`weave._link_columns`), so `_extras("alike")` is 0.
- `weave.ABOUT_ALIKE` and the comment on `weave.ALIKE` say the kind is not walked; `test_weave` asserts "not walked" in the `kb --help`
  text.
- `weave.read`, `weave.judge` and `weave.link_hint` take `alike` (plan `2026-12-03-link-themes-of-similar-subject-as-a-reference`).

### Constraints

- An edit of `engine/kb` voids the crawl approval. A is built in a worktree, copied to the main tree and committed there (the commit
  helper refuses a worktree), and the owner approves the crawl again once, in a Terminal.
- B sends its questions to the embedding model on the owner's network (`ned`), in the clear. It runs only on the owner's word, after
  `wb run ask-ollama check`.

## Completion criteria

1. `theme-walk --kind alike` gives leads one step from the starting themes, through the engine and through the `kb` helper; a call without
   `--kind` gives the same output as at `aebea2e`.
2. `--kind alike` with `--steps` above 1 is refused with a message that names the kind; with no `--steps` it walks one step and says so in
   `defaults_used`; `reached_by_level` counts one step for alike.
3. At one step, narrow and medium give the same leads for alike and wide gives all of a theme's links, as a test shows.
4. `why` of an alike lead shows the summaries of both themes; a step shows closeness and band only; `explain` carries `--kind alike`.
5. `walk.KINDS`, the helper's `WALK_KINDS` and the skill name the same four kinds, and a kind the weave knows that the walk's list does
   not name is still refused.
6. The skill, the help texts, the `about` that `theme-links show --kind alike` prints, both specs and both READMEs say alike is walked on
   request, one step, and what it is for; none says it is not walked.
7. B's measured entry in the walk spec records, for alike on the owner's library, the leads per lane, the share of exploration leads from
   the third band, the share of leads in the ordinary set, and the leads that join books of the same title, with its provenance.

## Increments

### Increment A — The walk, the helper and the skill take alike, one step

**Outcome:** criteria 1 to 6.
**Dependencies:** none.
**Affected areas:** `engine/kb/walk.py`, `engine/kb/__main__.py`, `engine/kb/weave.py` (two texts), `package/kb/helper/kb`,
`package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `engine/tests/test_walk.py`, `engine/tests/test_package.py`,
`engine/tests/test_weave.py`, `docs/specs/theme-walk.md`, `docs/specs/weave.md`, `engine/README.md`, `README.md`. One commit, because `test_package` compares the
helper's and the skill's kinds with `walk.KINDS`, so neither can change alone.
**Steps:**
1. In a worktree, write the tests first and see them fail:
   - `walk.KINDS` is the four kinds, alike last; a stand-in fifth weave kind is still refused by `build_graph`, `select` and `theme_walk`.
   - For alike: `--steps 2` refused with a message naming the kind; no `--steps` gives 1 in the result and `steps` in `defaults_used`;
     `reached_by_level` at one step for every level.
   - On a fixture of alike links in bands 2 and 3: narrow and medium give the same leads; wide gives all of a theme's links.
   - `why` of an alike lead holds the two summaries and no method; a step has no `method_closeness`, `given`, `provider` or `needer`;
     `explain` ends with `--kind alike`; the header's starts have no `matched`.
   - The default kind's output on the existing fixtures is unchanged.
   - `test_package`: `alike` leaves the helper's refused kinds; the helper passes `--kind alike`; the skill holds the new phrases on when
     to take alike and its one step, and no longer "is not walked".
2. Make them pass: the kind in `walk.KINDS`; a kind-aware most-steps in `_check` and in `select`'s `reached_by_level`; an alike branch in
   `_why`; the help texts; `ABOUT_ALIKE` (which must still name the summaries and must not hold the word "method", as a test of
   `test_weave` asserts) and the comment on `ALIKE`; `WALK_KINDS` and the helper's two usage texts; the skill's section on
   the kind, with each kind in backticks.
3. Make the deliberate breaks the project uses after tests pass: each single change of the new code is made and reverted, and every one
   that no test catches is recorded and either caught by a new test or argued equivalent in the Result.
4. Write the texts of the Scope.
5. Run the verification. Review with the `reviewer` agent.
6. On the owner's word, copy the changed files to the main tree, compare each with the worktree's byte for byte, run the verification
   again there, and commit with the trailer `#A`. Tell the owner the crawl approval is void until they approve it again.
**Verification:** in the worktree, and again in the main tree after the copy, with the main tree's `engine/.venv/bin/python` (a worktree
has no `.venv` of its own): `-B -m unittest engine.tests.test_walk engine.tests.test_weave`, and, with `KB_WORKBENCH_CHECKOUT` set as the
project documents, `engine.tests.test_package`; then `wb run code-work check`. These are the modules that hold the walk, the weave's two
texts and their help test, the helper and the skill.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-let-an-agent-walk-the-alike-weave-on-request#A`.

### Increment B — Three questions walked at alike on the owner's library

**Outcome:** criterion 7: the owner sees what alike offers through the walk, and how the lanes and the ordinary set sort it.
**Dependencies:** A, and the owner's word to send the questions.
**Affected areas:** `docs/specs/theme-walk.md` (a measured entry), the plan's Result.
**Steps:**
1. **Check the model first.** Run `wb run ask-ollama check`. If the embedding model does not answer, stop and tell the owner.
2. **Fix and hash the questions before any call.** Use the three questions of the earlier walk run (problems 1, 2 and 5 of 2026-11-14) if
   a copy whose sha256 is `4d30403b587b7de73077c18cc1921182be34f06d06ca9f125a897d9e5156fdd0` is found; otherwise write three in general
   terms for the same problems and say they are new. Keep them outside the repository.
3. **Run the walk for each question at `--kind alike`,** level wide and the other settings at their defaults, read only: 3 calls, 3
   questions sent to the embedding model on the owner's network, in the clear. Then, for comparison, the same three at narrow (no more
   questions are sent if the script reuses the search; if it cannot, 3 more, and the Result says so).
4. **Record,** by a script outside the repository whose hash is recorded before it runs:
   - the starting themes and the leads per lane; the counts passed over and held back;
   - the exploration leads from the third band, and from the nearest band under 0.66;
   - the leads in the ordinary set, and the notes the walk gave;
   - the leads that join two books of the same title;
   - the time of each call and the largest reply.
5. **Write the measured entry** in the walk spec, with the versions, the commit, the hashes and the conclusion. It puts any setting that
   looks wrong for alike to the owner as a question, not a change.
6. **Review.**
7. **On the owner's word,** commit with the trailer `#B`.
**Verification:** the run as recorded, and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-let-an-agent-walk-the-alike-weave-on-request#B`.

## Verification for the plan as a whole

A's recorded run of `test_walk`, `test_weave` and `test_package` stands unless B changes the engine, which it does not; B changes only documents, so
`wb run code-work check` is rerun and nothing else.

## Risks and sensitive actions

- **The crawl approval.** A edits `engine/kb`, so the crawl stops being approved until the owner approves it again in a Terminal.
- **Questions leave the machine.** B sends 3 to 6 questions to the embedding model on `ned`, in the clear, on the owner's word.
- **Agents in the owner's projects** get alike only when the package is installed there again, which is the owner's (a todo already
  holds it). Until then they keep the version that refuses it.
- **An agent may take alike when it wants other fields.** The skill's text is the only guard; B's run shows what such a mistake returns.

## Review record

### Plan review, round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: one blocking finding. The reviewer checked the plan's claims about steps, levels, `reached_by_level`, `_why`'s fallback, the
extras of an alike link, `explain`, `matched` and choice 3 against the code and found them true, and found the candidate's boundary kept.
- **F1 (blocking): A would rewrite the `theme-links` help, which a test in `test_weave` pins with "not walked", and `weave.ABOUT_ALIKE`,
  printed by the command every alike lead's `explain` names, says the kind is not walked; A did not run `test_weave`.** Applied: the two
  texts of `weave.py` and the test are in the Scope and A, `test_weave` is in A's verification, and criterion 6 covers the `about`.
- **F2 (not blocking): four tests of `test_walk` that depend on the refusal were not named, one of which would keep passing for another
  reason.** Applied: named, and that one is rewritten to test what its name says.
- **F3 (not blocking): the literals of `test_package` and the helper's two usage texts were not named.** Applied.
- **F4 (not blocking): stale texts not listed** (the walk's docstrings and help of the levels and steps, the engine README's phrases, the
  walk spec's Scope, synopsis and table of levels, the weave spec's "three walked weaves"). Applied.
- **F5 (not blocking): the list of branches by kind was inexact.** Applied.
- **F6 (not blocking): A did not run its verification again in the main tree after the copy.** Applied, with the byte comparison, and the
  verification names the main tree's Python, since a worktree has no `.venv`.
- **F7 (not blocking): the exploration lane puts alike's third-band leads before its nearest-band leads under 0.66, which the plan did not
  say.** Applied: stated in choice 6 for the owner to weigh, and counted by B.
- **F8 (not blocking): the uncommitted roadmap candidate had no planned commit.** Applied: it goes in the plan's commit.

### Plan review, round 2 of 3 (the same `reviewer` agent; 2026-12-03)

Outcome: no blocking findings; every finding of round 1 resolved, checked against the code and the tests.
- **R2-1 (not blocking): the verification of the plan as a whole named two test modules, not three.** Applied.
- **R2-2 (not blocking): a test of `test_weave` asserts that the `about` of alike names the summaries and does not hold "method".**
  Applied: A's step 2 says so.

### Increment A, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking findings. The reviewer found choices 1 to 7 met in the code, the default kind unchanged (the test against an
independent reference walk is the same in both trees), and only A's twelve paths changed.
- **F1 (not blocking): the cap of 3 leads of one start in a lane holds alike's nearest-band leads under 0.66 back, not only after the
  third band's.** Applied as text: the walk spec, the skill and this Result say so, and B counts `held_back.start`. The cap and the lane
  order are not changed (non-goals); the owner decides after B.
- **F2 (not blocking): `AlikeWalkTest` stood after the module's `unittest.main()`.** Applied: moved above it.
- **F3 (not blocking): the test of the default kind beside an alike weave checked only the header.** Applied: it now compares a whole
  walk with and without the alike weave file.
- **F4 (not blocking): the skill's description, its reading of `why`, of a null `ordinary_rank` and its advice to widen did not fit
  alike.** Applied.
- **F5 (not blocking): the engine README's walk paragraph listed three kinds, three levels' steps for every kind and no `why` of alike.**
  Applied.
- **F6 (not blocking): two phrases of the walk spec.** Applied.
- **F7 (not blocking): a comment in `weave.py` on repairing "the walked weaves" first.** Deferred: outside A's two texts of `weave.py`;
  on the owner's todo list.
- **F8 (not blocking): a test tied `walk.KINDS` to `weave.KINDS`, against choice 7.** Applied: it checks the order and membership only.
- **F9 (not blocking): a doubled "or" in the `--kind` help.** Applied.

### Increment B, review round 1 of 3 (a new `reviewer` agent, read only; 2026-12-03)

Outcome: two blocking findings. The reviewer checked every figure of the entry against the output and found them matching, and found the
questions put to the owner as questions.
- **F1 (blocking): the time of a walk left out the search, unsaid, beside whole calls of 67 to 70 seconds.** Applied: the entry and the
  Result say the time is without the search. Measuring whole calls would send the questions again, which the owner has not asked for.
- **F2 (blocking): the embedding model and its host were not named.** Applied: `embed-qwen`, `qwen3-embedding:4b` on `ned`, read from the
  config after the run, which sends nothing.
- **F3 (not blocking): the Result gave the range of narrow's exploration leads as 0.59 to 0.65 "where it had any".** Applied: 0.59 to
  0.66, and the third question's two third-band leads.
- **F4 (not blocking): the counts passed over were not recorded.** Applied as a stated limit; not measured again.
- **F5 (not blocking): no limits stated, an inference stated as a finding, and "stronger" meaning closeness.** Applied, and the ordinary
  set of `narrow` is put beside the question of defaulting to it.
- **F6 (not blocking): no hash of the output and no generation of the weave.** Applied: the output's sha256, and the weave's generation 1,
  built at 20:25Z and the same after the run.

### Increment B, review round 2 of 3 (the same `reviewer` agent; 2026-12-03)

Outcome: no blocking findings; every finding of round 1 resolved, the figures still matching the output.
- **Not blocking: a gloss of "stronger" that no longer had a word to refer to.** Applied.
- **Not blocking: the entry did not say the model was read from the config after the run.** Applied.
- **Not blocking: "every walk read it" rested on the build time and on a repair raising the generation, unsaid.** Applied: the entry
  says both.

### Codex review (the review engine, `wb run review-engine`; its own record is kept beside this plan)

- Round 1 of 3 (gpt-5.6-terra, profile standard; 2026-12-03): converged with no findings: "No material issues found. The plan aligns
  with the walk-alike roadmap candidate and identifies the necessary updates to both named specs."

## Deferred work

- **A rule of the lanes or of the ordinary set for alike,** if B shows the follow-through lane or the ordinary set sorts alike's leads
  badly. The owner's decision.
- **Walking alike more than one step.**
- **The third band of alike** (the owner's todo).

## Result

### Increment A (the walk, the helper and the skill take alike, one step; built in a worktree on 2026-12-03, committed from the main tree)

- **Tests first.** The new and changed tests were run before the code and failed: `test_walk` 21 failures and errors, `test_package` 6,
  `test_weave` 1.
- **The code.** `walk.KINDS` holds alike, and `ONE_STEP` names it. `_most_steps(level, kind)` gives `_check` and `reached_by_level`
  their most steps, so a walk of alike takes one step at every level and refuses more with "a walk of alike takes one step at every
  level: the steps are 1". `_why` has an alike branch with the two summaries. The help texts, `ABOUT_ALIKE`, the comment on `ALIKE`, the
  helper's `WALK_KINDS` and two usage texts, and the skill follow.
- **Found while testing:** at one step a start shows at most 3 leads in each lane (`PER_START`). The exploration lane sorts the third band
  first, so a start with three third-band links holds its nearest-band leads under 0.66 back (`held_back.start`), unless they are in the
  ordinary set. The test of the levels counts it; the walk spec and the skill say it; B measures it.
- **Verification**, in the worktree with the main tree's `engine/.venv/bin/python` (Python 3.15.0, numpy 2.5.4), after the review's
  fixes: `-B -m unittest engine.tests.test_walk engine.tests.test_weave` 462 tests OK; `engine.tests.test_package` with
  `KB_WORKBENCH_CHECKOUT` set, 171 OK.
- **Deliberate breaks:** 15 single changes of the new code (the list of kinds, `ONE_STEP`, `_most_steps` twice, the kind passed to
  `_check` by `select` and by `theme_walk`, the reach, the refusal's words, three of `_why`'s alike branch, `ABOUT_ALIKE`, the help, the
  helper's list, the skill's line), each made, the walk, weave and package classes that bear on it run, and the file restored and checked
  by sha256: **15 caught**.
- **In the main tree**, on the owner's word: the 13 files copied and each compared with the worktree's byte for byte; the same
  verification run again there, 462 and 171 tests OK; `wb run code-work check` found no problems. The crawl approval is void until the
  owner approves it again. The owner approved it again on 2026-12-03 (approval `428e3512…`, whose fingerprint matches the engine's,
  `91c00875…`, with A). Committed as `723f949`.

### Increment B (three questions walked at alike on the owner's library; run on 2026-12-03 at `723f949`)

Started on the owner's word, after the owner was told that 3 questions go to `ned` in the clear.
- **Step 1.** `wb run ask-ollama check` answered: `ned`, plain HTTP on the owner's network, unauthenticated, with the embedding models listed.
- **Step 2.** The questions file of the run of the three kinds was found, and its sha256 matched the recorded
  `4d30403b587b7de73077c18cc1921182be34f06d06ca9f125a897d9e5156fdd0`, so its three questions were reused. The script was hashed before it
  ran: `2a73719e2596eee0bc7a828af771bc7351b3630734510bc330ba13dbf5fc57eb`, which stopped at the search's check of the queries before
  anything was sent (it passed the file's entries, each a problem and a question, and not the questions); then, corrected,
  `4dac05aa4b402a0193d1e41f49eebaf39dd9a5842fad9d39a29fcce9dd8a4e60`.
- **Step 3.** Each question was searched once and its results reused for the walk at `wide` and at `narrow`, so 3 questions were sent and no
  more. All 6 walks ended normally, read only, with the crawl approved.
- **Steps 4 and 5.** The measured entry is in `docs/specs/theme-walk.md`, under "Built". In short:
  - at `wide` the exploration lane was 4 third-band leads at 0.42 every time, and the cap of one start held 0, 4 and 5 leads back;
  - at `narrow` the exploration lane held nearest-band leads (0.59 to 0.66), and for the third question also two third-band leads at 0.42;
  - the ordinary set held 6 and 10 of 12 leads for the first question and almost none for the others;
  - no lead joined books of the same title;
  - 22,275 of 22,932 themes have three third-band links, and half the nearest-band links are under 0.66.
  It puts three questions to the owner and changes no setting. The time of a walk is without the search, which ran once for each question
  before its two walks. The model (`qwen3-embedding:4b` on `ned`), the weave's generation (1 throughout) and the output's hash are recorded
  in the entry; the counts the search passed over were not recorded, which the entry says.
