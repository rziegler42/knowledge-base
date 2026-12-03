# Link themes of similar subject, as a reference

Status: Completed
Created: 2026-12-03
Candidate: theme-weave#theme-links-alike
Specs: docs/specs/weave.md, docs/specs/theme-walk.md

## Goal

A weave of "alike" links exists over the themes of the library, beside the three weaves built so far. A link joins two themes of
different books whose summaries are close: the same subject, said in nearby words. It maps a theme's neighbourhood, as a reference for
an agent that works in its home field. It is not walked: the roadmap keeps it as a reference, and the walk spec says it would not be
walked by default.

The weave is precomputed and stored with the same store, slot rule, floor of strength and repair as the other symmetric weaves
(`docs/specs/weave.md`, "Keeping the graph sparse without losing novelty"). Its links can be read with `theme-links show --kind alike`.

When the plan is done, the weave is built over the owner's library and measured, and the owner has read the links of some real themes and
said what they make of them.

## Scope

- **The kind in the weave module** (`engine/kb/weave.py`).
  - A fourth kind, `alike`: the closeness of a link is the closeness of the **summary** vectors of its two themes.
  - That is also the wording closeness that every weave puts in bands. So for this kind the summary vectors are given to the existing
    selection and repair (`select`, `repair_links`) as both of their vector sets: one closeness decides both the band and the strength.
    The shared selection code (`_prepare`, `_candidates`, `select`) is not changed.
  - Every place in the module that chooses by kind learns the alike kind: the build's choice of selection, the repair, `show` (its
    matched texts, its column count and its text about the closeness), the refusal that names the vectors a left-out theme lacks, and the
    file names. Today some of these places treat any kind that is neither the first nor *fit together* as *same problem*.
  - The three built kinds behave and store exactly as they do now.
- **The rules, applied as agreed for every symmetric weave:**
  - four bands of wording distance, the quarters of the summary closeness over all pairs of themes of different books;
  - 3 slots in each band, and one link to one book in a band;
  - the floor at the median closeness of those pairs;
  - the cut of 300 candidates per band;
  - the repair.

  Because the closeness *is* the summary closeness, the floor at the median is the edge between the second and the third band. Every
  link therefore falls in the two wording-nearest bands, and a theme keeps at most 6 links, not 12. This is the agreed rules giving what
  they give; see "Assumptions and constraints", choice 1. It follows, too, that the build's count of themes with no link in the farthest
  band equals the themes processed for this kind by construction; it is not a finding about sparseness. The build's second selection
  without the floor (`links_without_floor`) still runs over all four bands, and its cost is counted in the measurement.
- **The file:** `weave-alike.sqlite`, with `weave-alike.previous.sqlite` for the generation before, under the same lock. Its tables are
  those of *same mechanism*: the themes table records the summary hash only, and a link row carries its closeness, its wording closeness
  (equal to it) and its band.
- **The commands** `theme-links build`, `show`, `status` and `repair` take `--kind alike`. `show` gives, as the matched texts of a link, the
  summaries of both themes, with a line about the closeness written for this kind. The `theme-links` help names the fourth kind.
- **The walk does not walk it.** The walk takes its kinds from a list of its own (`walk.KINDS`), the three it walks today, made before the
  fourth kind exists. `theme-walk --kind alike` is refused by the engine's parser, before anything is read or sent, and `build_graph`,
  `select` and `theme_walk` refuse the kind too. The helper's list of walk kinds (`WALK_KINDS`) and the walk skill are unchanged; the
  package tests that compare them with the engine compare them with the walk's list instead of the weave's.

  This edits the walk. The roadmap candidate's boundary first put "the walk" out; on 2026-12-03 the owner widened it to "in, the walk's
  refusal of the kind; out, walking the kind", because the walk checks its kinds through the weave module and would otherwise accept
  `alike`. It is the least change that keeps the alike weave from being walked, and it changes no walk of the three kinds.
- **The idle window** of the crawl (`engine/kb/crawlidle.py`) repairs the alike weave in its turn when a repair is due, as it does the
  others. When there is no alike weave yet, it passes it over, as it does any kind with no weave, and the other kinds are unaffected.
  Each kind is logged under a step of its own (`WEAVE_STEPS`), so the kind gets the step `weave-alike`: in the window's table, in the
  crawl log's list of steps (`engine/kb/crawllog.py`), in the crawl status's list and in its count of weave repairs
  (`engine/kb/crawlstatus.py`), and in the population spec's list of log steps (`docs/specs/population.md`).
- **The documents:** the weave spec, the walk spec (`docs/specs/theme-walk.md`, which lists alike among the kinds not built),
  `engine/README.md`, the top `README.md`, and the evidence of the build, where they describe what is built.

## Non-goals

- Walking the alike weave, or mixing kinds in one route.
- Marking near-duplicates and themes of books that are the same work (`docs/specs/weave.md`, "[proposed] Near-duplicates…"). This plan
  only measures how many of the strongest alike links look like duplicates, for the owner to decide on. See "Deferred work".
- Combining weave scores, such as the spec's idea of "minus the alike score".
- Any call to a model, any network use, and any change to the file of the theme vectors, the themes or the cards.
- A change to the slot rule, the floor, the bands or the cut. These are agreed rules; changing them for this kind is the owner's decision
  (choice 1).
- *Builds on*, *incompatible* and *disagrees*.

## Assumptions and constraints

- **The owner's decisions that this plan applies:**
  - separate weaves, one per kind, each with a score that means one thing;
  - *alike* is kept as a reference and is not walked by default;
  - the slot rule, the floor at the median, the bands and the cut on the candidates are the rules for every symmetric weave;
  - links are precomputed and stored;
  - the library never drops a link for looking weak.

  These are `docs/specs/weave.md`, marked `[agreed]`, and the roadmap's candidate.
- **Choice 1: what "similar subject" is measured by.** This plan takes the **summary** vector, the agent's call. The summary is the
  theme's subject in its own field's words, which is what "alike" means for an agent in its home field. It is also the vector the
  weaves already band by.

  The alternative is the vector of the whole neutral description. That would also catch themes that share a subject in other words, but
  the description is built to strip a field's words, so it is closer to *same mechanism* than to subject.

  With the summary, applying the agreed rules leaves links only in the two wording-nearest bands, at most 6 a theme. If the owner wants
  12 links a theme, or bands of their own for this kind, that changes an agreed rule, and the plan is changed and approved again
  before work starts. The owner was asked this as a question of its own and answered on 2026-12-03: summary closeness, at most 6 links
  a theme, with bands or slots of its own for this kind left deferred. C records the answer in the spec's entry for the build.
- **Not walked, by refusal.** "Not walked by default" in the walk spec could also be read as "walked only when asked". This plan follows
  the roadmap's boundary (out, walking the kind): the walk refuses the kind. Letting an agent walk it later is a change to the walk, with its
  own plan.
- **Few themes are left out.** A theme is left out only when it has no usable summary vector. On 2026-12-03 the three built weaves left
  out 1,043 to 1,665 themes of 22,932, each for a blank method, problem, needs or provides, and none for a missing summary.
- **Memory and time.** The kind needs one vector set where the others need two or three, so its build should cost no more than the
  build of *same mechanism*. That is measured in Increment C. The stop line is a peak footprint of 10 GB, the line the earlier weave
  plans used. Above it, the build is stopped and reported.
- **numpy**, as for the other weaves: the build and the repair need it, and `show` and `status` do not.
- **The crawl approval.** A and B edit `engine/kb`, which voids the crawl's approval. They are built in a worktree, copied to the main tree
  together on the owner's word, and the owner approves the crawl once after.
- **Each increment stands on its own.** A changes no behaviour and adds no kind. B adds the kind to `weave.KINDS` together with every
  reader of that list that would otherwise fail or change (the idle window's steps, the log, the status, the walk's list from A), so
  every commit passes its own tests.

## Completion criteria

1. `theme-links build --kind alike` builds a weave in which:
   - every link joins themes of different books;
   - its closeness is the summary closeness, above the median of that closeness over all pairs of themes of different books;
   - every link lies in one of the two wording-nearest bands;
   - no theme has more than 3 links in a band, nor two links to one book in a band.

   Tests on fixtures show this, and a deliberate break of each rule is caught.
2. The other three kinds give the same links, themes, edges and median as before, on the tests' fixtures, before and after the change.
3. `show`, `status` and `repair` take `--kind alike`. The idle window repairs the alike weave when it is due, and passes it over when it
   does not exist, without failing the other kinds.
4. `theme-walk --kind alike` is refused before anything is read or sent, and `walk.build_graph`, `walk.select` and `walk.theme_walk`
   refuse the kind. The walk's output for the three kinds is unchanged, and the helper's `WALK_KINDS` equals the walk's list.
5. On the owner's library, nothing sent, the following are recorded in the weave spec with their provenance, and the owner has read
   the links of some themes:
   - the build's time and peak footprint, under the 10 GB stop line, which a watchdog enforces while it runs;
   - the number of themes processed and left out, and the links;
   - the edges and the median;
   - how many links have a closeness of 0.95 or more, and of those how many join books with the same title;
   - how the links with the cut of 300 compare with those of a larger cut (the agreed measurement of the cut).
6. The weave spec, the walk spec, `engine/README.md` and `README.md` say what is built.

## Increments

### Increment A — The walk's own list of kinds, with nothing changed

**Outcome:** the walk takes its kinds from a list of its own, equal to the three kinds of the weave today, so that a kind added to the weave later is not walked. No behaviour changes.
**Dependencies:** none.
**Affected areas:** `engine/kb/walk.py`, `engine/kb/__main__.py`, `engine/tests/test_walk.py`, `engine/tests/test_package.py`.
**Steps:**
1. Write tests first:
   - `walk.KINDS` is the three kinds, in the weave's order, written as its own tuple: the walk module still holds the three when it is
     loaded again with a stand-in weave module whose list has a fourth kind;
   - the `theme-walk` parser's choices are `walk.KINDS`;
   - `build_graph`, `select` and `theme_walk` refuse a kind outside `walk.KINDS` even when the weave module would accept it (tested by
     standing in a weave module whose list has a fourth kind);
   - the package tests compare the helper's `WALK_KINDS` and the walk skill's kinds with `walk.KINDS`, not with `weave.KINDS`.
2. Add `walk.KINDS` and a check of the kind against it in `build_graph`, `select` and `theme_walk`, before the weave's own check, with
   the same message as the weave's refusal ("the kind of weave is one of: …", naming the walk's kinds), so that no refusal's text
   changes. Use it for the `theme-walk` parser's choices.
3. Run the tests, then the deliberate breaks:
   - `walk.KINDS` made `weave.KINDS`;
   - the check left out of each of `build_graph`, `select` and `theme_walk` in turn;
   - the package test put back on `weave.KINDS` with a stand-in fourth kind.
4. Get a review.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_walk`, with step 3's breaks, and
`KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest engine.tests.test_package`, because the package test reads
the walk's list of kinds and the helper's.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-link-themes-of-similar-subject-as-a-reference#A`.

### Increment B — The alike kind: the weave, the commands and the idle window

**Outcome:** the weave module builds, repairs, shows and reports an alike weave from the summary vectors; the commands take the kind; the crawl's idle window repairs it in turn and logs it under `weave-alike`; the walk refuses it; and the three built kinds give exactly what they gave.
**Dependencies:** A.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/__main__.py`, `engine/kb/crawlidle.py`, `engine/kb/crawllog.py`, `engine/kb/crawlstatus.py`,
`docs/specs/population.md`, `engine/tests/test_weave.py`, `engine/tests/test_walk.py`, `engine/tests/test_crawlidle.py`, `engine/tests/test_crawllog.py`,
`engine/tests/test_crawlstatus.py`.
**Steps:**
1. Write tests first:
   - **an alike build on the fixtures:** every link is of different books, above the median of the summary closeness, and in one of the
     two nearest bands; at most 3 links a band and one book a band; a theme with no usable summary vector is left out and counted, and
     the refusal that names what it lacks names the summary vector only;
   - **the repair:** a repair of an alike weave adds new themes and drops gone ones by the agreed repair rules;
   - **the other kinds:** for each of the three built kinds, the links, the themes, the edges and the median of a build on the fixtures
     are equal to those of the code before the change, kept in the test as expected values taken at the plan's commit;
   - **the file:** `read` reads an alike weave with its columns, and refuses one whose meta names another kind;
   - **the commands:** `theme-links build|show|status|repair --kind alike` act on the alike weave; `show` gives both summaries as the
     matched texts and the alike text about the closeness; the help names the fourth kind;
   - **the walk:** `theme-walk --kind alike` exits with the parser's refusal, and nothing is read or sent; `build_graph`, `select` and
     `theme_walk` refuse `alike`;
   - **the idle window:** it repairs the alike weave when it is due; it passes it over when there is no alike weave; in both cases it
     repairs the other kinds as before; its lines for the kind are logged under `weave-alike`;
   - **the log and the status:** the crawl log accepts the step `weave-alike`, and the crawl status counts it with the other weave repairs.
2. Add the kind to the weave module: its name in `KINDS`, last, after `fit-together`, so that the idle window repairs the three walked
   weaves first, as now (tested: the order of `KINDS` and of the window's repairs), and its files, its entry in `_SPECS` (the summary as its only field and its
   only hash), and a branch for it at each place that chooses by kind (the build's selection, the repair, `show`, the refusal's
   wording), passing the summary vectors as both vector sets to `select` and `repair_links`. Keep every name that other code reads.
3. Name the fourth kind in the `theme-links` help. Add the step `weave-alike` to `WEAVE_STEPS`, to the crawl log's steps, to the crawl
   status's steps and its count of weave repairs, and to the population spec's list of log steps.
4. Run the tests, then the deliberate breaks:
   - the floor dropped;
   - the bands taken from another vector;
   - pairs of the same book allowed;
   - the slot rule set to 4;
   - one of the other kinds made to read the alike entry, and the alike kind sent down the *same problem* branch of the build, the repair
     and `show`;
   - a missing alike weave failing the idle window;
   - `show` giving other texts than the summaries;
   - the step `weave-alike` left out of the crawl status's count of weave repairs.
5. Get a review.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle engine.tests.test_crawllog engine.tests.test_crawlstatus`,
with step 4's breaks, and `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest engine.tests.test_package`, because
the package test compares the helper and the skill with the engine's lists of kinds.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-link-themes-of-similar-subject-as-a-reference#B`. On the owner's word, A and B are copied to the main tree
together, and the owner approves the crawl again.

### Increment C — The weave on the owner's library, the documents, and the owner's reading

**Outcome:** the alike weave exists over the owner's library, its numbers and cost are recorded, the documents say what is built, and the owner has read some of its links.
**Dependencies:** A and B, committed and in the main tree.
**Affected areas:** `docs/specs/weave.md`, `docs/specs/theme-walk.md`, `engine/README.md`, `README.md`, this plan's Result. No code.
**Steps:**
1. **The watchdog, before any run on the library.** A scratch script, fixed and hashed before it runs, starts a command, reads the
   command's memory footprint with `/usr/bin/footprint -p <pid>` every 2 seconds, and ends the command (SIGTERM, then SIGKILL after 10
   seconds) when the footprint passes **9.5 GB**, the 10 GB stop line less a margin for the time between two readings. It reports
   whether it ended the command and the highest reading. It is tried first on a stand-in that grows its memory past the line, and it must
   end that stand-in. A build it ends has not reached its last step, which is the only step that puts the weave file in place
   (`weave._publish`), so no alike weave is left half made. A folder that a killed build leaves in the index root is removed by the next
   build or repair, under the lock, before it writes (`weave._clean_leftovers`).
2. On the owner's word, and at a time the owner chooses, run `engine/.venv/bin/python -m kb theme-links build --kind alike` under the
   watchdog and under `/usr/bin/time -l`, which only records the peak afterwards. It sends nothing and writes only the alike weave's
   files in the index root. Record:
   - its time and peak footprint;
   - the themes processed and left out, and the links;
   - the edges and the median, and that the floor equals the second edge.

   If the watchdog ends it, stop and report; the plan does not go on to the next step.
3. **The cut on the candidates** (`docs/specs/weave.md`, the agreed bound of 300: how often it changes a result is measured on the
   owner's library). The earlier measurement was for *same mechanism* on 1,616 themes, where the cut changed nothing; this kind orders
   candidates by another closeness and the library is now 14 times larger. A script, fixed and hashed before it runs, reads only and
   writes nothing in the index root, calls the module's selection for the alike kind on the same vectors with the cut at 300 and at
   1,200 (four times as many candidates; a selection with no cut at all needs memory that grows with the square of the themes), under
   the watchdog, and records:
   - the links in common, the links only in one, and the themes whose links differ;
   - the time and peak footprint of each.

   If the run at 1,200 is ended by the watchdog, it is run once more at 600 (twice the cut) and the comparison is made with that. If the
   run at 600 is ended too, the measurement is recorded as not done, with the readings of both runs, and the plan stops and reports to
   the owner: a comparison of the cut with itself is never taken as the measurement. If the links
   differ by more than 1 percent, the difference is brought to the owner with the rule the spec names for it (further rounds of
   candidates for themes with free slots), and the plan records the owner's answer; it builds nothing more.
4. With a script that is fixed and hashed before it runs, and reads only, count:
   - the links with a closeness of 0.95 or more, and of those, the links whose two books have the same title;
   - the links per band, and the themes with no link (the count of themes with no link in the farthest band is not a finding: it is
     every theme by construction).
5. Show the owner the links of five themes the owner chooses, or of five taken at random if the owner prefers, with `theme-links show
   --kind alike`. Record what the owner says, in the owner's words or as a line the owner accepts.
6. Record the build and the comparison of the cut in `docs/specs/weave.md`, as a `[measured]` entry with its provenance and the owner's
   answer on choice 1, and say
   in `docs/specs/theme-walk.md`, `engine/README.md` and `README.md` what is built: the kind, the commands, that it is not walked, and
   the measured cost.
7. Get a review.
**Verification:** the watchdog's trial on the stand-in, steps 2, 3 and 4 as run, and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-link-themes-of-similar-subject-as-a-reference#C`.

## Verification for the plan as a whole

- **Confirmed:** each increment's recorded verification stands unless a later increment changed its inputs.
- **Rerun in B:** B changes the weave module that A's walk tests stand on, so `test_walk` and `test_package` are rerun there with B's tests.
- **Real data:** C's build and count check the rules on the owner's library, and the owner's reading checks what the links are good for.

## Risks and sensitive actions

- **The crawl approval.** A and B edit `engine/kb`, which voids it. They are built in a worktree and copied together, so the owner approves once.
- **The build on the library.** It writes new files in the index root (`weave-alike.sqlite` and its lock and build folder) and reads the
  vectors file. It changes none of the other weaves, and it sends nothing.

  Its memory is expected below the other builds, which peaked at 5.85 to 10.13 GB. It is run when the owner says, with large programs
  closed, under a watchdog that ends it before the 10 GB line (C, step 1). The comparison of the cut runs a second, larger selection
  under the same watchdog.
- **The idle window.** Once B is in place and an alike weave exists, the crawl's idle window also repairs it when due. That adds a
  repair's time and memory to the window on those days. C's measurement shows how much.
- **The walk.** The walk's list of kinds becomes its own, so a later kind added to the weave is not walked by accident.
- **Sending.** Nothing is sent to any model or outside service in this plan.

## Review record

### Plan review, round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: revise first, two blocking findings. All eight were checked against the code and applied:

- **F1 (blocking): A could not pass alone.** Adding the kind to `weave.KINDS` changes every reader of that list. Tests would fail
  (`test_walk`, `test_crawlidle`, `test_package`), and the idle window would raise a `KeyError` on `WEAVE_STEPS`. Applied by reordering:
  A now gives the walk its own list, with no change in behaviour, and B adds the kind together with every reader of the list.
- **F2 (blocking): B's package test.** `test_package` compares the helper's `WALK_KINDS` and the walk skill's kinds with `weave.KINDS`.
  Applied: A moves those comparisons onto the walk's list, so neither the helper nor the skill changes.
- **F3: the module's choice by kind.** The build's selection, the repair, `show` and the left-out refusal send any kind other than the
  first and *fit together* down the *same problem* branch. Applied: B names each of these sites, `show`'s text about the closeness, and
  a deliberate break that sends alike down that branch. It also says the summary vectors are passed to the existing `select` and
  `repair_links` as both vector sets, so the shared selection code is not changed.
- **F4: the walk's refusal.** `build_graph` and `select` also check the kind. Applied in A.
- **F5: the farthest band is empty by construction.** Its count of themes with no link is not a finding for this kind, and the
  selection without the floor still spans all four bands. Applied in the scope and in C.
- **F6: documents not listed.** `docs/specs/theme-walk.md`, and the `theme-links` help, which names three kinds. Applied, in C and in B.
- **F7: the roadmap boundary puts the walk out.** Applied: the scope says plainly that the plan edits the walk, and why.
- **F8: choice 1 should be asked, not implied.** Applied: it is put to the owner as a question of its own, and the answer is recorded.

### Plan review, round 2 of 3 (the same `reviewer` agent; 2026-12-03)

Outcome: no blocking findings; ready for the owner's approval. The reviewer confirmed that A changes no behaviour and that each
increment can pass its own verification at its own commit, and found no reader of `weave.KINDS` left unguarded after B. Three small
findings, all applied:

- **N1: the refusal's wording.** A walk check with a message of its own would change the text of an existing refusal. Applied: the same
  message as the weave's refusal.
- **N2: a deliberate break A could miss.** At A, the walk's list and the weave's list hold the same three kinds, so binding one to the
  other would pass. Applied: the test loads the walk module again with a stand-in weave list of four kinds.
- **N3: the order of the kinds.** The idle window repairs the kinds in the order of `weave.KINDS` and skips a kind when time runs short.
  Applied: `alike` is added last, and the order is tested.

### Codex review (the review engine, `wb run review-engine`; its own record is kept beside this plan)

- **Round 1, R1-F1 (major): the plan edits the walk, which the candidate's boundary put out.** Applied by the owner's decision of
  2026-12-03: the candidate's boundary on the roadmap now takes in the walk's refusal of the kind and keeps walking it out, and the
  scope above says so.

- **Round 2, R2-F1 (major): the agreed measurement of the cut is missing.** Applied: C compares the cut of 300 with a cut of 1,200 on
  the owner's library, records the difference, and brings it to the owner past 1 percent. A run with no cut is not made, because its
  memory grows with the square of the themes; the record says so.
- **Round 2, R2-F2 (major): `/usr/bin/time -l` cannot stop a build at 10 GB.** Applied: C's runs go under a watchdog that reads the
  footprint every 2 seconds and ends the command past 9.5 GB, and it is tried on a stand-in first.

- **Round 3, R3-F1 (major): the fallback could compare the cut of 300 with itself.** Applied: a stopped run at 1,200 is followed by one
  at 600, and if that is stopped too the measurement is recorded as not done and the plan stops and reports.
- The review reached its bound of 3 rounds with this last finding applied but not reviewed again; the owner extended it by one round.

- **Round 4: converged**, no findings. The reviewer found the earlier findings addressed and no drift from the candidate or the specs.

The owner's answer on choice 1 (2026-12-03): summary closeness, at most 6 links a theme.

### Increment A, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking findings. The reviewer read that the refusal text and the order of the checks are unchanged, that the module
reload in the test leaves the walk usable, and that no reader of the walk's kinds was missed.

- **F1 (not blocking): the parser test checked only that `alike` is refused.** Applied: it also checks that the help offers exactly the
  three kinds while the weave's list holds four.
- **F2 (not blocking): `walk.KINDS == weave.KINDS` in the new test fails once B adds the kind.** Not a defect: the plan's B updates the
  walk's tests among the readers of the list; B changes that line to a check that the walk's kinds are the weave's first three.

### Increment B, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking findings. The reviewer read the following and found them sound:
- the three built kinds are unchanged, including the `show` branches that went from `!= KIND` to `== PROBLEM` and the wording of the
  left-out refusal;
- every place that chooses by kind handles alike;
- the idle window, the log and the status agree;
- nothing reads the list of kinds unguarded.

- **F1 (not blocking): the population spec still gave the order of repairs as three kinds** (two places). Applied.
- **F2 (not blocking): the plan's repair test for a gone theme was missing.** Applied: a test removes a linked theme, repairs, and
  compares with the shared repair. A break that passes no removed themes to the alike repair was **not** caught by it. A gone theme's
  links are dropped because the theme is no longer among the repair's keys, so the removed set matters only for a changed theme, which
  the shared repair's own tests cover for the other kinds. Recorded, not extended.
- **F3 (not blocking): reading an alike file does not check that closeness equals wording and that the median is the second edge.**
  Deferred: the plan does not ask for it. It is on the owner's todo list as hardening.
- **F4 (not blocking): three docstrings and comments in `weave.py` named only the summary and the method.** Applied.

### Increment C, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: two blocking findings. The reviewer checked every figure that a saved output held against the documents and found them
matching, and found no tracked document pointing to an untracked file.
- **F1 (blocking): the owner's reading was recorded as more than the owner said.** Applied. The owner's first answer had been "go with
  your recommendation" to a question with no option marked. The owner then read the five themes in full and another model's reading of
  them, and adopted that model's line on the agent's recommendation. The spec, the engine README and the Result say so, and the agent's
  own description of the five is no longer under the owner's name.
- **F2 (blocking): the watchdog's line was 9.5 GiB, which is 10.2 GB, above the stop line; the overshoot had three causes, not one.**
  Applied in the spec and the Result. The owner accepted the overshoot. A todo on the watchdog's units was added.
- **F3 (not blocking): three figures of the cut comparison came from no hashed script.** Applied: a script, hashed before it ran,
  computed them again, and its output and those of the comparison and the counts were saved.
- **F4 (not blocking): the claim that the third-band links sit just under the edge rested on 15 links.** Applied: measured over all of
  them (97.2 percent within 0.01).
- **F5 (not blocking): the record did not say that no run without the cut was made, that 600 was the fallback, or what the owner was
  offered.** Applied.
- **F6 (not blocking): was the overshoot reported to the owner?** Answered: it was, and the owner accepted it.
- **F7 (not blocking): provenance thinner than earlier entries.** Applied: full script hashes and the hashes of the vectors file read and
  the weave made.
- **F8 (not blocking): the status still read `Proposed`.** Applied: `In Progress`.

### Increment C, review round 2 of 3 (the same `reviewer` agent; 2026-12-03)

Outcome: no blocking findings. Round 1's findings resolved, and every new figure matched the saved outputs.
- **N1 (not blocking): the engine README put the other model's point, that closeness does not tell which links reward reading, under the
  owner's name.** Applied: attributed to the other model.
- **N2 (not blocking): "in both bands" for the links that differ between the cuts had no saved output behind it.** Applied: dropped.
- Left for the owner: the reviewer could not compute the hashes, and had only the agent's account of the owner's exchanges.

## Deferred work

- **Marking near-duplicates and books of the same work**, so that they do not make strong, useless alike links (`docs/specs/weave.md`).
  C counts how many of the strongest links look like this; whether to mark them, and how, is the owner's decision.
- **Walking the alike weave on request**, and combining weaves (for example, "same mechanism minus alike"). Both are changes to the walk,
  each with its own plan.
- **Bands or slots of its own for this kind**, if the owner wants more than 6 links a theme (choice 1).

## Result

### Increment A (the walk's own list of kinds; committed as 84b1e53)

- **What was done:**
  - `engine/kb/walk.py` has `KINDS`, the three kinds as a tuple of its own, and `_kind`. `_kind` refuses a kind outside that list in
    the weave's words, naming the walk's kinds, and then asks the weave. `build_graph`, `select` and `theme_walk` use it at the place
    where they asked the weave before, so the order of the checks is unchanged.
  - The `theme-walk` parser offers `walk.KINDS`.
  - `engine/tests/test_package.py` compares the helper's `WALK_KINDS` and the walk skill's kinds with `walk.KINDS`.
  - The helper, the skill and the weave are unchanged.
- **Tests:** a new class `WalkKindsOfItsOwnTest` in `engine/tests/test_walk.py`. It checks:
  - the three kinds;
  - that the list does not follow a weave list of four when the walk is loaded again;
  - the refusal by each function, in exact words;
  - that `select` refuses the kind before it checks the level;
  - the parser's refusal and its offered choices;
  - the refusal of kinds outside both lists.
- **Verification as run** (from the worktree root, the engine venv's Python 3.15):
  - `python -B -m unittest engine.tests.test_walk`: 180 tests, OK.
  - `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench python -B -m unittest engine.tests.test_package`: 171 tests, OK.
- **Deliberate breaks** (each made, tested and restored):
  - `walk.KINDS` bound to `weave.KINDS`: caught.
  - The walk's check replaced by the weave's in `build_graph`: caught.
  - The same in `select`: missed at first, because `select` also refuses through the `build_graph` it calls. After the test of the
    order was added, caught.
  - The same in `theme_walk`: caught.
  - The parser back on `weave.KINDS`: caught.
  - The package test back on `weave.KINDS` with a fourth kind in the weave: caught. The package test as written passes with that kind.
- **Review:** one round, no blocking findings (see the review record).
- **Not run:** the rest of the engine's suite, which A does not touch. The crawl approval is voided only when A and B are copied to the
  main tree together.

### Increment B (the alike kind: the weave, the commands and the idle window; committed with this record, after A)

- **What was done:**
  - **`engine/kb/weave.py`:**
    - `KINDS` gains `alike`, last. `PROBLEM` and `ALIKE` are named.
    - The new files are `weave-alike.sqlite` and `weave-alike.previous.sqlite`.
    - `_SPECS["alike"]` has the summary as its only field and its only hash.
    - The build and the repair pass the summary vectors as both vector sets to `select` and `repair_links`. The shared selection code is
      unchanged.
    - `show`: the summary is the matched text; the two branches that sent any other kind down *same problem* now test `== PROBLEM`; and
      there is a new text, `ABOUT_ALIKE`.
    - The left-out refusal names exactly the kind's vectors.
  - **`engine/kb/__main__.py`:** the `theme-links` help names the fourth kind and says it is not walked.
  - **The idle window, the log and the status:** `WEAVE_STEPS`, `crawllog.STEPS`, and `crawlstatus.STEPS` and its count of weave repairs
    take `weave-alike`.
  - **`docs/specs/population.md`:** its lists of steps and its order of repairs include alike.
- **Tests:**
  - **`engine/tests/test_weave.py`:**
    - `FitFilesGoldenTest`: a build and a repair of *fit together*, recorded by running it on the code before `weave.py` changed
      (digest `1cc89385…`). With the existing golden tests of the other two kinds, it shows that the three built weaves are unchanged.
    - `AlikeBuildTest` checks:
      - the links of the selection over the summaries;
      - per link: different books, closeness equal to wording and to the summary closeness, above the median, in band 2 or 3, at most
        3 a band and one book a band;
      - that the median is the second edge;
      - that the farthest band is empty by construction;
      - the summary-only columns;
      - the left-out theme and the refusal's words;
      - that the file is read only as alike.
    - `AlikeRepairTest`: a new book added by the rule; a gone theme dropped; a changed method text not counted as a change.
    - `AlikeShowTest`: the summaries as the matched texts, `ABOUT_ALIKE`, and no number of another kind.
    - `AlikeCommandTest`: the four commands with `--kind alike`, and the help.
    - `WeaveKindTest`: four kinds and eight files.
  - **`engine/tests/test_walk.py`:** the walk's kinds are the weave's first three, and the real `alike` is refused by the three
    functions and by the parser.
  - **`engine/tests/test_crawlidle.py`:** the four kinds are repaired in order with alike last under `weave-alike`, and with no alike
    weave it is passed over and the others are repaired.
  - **`engine/tests/test_crawllog.py` and `engine/tests/test_crawlstatus.py`:** the step, and its count with the other repairs.
- **Verification as run** (from the worktree root, the engine venv's Python 3.15, on the final code):
  - `python -B -m unittest engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle engine.tests.test_crawllog engine.tests.test_crawlstatus`:
    947 tests, OK.
  - `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench python -B -m unittest engine.tests.test_package`: 171 tests, OK.
- **Deliberate breaks:** each was made, tested and restored, and all 15 the plan names, or that stand for them, were caught:
  - the floor dropped for alike;
  - the closeness from another vector than the bands;
  - pairs of one book allowed;
  - three slots made four;
  - same mechanism reading the alike entry;
  - alike sent down the *same problem* branch of the build, of the repair, and of `show`;
  - `show` with the method texts;
  - `show` with the text about the problem;
  - alike first in the list;
  - no step for alike in the idle window;
  - the idle window not catching the refusal of a missing alike weave;
  - `weave-alike` left out of the status count;
  - the walk's list bound to the weave's.

  One break after the review was not caught: the alike repair given no removed themes (see the review record).
- **Review:** one round, no blocking findings (see the review record).
- **Not run:** the rest of the engine's suite, which B does not touch beyond the modules named.
- **Committed:** on the owner's word, A and B were copied to the main tree and committed there, A first and then B, because the commit
  helper does not work in a worktree. On the main tree, before each commit, the increment's named runs were run again: for A,
  `test_walk` (180 tests) and `test_package` (171), OK; for B, the five modules (947) and `test_package` (171), OK. The crawl approval is
  void until the owner approves the crawl again. The owner approved it again on 2026-12-03 (approval `83c90697…`, which matches the engine's fingerprint
  `5e089f28…` with A and B).

### Increment C (the weave on the owner's library, the documents, and the owner's reading; run on 2026-12-03 at `8d434b4`)

- **Step 1, the watchdog.**
  - A scratch script runs a command under `/usr/bin/time -l`, reads the footprint of every process below it with `/usr/bin/footprint`
    every 2 seconds, and ends them past the line (SIGTERM, then SIGKILL after 10 seconds). The script's hashes are in the spec's entry.
  - **Its line is in GiB.** The 9.5 it was given is 9.5 GiB, which is 10.2 GB: above the plan's stop line of 10 GB, not under it with a
    margin. The plan's step 1 was not met in this; the review found it.
  - **Trial.** It was tried with a line of 1 GiB instead of 9.5, to spare the machine; the mechanism is the same. A stand-in growing to
    3 GiB was ended at its first reading (1.01 GiB). A stand-in of 0.5 GiB ran its full 31 seconds and was not ended.
- **Step 2, the build** (`theme-links build --kind alike`, under the watchdog):
  - 22,932 themes processed, none left out; 66,854 links; 60 themes with no link.
  - Edges 0.2972, 0.3568 and 0.4246, and the median 0.3568, equal to the second edge.
  - 198 seconds, with a peak footprint of 7.56 GB (4.11 GB resident). The watchdog did not end it.
- **Step 3, the cut.**
  - A selection with no cut was not run, because its memory grows with the square of the themes (Codex round 2).
  - At 300 it took 107.5 seconds and 5.18 GB and gave the build's 66,854 links.
  - At 1,200 the watchdog ended it, but only after a peak footprint of **10.98 GB**, past the stop line. There were three causes: the line
    was in GiB, the memory grew between two readings, and it grew in the 10 seconds' grace. Nothing was written in the index root. It
    was reported to the owner, who accepted it (2026-12-03).
  - At 600, the plan's fallback, it took 111.6 seconds and 8.00 GB.
  - Against 600, the cut of 300 differs by **1.37 percent** of its links: 363 links only at 300 and 553 only at 600, over 1,111 themes,
    with a median closeness of 0.4417. That is above the plan's 1 percent.
  - The owner was offered three answers: keep 300, plan the spec's rounds of further candidates for themes with free slots, or raise the
    cut for alike. The owner chose "Keep 300 as is". Nothing more was built.
- **Step 4, the counts:**
  - 32,994 links in the wording-nearest band and 33,860 in the third, none in the two farther bands.
  - 21,189 themes have all 6 links.
  - 193 links have a closeness of 0.95 or more; 89 of them join books of the same title, over 24 pairs of books.
  - After the review, the closeness by band: 97.2 percent of the third-band links are within 0.01 of the nearest band's edge.
  - The outputs of the comparison and the counts were saved when they were run again after the review, with the same figures.
- **Step 5, the reading.**
  - Five themes at random (seed 20261203). The agent first gave the owner a summary and offered a line that overstated it ("a useful
    map", "not worth reading"). The owner's first answer, "go with your recommendation", was recorded as the owner's reading, which the
    review found overstated (F1).
  - The owner then asked to see the five in full and read them. The owner also pasted another vendor's model's reading of them.
  - On the agent's recommendation, the owner adopted that model's line as their reading: "The wording-nearest links usually locate a broad subject neighbourhood, but some follow shared vocabulary rather than a shared mechanism. The third-band links in this sample are mostly unhelpful; an occasional low-scoring link still offers a concrete connection worth investigating."
  - The owner's todo on keeping only the nearest band for this kind was replaced by a softer one, because the sample's one useful
    third-band link argues against dropping the band.
- **Step 6, the documents:**
  - `docs/specs/weave.md`: a `[proposed]` entry for what is built, with the owner's answer on choice 1, and a `[measured]` entry.
  - `docs/specs/theme-walk.md`: alike is built and refused by the walk.
  - `engine/README.md` and `README.md`: the kind, the commands, that it is not walked, and the cost.
- **Not run:** a repair of the alike weave on the library (none is due; the idle window will run one when it is).
