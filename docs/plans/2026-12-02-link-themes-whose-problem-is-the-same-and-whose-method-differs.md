# Link themes whose problem is the same and whose method differs

Status: Completed
Created: 2026-12-02
Candidate: theme-weave#theme-links-same-problem
Specs: docs/specs/weave.md

## Goal

A weave of "same problem" links exists over the themes of the library, beside the weave of "same mechanism". A link joins two themes of
different books whose problem texts are close, so that an agent who knows how one field solved a problem can see how other fields
solved the same one. The weave is precomputed and stored, with the same store, slot rule, floor of strength and repair as the first
weave (`docs/specs/weave.md`, "Keeping the graph sparse without losing novelty"), and an agent can look at the links of a theme in
it. When the plan is done the owner has read the links of some real themes and said what they make of them.

## Scope

- The weave module `engine/kb/weave.py` learns the idea of a kind of weave: the name, the file, which vectors of a theme a build
  collects, the columns of the themes table and the hashes it records, and which vector decides the closeness of a link. The first
  kind, *same mechanism*, behaves and stores exactly as it does today, and the names that other code reads (`walk.py` reads `KIND`,
  `INDEX_FILE`, `COMMAND`, `BAND_NAMES`, `SCALE`, `path_of` and `read`, whose link rows are 5-tuples) keep their meaning.
- The second kind, *same problem*: the closeness of a link is the closeness of the **problem** vectors of the two themes; the wording
  distance is, as in the first weave, the closeness of their summary vectors. The four bands, 3 slots in each band, one link to one
  book in a band, the floor at the median closeness of all pairs of themes of different books (worked out for this weave) and the
  repair are the first weave's rules, applied to the problem closeness.
- Each link also carries the closeness of the **method** vectors of its two themes, as a number and never as a pass or a fail, and
  the matched texts shown with a link are the problem texts of both themes and their method texts, so that a reader sees "same
  problem" and "different method" side by side.
- The commands `theme-links build`, `show`, `status` and `repair` take the kind (`--kind same-problem`; with none given they act on
  *same mechanism* as they do today).
- The idle window of the crawl repairs both weaves when a repair is due (`engine/kb/crawlidle.py`).
- The weave spec, the READMEs and the evidence, where they describe what is built.

## Non-goals

- The other kinds of weave (*fit together*, *alike*, *builds on*, *incompatible*, *disagrees*) and the walk.
- Filtering links by how different their methods are. The owner's rule is that the library never drops a link for looking weak or
  noisy (the spec, "What a thread is"), and "the method differs" is carried as a number for the agent to read, not applied as a
  threshold. See "Assumptions and constraints".
- Any call to a model, any network use, and any change to the file of the theme vectors, the themes or the cards.
- Slots for a directional weave, an approximate nearest-neighbour index, and any package other than numpy.
- Testing whether the library helps an agent extrapolate. That waits for the weaves and the walk.

## Assumptions and constraints

- **The owner's decisions** that this plan applies: separate weaves, one for each criterion, each with a score that means one thing;
  *same problem* is the mirror of *same mechanism* (the problem close across fields, the method different); the slot rule, the floor and
  the batching rule are the first weave's; links are precomputed and stored; the library never prunes a link for looking weak
  (`docs/specs/weave.md`, marked `[agreed]`; the draft notes of 2026-11-13).
- **The definition that needs the owner's word before approval.** The spec marks *same problem* `[agreed]` as "the problem is close
  across fields and the method differs, so it shows how other fields solved the same problem". This plan builds the problem
  closeness and **shows** whether the method differs, as a number, without a rule that makes it differ (choice 1 below). A link of
  the weave can therefore have the same method on both sides; whether that is enough is the owner's decision, and the owner's
  approval of the plan is taken as the answer. If the owner wants a rule that enforces a difference (a ceiling on the method
  closeness, or a rank among the candidates by problem closeness minus method closeness), it is a different weave from the one this
  plan builds, and the plan is changed and approved again before work starts. The plan changes no text of the spec that is marked
  `[agreed]`; Increment E records what was built and what the owner said.
- **The order of the weaves.** The spec's agreed building order is *same mechanism*, *fit together*, *same problem*, *alike*, and the
  spec says that which kinds the first plan builds is not decided. The owner asked for the plan for this candidate, and the roadmap
  lists its only dependency as `theme-links` and says that order and dependencies are hints only, so this plan does not build *fit
  together* first. It is the owner's order to change, and no direction of the roadmap or the spec is changed by this plan.
- **My choices, not the owner's, to confirm at approval:**
  1. The method closeness is carried on each link as a number and nothing is filtered by it. The other reading, that a link is kept
     only if the methods are far apart, would make the weave answer a second question and would break "a score that means one thing".
  2. The same four bands, 3 slots and the median floor as the first weave, each worked out again from the problem closeness.
  3. A theme is in this weave only if it has a usable summary vector, problem vector **and** method vector, because every link
     carries all three closenesses and none may be empty. A theme missing any of the three is left out and counted. The themes table
     of this weave records the hash of the problem text, the summary text and the method text of each theme (the first weave records
     the summary and the method), and a theme is changed if its generation or any of the three hashes differs, so that a changed
     problem text or a changed method text is seen and its links are replaced.
  4. The kind is a fixed list in the code (two names); the file names come from it, never from user input.
  5. Links are taken strongest problem closeness first, so near-duplicate themes whose methods are also alike can take slots; a
     link of this weave need not show a different method, and the method closeness is there for the reader to see that.
- **The measurement this rests on.** Read only, with nothing sent to a model (Python 3.15.0, repository at `e7093bf`, 2 December
  2026), on the owner's library, which is not in this repository: the file of the theme vectors holds 15,763 themes; 14,816
  (94 percent) have a summary vector and a problem vector, 15,008 have a summary and a method vector, and 14,569 (92 percent) have
  all three, so about 1,200 themes would be left out of the new weave. The first weave was measured at 1,805 themes in 5 seconds
  (`docs/specs/weave.md`, "Evidence"); the library has grown about eightfold, so the pairs have grown about seventy-fold. A build
  runs the selection twice (once without the floor, to count what the floor leaves out), so its time and its memory at this size are
  not known and are measured in Increment A before anything is built on them.
- **The engine is on disk under an approval.** The unattended crawl is approved against a hash of `engine/kb` on disk, so a change
  copied into the main tree voids the approval until the owner approves again, and the crawl refuses to start until then. The work
  of A to D is built and tested in a worktree, one local commit for each increment there. The owner then picks a time, and in one
  sitting the files of each increment are copied into the main tree in order and committed through the git helper (one commit for
  each increment, with its trailer), and the owner approves the crawl once, at the end (Increment E, step 1).
- Tests that import numpy run in the pinned environment (`engine/.venv/bin/python`). Nothing is installed.
- A full build over the real library reads the file of the theme vectors only and runs on the owner's machine. The weave files stay
  in the index root, outside the repository.
- Nothing tracked points to anything untracked: figures from the real library are given with their provenance line (what was run,
  with which tool versions, at which commit), and no path of an untracked file is cited.

## Completion criteria

1. `python3 -m kb theme-links build --kind same-problem` makes `weave-same-problem.sqlite` in the index root. Every link joins themes
   of different books, no theme has more than 12 links, more than 3 in one band or two to one book in a band, and every link is
   closer (by problem closeness) than the median problem closeness of all pairs of themes of different books. The same vectors file
   gives the same links.
2. The file says what it was made from (the model, the dimension and the build of the vectors file), its kind, its generation, the
   band edges, the median it used, the slot count, and every theme it processed with its generation and the hashes of its problem,
   summary and method texts, those left with no link included. A weave of one kind is never read as the weave of the other, and the
   check of the shape of a file is the check of its own kind.
3. Each link of the new weave carries the problem closeness, the wording closeness and the method closeness of its two themes.
   `theme-links show --kind same-problem` prints the links of a theme by band, each with the other theme as a theme search shows it,
   the three numbers, and the problem and method texts of both, every text cleaned and withheld whole if it holds the words of an
   untrusted-text marker, as the rest of the engine shows it.
4. `status` and `repair` work for the new kind by the first weave's rules (the three triggers, the 5 percent limit, one previous
   generation kept, a changed or removed book treated as removed and added again).
5. The weave of *same mechanism* built from the same vectors file is identical, link for link and in every meta value except `built`
   and `numpy`, before and after the change; its file format, its commands, the names and the link rows that `walk.py` reads, and
   the tests of the walk are unchanged.
6. The idle window repairs the weave of each kind when a repair of it is due and at least `WEAVE_RESERVE_S` seconds are left when it
   begins; a repair that has begun is not cut, as today; a failure or a skip of one kind does not stop the other; the new kind is
   logged under its own step name; and `docs/specs/population.md` says so, with the measured time of a repair at the real size.
7. The weave has been built over the owner's real library, nothing was sent to any model, the figures are recorded in the Result,
   and the owner has read the links of some real themes and said what they make of them.

## Increments

### Increment A — a kind of weave in the module, with the first weave unchanged

**Outcome:** the cost of a build at the size of the real library is known, and `engine/kb/weave.py` takes a kind (a name, a file
name, which vectors a build collects, the columns of the themes table and the hashes it records, and which vector decides the
closeness), with the kind *same mechanism* giving every result it gives today.
**Dependencies:** none. The work is done in a worktree (see "Assumptions and constraints").
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`. Read, not changed: `engine/kb/walk.py`,
`engine/kb/crawlidle.py` and `engine/kb/__main__.py`, which call the module.
**Steps:**
1. Measure first, before any change, on a copy: put a copy of the file of the theme vectors under a scratch index root (the owner's
   index is not written), run the present `theme-links build` over it with `/usr/bin/time -l`, and record the seconds, the peak
   memory and the number of themes. **The plan stops here and reports to the owner if the build takes more than 15 minutes or its
   peak memory is over 8 GB** (my numbers, to confirm at approval), because the module's own limit is recorded as a few thousand
   themes (`docs/specs/weave.md`, the limits accepted after the security review), and an index for the candidates would then be a
   plan of its own and not a part of this one.
2. Make a golden test: from a small fixed set of vectors, build the weave of *same mechanism*, and record its links and its meta
   except `built` and `numpy`. Run the whole of `engine.tests.test_weave` and `engine.tests.test_walk` and see them pass as they are
   now.
3. Write the tests for the kind first and see them fail: the two kinds are a fixed list, an unknown name is refused, each kind has
   its own file, previous file and meta `kind`, a file of one kind is refused when the other kind reads it, and the module-level
   names that `walk.py` reads (`KIND`, `INDEX_FILE`, `COMMAND`, `BAND_NAMES`, `SCALE`, `path_of`, `read`) keep their meaning and
   `read` of the first weave still gives 5-tuple link rows.
4. Pass the kind down from `build`, `status`, `repair`, `show` and the file functions, with *same mechanism* as the default so that
   every present caller is unchanged. Do not change `select`, `repair_links`, the themes table or the link table here.
5. The golden test and the tests of the walk pass with the new code and give the same links and the same meta (the format stays 1).
6. Deliberate breaks, each restored byte for byte and each caught: the default kind changed; both kinds sharing one file; a file of
   one kind read as the other; the meta `kind` not checked; the kind taken from the caller without the list; `read` giving rows of
   another length for the first weave.
7. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk`. The walk is run because it
reads the module's names and rows. No wider run: `crawlidle` and `__main__` call the module with no kind, which is the unchanged
default, and Increment D runs the tests of the crawl.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs#A`.

### Increment B — the selection of links by problem closeness

**Outcome:** a function that, given the summary, problem and method vectors of themes and the book of each, returns the links of
*same problem* by the slot rule and the floor, each with its three numbers, with no file and no store.
**Dependencies:** A.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`.
**Steps:**
1. Write the tests first, on small vectors made by hand so that the answer is known, and see them fail: the closeness of a link is
   the closeness of the problem vectors and not the method vectors (a pair close in method and far in problem is not linked, and the
   reverse is); the bands are the quarters of the summary closeness over pairs of themes of different books; the floor is the median
   problem closeness of those pairs and a pair exactly at it is not linked; the slot rule; every link carries the method closeness of
   its two themes as a number, and a pair whose methods are identical is linked all the same (nothing is filtered by method); the
   same links whatever the order or the block size; a theme missing a problem, a summary or a method vector is left out and
   counted.
2. Reuse the module's selection with the field that decides the closeness as a parameter, so that the two kinds share the code that
   the first weave's tests and review already cover; write no second copy of the slot rule. Carrying the method closeness is a
   change of its own and is a step of its own: a third matrix of the method vectors in the candidates, and a third number in each
   tuple that the slot and the repair code pass on. The tuple is widened **only when the kind asks for it**, so that the path of
   *same mechanism* is the same code with the same tuples as before, and the golden test of A shows it.
3. Deliberate breaks, each restored and each caught: the method vectors used for the closeness; the method closeness used as a
   filter; no floor; a pair exactly at the median linked; the bands taken from the problem closeness instead of the summary
   closeness; a theme without a problem vector linked from its method vector.
4. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk`, which also re-runs the
golden test of A, because the selection code is shared and the walk reads its rows.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs#B`.

### Increment C — the file, the commands and the repair for the new kind

**Outcome:** `theme-links build`, `show`, `status` and `repair` work with `--kind same-problem`, on a file of its own whose themes
table records the hashes of the problem, summary and method texts and whose link table records the three numbers of each link.
**Dependencies:** B.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/__main__.py`, `engine/tests/test_weave.py`.
**Steps:**
1. Write the tests first and see them fail: a build over a small vectors file makes the file and gives the links of B; the file
   holds the problem closeness, the wording closeness and the method closeness of each link, and the kind and the median it used;
   its themes table holds the three hashes; the vectors that a build collects are the summary, the problem and the method (a theme
   missing one is left out and counted); `show` prints the links by band with the problem and method texts of both themes and the
   three numbers; `status` and `repair` follow the first weave's tests (a repair when due, a refusal when none of the three triggers
   holds, the full build needed above 5 percent, one previous generation kept, a changed book removed and added again); a theme
   whose problem text alone changed, and one whose method text alone changed, are each seen as changed; a weave of one kind and a
   vectors file that has changed are said to be out of date.
2. Give the new kind its own themes table (the three hashes), its own link table (the third number) and its own check of the shape
   of a file, and make `_usable_vectors`, `_inspect`, `_has_usable_vectors`, `_same_theme` and the build and the repair use the
   kind's list of vectors and hashes. The tables of *same mechanism* are unchanged, so its file keeps its format, and a file of
   either kind that does not match its kind is refused.
3. `show` for the new kind gives the problem text and the method text of each theme, each cleaned and withheld whole if it holds a
   marker word, by the same function as the first weave's single text (one call for each field, or a small function that makes
   both), and the explanation (`ABOUT`) says what the three numbers are for each kind.
4. Add `--kind` to the four commands, with a fixed list of choices, defaulting to *same mechanism*, and the help text.
5. Deliberate breaks, each restored and each caught: `show` printing the method text as the problem text; the repair of one kind
   writing the other kind's file; the previous generation of one kind overwritten by the other; a repair that keeps the old method
   closeness of a replaced link; a changed problem text not seen as a change; a changed method text not seen as a change.
6. The `reviewer` agent, and an ask to the owner about a security review (below).
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk`, and a run of `theme-links
build --kind same-problem` over a small vectors file made by the test, under a scratch index root, not the owner's library.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs#C`.

### Increment D — the idle window repairs both weaves

**Outcome:** the idle window of the crawl repairs the weave of each kind when a repair of it is due, and a failure or a limit of one
leaves the other its turn.
**Dependencies:** C.
**Affected areas:** `engine/kb/crawlidle.py`, `engine/tests/test_crawlidle.py`, and `docs/specs/population.md`. Read for this plan: its
idle-window bullets say the weave repair "takes seconds (a full build took 5.2 seconds on a copy on 2026-11-18) and is begun when it
is due and at least 30 seconds are left", name a log step `weave` with fixed reasons, and list the log steps (the paragraph on the
log and item 20 of its acceptance list). The change to the spec is stated in step 3.
**Steps:**
1. Write the tests first, changing the fake `weave` module of `test_crawlidle.py` so that its `status` and `repair` take a kind, and
   see them fail. What `WEAVE_RESERVE_S` is today is an entry test (the part skips when fewer seconds are left), and a repair that
   has begun is not cut; this increment keeps that and adds no clock inside a repair. The new behaviour: the kinds are asked in
   turn, *same mechanism* first; each kind has the entry test on its own, with the time left at that moment, so a window that has
   time for the first repair and not for the second skips the second and says "too little time"; a due repair of each kind runs; a
   failure of the first is logged and the second still runs; a kind with nothing waiting is skipped without work.
2. The log. The spec keeps one fixed set of reasons for a `weave` line, so the reason is not made to carry the kind. The line of
   *same mechanism* keeps its step name `weave` and its text, so that the tests and the reports that read it do not change; the
   lines of the new kind have their own step name, `weave-same-problem`, with the same outcomes and the same fixed reasons. The
   plan reads `crawlstatus` and `crawlreport` for any place that counts these lines or checks the step names, and keeps them right
   (a read, then a test if one counts them).
3. Loop over the kinds in `_weave`, keeping the present behaviour for a single kind unchanged. **The spec change that goes with
   it** (a statement of what is built, and the plan's measurement of Increment A, not a change of direction): in
   `docs/specs/population.md` the idle-window bullet that says the repair "takes seconds" is rewritten with the measured time of a
   repair of each kind at the real size, the entry test (at least 30 seconds left, for each kind in turn) is stated for both kinds,
   the log paragraph lists the step `weave-same-problem`, and item 20 of the acceptance list says that the kinds are repaired in turn
   and that a failure or a skip of one does not stop the other. If the measurement of A shows a repair too long for the idle window,
   the plan stops and reports before D is built.
4. Deliberate breaks, each restored and each caught: the second kind never run; a failure of the first stopping the second; the
   entry test made once for both kinds; the second kind run with no time left; the second kind logged under the first one's step
   name.
5. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_crawlidle engine.tests.test_weave engine.tests.test_walk`
and the tests of `crawlstatus` and `crawlreport` if step 2 finds that they count the lines. This step is in code the unattended
crawl runs. The tests use fakes and send nothing to any model. A wider run is not named. What the tests do not cover is how long a
repair takes over the real library, which no test shows; that is measured in Increment E (a repair of the first weave is measured
there too), and if a repair is long, a window with the reserve would run past its deadline by one repair, as it can today.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs#D`.

### Increment E — the weave over the owner's real library, and the owner's reading

**Outcome:** `weave-same-problem.sqlite` exists over the real library, the figures are recorded, and the owner has read the links of
some real themes. The spec and the READMEs say what is built.
**Dependencies:** D, and the owner's word to copy the changes into the main tree, followed by the owner's new approval of the crawl
(the approval hashes `engine/kb`).
**Affected areas:** the index root (the new weave file, outside the repository), `docs/specs/weave.md`, `README.md`,
`engine/README.md`.
**Steps:**
1. With the owner's word and at a time the owner picks (the crawl refuses to start between the first copy and the approval), copy
   the files of Increment A into the main tree and commit them through the git helper with A's trailer, then B, C and D in the same
   way, each commit made from the files as that increment left them in the worktree, and ask the owner for the crawl approval
   again at the end.
2. Run `engine/.venv/bin/python -m kb theme-links build --kind same-problem` on the real library. Record the number of themes
   linked and left out, the links, the band edges, the median, the time and the memory, and the share of themes with no link in the
   farthest band, as the first weave's evidence was recorded. Run `status`. A repair cannot be run over a fresh build (it refuses
   when nothing waits, even when told to go on), so measure it on a copy: a scratch index root with a copy of the vectors file from
   which a few themes have been taken out and a build of the copy, then the themes put back and `repair --now`; record the time of
   it for both kinds.
3. Draw 10 themes by a fixed seed (the first weave's rule), print their links with `show`, and give them to the owner. The owner
   says what they make of them; the agent's own reading is marked as the agent's.
4. Write the figures, the owner's reading and the limits into `docs/specs/weave.md` ("Evidence") and mark the weave as built. Update
   the two READMEs.
5. The `reviewer` agent on the documents.
**Verification:** the build and `status` ran on the real library and the repair on a copy, with nothing sent to a model; the first
weave, built from the same copy of the vectors file by the code of the base commit (`e7093bf`, in a worktree) and by the changed
code, has identical links (a comparison of the two files' links; this builds the first weave twice at the size of the library, which
Increment A has measured); `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_crawlidle engine.tests.test_walk`.
**Evidence:** the one local commit of the documents, with the trailer `Plan: 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs#E`, and the Result's record of the run.

## Verification for the plan as a whole

Each increment's recorded verification still stands unless a later increment changed its inputs. Increments B, C and D change
`weave.py`, which A's golden test covers, so the golden test and `engine.tests.test_weave` are rerun after each. The plan as a whole
adds one run: the real library, in E, because the speed and memory of a build at about eight times the size of the first weave's
measurement are not shown by the tests. No wider run is named. What could break outside the tested area: the crawl's idle window
(if the loop of D mis-spends the reserve) and the engine hash that the crawl approval holds; both are named in the risks.

## Risks and sensitive actions

- **The crawl approval.** Copying a change of `engine/kb` into the main tree voids it, and the crawl then refuses to start until the
  owner approves it again. The plan builds in a worktree and copies in one sitting at a time the owner picks, with the approval at
  the end. Until the first copy the crawl runs the code it was approved with.
- **The idle window.** D changes code the unattended loop runs. A repair that has begun is not cut, so a repair of a weave over the
  real library that takes minutes would make a window run past its deadline by that much; the plan measures a repair of each kind in
  E and reports it. The full build stays a command of the owner and never runs in the window.
- **Time and memory at 15,000 themes.** The first weave was measured at 1,805 themes and the module's recorded limit is a few
  thousand. Increment A measures a build at the real size before the rest is built, with a stop at 15 minutes or 8 GB (to confirm);
  the candidate arrays hold up to 300 candidates for each theme in each of 4 bands. If the limit is passed, an index for the
  candidates becomes a separate plan and this one stops.
- **Callers outside the weave.** The walk reads the module's names and rows, so A and C run the walk's tests and keep the rows of
  the first weave as they are.
- **A weak proxy.** Closeness of problem texts is a proxy for "the same problem", as closeness of method texts was for "the same
  mechanism", and the owner's reading of the first weave found the method sentences short and generic. The same may hold for the
  problem sentences. The plan records the owner's reading and changes no rule on it.
- **Security.** No new input reaches a privileged use: the kind is one of two names fixed in the code, the file is derived from it, the
  vectors file is the library's own, nothing is sent to a model and nothing is fetched. The text shown by `show` is cleaned and withheld whole
  if it holds a marker, as it is today. The first weave's module had a security review (its Increment E-A). The agent asks the owner,
  at Increment C, whether to run one for the added kind; a review runs only when the owner asks.

## Review record

**Round 1 of the `reviewer` agent (whole plan, before approval; model not recorded by the harness).** 12 findings, three blocking.
All were checked against `engine/kb/weave.py`, `walk.py`, `crawlidle.py` and the tests before acting.

Applied:
- 1 (blocking): the themes table and the test for a changed theme did not follow the new kind. The plan now gives the new kind its
  own themes table with the problem, summary and method hashes, its own shape check, and the vectors it collects (Scope,
  assumption 3, completion criterion 2, Increment C steps 1 and 2).
- 2 (blocking): themes with no method vector. A theme is in this weave only with all three vectors; the others are left out and
  counted (assumption 3, and the count of about 1,200 themes left out).
- 3 (blocking): `walk.py` reads the module's names and 5-tuple link rows, and its tests were not run. The plan names them, keeps
  them as they are, and adds `engine.tests.test_walk` to A, B, C, D and E (Scope, completion criterion 5, Increment A step 3).
- 4: carrying the third number through the selection is now its own step in B, widened only when the kind asks for it.
- 5: `show` for two texts for each theme is now a step in C.
- 6: what the reserve is today (an entry test, a repair not cut) is stated, the second kind gets its own entry test, the log line
  of the first kind keeps its name, and the reports that count lines are read in D.
- 7: a repair cannot run over a fresh build; E measures it on a copy.
- 8: the time and memory of a build at the size of the library are measured in A before the rest is built, with a stop at 15
  minutes or 8 GB. The two `select` calls in a build and the doubled build of the identity check are stated.
- 9: how the commits reach the main tree is stated (one commit for each increment, from the files as that increment left them).
- 10: the scratchpad path and the description of an untracked report are replaced by a provenance line.
- 11: the effect of strongest-first on near-duplicate themes is stated as assumption 5. No contradiction with the spec was found.
- 12: the golden test leaves out `built` and `numpy`, the identity check on the real library builds from the base commit, and the
  unclear sentence is gone.

Rejected: none.

Left for the owner: the choices marked mine in "Assumptions and constraints" (the method closeness carried and not filtered, the
first weave's rules, the three-vector rule for a theme, the 15 minutes and 8 GB stop), and whether to run a security review at C. The
reviewer found no concrete security risk. Not checked by the reviewer: any test run, whether the first weave builds at 15,763
themes, the whole of `test_weave.py`, and whether the idle log accepts a changed step name (the plan keeps the first kind's name).

**Round 1 of codex (`gpt-5.6-terra`, through `review-engine`; round 1 of 3).** Verdict `changes_needed`, 3 findings.
- R1-F1 (blocker), a link may have the same method on both sides, against the spec's "the method differs": **not applied as a
  change of the plan; recorded as the owner's decision.** The plan already named this as my choice. The finding's second suggestion
  (an owner-approved definition) is the route taken: the plan now states the conflict at the top of "Assumptions and constraints",
  says that approving the plan is the owner's answer, and says what changes if the owner wants an enforced difference (a different
  weave and a new approval). Adding an enforcing rule on my own would decide a definition that is the owner's.
- R1-F2 (blocker), the build order of the spec: **rejected as a defect, recorded.** The order in the spec is a suggestion, the spec
  says which kinds the first plan builds is not decided, the roadmap says order and dependencies are hints, and the owner asked for
  this candidate. The plan now says so in "The order of the weaves". No direction is changed.
- R1-F3 (major), `population.md` named but not read: **applied.** I read it; Increment D now says what it holds (the repair
  "takes seconds", a fixed set of reasons on a `weave` line, the list of log steps, item 20) and states the change to each, and a
  stop if A shows a repair too long. That also found that the earlier version's plan to put the kind in the reason would have broken
  the spec's fixed reasons, so the new kind has its own log step name.

**Round 2 (codex):** not asked. The owner asked for the review by the reviewer agent and then one review by codex; both were done
before approval, and the findings of the one round of codex are decided above.

**Increment A, review by the `reviewer` agent, round 1:** no blocking findings, three not blocking, all accepted (see the Result of
Increment A).

## Deferred work

- *Fit together*, *alike*, the walk and the check of whether an ordinary search would have returned a theme: their own candidates in
  the roadmap.
- An index for the candidates, if a build over the library is too slow or large: a plan of its own, if E shows it.
- Whether links just above the median are useful, and a larger sample for the owner's reading: not part of this plan.

## Result

### Increment A (a kind of weave in the module, with the first weave unchanged; implemented in the worktree, not yet committed)

**What was done.**
1. *Measurement (step 1).* Provenance: Python 3.15.0, numpy as pinned in `engine/.venv`, repository at `f6be1c4` (the code of the base
   commit, unchanged), 2 December 2026. A copy of the owner's file of theme vectors (15,763 themes) was put under a scratch index
   root, and `theme-links build` of the first weave ran over it under `/usr/bin/time -l` with nothing sent to a model and the
   owner's index untouched. Result: 121 seconds, peak memory footprint 5.7 GB (maximum resident set 3.8 GB), 15,008 themes
   processed, 14,967 with links, 755 left out (no text), 71,528 links, 111,942,861 pairs. The plan's stop (15 minutes or 8 GB) was not
   reached. The figure is for the first weave: the same-problem build handles three vectors for each theme, so its memory is not
   shown by this measurement, and 5.7 GB is about 71 percent of the stop, which is not large headroom. Increment E measures the
   second weave.
2. *Golden test.* `FirstWeaveGoldenTest` holds the counts, links, themes and meta (without `built`, `numpy` and the `vectors_*`
   keys) of the first weave over the fixed fixture of `WeaveCase`, recorded from the code of `f6be1c4` before any change, and it
   passes on the changed code.
3. *The kind.* `weave.KINDS` (a fixed list of two names), `KIND` unchanged as the default, `path_of(root, kind)`, a new
   `previous_path_of(root, kind)`, and a `kind` argument on `read`, `build`, `status`, `repair` and `show`. `read` checks the meta
   kind against the kind it is given. `build`, `status`, `repair` and `show` refuse the second kind with "not built by this version
   of the engine yet" before any read or write. `select`, `repair_links`, the themes table, the link table and the format are not
   changed.

**What A gives, plainly.** The name, the file names and the refusals. The code that writes a file (`_publish`, `_existing`,
`_refuse_the_last_generation`) and the meta that `build`, `repair` and `show` write still use the first kind's names; the kind is
threaded through them, with the themes table and the vectors a build collects, in Increments B and C, where the plan places them. The
Outcome of A in the plan lists some of that (which vectors a build collects, the themes-table columns and hashes, which vector
decides the closeness); those parts are done in B and C and A's evidence does not claim them.

**Verification as run.**
- Before the change: `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk` from the worktree root:
  259 tests, OK.
- Tests first: the 7 new tests of `WeaveKindTest` failed (errors for the missing names) before the code; the golden test passed on
  the unchanged code.
- After the change, the same command: 267 tests, OK (the 259 and the 8 new ones).
- Deliberate breaks, each restored (the file was compared byte for byte by its hash afterwards) and each caught by the new tests:
  the default kind changed; both kinds sharing one file; both kinds sharing the file for the generation before; the meta kind not
  checked; `read` ignoring the kind it is given; the kind taken without the list; `read` giving a row of another length; the second
  kind built as if it were the first.
- Not run: the rest of the engine's tests, because nothing outside `weave.py` changed and `crawlidle` and `__main__` call the module
  with no kind (Increment D runs the tests of the crawl).

**Review.** The `reviewer` agent, round 1 of the cap: no blocking findings. Three not blocking, all accepted: (1) A does less than
its Outcome says, recorded above; (2) the measurement's provenance, recorded above with the note on headroom; (3) the golden test
covers `build` and `read` of the first weave and not `repair`, `status` or `show` output, which gained only the guard and whose own
tests pass unchanged. The reviewer could not run any program, so the counts and the breaks above are mine. A security point: none
found; the kind is a fixed list and no input reaches a path or a query.

**A deviation from the plan, decided by the owner (option 1, at the owner's word after the helper refused).** The plan says each of
A to D is one local commit in the worktree. `wb run safe-git` refuses a work tree ("the repository's .git is not a directory"), so
no commit can be made there. The owner chose to build B to D in the worktree without a commit, to keep a copy of the files of each
increment when it is verified and reviewed (a folder outside the repository, with the hash of each file), and to replay them in the
main tree in Increment E: the files of A copied and committed through the helper, then those of B, C and D, one commit each with its
trailer. The work of A, B, C and D is therefore verified and reviewed in the worktree and committed in the main tree.

### Increment B (the selection of links by problem closeness; implemented in the worktree, not committed; copy kept)

**What was done.** `select` takes `extras`, a third vector for each theme: a theme is usable only with all three vectors, and each link
is a row of six whose last number is the closeness of the third vectors of its two themes, in billionths, worked out in the
candidate loop for the pair that is kept and used for nothing (not the floor, not the order, not the slots, not the choice of
candidates). Without `extras` every row is a five-tuple and the code of the first weave is the same code. `select_same_problem(keys,
books, summaries, problems, methods)` gives the problem vectors as the vectors that decide the closeness and the floor, the summary
vectors for the bands as before, and the method vectors as the carried number. `_prepare` and `_candidates` gained the argument and a
sixth value; `repair_links` only unpacks the sixth value of `_prepare` and discards it, and still calls `_candidates` without a third
vector. `repair_links` is widened for the new kind in Increment C, where the plan puts its repair.

**Verification as run.**
- Tests first: the 9 new tests of `SelectSameProblemTest` failed (no `select_same_problem`) before the code; after it, 10 tests
  (one added after the review, below), all OK.
- `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk` from the worktree root: 267 tests before B,
  277 after, OK.
- Deliberate breaks, each restored (the file was compared by its hash afterwards) and each caught: the method vectors deciding the
  closeness with the problem vectors carried; the method closeness used as a filter; no floor; a pair exactly at the median linked;
  the edges of the bands taken from the deciding vector and not the summary; the carried number taken for the wrong pair; a theme
  with no third vector not left out (the plan's "a theme without a problem vector linked from its method vector", in the position
  of the third vector); the rows of the first weave widened too.
- The lines that `git diff` shows removed from `weave.py` against the base are the signatures and the unpacking that the change
  names, and the lines of Increment A; no line of the selection rule itself is removed.
- Not run: the rest of the engine's tests (nothing outside `weave.py` changed).

**Review.** The `reviewer` agent, round 1: no blocking findings, three not blocking. (1) Memory: the sixth array and the list of
the carried numbers add some hundreds of MB to the candidate set at about 15,000 themes, over the 5.7 GB measured for the first
weave in Increment A; the margin to the 8 GB stop is small and the same-problem build has not been measured, so nothing here calls
it safe: Increment E measures it, and the plan stops there if it is over. Accepted. (2) The test of a missing vector covered each
vector singly: applied, a test of two and of three missing vectors, with two themes named once each. (3) A wording difference in the
list of breaks: noted above. The reviewer ran nothing, so the counts and the breaks are mine. A point it could not check: whether the
products of the third vectors for a pair put forward from both ends are bit-identical (the kept pair is the first, and a difference
would be at most one billionth, as for the other closenesses).

**Copy.** The files as B leaves them are kept for the replay, outside the repository, with their hashes kept beside them (a plan cannot hold the hash of itself).

### Increment C (the file, the commands and the repair for the new kind; implemented in the worktree, not committed; copy kept)

**What was done.**
- A table of what differs between the kinds (`_SPECS`): the vectors a build collects, the texts whose hashes the themes table records,
  and whether a link carries the method closeness. The tables, the shape check, the file names, the commands and the messages are
  made from it. For the first kind the generated `CREATE TABLE` statements, the columns and the `_AGAIN` text are identical to the
  base commit's literals (compared by a script that reads them from `f6be1c4`).
- The second kind's themes table records the hashes of the problem, summary and method texts, and its links table has a sixth number,
  `method_closeness`. `check_rows` takes the kind and refuses a link of the wrong length; `read` gives six-tuples for the second kind
  and five for the first. `_same_theme` compares all three hashes, so a change of any text is a change of the theme.
- `build`, `status`, `repair` and `show` take the kind and work for both. `repair_links` takes `extras` and carries the sixth number
  for old, new and replaced links; without it the code and the rows are the first weave's. A theme is in the second weave only with
  all three vectors, and a theme that lost one is dropped with its links.
- `show` for the second kind gives the problem text (cleaned by the same function) and the method text of both themes, the three
  numbers, and an explanation (`ABOUT_PROBLEM`) that says the method closeness decides nothing. The first kind's output is unchanged.
- `theme-links build`, `show`, `status` and `repair` take `--kind` with the two names as the only choices, the first kind by default.
- A's temporary refusal (`_built_here`) is removed, with its test, because the second kind is now built; the test of a relabelled
  file was rewritten (a file of one kind that says it is the other is refused whatever it is read as).

**Verification as run.**
- Tests first: the new tests failed with the "not built by this version" refusal and a missing `extras` argument before the code.
- `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle` from the worktree
  root: 391 tests, OK, after the fixes below (before C, `test_weave` and `test_walk` gave 277). The golden test of the first weave
  (recorded at `f6be1c4`) passes.
- The CLI part of the plan's verification (`theme-links build --kind same-problem` over a small file under a scratch index root) was
  run in-process through `kbmain.main` with the embedding call patched to raise, by `SameProblemCommandTest`, not as a subprocess;
  it also covers the choices of `--kind`, which refuse an unknown kind with exit 2.
- Deliberate breaks, each restored byte for byte: 13 of 14 caught (show printing the method as the problem; a repair writing the
  other kind's file; the file for the generation before shared; a changed problem text not seen; a changed method text not seen; a
  repaired link with a wrong carried number; an old link losing its number; the repair not given the third vectors; the carried
  number not checked on read; a refusal naming the first kind's command; the first kind shown with a method closeness; the status
  naming the first kind's repair command; the first kind's fields used for the second kind's build). The one not caught changes the
  name of the file inside the temporary folder of a build, which is renamed into place: it has no effect that any test could see,
  and it is recorded as an equivalent mutant.
- Not run: the rest of the engine's tests (nothing outside `weave.py`, `__main__.py` and the tests changed); the time and memory of
  a build and a repair of the second kind at the size of the library (Increment E).

**Review.** The `reviewer` agent, round 1: no blocking findings, five not blocking. Applied: (1) two docstrings that still said "same
mechanism" only; (2) one refusal about the shape of a file, raised while a file is written, named the first kind's command, now
retargeted; (5) `_inspect` now checks the kind. Accepted and recorded: (3) `method_closeness` is range-checked, not recomputed, when
a file is read, which is the trust the first kind gives `closeness` and `wording` (the files are private to the owner and
`check_rows` has no vectors); Increment E states it in the spec's limits; (4) the verification's CLI run is in-process, said above.
The reviewer ran nothing, so the counts and the breaks are mine.

**The security review (asked once, as the plan says).** What a review would look at: the SQL built from column names and
placeholders (constants and `?` only), the second pair of files with the link, copy and lock code of `_keep_previous` and
`_publish`, the reading of a forged or damaged weave file, and the text of untrusted books shown by `show`. Nothing new reaches a
network, a model, a subprocess or a path. A review runs only if the owner asks.

**Copy.** The files as C leaves them are kept for the replay (`engine/kb/weave.py`, `engine/kb/__main__.py`,
`engine/tests/test_weave.py`, this plan), with their hashes beside them.

### Increment D (the idle window repairs both weaves; implemented in the worktree, not committed; copy kept)

**What was measured, and why now.** The spec says the repair of the weave "takes seconds (a full build took 5.2 seconds)", and the
plan says D stops and reports if a repair is too long for the idle window. A measured only a full build of the first weave. So the
repair and the status were timed at the real size of the library before any code of D was written. Provenance: Python 3.15.0, numpy
as pinned in `engine/.venv`, the code of the worktree after Increment C (base `f6be1c4`), 2 December 2026, on a scratch copy of the
owner's file of theme vectors (15,763 themes), under `/usr/bin/time -l`, nothing sent to any model, the owner's index untouched, the
machine otherwise quiet. For a repair, 21 themes (one in 750) were taken out of the copy, both weaves were built over it, the themes
were put back, and `repair --now` was run for each kind.

| step | time | peak memory footprint |
|---|---|---|
| build, first kind (Increment A) | 121 s | 5.7 GB |
| build, second kind | 143 s | 7.1 GB (4.5 GB resident) |
| `status`, first kind | 7.3 s | 0.33 GB |
| `repair`, first kind, 21 new themes | 31 s | 2.2 GB |
| `repair`, second kind, 21 new themes | 32 s | 2.9 GB |

**What this means for D.** (1) A repair takes about 31 to 32 seconds, not seconds; the idle window enters the weave step with at
least `WEAVE_RESERVE_S` = 30 seconds left, and a repair that has begun is not cut, so a repair that starts with 30 seconds left runs a
little past its deadline, and the status that comes first costs another 7 seconds. (2) With two kinds, a window now pays two statuses
(about 14 seconds in all) each time, and two repairs only when both are due, which is rare (a repair is due at 5 percent of the
themes waiting, or 30 days). (3) The full build of the second kind is 7.1 GB at its peak against the plan's stop of 8 GB: under it,
with a margin of about 11 percent, and a build is a command of the owner and never runs in a window. D was stopped here and the
owner was asked how to set the reserve; **the owner chose the recommended option ("go with first option"): `WEAVE_RESERVE_S` from 30
to 45 seconds, with an entry test for each kind**, and the build of the second kind at 7.1 GB was accepted as under the stop.

**What was done.**
- `crawlidle.py`: `WEAVE_RESERVE_S` is 45 (it is also what the batches of the vectors of the cards and of the themes leave for the
  weave, so they have 15 seconds less, once in a window and not for each kind); `_weave` goes through `weaving.KINDS` in turn and
  calls `_weave_kind` for each, which makes the entry test with the time left at that moment, then the same steps as before
  (numpy, status, full build, due, repair), each logged under its kind's step (`WEAVE_STEPS`: `weave` and `weave-same-problem`) with the same
  outcomes and fixed reasons. A refusal, a skip or a shortage of time for one kind does not stop the other. A stop file made while an
  earlier kind was repaired keeps the next from being looked at and the window ends as `stopped` (added after the review, below).
- `crawllog.py` and `crawlstatus.py`: the step `weave-same-problem` is one of the steps, and the repairs of both kinds are counted
  together in the idle counts that `crawl-status` and `crawl-report` print. These two files are beyond the "affected areas" that D
  lists, which name `crawlidle.py`; step 2 of D says the places that check or count the step names are found and kept right, and
  the log refuses a step that its list does not hold, so the new step could not be written without them.
- `docs/specs/population.md`: the list of log steps, the paragraph on the repair of the weave (45 seconds for each kind, the
  measured times, the old figure marked as no longer true), the log paragraph (a step for each kind), and item 20 of the acceptance list
  (each kind in turn, the stop). Nothing that is marked agreed was changed in meaning.
- The name `weave-same-problem` has hyphens where the other steps have underscores; the plan names it so, and it is kept. A rename is a
  small change if the owner prefers `weave_same_problem`.

**Verification as run.**
- Tests first: the 10 new idle tests failed before the code (the 84 old ones passed). The step of the stop file, added after the
  review, failed first too.
- `engine/.venv/bin/python -m unittest engine.tests.test_crawlidle test_crawllog test_crawlstatus test_crawlreport test_weave
  test_walk` from the worktree root: 941 tests, OK. Every crawl test file (`discover -p 'test_crawl*.py'`): 2,132 tests, OK, and again
  after the stop fix: 2,133 tests, OK.
- Deliberate breaks, each restored byte for byte: 11 caught in the first run (the second kind never run; logged under the first's
  step; the reserve back at 30; the entry test only for the first kind; status or repair called without the kind; the window not
  saying a kind was short of time; a refused repair not contained; the second kind silent when short of time; the log not taking the
  new step; the status not counting the second kind's repairs), and 2 more for the stop check (the check removed; a stopped weave part taken
  for a normal end), all caught. A first run had one break not caught (a refusal of the first kind stopping the second, written as
  a break on "limited"), which showed that no test asserted the second kind's own "too little time" line: the assertion was added
  and the break replaced by sharper ones.
- Changes to tests outside the idle window that the new step made necessary: the list of steps in `test_crawllog`, a regex in
  `test_crawlstatus` that now allows a hyphen in a step name, two counts of lines in `test_crawlreport`, and one added line in its
  fixture, a skipped `weave-same-problem` line.
- Not run: any run of the loop on the real library (Increment E measures the repair at size again, on a copy, and the crawl is
  run again only after the owner approves it).

**Review.** The `reviewer` agent, round 1: no blocking findings, three not blocking. (1) The stop file was not looked at between the
two kinds: applied (above). (2) The Result of D did not yet record the owner's choice of 45 or the work: this section. (3) A window
with at least 45 seconds now pays two statuses (about 15 seconds); this is the plan's own consequence (2) above and is accepted.
The reviewer ran nothing, so the counts and the breaks are mine. It also noted that D edits `engine/kb`, which the crawl approval
hashes, so any later edit voids the approval again: the bundle is made after D, and the summary text of the approval
(`crawlapprove.py`) is unchanged.

### Increment E (the weave over the owner's real library, and the owner's reading; run on 2026-12-02; the commit of its documents waits for the owner's reading)

**What was done.**
1. *The sitting, at the owner's word ("start E", then "Go now").* The session left the worktree (kept on disk) and replayed A to D in
   the main tree, each from the files as that increment left them, each through the commit helper, in order: A `48f12d8`, B
   `2fddeb8`, C `b14cbcc`, D `651c572` (trailers `Plan: ...#A` to `#D`). The tree is clean and `engine/kb`, and the 13 files changed, are
   byte-identical to the verified worktree. `wb plan-status` still reads `approved` after the Result sections were edited.
2. *The crawl approval.* The first copy changed `engine/kb`; the owner approved again in a terminal: digest
   `46306d5ac15a620c266efcdc6d004c32`, fingerprint `1886a82e1ef9` (the summary differed from the earlier one in the fingerprint and
   the date of the code only). A crawl run that had started at 16:04Z, before the first copy, ended at 16:44Z with the code it had
   loaded; a new run started at 16:45Z under the new approval, with no refused start in between.
3. *The build of the second weave over the real library* (16,134 themes): 150 seconds, peak footprint 7.03 GB (4.64 GB resident) on a
   16 GB machine, under the stop of 8 GB; 14,924 themes processed, 1,210 left out for want of a text, 72,678 links. Nothing was sent to a model.
   The first weave of the real library (generation 36) was not rebuilt: the idle window keeps it up to date.
4. *The first weave is unchanged at the real size.* Built from the same copy of the vectors by the code of `f6be1c4` and by the new
   code: the themes table (15,008), the links table (71,528), the meta (without the time and the numpy version), the table
   definitions and the columns are identical.
5. *The second weave's links.* The quartiles of the problem closeness and the method closeness over the 72,678 links, the shares by method
   closeness, their correlation and the agent's reading of 10 themes (86 links; seed 20261202) are in `docs/specs/weave.md`, Evidence. The agent's reading is marked as the agent's. **The owner's reading is not yet
   given**, so completion criterion 7 is not met until it is.
6. *Documents.* `docs/specs/weave.md` (a Built entry and a measured Evidence entry), `docs/specs/population.md` (the correction below),
   `README.md` and `engine/README.md`.

**A finding that corrects what D recorded.** D set the reserve at 45 seconds from a repair of **21** waiting themes (31 to 32
seconds). A repair that is **due** (5 percent of the weave waiting) takes longer: at 16:42Z the old code made one of **889** themes
on the real library in **76 seconds**, while a scratch build was running. A repair that begins with 45 seconds left can therefore run
about 30 seconds or more past the end of its window. The spec (`population.md`) now says so. Whether to raise the reserve is the
owner's decision (it is a constant in `crawlidle.py`, so a change needs a new approval of the crawl); the recommendation is in the
report that goes with this Result.

**Verification as run.** (The plan's base commit `e7093bf` and the `f6be1c4` used below hold the same engine code: `f6be1c4` only adds the plan.) The time of a repair
on a copy, which step 2 of E asks for each kind, is given by Increment D's measurement (21 themes, both kinds) and by the live repair of
889 themes above, not by a second run. The build and the status ran on the real library; the comparison of the first weave ran on a scratch copy
of the file of vectors with `time -l`, the base code extracted from `f6be1c4` into a scratch folder; the engine's tests were not
rerun in the main tree because its files are byte-identical to those that passed in the worktree (941 tests of the weave, the walk
and the crawl's log, status, report and idle parts; 2,133 of the crawl's test files). The repair of a due weave was not run by me on
the real library: the figure of 76 seconds is the log of the crawl's own window.

**Review.** The `reviewer` agent on the documents, round 1: one blocking finding, six not blocking. Blocking: the sample was said to
hold "about 130 links", which the 12-link slot rule makes impossible for 10 themes; it holds 86 (counted from the printed reading), and the
spec now says so: applied. Not blocking, applied: the owner's name taken off the "shown, not enforced" choice (it is the plan's choice,
approved with the plan); "answers the worry" about crowding made weaker (a distribution does not show that nothing was crowded out);
the agent's reading limited to "in these 10"; the claim of a wording-closeness distribution in item 5 corrected; the kind of the 889-theme
repair named and its figure marked as a loaded machine's; the base commits `e7093bf` and `f6be1c4` explained. The reviewer ran nothing
and could not check the figures from the real library.

**The owner's decision on the reserve ("keep 45"):** `WEAVE_RESERVE_S` stays at 45 seconds; no change of code, so the crawl approval
`46306d5ac15a620c266efcdc6d004c32` stands. The overrun of a due repair past its window (about 30 seconds in the one measured case) is
accepted and is stated in `docs/specs/population.md`.

**At the owner's word to commit ("commit"), the owner's reading of the links had not been given.** The documents are committed with
that said (the spec's Evidence still reads "the owner's reading of these links: not yet given"), so **completion criterion 7 is met
in its first part (the weave was built over the real library, nothing was sent to a model, the figures are recorded) and not in its
second (the owner has read the links of some real themes and said what they make of them)**. The plan is therefore left `In
Progress` and not set to `Completed`. Not yet seen: the step `weave-same-problem` in a live window of the crawl (the first run under
the new approval had not ended when this was written).

**The owner's reading, given after the commit of E (2 December 2026).** The agent drafted a one-line reading and the owner answered
"yes" to adopt it; the line is recorded in the Evidence of `docs/specs/weave.md` as the owner's reading, with the note that the agent
drafted it and that what the owner read to adopt it is not recorded. **Completion criterion 7 is now met**, with that limit stated,
and the plan is set to `Completed`. Not seen at that moment: the step `weave-same-problem` in a finished live window of the crawl
(the first run under the new approval, started at 16:45Z, was still in its window at 16:55Z); this is covered by the tests of
Increment D and is a todo item of the owner's list.

**Left for the owner.** Nothing in this plan; the commit of E's documents was made as above once the reading is in (paths: this plan, `docs/specs/weave.md`, `docs/specs/population.md`,
`README.md`, `engine/README.md`, with the trailer `Plan: ...#E`); then the plan's status can be set to `Completed`.
