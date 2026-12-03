# Link what one theme provides to what another needs

Status: Completed
Created: 2026-12-02
Candidate: theme-weave#theme-links-fit-together
Specs: docs/specs/weave.md, docs/specs/population.md

## Goal

A weave of "fit together" links exists over the themes of the library, beside the weaves of "same mechanism" and "same problem". A
link has a direction: it runs **from** the theme that provides **to** the theme that needs, when the *provides* text of the first is
close to the *needs* text of the second, so that an agent can chain themes from different fields into one answer. The weave is
precomputed and stored with the store, the bands, the floor of strength and the repair of the other weaves, with slots of its own
for a directional weave and the floor on incoming links that the spec agreed (`docs/specs/weave.md`, "Keeping the graph sparse
without losing novelty"). When the plan is done the owner has read the links of some real themes and said what they make of them.

## Scope

- A third kind, `fit-together`, in `engine/kb/weave.py`, in the fixed list `KINDS`, with its own file `weave-fit-together.sqlite` and
  previous file, under the same lock.
- The closeness of a link from A to B is the dot product of A's **provides** vector and B's **needs** vector. The wording distance and
  the bands are those of the other weaves: the quarters of the summary closeness over **unordered** pairs of themes of different
  books (the summary closeness is the same both ways), worked out as today. The median of the floor of strength is over **ordered**
  pairs, because provides·needs is not the same both ways.
- A directional selection: slots for outgoing and incoming links, the floor of strength, and the floor on incoming links.
- The direction is stored explicitly and is never put in key order.
- The commands `theme-links build`, `show`, `status` and `repair` with `--kind fit-together`.
- The idle window of the crawl repairs the third weave in turn after the other two.
- The weave spec, `docs/specs/population.md`, the READMEs and the evidence, where they describe what is built.

## Non-goals

- The walk. It reads only the weave of *same mechanism* and is not changed. Following links with a direction is a walk question for
  its own candidate.
- The other kinds of weave (*alike*, *builds on*, *incompatible*, *disagrees*).
- Any call to a model, any network use, and any change to the file of the theme vectors, the themes or the cards.
- Filtering by the *stated* or *inferred* mark of a text, or by how generic a text is. The library never drops a link for looking weak
  or noisy (the owner, 2026-11-13); the mark is shown with the link.
- An approximate nearest-neighbour index, and any package other than numpy.
- Testing whether the library helps an agent extrapolate. That waits for the weaves and the walk.

## Assumptions and constraints

- **The owner's decisions** that this plan applies (`docs/specs/weave.md`, marked `[agreed]`): separate weaves, one for each
  criterion, each with a score that means one thing; links precomputed and stored, with no model judging a pair; a cap on the links
  of a theme for every weave; for a directional weave, a floor on incoming links, "a theme with fewer than a few incoming links is
  given some, chosen from the themes whose *provides* is closest to its *needs*"; bands of wording distance from the summary
  closeness; the floor of strength at the median closeness of the weave's kind; the bound of 300 candidates; the batching and the
  repair rules. The spec marks the direction itself `[proposed]` ("the first theme provides what the second needs") and leaves "the
  numbers for a directional weave" and "slots for a directional weave" to this plan.
- **The owner skipped the brainstorm questions** and asked for the plan with my defaults. Every choice below is mine, not the
  owner's, and the owner's approval of the plan is taken as the answer to each. A choice the owner changes changes the plan, which is
  then approved again before work starts:
  1. **Direction.** A link A→B means "A provides what B needs": closeness = provides(A)·needs(B). It is stored with A in the `a_`
     columns and B in the `b_` columns, and nothing puts the pair in key order.
  2. **Both directions may exist.** A→B and B→A are separate candidates, each with its own closeness. They are nearly symmetric
     but not quite (measured below), and keeping both lets a pair that fits both ways say so.
  3. **Slots.** In each of the four bands a theme has **3 outgoing slots** (as provider) and **3 incoming slots** (as needer). A link
     takes an outgoing slot at A and an incoming slot at B, so a theme keeps at most 12 outgoing and 12 incoming links. A theme links
     out to at most one theme of one book in a band, and in from at most one theme of one book in a band. Links are taken from the
     strongest closeness down, a tie going to the keys (provider first, then needer).
  4. **Floor of strength.** A link is kept only if its closeness is above the median of provides·needs over all **ordered** pairs of
     themes of different books, worked out for this weave by the module's exact radix selection. A pair exactly at the median is not
     linked.
  5. **Floor on incoming links: K = 2**, to be confirmed by the owner at Increment B, step 1, from an estimate made there. After the
     slot rule, a theme with fewer than K incoming links is given links up to K, from the providers whose provides is closest to its
     needs. A given link:
     - takes an incoming slot at the needer in its band, so a theme never keeps more than 3 incoming links in a band or 12 in all,
       given ones included; a needer whose slots in a band are full takes no given link in that band;
     - ignores the provider's outgoing slots, but **a provider carries at most 3 given links in all** (my number), counting the given
       links already in the file during a repair, so that the rule does not pile onto generic providers;
     - keeps one book per band at both ends, and never joins themes of the same book;
     - is chosen among the needer's own candidates (the cut of 300 per band applies), strongest closeness first, a tie going to the
       provider's key; a provider already at 3 given links is not available;
     - is taken by the needers in order of their strongest available candidate, strongest first, a tie going to the needer's key, so
       that a needer does not win a provider because its key sorts early;
     - is marked `given` (0 or 1) in the file and in `show`, so a reader can tell a given link from an earned one;
     - is kept in a repair while its needer has fewer than K earned incoming links, is dropped once the needer has K earned ones, and
       can be replaced like an earned link by a stronger earned candidate.
     A theme with no available provider (every candidate's book used, or every candidate at its cap) is counted in the meta and not
     forced. With this a theme keeps at most 12 outgoing earned links, 3 outgoing given links and 12 incoming links: **27 links in all**,
     which is the cap of this weave.
  5a. **The exception to the floor of strength, which is the owner's question, not my choice.** Two `[agreed]` rules of the spec meet
     here: the floor of strength ("a link is kept only if its closeness for the weave's kind is above the median", no exception) and
     the floor on incoming links ("a theme with fewer than a few incoming links is given some"). A theme with no supplier above the
     median can meet the second only if a given link may be below the median. My recommendation is that **given links are exempt
     from the floor of strength and are marked**, and that the spec records this as the owner's decision in the bullet that says what
     is built, beside the `[agreed]` text, which is left as it is. The other answer is that given links also respect the floor, and a
     theme with no supplier above it stays without incoming links and is counted. **The owner answers this explicitly at approval**,
     and the plan's Increment B builds the answer given. **The owner's answer (2026-12-02): yes — given links are exempt from the floor
     of strength and are marked.**
  6. **Which themes are in the weave.** A theme needs a usable summary, provides **and** needs vector. A theme missing any is left out
     and counted. Texts marked *inferred* count like *stated* ones, and the mark is shown. The themes table records the hashes of the
     summary, provides and needs texts, and a change of any of them is a change of the theme.
  7. **What `show` prints.** For each link of a theme, outgoing and incoming apart, by band: the other theme as a theme search shows
     it, the closeness, the wording closeness, whether it was given, and the provider's provides text beside the needer's needs text,
     each with its mark, cleaned and withheld whole if it holds the words of an untrusted-text marker, as the rest of the engine shows
     text.
  8. **The stop line of Increment A.** A build over a copy of the real library that takes more than 15 minutes, or peaks above 10 GB
     of memory, stops the plan and is reported to the owner. A bound on the candidates is then the owner's choice, not mine. What A
     measures is the whole build of this kind as E will run it: the gather of candidates, the earned selection and a stand-in for the
     floor pass that reads the same candidates (no second gather). The new kind does **not** run the selection a second time with no
     floor, as `build` does for the other kinds to count what the floor leaves out; it counts that from its own candidates.
  9. **The order of the given links** (in 5): strongest needer first, not key order. Key order is the other deterministic answer and
     was rejected because it favours early keys.
- **The module cannot simply reuse the symmetric selection.** Every piece of it assumes one matrix and unordered pairs:
  `_closeness_of_rows` multiplies one matrix by itself; `_candidates` stores each pair as `np.minimum` and `np.maximum` of its indexes
  and merges a pair put forward from both ends into one; the passes that give the median count only pairs with `cols > rows`;
  `repair_links` keys a link by `(min(x, o), max(x, o))`; and `check_rows` refuses a link whose first key is not the smaller. The
  third kind therefore has **its own directional versions** of the candidate gather, the closeness of rows, the passes over ordered
  pairs, the selection and the repair, and its own check of link rows that requires no key order and allows A→B beside B→A. The
  symmetric functions are not changed at all, so the golden tests of the other two kinds guard nothing that moved. What is shared is
  only what has no idea of order: `exact_ranks` and `exact_quantiles` (the radix selection over whatever values the passes give),
  `_prepare`, the bands (the summary closeness over unordered pairs, as today) and the file machinery (lock, publish, previous
  generation). This is a second copy of the slot logic, written for a different rule, and the plan accepts it rather than bend the
  symmetric path.
- **What `weave.py` branches on today.** Several places choose between two kinds by `kind == KIND` or not, so a third kind would fall
  silently into the *same problem* path unless each is changed: `build`'s `choose()`, `repair`'s choice of `repair_links`, and in
  `show` the first field, the method lines, `method_closeness`, the left-out message and `about`. `_META_KEYS` is one tuple that
  `_read_meta` requires exactly, so the meta keys become a set for each kind (the new kind adds K, the cap on given links and the
  count of themes with no available provider), with the two symmetric kinds keeping exactly their present set. `repair` writes the
  count of pairs as unordered (`// 2`); the new kind writes the ordered count. Increment C changes each of these and tests each.
- **The measurement this rests on.** Read only, nothing sent to a model (numpy in `engine/.venv`, repository at `c69b052`,
  2 December 2026), on the owner's library, which is not in this repository:
  - The file of the theme vectors holds 17,531 themes. 16,358 (93 percent) have a summary, a provides and a needs vector.
  - The needs text is empty in 1,118 themes and the provides text in 463. 5,780 needs texts and 3,368 provides texts are marked
    *inferred*.
  - The commonest needs texts are short and generic ("probability distributions", "power source", "large datasets"), but no single
    one is shared by more than 8 themes.
  - On a random sample of 4,000 themes, provides·needs over ordered pairs of different books has quartiles 0.427, 0.484 and 0.538,
    and a 99th percentile of 0.668. The median difference between the two directions of a pair, |c(A,B) − c(B,A)|, is 0.067, with a
    90th percentile of 0.169.
  - With no slots, each provider's 3 closest needers leave 1,294 of the 4,000 themes (32 percent) with no incoming link, and the
    busiest needer is chosen 48 times. Each needer's 3 closest providers leave 994 providers unchosen, the busiest chosen 37 times.
    Its provides text is "A practical guide for building a functional circuit with known parameters." That is the case for the
    incoming floor and for the slots.
  - The second weave's build peaked at 7.0–7.1 GB on a 16 GB machine. A directional build gathers candidates as provider and as
    needer, so about twice the candidate state is to be expected. Increment A measures this before anything is built on it.
- **The engine is on disk under an approval.** The crawl is approved against a hash of `engine/kb` on disk, so a change copied into
  the main tree voids the approval until the owner approves again, and no new run starts until then. As for the plan of the second
  weave, the files of each increment are kept as a snapshot outside the tree once its commit is ready. At a time the owner picks,
  the snapshots are replayed into the main tree in order and committed through the git helper (one commit for each increment, with
  its trailer), and the owner approves the crawl once, at the end (Increment E, step 1). The approval to lift the pause on fetches
  can be made in the same sitting if the owner wishes. That is the owner's file and the owner's call, and this plan does not change
  it.
- Tests that import numpy run in the pinned environment (`engine/.venv/bin/python`). Nothing is installed.
- Nothing tracked points to anything untracked. Figures from the real library are given with their provenance line, and no path of
  an untracked file is cited.

## Completion criteria

1. `python3 -m kb theme-links build --kind fit-together` makes `weave-fit-together.sqlite` in the index root. Every link joins themes
   of different books and runs from provider to needer. No theme has more than 3 outgoing earned links or 3 incoming links (given
   ones included) in a band, two outgoing or two incoming links to one book in a band, more than 3 given links as provider, or more
   than 27 links in all. Every link not marked given is closer than the median provides·needs closeness of all ordered pairs of
   themes of different books. These are checked by the new `check_rows` from the file alone. Every theme in the weave has at least K
   incoming links, or is counted as having no available provider (choice 5); this needs the vectors, so the build's tests check it,
   not `check_rows`. The same vectors file gives the same links.
2. The file says what it was made from, its kind, its generation, the band edges, the median, the slot count, K and the cap on given
   links, and every theme it processed with its generation and the hashes of its summary, provides and needs texts, those left with
   no link included. A link stored as A→B is read back as A→B, and a file of one kind is never read as another.
3. `theme-links show --kind fit-together` prints a theme's outgoing and incoming links by band, as choice 7 says.
4. `status` and `repair` work for the new kind by the rules of the other weaves (the three triggers, the 5 percent limit, one
   previous generation kept, a changed or removed book treated as removed and added again), and a repair keeps the floor on incoming
   links true.
5. The weaves of *same mechanism* and *same problem* built from the same vectors file are identical, link for link and in every meta
   value except `built` and `numpy`, before and after the change. Their file formats, their commands, the names and link rows that
   `walk.py` reads, and the tests of the walk are unchanged.
6. The idle window repairs the third weave after the other two when its repair is due and at least `WEAVE_RESERVE_S` seconds are
   left, logs it under its own step `weave-fit-together`, and a failure or a skip of one kind does not stop the others.
   `docs/specs/population.md` says so, with the measured time of a repair at the real size.
7. The weave has been built over the owner's real library, nothing was sent to any model, the figures are recorded in the Result, and
   the owner has read the links of some real themes and said what they make of them.

## Increments

### Increment A — the directional selection, measured at the real size

**Outcome:** a pure function that, given the summary, provides and needs vectors of themes and the book of each, returns the earned
links of *fit together* by the slot rule of choice 3 and the floor of choice 4, each with its direction, closeness and wording
closeness. Its cost at the real size is known.
**Dependencies:** none.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`. Read, not changed: `engine/kb/walk.py`.
**Steps:**
1. Golden tests first: from a small fixed set of vectors, record the links and the meta (except `built` and `numpy`) of the weaves of
   *same mechanism* and *same problem* as the code makes them today. Run `engine.tests.test_weave` and `engine.tests.test_walk` and see
   them pass.
2. Write the tests of the selection first, on small vectors made by hand so that the answer is known, and see them fail:
   - The closeness of A→B is provides(A)·needs(B), not the reverse. A pair whose provides(A)·needs(B) is high and provides(B)·needs(A)
     low gives A→B and not B→A.
   - A→B and B→A can both be kept, each in its own slots.
   - The bands are the quarters of the summary closeness, and a pair exactly on an edge is in the band above.
   - The floor is the median over ordered pairs, and a pair exactly at it is not linked.
   - The slots are 3 out and 3 in per band, with one book per band in each direction.
   - Same links whatever the order or the block size.
   - A theme missing a summary, provides or needs vector is left out and counted.
3. Write the directional gather of candidates (each theme puts forward its top 300 needers in each band as provider, and its top 300
   providers in each band as needer, kept as ordered pairs, a pair put forward from both ends counted once **in its own direction**),
   the closeness of rows from two matrices, the passes over ordered pairs for the median, and the selection with outgoing and incoming
   slots. Share only `_prepare`, the bands and `exact_ranks` / `exact_quantiles`. The symmetric functions are not changed.
4. Measure on a copy (the owner's index is not written): a copy of the file of the theme vectors under a scratch index root, the new
   selection run over it with `/usr/bin/time -l`, while the crawl's idle work runs as usual, followed in the same process by a
   throwaway stand-in for the floor pass over the same candidates (a script in the scratchpad, not committed, that applies choice 5
   with K = 2 and K = 3). Record the seconds, the peak memory, the number of themes and earned links, how many themes get 0, 1 and 2
   incoming earned links, and, from the stand-in, how many given links K = 2 and K = 3 add, to how many providers, how many hit the
   cap of 3, and how many needers are left with no available provider. **The plan stops here and reports to the owner if the stop
   line of choice 8 is crossed.**
5. Deliberate breaks, each restored byte for byte and each caught:
   - provides and needs swapped;
   - the closeness made symmetric (the mean of both directions);
   - the pair keys put in order;
   - one slot pool for in and out;
   - the median over unordered pairs;
   - a pair exactly at the median linked;
   - one link to one book per band dropped in one direction.
6. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk`. The golden tests show that the
symmetric kinds are unchanged.
**Evidence:** the one local commit (kept as a snapshot until the replay), with the trailer
`Plan: 2026-12-02-link-what-one-theme-provides-to-what-another-needs#A`.

### Increment B — the floor on incoming links

**Outcome:** after the slot rule, every theme with any provider available has at least K incoming links. Given links are marked, and
no provider carries more than 3.
**Dependencies:** A.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`.
**Steps:**
1. From the measurement of A and its stand-in, report to the owner how many themes have 0, 1 and 2 incoming links, and how many given
   links K = 2 and K = 3 would add, to how many providers, and how many needers are left with no available provider. **K and the cap
   of 3 given links per provider are confirmed or changed by the owner here before step 2.** A change is a change of the plan.
2. Write the tests first and see them fail:
   - A theme with no incoming link is given K, from the providers closest to its needs (below the floor of strength only if the owner
     answered 5a that way; otherwise only above it).
   - A theme with one is given one more.
   - A theme with K or more is given none.
   - A given link takes an incoming slot, and a needer whose band is full takes none there.
   - A provider at 3 given links is passed over for the next.
   - Needers take providers strongest first, not by key, with ties to the keys.
   - One book per band holds at both ends, and the same book is never linked.
   - Given links are marked and earned ones are not.
   - A theme with no available provider is counted and not forced.
   - The result is the same whatever the order of the themes.
3. Write the floor as a pass after the slot rule, as choice 5 says.
4. Deliberate breaks, each restored and each caught:
   - if the owner exempted given links (5a): given links held to the floor of strength; if not: a given link below the floor kept;
   - no cap on given links per provider;
   - given links not marked;
   - a given link to a theme of the same book;
   - the floor applied to outgoing links instead of incoming.
5. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk`.
**Evidence:** the one local commit (kept as a snapshot until the replay), with the trailer
`Plan: 2026-12-02-link-what-one-theme-provides-to-what-another-needs#B`.

### Increment C — the file, the commands and the repair for the new kind

**Outcome:** `theme-links build`, `show`, `status` and `repair` work with `--kind fit-together` on a file of its own, which stores the
direction and the given mark.
**Dependencies:** B.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/__main__.py`, `engine/tests/test_weave.py`; and, for the step name only (step 4),
`engine/kb/crawlidle.py`, `engine/kb/crawllog.py`, `engine/kb/crawlstatus.py`, `engine/tests/test_crawllog.py`,
`engine/tests/test_crawlstatus.py`, the report tests and fixtures if they list the steps, and the log paragraph of
`docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail:
   - A build over a small vectors file gives the links of A and B.
   - The file holds each link as provider→needer with its closeness, wording closeness, band and given mark, and its meta holds K and
     the cap on given links.
   - Its themes table holds the summary, provides and needs hashes. A theme whose provides text alone changed, and one whose needs
     text alone changed, are each seen as changed.
   - A file with a link stored the wrong way round is refused or read back the way it was written, never flipped.
   - A→B beside B→A is accepted, and a link from a theme to itself or between themes of one book is refused.
   - `show` prints outgoing and incoming links by band, with the provides and needs texts, the marks and the given mark.
   - `status` and `repair` follow the tests of the other weaves, and after a repair every theme still meets the floor on incoming
     links: the floor is run again over **every theme under K in the weave**, not only those the repair touched, because a provider
     freed from a given link elsewhere can now serve an unchanged theme that had none. A test covers that case: an unchanged theme
     counted as having no available provider gets a link once another needer's given link on that provider is dropped.
   - A given link is dropped in a repair once its needer has K earned incoming links, and the cap of 3 per provider counts the given
     links already in the file.
   - `check_rows` of the new kind refuses: `given` other than 0 or 1; a link not marked given at or below the median; more than 3
     incoming links in a band; more than 3 outgoing earned links in a band; more than 3 given links on one provider; two links to one
     book in a band at either end; more than 27 links on a theme; a link within one book or to itself.
   - The two symmetric kinds keep exactly their present meta keys, and their files are byte-for-byte the same tables as before.
2. Give the kind its own spec in `_SPECS` (fields, hashes, link columns with `given`), its own meta keys, and its own check of link rows
   that requires no key order. Change each place that today chooses between two kinds (named under "What `weave.py` branches on today")
   so that each kind takes its own path. Write a directional repair:
   - It removes the links of changed and removed themes in both directions, and takes the new themes as provider and as needer.
   - It replaces the weakest link of a full slot only if the candidate is strictly stronger, as the first weave's repair does.
   - It then drops given links whose needer has K earned ones, and runs the floor on incoming links again over every theme under K in
     the weave, in the order of choice 9, with the cap counting the given links kept.
   - It keeps the median, the edges, K and the cap from the weave in place, and writes the ordered count of pairs.
3. `show` and the explanation (`ABOUT_FIT`) say what the numbers and the direction are.
4. Add `fit-together` to `KINDS` and so to the choices of `--kind`. The default stays *same mechanism*. Because the idle window loops
   over `KINDS` and looks each kind up in `WEAVE_STEPS`, add the entry `"fit-together": "weave-fit-together"` to `WEAVE_STEPS` and the
   step to the two step lists (`crawllog.STEPS` and `crawlstatus.STEPS`) in this same increment, so that no commit leaves the idle
   window raising on an unknown kind. In the same step, update every exact list that checks them: the fixed step list in
   `test_crawllog.py`, the step list in the log paragraph of `docs/specs/population.md` (which `test_crawlstatus.py` compares with
   `crawlstatus.STEPS`), and any report test or fixture that lists the steps. D then adds the tests of the behaviour of the third
   repair.
5. Deliberate breaks, each restored and each caught:
   - the link rows sorted by key on write;
   - `show` printing the needer's provides text;
   - a repair that drops a theme below K;
   - a repair of one kind writing another kind's file;
   - a changed needs text not seen as a change.
6. The `reviewer` agent, and an ask to the owner about a security review of the new file reading (`check_rows` for the new kind),
   once.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle
engine.tests.test_crawllog engine.tests.test_crawlstatus engine.tests.test_crawlreport`, the crawl's tests because step 4 adds the kind
that the idle window loops over and the step names they check, and a run of `theme-links build --kind fit-together` and `show` over a
small vectors file made by the test, under a scratch index root.
**Evidence:** the one local commit (kept as a snapshot until the replay), with the trailer
`Plan: 2026-12-02-link-what-one-theme-provides-to-what-another-needs#C`.

### Increment D — the idle window repairs the third weave

**Outcome:** the idle window repairs the weave of each of the three kinds in turn when its repair is due, and a failure or a skip of
one leaves the others their turn.
**Dependencies:** C.
**Affected areas:** `engine/kb/crawlidle.py`, `engine/kb/crawllog.py`, `engine/kb/crawlstatus.py`, `engine/tests/test_crawlidle.py`,
`engine/tests/test_crawllog.py`, `engine/tests/test_crawlstatus.py`, `engine/tests/test_crawlreport.py` and its fixture if it counts
the step, and `docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail:
   - The kinds are repaired in the order of `KINDS`, with the third after the other two.
   - The third has the entry test of `WEAVE_RESERVE_S` on its own.
   - It is logged under the step `weave-fit-together`.
   - A failure of the second does not stop the third.
   - A stop file between kinds stops the rest.
   - `crawlstatus` counts the new step with the other weave steps.
2. Add the step to the count of weave steps in the status (`crawlstatus.py`, where `weave` and `weave-same-problem` are counted
   together). The step names themselves were added in C.
3. In `docs/specs/population.md`, say that the three kinds are repaired in turn, in the paragraphs that the second weave's plan
   rewrote (C already listed the step). The measured time of a due repair is written in E, which measures it.
4. Deliberate breaks, each restored and each caught:
   - the third kind never run;
   - the third logged under another kind's step;
   - a failure of the second stopping the third;
   - the stop file not looked at before the third.
5. The `reviewer` agent.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_crawlidle engine.tests.test_crawllog
engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_weave engine.tests.test_walk`. The tests use fakes and
send nothing to any model. What they do not cover is how long the third repair takes at the real size, which is measured in E. If it
is long, a window with the reserve can run past its deadline by one repair, as today.
**Evidence:** the one local commit (kept as a snapshot until the replay), with the trailer
`Plan: 2026-12-02-link-what-one-theme-provides-to-what-another-needs#D`.

### Increment E — the weave over the owner's real library, and the owner's reading

**Outcome:** `weave-fit-together.sqlite` exists over the real library, the figures are recorded, the owner has read the links of some
real themes, and the spec and the READMEs say what is built.
**Dependencies:** D, and the owner's word to replay the snapshots into the main tree, followed by the owner's new approval of the
crawl.
**Affected areas:** the index root (the new weave file, outside the repository), `docs/specs/weave.md`, `docs/specs/population.md`,
`README.md`, `engine/README.md`.
**Steps:**
1. With the owner's word and at a time the owner picks, replay the snapshots of A to D into the main tree in order, committing each
   through the git helper with its trailer, then ask the owner to approve the crawl in a terminal. No new run starts in between.
2. Check that the weaves of *same mechanism* and *same problem*, built from a copy of the real vectors file, give the same links and
   meta as the code before the change.
3. Build the third weave over the real library. Record the seconds, the peak memory, the number of themes in and left out, the links
   earned and given, the median and the edges, and the distribution of incoming and outgoing links. Measure a due repair of it, and
   record it in `docs/specs/population.md`.
4. Give the owner the links of about ten real themes, chosen at random and not by me: for each, its outgoing and incoming links with
   the provides and needs texts side by side. Record what the owner says, in the owner's words, and my own reading kept apart.
5. Write in `docs/specs/weave.md`, under the bullets that describe what is built, what was built and measured. No text marked
   `[agreed]` is changed. The owner's answer to 5a is recorded there as the owner's decision, beside the `[agreed]` floor of strength,
   so that the spec stays true for this weave. Choices 1 to 9, as approved, are recorded as the plan's and not as the owner's
   decisions.
6. `README.md` and `engine/README.md` name the new kind.
7. The `reviewer` agent on the documents.
**Verification:** the checks of step 2 and the build of step 3, as run, and `engine/.venv/bin/python -m unittest
engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle engine.tests.test_crawllog engine.tests.test_crawlstatus
engine.tests.test_crawlreport` once in the main tree after the replay, because the replay is a copy and a copy can miss a file.
**Evidence:** the commits of the replay, and the one local commit of the documents, with the trailer
`Plan: 2026-12-02-link-what-one-theme-provides-to-what-another-needs#E`.

## Verification for the plan as a whole

Each increment's recorded verification still stands unless a later increment changed its inputs. C changes the code that A's and B's
tests cover, so C's verification reruns them, with the crawl's tests because C adds the kind the idle window loops over. After the
replay into the main tree, E reruns the tests of the weave, the walk, the idle window, the log, the status and the report, because the
replay is a copy. No wider run is named. The rest of the engine reads the weave module only through `walk.py`, `crawlidle.py` and
`__main__.py`, which are covered.

## Risks and sensitive actions

- **Memory and time: A is likely to stop the plan.** The second weave peaked at 7.0–7.1 GB, and a directional gather holds about twice
  the candidates, which is about 14 GB, above the stop line of 10 GB. The new kind avoids the second selection with no floor, which
  saves part of it, but the plan expects A to report a crossing and the owner to choose a bound (fewer candidates than 300, or a
  gather in two halves written to disk). The owner decides it; the plan does not.
- **A new file reader.** `check_rows` of the new kind must enforce the given mark and its limits (Increment C, step 1), or a crafted
  or damaged file could pass links below the floor off as given and `show` would print them.
- **The crawl approval.** Replaying the engine into the main tree stops new runs until the owner approves again. The owner picks the
  time.
- **Generic needs and provides.** Short texts like "power source" may pile links onto a few themes. The slots and the cap on given
  links limit this. E's reading shows whether it is a problem. No link is dropped for it, by the owner's rule.
- **Direction lost silently.** A key-ordering habit of the symmetric code could flip links without an error. A's and C's breaks
  cover it.
- **A new file reader.** The file of the new kind is read by `check_rows`, which guards what `show` prints. C asks the owner once
  about a security review.
- Nothing is sent to any model or over the network, and nothing is pushed.

## Review record

**Round 1, the `reviewer` agent (read only), on the whole plan before approval.** Recommendation: blocking findings. Every finding was
checked against the code it named and applied:

- (blocking) The symmetric candidate gather, closeness of rows and median passes put pairs in key order and count unordered pairs, so
  "share the helpers" and "leave the symmetric path unchanged" could not both hold. Applied: the new kind has its own directional
  versions; only order-free helpers are shared.
- (blocking) Given links below the floor of strength meet an `[agreed]` rule with no exception. Applied: choice 5a puts it to the
  owner explicitly at approval, with a recommendation, and E records the answer in the spec as the owner's.
- The places in `weave.py` that branch on two kinds, the per-kind meta keys, the ordered count of pairs and the second no-floor
  selection. Applied: named in "What `weave.py` branches on today" and in C, and the new kind does not run the second selection.
- C would leave the idle window raising on an unknown kind until D. Applied: `WEAVE_STEPS` and both step lists move to C, with the
  crawl's tests in C's verification.
- `crawlstatus.STEPS` was not named. Applied, in C.
- D step 3 used a figure measured only in E. Applied: E writes it.
- Gaps in the floor on incoming links (slot use of given links, their fate in a repair, added themes, the provider cap across a
  repair, ties, order, "available"). Applied in choice 5, new choice 9, B and C; criterion 1 now says what `check_rows` checks and
  what the build's tests check.
- The stop line measured less than the real build, and the expected memory is above it. Applied: A measures the whole build with a
  stand-in floor pass, and the Risks say A is likely to stop the plan.
- K could not be measured before the floor pass existed. Applied: a throwaway stand-in in A.
- `__main__.py` also reads the weave module, and E's rerun missed the log, status and report tests. Applied.
- The cap stated per direction. Applied: 27 in all.
- Security: `check_rows` must enforce the given mark and its limits. Applied in C step 1 and the Risks.

Rejected: none.

**A second model through the review engine** (its rounds 1 to 3, of a bound of 3; the models were `gpt-5.6-terra` for the first
two and `gpt-6.1-sol` for the last). Outcome: converged, with no meaningful changes in the last round. All applied:
- C added the step names but not the exact lists that test them. Applied: C now updates the log test, the spec's log paragraph and any
  report fixture with them.
- The cap on given links per provider makes availability global, so a repair that reran the floor only for touched themes could leave
  an unchanged theme under K. Applied: a repair reruns the floor over every theme under K, with a test.
- (minor) One deliberate break in B assumed the answer to 5a. Applied: it follows the answer.

Left for the owner: the answer to 5a, and K and the given-link cap at B step 1.

## Deferred work

- Following links with a direction in the walk: the walk's own candidate.
- Whether to weigh *stated* over *inferred* texts. That is not done, by the owner's rule against pruning, and is left to the reading.

## Result

### Increment A — done, reviewed, held as a snapshot until the replay (not committed)

**What was done.** In `engine/kb/weave.py`, after `select_same_problem`, new functions of their own: `_closeness_between`,
`_unordered_passes`, `_ordered_passes`, `_directional_candidates` and `select_fit_together`. Nothing else in the module changed, and
`KINDS` still holds two kinds (C adds the third). In `engine/tests/test_weave.py`: `SymmetricSelectionGoldenTest`, a hash of what
`select` and `select_same_problem` give over fixed random themes, recorded from the code at `2604a5e` before any change; a
plain-Python `reference_fit` of the rule; and `SelectFitTogetherTest`, with 10 tests. Built in a scratch git worktree, outside the
main tree, so the crawl's approval stands.

**Verification as run.**
- `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk` from the worktree: 317 tests, OK. The band-edge
  test was added after review, and `SelectFitTogetherTest` was run again: 10 tests, OK.
- Before the code existed the new tests failed (no `select_fit_together`) and the golden test passed.
- Deliberate breaks, each restored byte for byte and checked by hash, all caught:
  - provides and needs swapped: 12 failures;
  - the closeness made the mean of both directions: 12;
  - the pair keys put in key order: 13;
  - one slot pool for in and out: 11;
  - the median over unordered pairs: 11;
  - a pair exactly at the median linked: 1;
  - one book per band dropped for incoming: 11;
  - an edge value put in the band below (after review): 5.

**Measurement (step 4)**, read only, nothing sent to a model (numpy in `engine/.venv`, worktree at `2604a5e` plus this increment,
2 December 2026, on the owner's machine of 16 GB while the crawl ran):
- 17,531 themes in the vectors file, 1,173 left out and 16,358 in. A vector counted only when its text hash matched the theme's.
- 266,214,530 ordered pairs. The median provides·needs is 0.4836, and the band edges are 0.2979, 0.3574 and 0.4250.
- 159,693 earned links.
- Selection 91–96 s, whole run 97–104 s.
- Peak memory footprint 9.68–9.69 GB, and maximum resident 5.3–5.5 GB. This is the same measure as the second weave's 7.1 GB.
- The second run held the 29,296,374 candidate pairs (1.17 GB) alive through the stand-in floor pass and peaked at the same 9.68 GB,
  so the peak is in the gather and not after it.
- **The stop line of choice 8 (15 minutes, 10 GB) was not crossed, with a margin of about 0.3 GB.**
- Incoming earned links per theme, 0/1/2/3/4/5 or more: 83/95/106/392/459/15,223. Outgoing: 35/45/71/405/459/15,343. At most 12 each.
- A throwaway stand-in of the floor on incoming links, below the floor allowed, with its own unfloored gather for the needers under K:
  - K = 2: 178 needers under K, 261 given links on 233 providers, 4 providers at the cap of 3, none left without a provider.
  - K = 3: 284 needers, 545 given links on 465 providers, 12 at the cap, none left.

**Departures from the plan, recorded.**
- Step 4 measured the live vectors file opened read only (`mode=ro`), not a copy. The index disk had about 12.7 GB free against the
  10 GB floor that stops the crawl, and a copy is 1.4 GB. The database has no WAL or shared-memory file beside it, so nothing was
  written there.
- Choice 8 said the floor pass reads the same candidates with no second gather. Under the owner's answer to 5a it cannot: the
  candidates are gathered above the floor, and the merge forgets which end put a pair forward. B needs a second, unfloored gather from
  the needers under K only, which is about 180–290 rows and took under a second in the stand-in. This is put to the owner at B step 1.

**Review.** The `reviewer` agent, 1 round. Recommendation: blocking findings. Every finding was checked and applied:
- (blocking) The stop line was measured with the stand-in apart from the held candidates. Applied: measured again with the candidates
  held, and got the same peak.
- The floored gather cannot supply what 5a allows. Recorded above, for B.
- The golden test covers the selections, not the built file, its meta or `repair_links`. Accepted for A, which changes neither.
  **C records a golden of the built file and of a repair of both symmetric kinds before it changes anything.**
- The step was measured on the live file, not a copy. Recorded above.
- There was no test for a pair exactly on a band edge. Applied: a test, and a break for it.

Rejected: none.

### Increment B, step 1 — the owner's word (2026-12-02)

The owner was shown the figures above and said: **K = 2, keep the cap of 3 given links per provider, and allow the second gather** (the
unfloored gather from the needers under K only, which departs from choice 8's "no second gather").

### Increment B — done, reviewed, held as a snapshot until the replay (not committed)

**What was done.** In `engine/kb/weave.py`:
- the constants `LEAST_IN = 2` and `GIVEN_CAP = 3`;
- `_give_incoming`, the floor on incoming links as choices 5, 5a and 9 say;
- `select_fit_together` now takes `least` and `given_cap`, returns rows of six with the given mark last, and returns `least`, `given_cap`,
  `given` and `no_provider`.

The floor's candidates come from a second gather, unfloored, from the needers under K only (the owner's word above). In
`engine/tests/test_weave.py`:
- the tests of A now run with K = 0 and take the mark off;
- `reference_given`, a plain-Python rescan of every needer each round, not a heap;
- `FitTogetherFloorOnIncomingTest`, with 9 tests. The hand cases use K = 2. The random-theme cases use K of 4 to 8, because random
  themes earn most themes several incoming links and K of 2 or 3 gave the floor nothing to do.

**Verification as run.**
- `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk` from the worktree: 327 tests, OK. This is after
  the review fixes. It was 326 before them.
- Before the code the new tests errored (unknown keyword `least`).
- Deliberate breaks, each restored byte for byte and checked by hash, all caught:
  - given links held to a floor of strength: 28 failures, 2 errors;
  - no cap per provider: 13;
  - given links not marked: 27, 1;
  - a given link to the same book or to itself: 25;
  - the floor counted on outgoing links: 24;
  - needers taken by key, not strongest first: 16;
  - a given link taking no incoming slot: 9;
  - one book per band at the needer dropped: 19;
  - one book per band at the provider dropped: 25.
- The fix for the count of themes with no possible provider has a test of its own. It was not run as a deliberate break.

**Review.** The `reviewer` agent, 1 round. Recommendation: no blocking findings.
- Applied: with fewer than two themes, or every theme in one book, `no_provider` was 0 though every theme was under K with no provider.
  It is now the number of themes when K is above 0, with a test.
- Applied: the docstring of `select_fit_together` said "the earned links".
- Left for the owner: the text of choice 8 still says "no second gather". The owner's word to allow it is recorded above, in the Result.
  Whether to amend choice 8 and approve the plan again is the owner's decision.

Rejected: none. The reviewer could not check the time and memory of the second gather at the real size. The stand-in of A did the same
gather in under a second, and E measures the real build.

### Increment C — done, reviewed, held as a snapshot until the replay (not committed)

**What was done.** In `engine/kb/weave.py`:
- `fit-together` is the third of `KINDS`, with its own files (`weave-fit-together.sqlite` and its previous generation), its own spec
  (fields summary, provides and needs; hashes provides, needs and summary; the link column `given`) and its own meta keys (`least`,
  `given_cap`, `no_provider`). The two symmetric kinds keep exactly their keys.
- `_check_rows_fit`, the check of the link rows of the new kind, as step 1 lists it. It asks for no order of the keys.
- `_build_fit`, the build: one selection, earned and given links.
- `repair_fit_links`, the directional repair, and the branch of `repair` that writes it with the ordered count of pairs.
  `_give_incoming` takes the given links a repair keeps, which count against their provider's cap.
- `show`: the outgoing and incoming links by band, each with its direction, its given mark and the provides and needs texts;
  `ABOUT_FIT` says what the numbers and the direction are.
- The step `weave-fit-together` in `crawlidle.WEAVE_STEPS`, `crawllog.STEPS` and `crawlstatus.STEPS`; `crawl-status` counts its
  repairs with the others; the help of `theme-links`; the three places in `docs/specs/population.md` that name the steps or the kinds.

**Departures.**
- *The order of the repair.* Step 2 says to drop the given links of needers at K, then run the floor. A drop frees an incoming slot and
  a book, and a theme that lost a link fills free slots only once, so a slot freed after the re-gather stayed empty. The repair now drops
  and re-gathers in turn until no given link is dropped. Each pass only drops given links, so it ends. Then it runs the floor over every
  theme under K. A deliberate break of one pass only is caught.
- *More than 27 links on a theme.* `_check_rows_fit` refuses it, but no file that keeps the other rules can reach it. 12 earned links
  out, 12 in and 3 given out is the most the rules allow, and that is 27. The test is therefore that a theme with every slot and the cap
  full has 27 links and is accepted.

**Verification as run.** Python 3.15.0, numpy 2.5.4, worktree at base `2604a5e`.
- Before the code, the C tests errored or failed (18 of them). The two crawl tests of the new step failed for the right reason before
  the step was added.
- `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_walk engine.tests.test_crawlidle
  engine.tests.test_crawllog engine.tests.test_crawlstatus engine.tests.test_crawlreport` from the worktree: 989 tests, OK.
- `theme-links build`, `status`, `show` and `repair` with `--kind fit-together` run through the command's entry point over a small
  vectors file made by the test, under its scratch index root (`FitTogetherCommandTest`). No separate run was made.
- `SymmetricFilesGoldenTest` was recorded before any C change, twice with the same hash, and passes after C. It covers the built files
  and a repair of both symmetric kinds.
- The report fixture gained one `weave-fit-together` line, so its count of lines went from 44 to 45 in two tests.
- Deliberate breaks: 24, each restored byte for byte and checked by hash, all caught. They include the five that step 5 names:
  - the link rows sorted by key on write;
  - `show` printing the needer's provides text;
  - a repair with no floor run again;
  - a repair writing the first weave's file;
  - a needs text not tracked.

  The first run missed three breaks, and tests were added for them:
  - the re-gather of the themes that lost a link (a test that no earned pair that would fit is left out);
  - `no_provider` not written by a repair (a library where themes stay under K);
  - the given mark in `show`.

**Review.** The `reviewer` agent, 1 round. Recommendation: no blocking findings. All seven findings were applied:
- F1: `ABOUT_FIT` said a given link is below the floor. A given link can be above the median when its provider's earned slots are full.
  It now says such a link may be below the floor.
- F2: `show` mixed the two directions in one list per band. Choice 7 says apart, so each band of the new kind now has an `out` list
  and an `in` list.
- F3: the reading of the file trusted the file's own K and cap. It now refuses a file whose K or cap is not the engine's.
  `_check_rows_fit` also refuses what the file alone shows is wrong:
  - a given link on a theme that has K earned incoming links;
  - more given links on a theme than K;
  - any given link when K is 0.
- F4: a given link that the repair could now make earned stayed given. When the provider has a free earned slot in the band, it now
  becomes earned, as a full build would mark it. The test helper asks this of every given link above the median.
- F5: the plan's case of a provider freed elsewhere had no test built to show it. A test made by hand now shows it: an untouched theme
  with no provider gets the freed provider's given link.
- F6: the test of the marks in `show` allowed none. It now compares both marks with the theme's own.
- F7, a departure: C also counts `weave-fit-together` in `crawl-status` and names the third kind in the idle-window paragraphs of
  `docs/specs/population.md`. The plan gives both to D. Adding the kind to `KINDS` already makes the idle window loop over it, so the
  spec would not be true without them. D keeps the tests of the behaviour of the third repair.

Not done from F6: no test or break covers the rule that a repair replaces a link only on a strictly stronger candidate.

**After the review.**
- The verification line again: 991 tests, OK.
- Five breaks of the fixes, all caught.
- The whole list again: 28 of 29 caught. The one missed is "one pass only" of the drop and re-gather loop. Since given links are made
  earned where they can be, the random cases no longer show a slot left free by one pass. A case could not be made by hand in this
  sitting. The loop stays, because it is the safe order.
- The snapshot of C holds 12 files; `engine/kb/weave.py` is sha256 3a52795d…, `engine/tests/test_weave.py` is 07dc66a2….

**Security review (step 6).**
- The owner was asked once about a security review of the reading of the new file.
- The recommendation was to skip it:
  - A crafted file needs write access to the index root, which already holds the theme vectors and the catalog.
  - The file holds only checked ids and whole numbers.
  - The texts `show` prints come from the theme vectors file, cleaned.
- The owner's word (2026-12-02): skip it, and go on to D.

### Increment D — done, reviewed, held as a snapshot until the replay (not committed)

**What was done.**
- `engine/tests/test_crawlidle.py`: `ThirdKindTest`, with 7 tests, over a stand-in for the weave with the three kinds. It covers:
  - the real list of kinds;
  - the order of the three, each logged under its own step;
  - a refused repair of the second kind not stopping the third;
  - a skipped second kind leaving the third its turn;
  - the third's entry test, with 30 seconds left (skipped) and with exactly 45 left (looked at);
  - a stop file made during the second repair keeping the third from being looked at.
- `engine/kb/crawlidle.py`: the docstring of `_weave` now speaks of the later kinds, not "the second".

**Departures.**
- Steps 2 and 3 (the count in `crawl-status` and the paragraphs of `docs/specs/population.md`) were done in C, as C's Result records.
- The tests of step 1 passed when first written. The window's loop already runs over `KINDS`, and C added the step of the third kind.
  So they were not seen to fail before code; D's four breaks show instead that each test bites.

**Verification as run.** Python 3.15.0, numpy 2.5.4, worktree at base `2604a5e`.
- `engine/.venv/bin/python -m unittest engine.tests.test_crawlidle engine.tests.test_crawllog engine.tests.test_crawlstatus
  engine.tests.test_crawlreport engine.tests.test_weave engine.tests.test_walk`: 998 tests, OK.
- The four breaks of step 4, each restored byte for byte and checked by hash, all caught:
  - the third kind never run: 6 failures;
  - the third logged under the second's step: 6;
  - a refused repair of the second ending the loop: 1;
  - the stop file looked at only before the second: 1.

  The first form of the third break returned a value that `_weave` ignores, so it broke nothing and was missed. It was rewritten to
  end the loop.
- Not covered, as the plan says: how long the third repair takes at the real size. E measures it.

**Review.** The `reviewer` agent, 1 round. Recommendation: no blocking findings. It checked each item of step 1 against a test and found
no way for the stand-in to pass on wrong code.
- F1, the departure from step 1 not recorded: it was already written above. The reviewer had read the plan before this entry was written.
- F2, applied: the comment on `KINDS` in `test_crawlidle.py` and the docstring of `WeaveTest`'s stand-in still spoke of two kinds as
  the real list.
- F3, applied: one sentence of `docs/specs/population.md` still said "the first kind ... leaves the second". It now says an earlier
  kind leaves the later ones.

After the fixes: `test_crawlidle` and `test_crawlstatus`, which compares the spec's step list, 440 tests, OK.

The snapshot of D holds 3 files: `engine/kb/crawlidle.py` (sha256 21118601…), `engine/tests/test_crawlidle.py` (83304bc7…) and
`docs/specs/population.md` (effe7115…). The other files are as in C.

### Increment E — done, reviewed, documents not yet committed

**The owner's word (2026-12-02):** "start e", the word to replay.

**Step 2, as run on 2026-12-02**, before the replay.
- What was run:
  - Python 3.15.0, numpy 2.5.4.
  - One copy of the real file of theme vectors (1,485,107,200 bytes, sha256 3c87844c3e3dab0e…), copied into two scratch index roots.
  - The weaves of same mechanism and same problem were built from it twice: with the main tree's code at `2604a5e` (before the change)
    and with the worktree holding A to D (after it).
  - Nothing was sent to any model, and the real index was not written.
- What was compared: a digest of each built file's meta (without the time of the build and the numpy version), its themes and its links.
- Result: both pairs of digests are the same, so the change leaves both existing weaves as they were.

| Weave | Links | Themes | Before | After |
|---|---|---|---|---|
| Same mechanism | 82,725 | 17,383 | 136.7 s | 142.2 s |
| Same problem | 82,179 | 16,866 | 181.7 s | 181.0 s |

- Peak memory footprint of the two builds in one process: 8.04 GB before the change and 8.61 GB after it. The cause of the
  0.57 GB difference was not found.

**Step 1, as done on 2026-12-02.**
- The crawl run in progress was ended with the stop file, at the owner's word. Its window ended as `stopped` at 20:43:59Z, after
  themes for 48 books and 2,128 theme texts embedded.
- The snapshots were replayed in order and committed through the git helper:
  - A: `a0a2a33`;
  - B: `2e67e08`;
  - C: `3ce28f5`;
  - D: `ae093fd`, which also holds this plan's Result for A to D.
- Each copied file was checked against its snapshot's hash. After the replay, the main tree's `engine/` was the same as the
  worktree's.
- The verification line, once in the main tree after the replay: 998 tests, OK.
- The owner approved the crawl in a terminal. The plan's digest is now 851edfebbea1.

**Step 3, the build, as run on 2026-12-02.**
- What was run: `python -m kb theme-links build --kind fit-together` over the real index, under `/usr/bin/time -l`, Python 3.15.0,
  numpy 2.5.4, commit `ae093fd`. The stop file was in place, so no crawl run competed with it.
- Themes: 18,554 in the file of vectors. 17,292 are in the weave, and 1,262 were left out because they have no text.
- Links: 168,845, of which 281 were given. No theme has no incoming link, and no needer was left without a provider (`no_provider` 0).
- Ordered pairs: 297,593,978.
- Edges: 296,511,070, 356,125,462 and 423,902,517. Median: 483,927,906.5.
- Time: 139.4 seconds.
- Memory: maximum resident 4.23 GB, peak memory footprint **10.13 GB**.
- The file `weave-fit-together.sqlite` is 34,738,176 bytes.
- **The stop line of choice 8 (10 GB) was crossed, by 0.13 GB.** A measured 9.68 GB at 16,358 themes. The library has grown by 5.7%
  since, and the peak grew by 4.6%, with the gather. At the themes still to be made, about 426 books, a full build would peak at
  about 12 GB.
- **The owner's word (2026-12-02): "1, accept it and finish e".** The crossing is accepted. A bound on the candidates is left as a
  follow-up, for when the library grows.
- The stop file was removed at 20:51:58Z, and the crawl went on.
- The distribution of links per theme, counted after the review asked for it. It was read only from the weave file (sha256 9cf6f64b…),
  by a script outside the repository, at commit `ae093fd`.
  - Incoming, all: 2: 318, 3: 424, 4: 453, 5: 447, 6: 1,221, 7: 1,013, 8: 803, 9: 1,771, 10: 1,461, 11: 1,072, 12: 8,309.
  - Incoming, earned only: 0: 93, 1: 95, 2: 130, and from 3 up as above. So 93 themes hold 2 given links and 95 hold one, which is the
    281.
  - Outgoing: 0: 43, 1: 38, 2: 92, 3: 439, 4: 445, 5: 496, 6: 1,218, 7: 1,043, 8: 891, 9: 1,811, 10: 1,620, 11: 1,246, 12: 7,750,
    13: 140, 14: 16, 15: 4. The 160 themes above 12 carry given links on top of their earned ones, which choice 5 allows.

**Step 3, a due repair, as run on 2026-12-02.**
- What was run, on a scratch index root:
  - A copy of the real file of theme vectors, 18,554 themes, sha256 e4d5e507ba49ddd0….
  - The themes of 93 books drawn at random (seed 2026), 967 themes, were taken out of a second copy.
  - The weave was built from that copy, then the full copy was put back.
  - Then status and repair were run, each phase in its own process under `/usr/bin/time -l`, at commit `ae093fd`.
  - The real catalog was opened read only, for the ages of the books. Nothing was sent to any model.
- The build from the reduced copy: 16,400 themes, 160,150 links, 129.7 s, peak memory footprint 10.05 GB.
- The status: 892 themes waiting, 5.4 percent of the weave, so the repair was due (not forced). It took 6.7 s.
- The repair: 892 themes added, 160,150 links before and 169,729 after, 11,272 dropped and 20,851 added, 12,077 themes that lost a
  link, 268 given, `no_provider` 0.
- **It took 178.2 s, peak memory footprint 8.97 GB (maximum resident 4.94 GB).**
- **Conclusion: a due repair of this weave costs more time than a full build.** The new themes displace weaker links, and every
  theme that lost one gathers its candidates again. Here that is 12,077 themes, close to a full gather.
- In the idle window a repair begins with as little as 45 s left, so it can run past the window's deadline by about 2 to 3 minutes,
  and it holds about 9 GB in the crawl's process. The plan expected a repair to overrun the deadline (Increment D's verification), but
  not by this much.
- A cheaper repair, which re-gathers a theme only on the side where it lost a link, is left as a follow-up and is not part of this plan.

**Step 4, the reading, 2026-12-02.**

*The sample.*
- Ten themes of the real weave, drawn by `random.Random` with a seed made from the first 16 hex of the sha256 of the weave file
  (9cf6f64bcd8acc8a), so not chosen by hand.
- Each was shown as `theme-links show --kind fit-together` shows it: its provides and needs, its outgoing links with each needer's
  needs, and its incoming links with each provider's provides. 196 links in all.
- One of them is marked given: thermal printer mechanisms → conductive ink technology. (The agent first told the owner there were two.
  That was a miscount of the word in the file's header, and it was corrected.)

*The owner's words.* "I used an AI model from another vendor to check the links as this project is intended to be used by a research
agent rather than a human." The owner then gave that model's reading.

*The reading by the other vendor's model, given by the owner.* This is a summary, with its words in quotation marks.
- Its test of a link: "If I followed this link, would I obtain a missing method, resource, model, or input—or just encounter another
  discussion of the same subject?"
- Its verdict: "the sample contains some useful connections, but many links connect related language without showing that the
  provider supplies what the receiver lacks". It would trust the weave "more as a source of possible reading suggestions than as a map
  of dependencies".
- The links it found convincing or plausible:
  - Pgx and Crazy Stone into the game simulation platform;
  - agent-based modelling out to cooperation between communicating agents and to economic actors;
  - AI agents and robot behaviour into agent-based modelling;
  - molecular simulation and force fields into synaptic plasticity, though as partial fits;
  - out-of-order execution into instruction-level parallelism;
  - operating-system development and exokernels into network-level fault injection, as partial fits;
  - wireless networking out to the mobile dialog system.
- The failures it names again and again:
  - a result offered where equipment is needed, an analysis where data is needed, or an activity where its prerequisite is needed;
  - a similarly named operation from another field ("connections", "logic", "clock", "links", "network", "long-distance").
- Some of the theme texts are themselves too broad. The axiom of separation "provides a way to avoid logical contradictions", and
  instruction-level parallelism needs "a processor capable of re-ordering instructions".
- High closeness does not save a link: "even high closeness scores can accompany a basic mismatch".
- On given links, it rejects the one in the sample: "It adds apparent coverage without filling the need." Its conclusion: "I would
  rather see an explicitly unmet need than a forced provider, and I would preserve promising partial connections with a sentence
  stating exactly which part they could supply."

*The agent's own reading*, made before the other one was seen, kept apart:
- The links at about 0.75 and above are mostly real fits (the same ones named above, and amateur radio and transformers into long
  distance links).
- Many outgoing links are matches of words, not of needs: "connections", "logic", "paper" and "portable", "clock" and "instruction".
- Because each band has its own slots, the band of wording farthest takes the best of what is there, even when that is weak; interstellar
  travel as a provider of long-distance links is one.
- The links just above the median (about 0.49 to 0.55) are mostly noise. All six incoming links of the axiom of separation are of
  this kind.
- A theme in German matched across languages. One book per band held; the same textbooks recur across many themes.

The two readings agree on the strong links and on the matching of words. Where they differ, the other model is stricter, and its test,
whether a link supplies what the needer lacks, is closer to what the weave claims.

*What was put to the owner.* Whether, after this reading, to keep the given links (5a) or to drop them (K = 0, a change to the
approved plan). The agent recommended keeping them, for three reasons:
- they are marked, and `show` explains the mark;
- they are 0.17 percent of the links;
- the larger fault is in the earned links, which a model check that writes the bridge sentence would address, not a change of K.

*The owner's word (2026-12-02):* "1, keep the given links and finish e".

**Steps 5 and 6, the documents.**
- `docs/specs/weave.md`:
  - a `[proposed]` bullet on the built weave of fit together, with the plan's choices marked as the plan's;
  - an `[agreed]` bullet on given links, with the owner's answer to 5a, the owner's choice at B step 1, and the owner's word after
    the reading;
  - a `[measured]` entry in "Evidence": the build, the first two weaves unchanged, the due repair, the links per theme, and the two
    readings kept apart.
  - Every hunk of the diff is an addition, so no earlier `[agreed]` text was changed.
- `docs/specs/population.md`: the due repair of the third weave, and what it means for the idle window.
- `README.md` and `engine/README.md`: the third kind named, and a paragraph on it in the engine's README.

**Verification.** `test_crawlstatus`, which compares the spec's step list, OK after the edits. No code changed in E after the replay
commits, so the 998 tests run on the main tree then still stand.

**Step 7, the review.** The `reviewer` agent, 2 rounds.
- Round 1: blocking findings, all applied.
  - F1: plan choices sat under the `[agreed]` mark. They were moved to the `[proposed]` bullet.
  - F2: `population.md` said the owner accepted the repair cost, which the owner was never asked. It now says this is not decided.
  - F3: the words given as the owner's were the plan's wording, which the owner answered "yes" to, and a paraphrase. Both are now
    recorded as such.
  - F4 to F6: the agent's reading is now an entry of its own, the other model's rejection of the given link is attributed to it, and
    the model is said to be not recorded.
  - F7: a clause attached to the wrong number.
  - F8: the cap of 27 links on a theme was not stated.
  - F9: step 3's distribution of incoming and outgoing links was missing. It was counted, read only, and recorded above.
  - F10: a stale comment on `WEAVE_RESERVE_S` in `engine/kb/crawlidle.py`. Deferred, since an engine edit voids the crawl approval.
- Round 2: no blocking findings. N1, applied: the open decision on the repair cost is now recorded below.

**Left for the owner.**
- Whether the idle window should repair this weave, given a due repair of 178 seconds and about 9 GB, which can overrun a window by
  two to three minutes.
- A cheaper repair, a bound on the candidates, and a model check of each link that writes which part of the need is supplied, as
  follow-ups.

**Unpushed.** The commits of A to D (`2604a5e` to `ae093fd`) and the earlier `c69b052` are local, and are pushed only on the owner's word.

**After the plan's commit (2026-12-02).**
- Pushed on the owner's word: `main` to `origin`, `d07ab55..682469d`, 7 commits, after a push check with no finding.
- The owner's word on the first point left above: "leave the third weave's repait on the idle window for now". The repair stays in
  the idle window as built. The follow-ups remain open.

**The breaks of C and D run again with the cached bytecode cleared (2026-12-03).** A break that changes a file by the same number of
bytes within the same second can reuse the bytecode of the run before, and the runs of C and D did not clear it. Each list was run
again, by the same scripts outside the repository, in a worktree at the commit that holds its increment: C at `3ce28f5`, whose
`engine/kb/weave.py` and `engine/tests/test_weave.py` match the hashes recorded for C's snapshot (3a52795d…, 07dc66a2…), and D at
`ae093fd`. The bytecode of `engine/kb` and `engine/tests` was deleted before each break and the tests ran with `-B`; Python 3.15.0,
numpy 2.5.4. **The results are those recorded:** C 28 of 29 caught, the one missed again "one pass only"; D 4 of 4, failing 6, 6, 1
and 1 tests. Each file was restored and checked by hash.
