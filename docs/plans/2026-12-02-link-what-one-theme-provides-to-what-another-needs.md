# Link what one theme provides to what another needs

Status: Proposed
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

Empty until work starts.
