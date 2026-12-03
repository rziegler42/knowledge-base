# Let an agent walk the weaves of same problem and fit together

Status: Completed
Created: 2026-12-03
Candidate: theme-weave#walk-other-kinds
Specs: docs/specs/theme-walk.md, docs/specs/weave.md

## Goal

An agent asks the walk for the kind of link that fits its question:
- *same mechanism*, for other fields that work the same way (as now, and still the default);
- *same problem*, for other fields' methods for its problem;
- *fit together*, for themes that supply what its problem needs.

The walk reads the weave of that kind, says in its output which kind it walked, and reads and shows each kind's links as that kind
stores them. The `kb` helper passes the kind on. The skill `walk-from-themes` tells an agent:
- when to use each kind;
- how to read a fit-together route, which runs one way, from provider to need, at every step;
- to keep one kind across the rounds of a walk;
- that the *alike* weave is not walked.

## Why

At `ee56695` the walk reads only the weave of same mechanism. `walk.theme_walk` calls:
- `weave.read(weave.path_of(index_root))`, with the default kind;
- `weave.judge(...)` and `weave.link_hint(state)`, without a kind.

The header names `weave.KIND`.

The walk cannot read the links of the other two in any case. `build_graph` unpacks five numbers from each link, and a link of both
same problem and fit together carries six: the sixth is the closeness of the methods for same problem, and the mark `given` for fit
together (`weave._link_columns`). The helper offers no kind, and no skill names the two weaves.

They are built and repaired in every idle window, but only the owner, through `theme-links show --kind`, can see them.

## Scope

- **The engine.** `engine/kb/walk.py` and `engine/kb/__main__.py` take a kind (`--kind`, one of `weave.KINDS`; the default is same
  mechanism). The kind decides:
  - the weave read;
  - the rule of `weave.judge` for it, and so the warning's `next`;
  - the hint of `found_not_yet_linked`, through `weave.link_hint(state, kind)`;
  - the header's `weave.kind`;
  - which themes count as linked;
  - the direction of the steps;
  - what each step of a route shows, and what `why` shows;
  - the `explain` command.

  The command's help text names the kinds.
- **The helper.** `package/kb/helper/kb` checks `--kind` against the same three words and passes it in a fixed place. Its usage and
  docstring name it.
- **The skill.** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md` gains a section on choosing the kind and reading each,
  with the tests in `engine/tests/test_package.py` that pin it.
- **The texts.**
  - `docs/specs/theme-walk.md`: the non-goal that says only same mechanism is used, the behavior, the output, and the criteria.
  - The walk's paragraph of `docs/specs/weave.md`, and `engine/README.md`.
  - Rewriting the walk spec's non-goal is within the candidate's boundary ("a kind option ... and the skill's text"), so this plan's
    approval covers that change of the spec's direction.
- **A run on the owner's library,** read only: one question of each of three problems, at each kind. It records what each kind offers,
  which texts the fit-together starting themes matched on, and how each kind's links lie against the lane threshold of 0.66.

## Non-goals

- A route that mixes kinds, or a walk of several kinds in one call.
- Walking *alike*, which does not exist and would not be walked by default (`weave.md`).
- Tuning the levels, the bands, the lane threshold or the caps for the new kinds. Increment C measures; a change is a later plan the
  owner decides on.
- A search of the themes by one text only (for example the needs). See choice 2.
- Judging links by a model.
- Installing the package in the owner's projects. That stays with the owner.

## Assumptions and constraints

### Choices made by the drafter, which the owner confirms with the approval

1. **The default stays same mechanism, and its output is unchanged except in two places.**
   - A call without `--kind` gives the same leads, lanes, counts, `explain` and texts as at `ee56695`. For the default kind, `explain`
     carries no `--kind`, as `weave._command` already leaves it out.
   - First change: `defaults_used` gains `"kind"` when none was given, as it lists the level, the steps and the limit now.
   - Second change: the command's help text is new.
   - `weave.kind` was always in the header and keeps its value.
2. **Fit together is searched from a starting theme back to what supplies its needs; every link of the route still runs from provider
   to need.**
   - This follows the candidate's outcome ("what supplies what its problem needs") and its reading of a route ("one way from provider
     to need"): the walk looks up a theme's providers, and the route shows each step as the provider's provides meeting the needer's
     needs, in the stored direction of the link.
   - A link runs from a theme that provides to a theme that needs (`weave.md`, "Direction"). The walk follows a theme's *incoming*
     links at every step: its providers, then what supplies their needs, and so on.
   - The starting themes are found by the same search as for every kind, which matches a theme on the closest of its seven texts. So a
     start may have matched the question on its summary or its method, and the walk then gives what supplies *that theme's* needs,
     which are near the question only as far as the theme is.
   - To let the agent and Increment C see this, the header of a fit-together walk gives for each starting theme the name of the text
     it matched on (`matched`).
     - The value is the field name the search result holds (`matched`, one of the seven texts).
     - For a start found by several questions, it is taken from the question that ranked it best.
     - It is `null` for a start given with `--from`, which comes from no search.
     - The other kinds' headers are unchanged.
   - A search by the needs text alone would match the question more closely. It is a change to the search, outside this candidate, and
     is deferred until C shows whether it is needed.
   - The outgoing direction (what the agent's theme could supply) is not offered either; it is deferred too.
3. **"Linked" follows the direction.**
   - For fit together, a theme counts as linked when it has incoming links. In the built weave every theme has one (`weave.md`, "The
     build"), so `skipped_without_link` is 0 for this kind in practice. The case of a theme with only outgoing links is tested on a
     fixture.
   - For the two other kinds, linked is as now.
4. **What each step and `why` show.**
   - *Same mechanism:* as now. The route steps show their closeness and band, and `why` shows the method of the theme before the lead
     and of the lead.
   - *Same problem:*
     - each step also shows `method_closeness`, so an agent sees how far the method differs;
     - `why` shows the problem of the theme before the lead and of the lead, the texts the link matched, then the method of each, so
       that the agent can see how they differ.
   - *Fit together:*
     - each step also shows its direction (`provider` and `needer`) and `given`;
     - `why` shows the needs of the theme before the lead and the provides of the lead, the texts the link matched;
     - `weak_link` says `given` when the weakest step is a given link.
5. **Given links walk like earned ones and fall in a lane by their closeness, marked `given`.**
   - A given link is gathered with no floor (`weave._give_incoming`, the owner's answer to 5a of 2026-12-02). How close they lie is not yet measured (C counts it), and a strong
     pair that missed an earned slot only because the provider's outgoing slots were full can be given at its full closeness, at or
     above 0.66.
   - So a route through a given link is in the follow-through lane when its weakest link reaches 0.66, as for any route. The step and
     `weak_link` say `given`, so the agent sees it.
   - No new lane rule is made. Increment C counts the given links at or above 0.66, and a rule for them would be the owner's, later.
6. **The rest is the same for every kind:** the levels, the bands, the lane threshold, the caps, the ordinary set, the counts of results
   passed over and the warning rule. Their numbers were guessed for same mechanism; C shows how they sit for the other two.
7. **The helper places `--kind` right after the launcher and before `--level`.** The engine's argument order becomes `--launcher`,
   `--kind`, `--level`, `--steps`, `--limit`, the refs, the questions. The helper's list of kinds is tested against `weave.KINDS`.

### What the code holds

- At `ee56695`:
  - `weave.read(path, kind)` and `weave.path_of(index_root, kind)` take a kind;
  - `weave.judge(..., kind=kind)` builds `next` with the kind's commands, which `warning_of(state)` then gives;
  - `weave.link_hint(state, kind)` takes one;
  - `weave._kind` refuses a word outside `weave.KINDS`, the three kinds;
  - a missing weave is refused by `weave.read` with the build command of its kind.
- A search result carries `matched`, a list holding the name of the field a theme matched on. The walk's `_page_keys` keeps only the
  keys today, so it must also keep and check that name.
- The step tuple `(closeness, band)` runs through `_followed`, `routes`, `_best` and `select`. Showing the method closeness or `given` on
  each step means carrying them through all four.
- `build_graph`'s rule that "a pair given twice keeps its first numbers" must not fold a fit-together link P→N into N→P. They are two
  links (`weave.md`, "Direction").
- The fixtures of `test_walk.WalkCase` make summary and method vectors only. The new kinds need fixtures with the problem, provides and
  needs vectors, after the fixtures of `test_weave.py`.
- The walk needs no numpy and sends only each question to the embedding model. That stays.
- **The output size.** The new step fields make a lead larger. The walk's size cap (`MAX_BYTES`) drops leads and counts them in
  `held_back.size`, so a walk of the new kinds may show fewer leads at a large limit. C records it if it happens.
- **Switching kinds between rounds.** A ref from a walk of one kind may be unknown in the weave of another (`unknown_refs`), and with
  `--from` give `from_refs_unknown`. The skill says to keep one kind across rounds.

### What it depends on

- **The crawl.** Increment A changes `engine/kb`, which voids the crawl approval. It is done in a worktree, copied into the main tree on
  the owner's word, and the owner approves the crawl again in a terminal.
- **The package.** The helper's tests need a workbench checkout, named by `KB_WORKBENCH_CHECKOUT`: the owner's checkout, read only for
  its kit. Without it, 100 of the package tests skip.

## Completion criteria

1. **The default:** a walk without `--kind` gives the same leads, lanes, counts, `explain` and texts as at `ee56695` for the same weave
   and questions. Only `defaults_used` gains `"kind"`.
2. **The kind option:**
   - `--kind same-problem` and `--kind fit-together` walk their own weave, with that weave's warning, hint and header kind.
   - A missing weave of a kind is refused with that kind's build command.
   - Any other value is refused before anything is sent, by the engine and by the helper.
3. **Each kind's links:**
   - A link of same problem or fit together is read whole; no number is dropped or taken for another.
   - A fit-together walk follows only incoming links.
   - A route shows each step's direction and `given`.
   - `weak_link` says `given` when it is one.
   - A route through a given link is in the lane its weakest closeness gives, like any route.
4. **What each lead shows:**
   - A same-problem route shows the closeness of the methods on each step.
   - Each kind's `why` shows the texts its link matched.
   - `explain` carries `--kind` for the two new kinds.
   - The header of a fit-together walk gives what each starting theme matched on, `null` for a start from `--from`.
5. **The helper and the skill:**
   - The helper passes `--kind` in its place.
   - The skill says when to use each kind, how to read a fit-together route, to keep one kind across rounds, and that alike is not
     walked.
   - The tests pin both.
6. **Run on the library:** the run of C is recorded with its provenance.

## Increments

### Increment A — The walk takes a kind

**Outcome:** criteria 1 to 4 in the engine. The texts of the walk spec, the weave spec and the README say so.
**Dependencies:** none.
**Affected areas:**
- `engine/kb/walk.py`, `engine/kb/__main__.py`;
- `engine/tests/test_walk.py`;
- `docs/specs/theme-walk.md`, `docs/specs/weave.md`, `engine/README.md`.
**Steps:**
1. **Tests first.** The new behavior is each seen to fail at `ee56695`:
   - *Same problem:* a fixture weave in which each link's method closeness differs from its closeness, and each is shown in its place.
     `why` shows the problems, then the methods of both.
   - *Fit together:*
     - a fixture with links one way only, in which the walk reaches a provider from a needer and never a needer from a provider;
     - a theme with only outgoing links is not a starting theme;
     - a given link is shown as given, in the route and in `weak_link`;
     - a route through a weak given link is in the exploration lane, and through a given link at or above 0.66 in the follow-through
       lane;
     - `why` shows the needs and the provides.
   - *The kind reaches every part:* the warning, the hint and the header each name the walk's kind, and a missing weave of a kind is
     refused with its build command.
   - *Refusal:* a kind outside the three is refused before the search is called.
   - *`explain` and `matched`:* `explain` carries `--kind` for the new kinds. The fit-together header gives `matched` for each start:
     the best-ranking question's field, `null` with `--from`. No other kind's header has it.

   Regression pins, which pass at `ee56695` and must keep passing:
   - the leads, lanes, counts and `explain` of the default walk on a fixture weave;
   - the default hint.
2. **Write the code.**
   - `build_graph` takes the kind's link shape, and a direction for fit together. It keeps both of two opposite fit-together links.
   - The step tuple carries the kind's extra number through `_followed`, `routes`, `_best` and `select`.
   - `starting_themes` takes the linked set of that walk and keeps `matched`.
   - `_lead_shown` builds `why` by kind.
   - `theme_walk` and the command take `kind`.
   - The `judge`, `link_hint`, `read`, `path_of` and header lines of `theme_walk` pass it.
3. **Deliberate breaks,** with the cached bytecode deleted and `-B`, the file restored after each and checked by hash. One break for
   each of these, and each must fail a test:
   - the default kind changed;
   - `explain` given `--kind` for the default;
   - fit together walked both ways;
   - fit together walked outgoing;
   - two opposite fit-together links folded into one;
   - the method closeness taken from the `given` column, or the reverse;
   - `given` dropped from `weak_link`;
   - `why` of fit together showing methods;
   - the weave of same mechanism read for another kind;
   - `judge` given no kind;
   - the hint fixed on same mechanism;
   - `--kind` missing from `explain` for a new kind;
   - a kind outside the three let through.
4. **The texts:**
   - the walk spec's non-goal, behavior, output and criteria;
   - the walk's paragraph of `weave.md`;
   - the README;
   - the help text of `theme-walk`.
5. **Review** by the `reviewer` agent, with its findings judged and recorded.
6. **On the owner's word,** copy into the main tree, verify there, and commit with the trailer `#A`. The owner approves the crawl again.
**Verification:** in the worktree:
`engine/.venv/bin/python -B -m unittest engine.tests.test_walk engine.tests.test_weave engine.tests.test_package.WalkSkillTests`.
Then the same without `-B` in the main tree, before the commit. `WalkSkillTests` reads `kb.walk`'s constants, needs no checkout, and
holds the skill's numbers to the engine.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together#A`.

### Increment B — The helper and the skill

**Outcome:** criterion 5.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb`, `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`,
`engine/tests/test_package.py`.
**Steps:**
1. **Tests first:**
   - the helper passes `--kind` after the launcher and before `--level` (the pinned argument order and the pinned call line updated);
   - the helper refuses any other word, its list of kinds equals `weave.KINDS`, and `--kind` joins the options that are not passed when
     not given;
   - the usage names the option;
   - the skill names the three kinds and when to use each;
   - the skill says each link of a fit-together route runs one way, from provider to need, and that the walk finds the providers of its
     starting themes' needs; what `given` and `matched` mean, to keep one kind across
     rounds, and that alike is not walked;
   - the skill's options agree with the engine's (`test_what_it_says_agrees_with_the_engine`, and the check of the helper's lists
     against the skill).
2. **Write the helper's check and the skill's section.** The skill tells the agent:
   - to choose the kind from what it is after: same mechanism by default, same problem when it wants other methods for its problem, fit
     together when it wants what supplies a need;
   - to say which kind it walked;
   - for fit together, to look at what each start `matched`, since a start that matched on its method gives what supplies that theme's
     needs;
   - to read the fit-together links as matched words of a provides and a needs, not proof that one supplies the other (`weave.md`, the
     reading of 2026-12-02).
3. **Deliberate breaks:**
   - a kind passed out of its place;
   - a fourth word let through;
   - the direction of fit together said the other way in the skill;
   - the advice to keep one kind across rounds removed.

   Each must fail a test.
4. **Review.**
5. **On the owner's word,** commit with the trailer `#B`. The engine does not change, so the crawl approval stands. The owner installs
   the package again where it is used.
**Verification:** `KB_WORKBENCH_CHECKOUT=<the owner's workbench checkout> engine/.venv/bin/python -B -m unittest
engine.tests.test_package`, and the same without the variable.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together#B`.

### Increment C — One question of each kind on the owner's library

**Outcome:** criterion 6: the owner sees what each kind offers on the library, which texts the fit-together starts matched on, and how each kind's
links sit against the lane threshold.
**Dependencies:** A.
**Affected areas:** `docs/specs/theme-walk.md` (an entry of what was measured), the plan's Result.
**Steps:**
1. **Check the model first.** Run `wb run ask-ollama check`. If the embedding model does not answer, stop and tell the owner.
2. **Fix and hash the questions before any call.** Take three questions in general terms, one for each of the owner's problems 1, 2 and 5
   of 2026-11-14.
3. **Run the walk for each question at each of the three kinds,** with every other setting at its default (the level wide), read only.
   That is 9 calls, so 9 questions sent to the embedding model on the owner's network, in the clear.
4. **Record:**
   - each kind's starting themes, and for fit together what each matched on (from `matched` in its header; the other kinds' headers
     do not give it, and it matters only where the start stands for a need);
   - the leads per lane, and the counts of results passed over;
   - leads held back for size;
   - for fit together, the given links among the routes, and over the weave how many given links are at or above 0.66;
   - over each weave, by a script outside the repository whose hash is recorded, the share of links at or above 0.66 by band.
5. **Write the measured entry** in the walk spec, with the versions, the commit, the hashes and the conclusion. It names any setting that
   looks wrong for a kind, and whether fit-together starts matched mostly on texts other than the needs, as questions for the owner,
   not changes.
6. **Review.**
7. **On the owner's word,** commit with the trailer `#C`.
**Verification:** the run as recorded, and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands.
- **B** changes no engine file, so A's verification is not run again.
- **C** changes documents only.
- **If B or C leads to a change of `engine/kb`,** that is a new increment, with A's verification run again and the crawl approved again.

## Risks and sensitive actions

- **Untrusted input at a new place.**
  - `--kind` is text from the agent that reaches the engine. It is checked against the three words by the helper and by the command
    (`choices`, then `weave._kind`) before anything is read or sent.
  - It selects a file only through `weave.path_of`, which takes the name from a fixed table.
  - The helper runs the engine with no shell.
  - A security review of that surface is the owner's call, asked once.
- **The default output.** It changes only in `defaults_used`, which gains `"kind"`. Nothing an agent reads is removed.
- **What a fit-together lead means.**
  - The weave's links match words of a provides and a needs, not whether one supplies the other (the owner's reading of 2026-12-02).
  - A start found on another text gives what supplies that theme's needs.
  - The skill says both, so that an agent does not present a lead as a fit.
- **What is sent.** Increment C sends 9 questions to the owner's server, in the clear. The owner is told before it runs.
- **The crawl approval.** It is void after A's copy until the owner approves again.

## Review record

**The `reviewer` agent, round 1** (2 blocking findings, 14 not blocking). All applied in this text:
- 1, blocking: the plan said fit-together starts are the agent's needs, but the search matches a theme on the closest of its seven texts.
  Choice 2 now says so, the header gives `matched` for each start, the skill tells the agent, and C measures it. A search by the needs
  alone is deferred.
- 2, blocking: `why` was not covered for the new kinds. Choice 4 now says what it shows for each, with tests and a break.
- 3: fit together links carry six numbers, not seven; the Why is corrected.
- 4: the places in `theme_walk` that drop the kind are named in step 2.
- 5: the default's output is stated exactly: `explain` unchanged, `defaults_used` gains `"kind"`.
- 6: the default tests are regression pins, not tests that fail first.
- 7: step 2 names the functions that carry the step tuple, the fold of opposite links, and the fixtures.
- 8: given links in the lanes and `weak_link`, and what linked means for fit together, are choices 3 and 5.
- 9: switching kinds between rounds is in the assumptions and the skill.
- 10: the helper's place for `--kind` and the pinned tests are named (choice 7 and B step 1).
- 11: `WALKED` is dropped; `weave.KINDS` is used.
- 12: the help text is in A's texts, and `WalkSkillTests` is in A's verification.
- 13: a missing weave of a kind is tested.
- 14: the size cap is in the assumptions, and C records leads held back for size.
- 15: C's calls are 9 at the default level, and the script's hash is recorded.
- 16: the rewrite of the walk spec's non-goal is said to be within the candidate's boundary.

**The `reviewer` agent, round 2** (1 blocking finding, 4 not blocking). It found all 16 of round 1 resolved, and choice 7's order fits
the pinned tests. Applied:
- N1, blocking: choice 5 said a route through a given link is always in the exploration lane. Given links are gathered with no floor
  (`weave._give_incoming`), so a strong one can reach 0.66. Choice 5, criterion 3 and the tests now say a route falls in the lane its
  closeness gives, marked `given`, and C counts the given links at or above 0.66.
- N2: `matched` would have changed the default header; it is now given only in a fit-together header.
- N3: `matched` is the name of a field, not the text; it is taken from the best-ranking question and is `null` with `--from`, and
  `_page_keys` must keep it.
- N4: `why` for same problem now shows the methods of both themes, so the difference can be seen.
- N5: no change needed.
- B step 1 also adds `--kind` to the options not passed when not given.

**The `reviewer` agent, round 3** (no blocking findings). It found N1 to N4 resolved everywhere they appear. Applied: R3-1, "most lie
low" had no measurement behind it; choice 5 now says how close given links lie is not yet measured and C counts it. Noted for A: a
given link at or above 0.66 may need a fixture file written directly, since a built file gives one only when a provider's outgoing slots
are full.

**Codex, through the review engine** (3 rounds of 3, converged with no meaningful findings in round 3):
- R1-F1, applied: the plan said a fit-together route runs from a need to what supplies it, against the candidate's "one way from
  provider to need". The plan now says every link of a route runs from provider to need, and the skill says so. The search still starts
  from the theme with the need, which the candidate's outcome ("what supplies what its problem needs") asks for.
- R2-F1, applied: C would record what the starts of every kind matched on, but only the fit-together header gives it. C now records it
  for fit together only.

## Deferred work

- A search of the themes by one text (the needs) for fit-together starts, if C shows starts mostly match on other texts.
- Offering the outgoing direction of fit together: what the agent's theme could supply.
- Tuning the levels, bands, threshold and caps for each kind, after C.
- Walking alike, when it exists.

## Result

### Increment A

Approved on 2026-12-03 (digest a5ff33748782f0faf12df92001bc36d5), on the owner's word "once converged, commit, approve, and implement". Built in a worktree at `da9eb7b`.

**What changed.**
- `engine/kb/walk.py`:
  - `build_graph` reads a link of each kind whole and refuses another shape. A fit-together link is put only at the theme that needs, and two opposite links stay two.
  - The step carries the kind's extra number through `_followed`, `routes`, `_best` and `select`.
  - `select` gives `method_closeness` or `given` on each step, and `weakest_given` for fit together.
  - `_page_keys` and `starting_themes` keep `matched`, refusing a malformed one.
  - `_lead_shown` builds `why`, the route steps, `weak_link` and `explain` by kind.
  - `theme_walk` takes `kind` and passes it to the weave read, `judge`, `link_hint` and the header. The header lists `kind` in `defaults_used` when none was given, and shows `matched` only for fit together.
- `engine/kb/__main__.py`: `--kind` with `choices=weave.KINDS`, and the help text.
- The texts: `docs/specs/theme-walk.md` (the scope, the non-goal, the assumption, the kinds and their direction, the synopsis and defaults, the lead, the header, the built output and size, and criterion 12), the walk paragraph of `docs/specs/weave.md`, and `engine/README.md`.

**Tests first.** The new and updated tests in `engine/tests/test_walk.py` were run against the unchanged engine: 32 errors and 4 failures, all in them. The two regression pins of the default passed, as they should.

**Deliberate breaks.** There were 13 breaks as step 3 lists them. The last was made in the command's parser, since the walk's own check is backed by `weave.path_of`, which refuses an unknown kind too. Each was applied alone, with the bytecode deleted and `-B`, and each failed `test_walk`. The files were restored and checked by sha256: `walk.py` dc6ddadf…, `__main__.py` e048352a…. After the review a 14th break, `weak_link.given` forced to `False`, failed the new test, and `walk.py` was restored to the same hash. The break script is outside the repository (sha256 b453ac9215e92853827ec92e804ca613ff2d951d854980461a427f78938f6e61), run with Python 3.15.0.

**Review.** The `reviewer` agent, 2 rounds of 3.
- Round 1 had one blocking finding: F1, the spec's acceptance criteria not updated, as step 4 asked.
- Applied:
  - F1: criterion 12 was added.
  - F2: the synopsis and defaults now name `--kind`.
  - F3: the sizes are said to be of same mechanism, with the other kinds not yet measured.
  - F4: the spec says `matched` is also null for a search result without it. The code stays lenient, because the real search always gives it and the test fakes do not.
  - F5: the output test checks the value of `weak_link.given`, and a new test walks from the needer of the fixture's given link.
  - F6: the spec states the tie rule for `given`.
- Round 2: no blocking findings. N1 was applied: criterion 12 says `explain` names a kind other than same mechanism, and says the walk travels against the stored direction of a link.

**Verification.** In the worktree: `engine/.venv/bin/python -B -m unittest engine.tests.test_walk engine.tests.test_weave engine.tests.test_package.WalkSkillTests`, run with the bytecode deleted, gave "Ran 445 tests, OK". After the copy, on the owner's word "Copy and commit A", each copied file was compared byte for byte with the worktree's, and the same command without `-B` in the main tree gave "Ran 445 tests, OK". The copy voids the crawl approval until the owner approves the crawl again.

Committed as `ab7a105`. The owner then approved the crawl again in a terminal.

### Increment B

Started on the owner's word "I ran the crawl approval, start b". The work was done in the main tree, because B changes no file of `engine/kb`.

**What changed.**
- `package/kb/helper/kb`: `WALK_KINDS`; `--kind` is taken at most once, refused unless it is one of the three, and passed right after the launcher and before `--level`. It is not passed when not given. The usage and the docstrings name it.
- `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`:
  - the call with `--kind`;
  - "Choose the kind of link", saying when to take each kind, to say which was walked, that the alike kind is not walked, and to keep the same `--kind` across rounds;
  - "How to read a route of each kind": `method_closeness`; one way from provider to need; `provider`, `needer` and `given`; `matched`, and that it is null after `--from`; and that the links match words and are not proof;
  - `why` by kind, the same `--kind` in step 5, and an opening that names the three kinds of link.
- `engine/tests/test_package.py`: `ThemeWalkTests` and `WalkSkillTests` as step 1 lists.

**Tests first.** Before the helper and skill changes, 5 `ThemeWalkTests` failed. The test that options not given are not passed already passed, and pins that. 7 `WalkSkillTests` failed too. One skill test phrase was then corrected to the skill's longer sentence ("when your problem needs something and you want what could supply it").

**Deliberate breaks.** Each was applied alone with the bytecode deleted and `-B`, and each failed `engine.tests.test_package` with the checkout. The four breaks:
- the kind passed after `--level`;
- `alike` let through;
- the direction of fit together written the other way in the skill;
- the advice to keep one kind removed.

The files were restored and checked by sha256: helper b02a4b11…, SKILL.md 188879c2…. The break script is outside the repository (sha256 2816cee2e1320205ce7e28f74913fa4c145ca85eda33fbf37f20529994d6c602), run with Python 3.15.0. The helper and skill hashes are of the files before the review's two changes to the skill.

**Review.** The `reviewer` agent, 1 round of 3, found no blocking findings.
- Applied: F2, the skill now says `matched` is null after `--from`, and a test pins it. The note on the opening paragraph, which named only same mechanism, was applied too.
- Deferred: F1, the helper sentence of the theme-walk paragraph of `engine/README.md` still lacks `--kind`. The README is not among B's affected areas, so it is an item on the owner's list.

**Verification**, with the bytecode deleted, after the review's changes:
- `KB_WORKBENCH_CHECKOUT=<the owner's workbench checkout> engine/.venv/bin/python -B -m unittest engine.tests.test_package` gave "Ran 170 tests, OK".
- Without the variable: "OK (skipped=101)".

No engine file changed, so A's verification stands and the crawl approval is not touched. The owner installs the package again where it is used.

Committed as `c7f6627`.

### Increment C

Started on the owner's word "start c", after the owner was told that 9 questions go to `ned` in the clear.

**Step 1.** `wb run ask-ollama check` answered: `ned`, plain HTTP on the owner's network, unauthenticated, with the embedding models listed.

**Step 2.** The questions file of 2026-11-14 no longer exists, so three questions in general terms were written again for the owner's problems 1, 2 and 5. They and the script were fixed and hashed before any call:
- the questions: sha256 4d30403b587b7de73077c18cc1921182be34f06d06ca9f125a897d9e5156fdd0;
- the script: sha256 1c02eb521ab77aa72751675d9f5322992d729dbabb6f75f963be80f017b9064a.

Both are outside the repository.

**Step 3.** The run was made at `c7f6627`, with Python 3.15.0 and numpy 2.5.4, read only, while the crawl was running. There were 9 calls of `walk.theme_walk`, one for each question at each kind, wide with the other settings at their defaults. They sent 9 questions and nothing else. Every call ended normally; the output's sha256 is d93fc989e58812266ae8c74c70ad8269b8e1ba43d4ec40a4c534a3bbcee6643b.

**Steps 4 and 5.** The measured entry is in `docs/specs/theme-walk.md`, under "Built". Its figures:
- For each problem the kinds started from the same themes (5, 5 and 4 of 5) and had no lead in common.
- None of the 108 leads was in the ordinary set.
- Each call took 66.9 to 70.2 seconds, no warning was due, and the largest reply was 35,373 bytes.
- In same problem, the closeness of the methods ran from 0.32 to 0.79, with 42 of 65 steps between 0.4 and 0.6.
- In fit together, 1 of 15 starts matched on its needs, 10 on the summary and 4 on the method.
- No route used a given link. Over the weave, 45 of 303 given links are at or above 0.66.
- The share of links at or above 0.66 runs from about 0.42 to 0.44 in band 0 to 0.72 to 0.83 in band 3, close across the kinds.
- Every call filled its lanes 8 and 4, and all 36 exploration leads had a weakest link of 0.65 or 0.66.

The entry puts three questions to the owner and changes no setting:
- whether fit together should find its starts by the needs text alone;
- whether the exploration lane should reach lower;
- whether any setting should differ by kind.

Three figures of the first draft of the entry were checked against the output and corrected: the range of the closeness of the methods, the count of starts by text, and the time of a call. A sentence about earlier walks, which this run did not show, was removed. One script made both the walk calls and the shares of the links by band, so its hash is the one recorded.

**Review.** The `reviewer` agent, 1 round of 3, found no blocking findings and checked every figure of the entry and of this Result against the figures of the output. Applied, each checked against the output:
- F1: the counts of results passed over. There were none, except one waiting to be linked for problem 5 at same problem and at fit together.
- F2: every call reported the same generation of its weave as the count read, so the weaves did not change during the run. The entry says no hash of the weave files or of the vectors was taken, and gives the themes waiting in each weave: 0, 283 and 276.
- F3: the exploration leads' weakest links are said to be under 0.66, shown to two decimals.
- F4:
  - the difference of the methods is marked as a reading with no baseline;
  - "much the same place" became "within about 11 points", and the entry says these are shares of all links, not of the weakest links of routes;
  - "the farthest band first" was removed, because it is the rule and not a measurement.
- F5: the questions are said to be written again for this run.
- F6: confirmed. The largest reply, 35,373 bytes, was problem 1 at same problem.

Deferred, with an item on the owner's list: F7, the spec's count of themes with no link ("52 of the 1,805"), which is stale and outside C's affected areas.

**Verification.** The run as recorded above, and `wb run code-work check`.
