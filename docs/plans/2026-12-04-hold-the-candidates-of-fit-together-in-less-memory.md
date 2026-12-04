# Hold the candidates of fit together in less memory

Status: Completed
Created: 2026-12-04
Candidate: none (a correction that follows from a finding: the full build of fit together passed its stop line of 12 GB on the owner's library, Increment C of plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`)
Specs: docs/specs/weave.md

## Goal

The full build of the weave of *fit together* was ended by its watchdog on 2026-12-04, at a footprint of at least 12.35 billion bytes
after 172 seconds, over the owner's library of 22,932 themes in 2,007 books, with vectors of 2,560 dimensions (Increment C of the plan
`2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, its Result). Nothing was written.

That plan said that, if its build was ended, "bounding the candidates comes first". This plan reads that as bounding the **memory**
the candidates take, not their number. The number of candidates is the cut of 300 per band from both ends, a rule of the weave
(`docs/specs/weave.md`, the bullet "Slots" of fit together), and it does not change here. The owner may read it otherwise when
approving.

Read from the code (`engine/kb/weave.py`), not yet measured:
- **The candidates.** `_directional_candidates` puts forward up to `TOP` (300) partners a band (4 bands) for each theme, from both
  ends. At the owner's size that is about 22,357 providers and 21,444 needers, so about 52.6 million candidates.
- **How they are held.** They are first held as one small array per theme, band and column. Then they are concatenated, which holds
  two copies of five arrays of 64-bit integers. Then `np.unique` finds the pairs put forward twice, which holds more copies.
- **The greedy selection.** The greedy selection of `select_fit_together` turns all five arrays into Python lists before its loop
  starts (`zip(a[strongest].tolist(), ...)`). That is about 8 GB of lists, on top of the arrays.
- **The vectors.** The vectors are held twice for the whole selection: as the lists of rows `_prepare_fit` makes, and as the matrices
  stacked from them. That is about 1.4 GB each time. The build's caller holds a third copy, in single precision.
- **The samples fit this reading.** The footprint samples of 2026-12-04 show a peak of about 9.6 GB while the candidates are found and
  their pairs made unique, a fall to about 6.8 GB, and then a rise past 12 GB within ten seconds, when the lists are made.

When the plan is done:

1. The build of fit together gives **the same links, counts and file as today** for the same input, and so does its repair.
2. The candidates are held compactly:
   - their indexes and closeness are 32-bit, their bands 8-bit;
   - they are written into arrays made once per block, not gathered as small arrays;
   - the pairs put forward twice are found with a key of 64 bits;
   - the greedy selection of a build and the candidate steps of a repair take the candidates in chunks of a fixed size, instead of
     turning every one into a Python list at once;
   - the vectors are held once during the selection.
3. A stand-in for the build is measured before and after the change, by phase. The stand-in is made-up themes of the owner's shape,
   held as the build holds them (below, "Assumptions"). After the change its peak is **at most 8 GB**. That leaves room for the rest
   of the build under the line of 12 GB of the plan before, and for some growth.
4. The spec records the measurement and the reason. Increment C of the plan before can then be run again on the owner's word.

## Scope

- `engine/kb/weave.py`:
  - `_directional_candidates`: compact arrays made once per block, and the pairs put forward twice found with a 64-bit key, made
    in a small helper of its own so that a test can check its type;
  - `_prepare_fit`, `select_fit_together` and `repair_fit_links`, which also calls `_prepare_fit` and stacks what it returns: the
    vectors held once;
  - the greedy step of `select_fit_together`, and the loops of `repair_fit_links` over its candidates: candidates taken in chunks;
  - a constant for the size of a chunk.
- `engine/tests/test_weave.py`: the tests of completion criterion 2.
- `docs/specs/weave.md`: the limits of the weave of fit together, and a measured entry.

## Non-goals

- **The cut on the candidates.** It stays 300 per band from both ends, the rule of fit together (spec, "Slots"). A lower cut changes
  the links, and is a choice for the owner.
- **The rule of selection.** That is the slots, the bands, the floor, K and the cap of given links, and the order in which candidates
  are taken.
- **The floor on incoming links** (`_give_incoming`). It holds the candidates of the needers short of earned incoming links only:
  in the measured entry of fit together (2026-12-02, 17,292 themes, before themes joined by halves), 93 themes had no earned incoming
  link and 95 had one. That is in the low hundreds, so chunking it would risk the order of ties for little gain.
- **The precision of the vectors.** They stay 64-bit floats: single precision would round some closeness values differently and could
  change links.
- **Measuring the repair.** Its memory depends on how many themes lose a link, which made-up vectors do not stand in for. It takes the
  same compact candidates, but its peak at the owner's size is not measured here.
- **The other weaves** (same mechanism, same problem and alike). Their `_candidates` has the same pattern. Same problem peaked at
  7.03 GB at 14,924 themes. Scaled by the themes, that may be about 10.8 GB at 22,932 themes, an extrapolation and not a measurement,
  so it is deferred.
- **Running the build on the owner's library.** That is Increment C of the plan before, on the owner's word, after this plan.

## Assumptions and constraints

- **The stand-in for the build.** A scratch script makes the themes of a library of the owner's shape:
  - random unit vectors of 2,560 dimensions;
  - 22,932 themes over 2,007 books, with book sizes drawn to a median of 5 and a largest book of 445;
  - 983 themes with no needs, 70 with no provides and 505 with neither, as read on 2026-12-04;
  - every random draw from one generator with a fixed seed, 20261204, written in the script and in the record, so the runs before
    and after the change are made on the same themes. The script also writes a SHA-256 of the vectors and the books it made, and the
    two runs must print the same hash.

  It holds them as the build holds them before it calls the selection: a dictionary of single-precision vectors, and the lists
  built from it. Then it calls `select_fit_together`, the code under test and not a copy of it. It reads none of the owner's data and
  writes nothing but its log.
- **What the stand-in is good for.** At this size each theme fills its 300 candidates in each band from both ends, whatever its vectors
  mean. Random vectors give fewer pairs put forward from both ends than real ones, so the count of candidates is near its worst case.
  The stand-in is a fair bound for the candidates and the greedy selection. It is not one for the floor or a repair, whose sizes
  depend on what the vectors mean.
- **The peak is read from the kernel's high-water marks, not from samples.** Samples can miss a peak between them, so they do not
  decide the 8 GB:
  - the stand-in runs under `/usr/bin/time -l`, whose "peak memory footprint" at exit is the peak of the whole run, and is the figure
    the target is judged by;
  - for the phases, the script wraps, in the module, `exact_quantiles`, `_directional_candidates` and `_give_incoming`. Each wrapper
    writes, at entry and at exit, the time and the high-water mark of the resident set so far (`resource.getrusage`, `ru_maxrss`). The
    rise of that mark within a phase is the most that phase added. The greedy selection is the span from the exit of
    `_directional_candidates` to the entry of `_give_incoming`.
- **The watchdog** is a scratch script, fixed and hashed before it runs. It is a guard, not the measure: it samples `footprint` every
  second, and ends the stand-in past 11,000,000,000 bytes or 30 minutes. The line is below the build's 12 GB because the footprint can
  jump by 2 GB between samples. A run it ends has no figure from `/usr/bin/time` at exit, and its phase marks stand only up to the
  last wrapper it passed.
- **The run before the change** is expected to be ended in the greedy phase. What it records is the footprint at the end of each phase
  it reaches. Its peak while the candidates are found and made unique checks the stand-in against the owner's samples, which were
  taken every 5 seconds, so the owner's true peak there may have been above 9.6 GB:
  - a peak of 7.2 GB or more in that phase agrees;
  - a run ended at the watchdog's line of 11 GB before that phase is over also agrees, since the stand-in then holds at least as much
    as the owner's build;
  - a peak below 7.2 GB means the stand-in does not stand in: stop and report before changing code.
- **The crawl.** Each run is made with the crawl paused by `crawl.stop`, on the owner's word, as for the build of 2026-12-04, because
  an idle window may repair a weave beside it.
- **The pair put forward from both ends.** The two ends work a pair's closeness out in different ways, provides·needs from the
  provider's rows and from the needer's. They can differ in the last bit, which can change a link at the owner's size. The code before
  keeps the provider's value: the provider's candidates come first, and `np.unique` keeps the first. The change keeps that rule: the
  provider's candidates before the needer's, and a stable choice of the first.
- **An edit under `engine/kb` voids the crawl approval.** The change is built in a worktree and copied to the main tree once it is
  verified and reviewed. The owner approves the crawl again in a Terminal after the commit.
- **Tests in a worktree.** A worktree has no `engine/.venv`, so the tests run from the worktree's root with the main tree's interpreter,
  by its absolute path.

## Completion criteria

1. Each point of the Goal holds.
2. Tests show the same links and counts as the code before:
   - against the plain references `reference_fit` and `reference_given`, on random themes with and without one-half themes: a build
     and a repair with chunks of 1, 7 and the default size, and the floor with the compact candidates;
   - with a stub of `_closeness_between` that gives the two ends of one pair different values, where the provider's value is the one
     kept;
   - with the golden test of fit together keeping its hash, and the existing reference tests passing unchanged.
3. On a made-up library small enough for the code before to finish (about 3,000 themes), the code before (`git show` of the commit the
   worktree starts from) and the changed code give the same output of `select_fit_together`: the links, the edges, the median, the
   pairs, the left-out themes, the halves, the given count and `no_provider`. A file is not compared byte for byte, since its meta
   holds the time of the build and the version of numpy. This is run once, in a scratch script, and recorded.
4. Deliberate breaks are caught:
   - a chunk that drops its last candidate;
   - a chunk boundary that resets the slots taken;
   - the needer's value kept for a pair put forward from both ends;
   - the key of a pair made in 32 bits, caught by a test of the type the helper of the key returns (a build of more than 46,340
     themes, where 32 bits would overflow, is too large for a test).
5. The measurement before and after the change is recorded with its provenance: the command, the hashes of the scripts, the
   versions, the commit, the high-water marks by phase and the conclusion. The stand-in's peak after, the peak memory footprint that
   `/usr/bin/time -l` reports for the whole run, is at most 8 GB.

## Increments

### Increment A — Measure, then hold the candidates compactly and take them in chunks

**Outcome:** the build of fit together gives the same links with the stand-in's peak at most 8 GB at the owner's size, measured.
Its repair takes the same compact candidates.
**Dependencies:** none.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`, `docs/specs/weave.md`.
**Steps:**
1. Write the stand-in and the watchdog as scratch scripts, fixed and hashed. On the owner's word, with the crawl paused, run them on
   the current code. Check the stand-in against the owner's samples as the Assumptions say; stop and report if it does not agree.
2. In a worktree, write the tests of completion criterion 2, with the size of a chunk as a parameter of the functions it changes. See
   the tests that use the new parameter or the stub fail.
3. Change the code as the Scope says; make the tests pass.
4. Run the comparison of completion criterion 3.
5. Break it as completion criterion 4 says, and see a test catch each break.
6. With the crawl paused, run the stand-in on the changed code. If its peak is above 8 GB, stop and report to the owner what each
   phase holds. Do not change the cut or the precision.
7. Record a measured entry in the spec and update the limits of fit together.
8. After the review, copy the changed files to the main tree, verify there again, and commit.
**Verification:** from the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave`; in the main tree, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave`; `wb run code-work check`;
`git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-hold-the-candidates-of-fit-together-in-less-memory#A`.

## Verification for the plan as a whole

The plan has one increment, so its recorded verification is the plan's. Afterwards, Increment C of the plan
`2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has` is run again on the owner's word, under that plan's
watchdog and stop line. That run is the check on the owner's library.

## Risks and sensitive actions

- **The crawl approval** is voided by the commit until the owner approves the crawl again in a Terminal.
- **The crawl is paused** for each run of the stand-in, on the owner's word, and resumed after it.
- **Memory:** the run before the change reaches its line, as the build did. The watchdog ends it, and only a scratch process is lost.
- **A change of links** would be a silent change of the weave. The tests compare with the plain references, and with the code before
  on a made-up library, and the golden file must keep its hash.

## Review record

### The plan, review by the `reviewer` agent (read only; 2026-12-04), 3 rounds of 3, 3 exchanges

- **Round 1, no blocking finding.** Eleven not blocking, all applied:
  - the citation of the cut, with the reading of "bounding the candidates" stated;
  - the figure of same problem corrected and marked as an extrapolation;
  - the stand-in measured as the build holds its inputs;
  - the vectors held once;
  - the provider's value kept for a pair put forward twice, with a stub test;
  - a 64-bit pair key, with a break;
  - a comparison with the code before on a small library;
  - the method of the measurement (sampling, line, phases, agreement);
  - the Outcome narrowed to the build;
  - the floor and the repair's measurement as non-goals;
  - the limits of the stand-in.
- **Round 2, no blocking finding.** Six not blocking, all applied:
  - criterion 3 compares the output, not the file's bytes;
  - the floor's figure described as the spec does;
  - the repair named for the vectors held once;
  - the key in a helper whose type a test checks;
  - no pointer to an untracked list;
  - the agreement rule for a run ended before its phase is over.
- **Round 3, no blocking finding.** One wording point applied (criterion 2: chunks for a build and a repair, the compact candidates for
  the floor). One note needs no change: the agreement rule has no upper bound, which makes the stand-in at least as heavy as the build.

### The plan, peer review through the review engine (2026-12-04), 3 rounds of 3, converged

- **Round 1** (gpt-5.6-terra), one major finding, applied: one-second samples cannot show a peak of at most 8 GB. The target is now
  judged by the whole-run peak footprint that `/usr/bin/time -l` reports, and the phases by high-water marks of the resident set at
  the wrappers' entry and exit; the sampling watchdog is only a guard.
- **Round 2** (gpt-5.6-terra), one major finding, applied: the random stand-in was not reproducible. It now draws from one generator
  with a fixed seed, recorded, and prints a hash of its inputs that must match between the runs before and after.
- **Round 3** (gpt-6.1-sol, the profile's model for that round), no meaningful finding: converged.

### Increment A, review by the `reviewer` agent (read only; 2026-12-04)

- **Round 1, one blocking finding, applied:** the limits of fit together in the spec still gave the figure from before the change;
  the bullet now gives the peaks before and after.
- **Not blocking, applied:**
  - the measured entry took 12.9 GB, a rounded reading, as the owner's peak; it now says at least 12.35 billion bytes, so the build
    adds at least about 2.2 GB to the selection;
  - the phases were given only from footprint samples; the entry now gives the high-water marks of the resident set by phase as the
    plan asks, and the samples beside them, since the resident set is far below the footprint on this machine;
  - the hashes and the commands are given in full.
- **Not blocking, recorded (Result):** the arrays are made once per call, not once per block; the halved repair cases are pinned
  against the repair at the default chunk, not against an outside reference.
- **Round 2, no blocking finding.** Two not blocking, applied: the size of the due repair named in the limits (17,292 themes), and
  the scratch scripts cited by their hashes, not by file name. 2 rounds of 3, 2 exchanges.

## Deferred work

- The same compaction for the candidates of the other weaves, same problem first, if their builds near the line.
- The memory of the repair of fit together at the owner's size.
- Increment C of the plan before, the build on the owner's library, after this plan and on the owner's word.

## Result

### Increment A (2026-12-04)

- **The change** (`engine/kb/weave.py`):
  - `_directional_candidates` writes its candidates into five arrays made once for the call, at the most there can be: indexes,
    closeness and wording 32-bit, the band 8-bit. The pairs put forward twice are found by `_pair_key`, 64 bits, and `np.unique` keeps
    the first, which is the provider's. The plan says "once per block"; once per call holds less and was chosen over it.
  - `_in_order` gives the candidates in order `CHUNK` (65,536) at a time; `select_fit_together` and `repair_fit_links` take a `chunk`
    parameter and use it in the greedy step, the step of the new themes and `fill`.
  - `_prepare_fit` returns the matrices, each row copied in and let go, so the vectors are not held twice.
  - `_give_incoming` is unchanged, as the plan says.
- **Tests** (`engine/tests/test_weave.py`, `FitCompactCandidatesTest`, five tests): a build in chunks of 1, 7 and the default against
  `reference_fit` and `reference_given`, with and without one-half themes; a repair in chunks of 1 and 7 against the default, on the
  reference cases and on one-half themes; the provider's value with a stub of `_closeness_between`; the type and value of the key past
  46,340 themes; the compact types. On the code of `5870db9` they fail (97 errors, 1 failure: no `chunk`, no `_pair_key`, 64-bit
  arrays); the provider's value passes there, as it should.
- **Verification:** from the worktree's root, `engine.tests.test_weave`: 301 tests, OK. After the review, the four files copied to the
  main tree: `engine/.venv/bin/python -B -m unittest engine.tests.test_weave`, 301 tests, OK; `wb run code-work check`, no problems;
  `git diff --check`, clean.
- **Deliberate breaks**, each caught: a chunk that drops its last candidate (6 tests fail), a chunk boundary that resets the slots
  taken (the new build test), the needer's side first (the provider's-value test), the key in 32 bits (the key test).
- **Completion criterion 3:** on 3,000 made-up themes the code of `5870db9` and the changed code, in separate processes, give the same
  JSON at K of 2 and 40.
- **The measurement** (the spec's measured entry): the stand-in at the owner's shape peaked at 10.19 GB before and **6.11 GB** after,
  171 and 123 seconds, with the same inputs and the same 257,328 links. Before the change, the stand-in's candidate phase sampled
  9.47 GB, which agrees with the owner's 9.6 GB.
- **The crawl** was paused for each run, on the owner's word, and resumed after each.
- **Not anchored:** the halved repair cases are compared with the repair at the default chunk; the old repair is pinned by the
  reference test's golden hashes on full themes only.
