# Weave

Status: Draft

This specifies the weave, the exploratory layer that connects themes across the library so that an agent can find a combination of
ideas from unrelated fields that solves a problem none of them was written for. It belongs to the design in `knowledge-base.md` and
builds on the theme (`theme.md`), the card (`card.md`), the shelf (`shelf.md`) and the reading module (`reading.md`). **All of it is
exploratory, and nothing here is final.** The spec stays `Draft` until the owner approves it, and any statement can be reopened.
Each statement carries one of three marks:

- **[agreed]** The owner said it. It is the working position and it can still change.
- **[proposed]** The assistant's suggestion. The owner has not decided it.
- **[idea]** Exploratory. It is recorded so it is not lost, and it is not a requirement.

**This spec was revised after the first cross-field transfer experiment** (see "Evidence"). The experiment measured how far search over neutral descriptions gets on its own, before any weave exists. It does not decide how much of this spec is needed, and every statement below that is not marked [agreed] is still a hypothesis.

## Purpose

**[agreed]** Set by the decision `2026-11-11-the-library-equips-a-research-agent-to-extrapolate`; the points below are the owner's.

- The weave helps a research agent find novel, non-obvious concepts across fields. The agent, not the library, decides whether a find
  is worth pursuing, and the weave judges nothing for it.
- The aim is to extrapolate and not to interpolate. The agent's own knowledge is common, and the larger gap is seeing how ideas from
  separate fields fit together, and that a field outside its search parameters can shape a solution.
- The unit is one theme and a thread joins two themes. The owner's word *idea* means the same unit. The key ideas that cards hold
  today are the early, coarse form of themes (`knowledge-base.md`, "Vocabulary").
- The weave carries the agent from a theme a search found to distant themes it did not ask for. Its links must not be limited to
  strongly paired themes, or it becomes a search engine again. Weak and cross-field links are the point.
- The agent sets a weighting (narrow, medium, wide or similar, a short named scale; the default leans wide) and a distance (steps
  along threads, within the bounds the weighting sets). Noise is expected and accepted if each item is cheap to skim. The names and
  behaviour of the levels, how a level bounds the distance and what a step counts are open.

## Scope

A thread connects two themes, possibly from different shelves. The weave is the set of threads, with the ledger of pairs judged.
This spec covers the problem the weave is for, what a thread is, how candidate pairs are found and judged, how the graph is kept
sparse without losing novelty, where it is stored, how it is used at query time, how it is kept private and safe, and how it is
tested. It does not cover how themes are made or how the agent searches, which have their own specs.

## Non-goals

- **[agreed]** Verifying claims. A thread is a lead to follow, and a combination built from threads is a hypothesis.
- **[proposed]** A knowledge graph of facts. A thread says two ideas relate in a stated way, and carries a reason and a confidence.
  It does not assert that either idea is true.
- **[proposed]** Judging every pair. The space of pairs is far too large, so only candidates are judged.
- **[proposed]** Changing a book or a theme. The weave is derived and rebuildable.

## Assumptions and constraints

- Themes have a domain-neutral description with five parts: the problem it solves, the method in general terms, what it needs, what
  it provides, and where it would not work (`theme.md`).
- At the expected scale there may be millions of themes. On rough assumptions of 200,000 books, 2 MB each and 30 themes each, that is
  about 6 million themes, and an unconstrained graph would have tens to hundreds of millions of threads. A real disk-based vector
  index would be needed, and relevance scoring and duplicate detection would decide whether the result is useful. These figures are
  the assistant's assumptions, and the first extraction test suggests 30 themes per book may be high for short papers and low for
  long books.
- Judging a pair uses a model. The local model does the bulk, and the stronger class is used where it earns its cost (`models.md`).
- Threads and the ledger connect many books, so they live in the index root and are backed up with it (`library.md`).
- A thread with a private theme at either end is invisible to a guest (`shelf.md`).

## Behavior

### The problem

- **[idea]** Three unrelated shelves A, B and C, and a problem D with little relation to any of them, where a part from each,
  combined, gives a novel solution that would be very hard to find otherwise. The weave is meant to find that.
- **[proposed]** A sharper form of the same problem: a target problem stated in its own field's words, and a theme from a distant
  field that solved a structurally similar problem. Famous cases are simulated annealing from statistical physics, bandit methods
  into game search, and sequential testing from quality control into engine testing.
- **[proposed]** The previous standalone generator found little that was new, probably because it searched one domain at a time, its
  entries were answers and not leads, it was consulted only on request, and its library was thin. This is a guess, and it is why
  the weave looks across shelves.

### What a thread is

- **[idea]** A thread connects two themes. It holds: the two theme ids and the generation of each, a kind, a weight, a one-line
  reason that cites both themes' excerpts, a confidence, and a record of the model, prompt version and date that judged it.
- **[agreed]** A link made without a model judging the pair holds (the owner, 2026-11-13): its kind, the two themes, the structural
  closeness and the wording distance as numbers, which texts of the two themes matched and in which direction, and what lets the
  agent check it (the stated or inferred mark, the book's own words and the citation of each theme). It holds no model, prompt or date
  of judging, because none judged it. The library never drops a link because it looks weak or noisy to a reader, because what looks
  like noise to one search may be a find for another; the agent decides what is worth pursuing. The one rule that leaves a link out
  for its closeness is the floor of strength under "Keeping the graph sparse", which is the weave's own measure and no judgment of
  use.
- **[agreed]** The weaves are separate (the owner, 2026-11-13): each is a set of links of one kind, with a score that means one
  thing, rebuilt on its own. The kinds are *alike*, *same mechanism*, *same problem*, *fit together* and *builds on* (positive), and
  *incompatible* and *disagrees* (negative). *Same problem* is the owner's addition to the first six: the problem is close across
  fields and the method differs, so it shows how other fields solved the same problem, the mirror of *same mechanism*. The order of
  building, agreed with the owner's reading of the agent's table: *same mechanism*, *fit together*, *same problem*, then *alike*,
  which is kept as a reference for when the agent is in its home field and is not walked by default; *builds on* waits for reference
  data, and *incompatible* and *disagrees* wait for a model to judge each pair. Which of these the first plan builds is not decided.
  Whether weights are needed at all is open.
- **[idea]** What each kind is for. *Alike* (similar subject) maps the neighbourhood. *Same mechanism* (works the same way
  underneath, from a different field) is probably the main source of surprise. *Fit together* (one theme supplies what the other
  needs) is for combinations. *Builds on* (cites, extends or replaces) is the cheapest, because the citations come from the
  sources. *Incompatible* (assumptions clash) stops combinations that cannot work. *Disagrees* (contradicts) surfaces a tension as a
  lead and filters nothing out. *Same problem* (the problem is the same, the method differs) shows how else the problem has been
  solved.
- **[idea]** Combinations are never precomputed, because there are too many. Only themes and threads are prepared ahead, and a
  combination is composed at query time and cites every theme behind it.
- **[proposed]** *Fit together* and *builds on* are directional: the first theme provides what the second needs, or the second extends
  the first. The other kinds are symmetric.
- **[idea]** Novelty tends to sit on weaker, cross-shelf threads, so a search needs a setting for how far from the obvious to go.
- **[idea]** How the weaves might combine: look for themes far in topic but close in mechanism or fit, then drop the incompatible
  ones. Roughly the same-mechanism and fit-together scores, minus the alike score, minus incompatible. The hard weaves are same
  mechanism, fit together and incompatible, because they need the domain-neutral descriptions and recorded assumptions. A start, as
  the owner agreed on 2026-11-13: same mechanism, fit together and same problem, with alike as a reference, adding the rest once
  those produce something worth filtering.

### Staged build

- **[proposed]** The weave is built in stages, and each stage is built only if the evidence says the one before it is not enough.
  This holds for the stages in which a model judges pairs. It does not hold for stored links that no model judges, which are built
  as the next bullet says.
- **[agreed]** Links that no model judges are precomputed and stored (the owner, 2026-11-13), and are not made at the time of a
  search. A link depends on the two themes and not on any question. What depends on the agent's question, such as whether an
  ordinary search of it would have returned a theme, which links to follow, and the closeness of a theme to the question, is worked
  out at query time on top of the stored links. Stored links need no model call per pair, and a weave records the generation of
  each theme it processed, those left with no link included, so that it is rebuilt when the themes change and a theme the floor left
  with no link is not taken for one that is waiting.
- **[proposed]** *Stage 0, no weave.* The agent restates the problem abstractly, splits it into sub-problems, and searches the
  neutral descriptions of themes across all shelves for each (`reading.md`). The cross-field experiment measures how far this goes,
  including the composite problem where a theme from each of three shelves is needed.
- **[proposed]** *Stage 1, threads made at query time.* The agent or a model judges candidate pairs among the themes a search just
  retrieved, and uses the answers for the brainstorm report. Nothing is stored except an optional cache in the ledger. This tests whether
  judging pairs adds anything, without paying for a graph.
- **[proposed]** *Stage 2, stored threads that a model judged.* Threads are precomputed for the pairs most likely to matter and
  kept, with the ledger, so a search can follow them without judging again. It is built only if Stage 1 shows value and is too slow
  or too costly to run at query time. It is not the stored links of the agreed bullet above, which no model judges.
- **[proposed]** The decision between the stages is made on measures (see "Testing"), not on enthusiasm. This spec stays at the
  level of hypothesis until then.
- **[proposed]** The measures so far do not fit the purpose above. The cross-field experiments and the trial of cross-field search
  measured the retrieval of known transfers, the rank of a book the owner expected, and the rating of pairs by fit. None measured
  whether an agent extrapolates, so they do not show that Stage 0 is enough or that a stage above it is needed. Which stage to build
  is open until a measure for that exists, and a gate of the form "build the next stage only if search alone fails on retrieval" no
  longer stands.

### Finding candidate pairs

- **[proposed]** *Free threads first.* Some relations cost no model call. A resolved reference from one book to another gives a
  *builds on* thread. Shared authors, shared subject codes and "same work" notes give weak links (`book.md`). These are objective
  and are recorded as such.
- **[proposed]** *Neighbours in neutral space.* Candidates are the nearest neighbours of a theme in the embedding space of the
  neutral descriptions, taken across shelves and fields, and not only within the theme's own.
- **[idea]** *Provides and needs.* For *fit together*, the *provides* part of one theme is matched against the *needs* part of
  another, which needs those parts embedded separately. This is cheap and fits the five-part structure.
- **[agreed]** *Distance in field* is a wording distance and nothing stronger (the owner, 2026-11-13): the closeness of the summary
  vectors of the two themes, which are their own words, taken at the level of the theme and not of the book, so that a book on
  several topics does not blur them. It is carried on each link as a number and never as a pass or fail. It stands in for field and
  does not measure it, and it fails when a transfer borrowed the vocabulary of its home field. Where Wikipedia or arXiv categories
  exist they are shown beside it as evidence. The shelves' buckets are not used: the walk and its ranking do not read a book's shelf, though most books have moved off the default shelf since placement began (4,680 of the 4,734 books with a placement proposal had moved, read with `place-review --list` on 2026-12-30).
- **[proposed]** Near-duplicates and themes of books marked as the same work are marked, so they do not create strong, useless *alike*
  threads (`theme.md`).

### Judging

- **[proposed]** A model is given two neutral descriptions and their excerpts, and returns a kind, a weight, a one-line reason that
  cites both excerpts, and a confidence. A reason that does not refer to both excerpts is rejected.
- **[proposed]** Judging is staged by cost. The local model does the first pass over candidates, and the stronger class judges the
  survivors, if the cross-field experiment shows that class earns its cost.
- **[proposed]** Judging is a pipeline stage like any other: queued, resumable, idempotent, and subject to the shelf budgets and the
  model quotas (`pipeline.md`, `models.md`). It runs at low priority, after cards and themes.
- **[proposed]** Priority goes to pairs with a large field distance, high-confidence themes, and themes from shelves the owner has
  given weight.

### Keeping the graph sparse without losing novelty

- **[idea]** Two protections for novelty. Sparsifying the graph must not keep only each theme's most similar neighbours, which are
  the obvious ones: each theme keeps a quota of neighbours from other shelves and fields as well, and low-weight threads are kept
  and not pruned.
- **[agreed]** The reachability rule (the owner, 2026-11-13). In this rule a *link* is the line between two themes (this spec's
  *thread*) and a *weave* is a set of links of one kind. **Cap, for every weave:** no theme keeps more than a set number of links
  in all; when a theme is full, the themes that wanted it choose their next candidate, so that the cap holds back the generic
  themes that a choice made for variety of distance piles links onto. A link is turned away because its theme is full and not
  because it is weak (the floor of strength below is a separate rule). **Floor on incoming links, for a directional weave only** (*fit together*, and *builds on* when it exists): a theme with fewer
  than a few incoming links is given some, chosen from the themes whose *provides* is closest to its *needs*. A symmetric weave
  needs no such floor, because its links can be followed both ways and a theme is reached by its own links. For a symmetric weave
  the cap is the slot rule below, which holds a theme to 12 links; the cap near 60 that the first measurement under "Evidence"
  suggested, for a choice made without slots, is not needed. The numbers for a directional weave are set in the plan.
- **[agreed]** The slot rule, which links a theme keeps (the owner, 2026-11-13). The links of a symmetric weave are two-way. Every
  pair of themes of different books falls in one of four bands of wording distance, the quarters of the summary closeness over all
  such pairs, and the edges of the bands are stored with the weave. Each theme has 3 slots in each band, so at most 12 links. A link
  takes one slot at each end, a theme links to at most one theme of one book in a band, and links are accepted from the strongest
  closeness of the weave's kind down (method closeness for *same mechanism*). When a theme's slots are full, the themes that wanted
  it take their next candidate. Slots for a directional weave are not decided.
- **[agreed]** A bound on the candidates (the owner, 2026-11-13, on the agent's recommendation): each theme puts forward only its closest 300 partners in each band,
  so that memory grows with the number of themes and not with its square. A theme whose candidates in a band are all taken, or all of books it already links to in
  that band, gets no further link there even if other partners are free. How often this changes a result is measured on the owner's library by building with and
  without the cut, and the rule without it (rounds of further candidates for themes with free slots) is brought to the owner only if the measurement shows real
  differences.
- **[proposed]** A pair whose wording closeness is exactly on an edge is in the band above it.
- **[proposed]** Built: `engine/.venv/bin/python -m kb theme-links build` makes the weave of *same mechanism* from the file of the theme vectors (read only; nothing is
  sent to any model) and puts `weave-same-mechanism.sqlite` in the index root, in a folder of its own under a lock, keeping the generation before; the file records every
  theme it processed with its number of links, those left with none included, and what it was made from. The closeness is an integer in billionths and the median and
  the edges are exact (`engine/kb/weave.py`; `engine/README.md`). `theme-links show BOOK_ID THEME_ID` prints the links of a theme by band, each with the other theme as a search shows a theme, the closeness, the wording closeness and the matched texts, read only and without numpy; it says how many themes wait and how many are left out, with a fixed note for each kind (`left_out_note`, also in `status`) that says what the left-out number means: themes with no text, or no usable vector, for what the weave links by, which no repair or build of it can link, which may be in the other weaves and whose books are still found by the other searches; it is never a warning (plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`); and it warns, with the reasons and the command, only when the rule of `status` says a repair is due or a full build is needed (the walk does the same; plan `2026-12-03-warn-from-the-walk-only-when-the-weave-is-due`). `theme-links status` says what waits to be linked and whether a repair is due (waiting themes at 5 percent of the weave, or the oldest waiting book 30 days old) or a full build is needed (more than 5 percent of the themes changed or gone, or the vectors of another model); `theme-links repair [--now]` adds them as the adding-books rule says and writes the next generation as a new file, never over the file in place. Limits accepted after a security review of the weave module (2026-11-13): a weave file has no integrity tag, so a repair keeps the numbers the weave in place holds and only a full build works them out again; a leftover folder that cannot be removed makes a build refuse; a hot journal next to the weave makes it unreadable and a build then goes on from the generation before; and a build or a repair needs memory and time that grow with the number of themes (about 260 MB and 8 seconds at 2,000 themes), so a library of tens of thousands of themes needs an index for the candidates. The batching numbers are constants of `engine/kb/weave.py` that the owner may tune.
- **[proposed]** Built, the weave of *same problem* (plan `2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs`): every command above takes `--kind same-problem` (and `--kind same-mechanism`, the default, which acts as it always did); the file is `weave-same-problem.sqlite` with `weave-same-problem.previous.sqlite` for the generation before, under the same lock. A link joins two themes of different books whose **problem** vectors are close; the floor is the exact median of the problem closeness over the pairs of themes of different books; the bands come from the summary closeness; the slots, the one link to one book in a band and the cut on the candidates are those of the first weave. **Each link also carries the closeness of the two themes' method vectors as a number of its own, which decides nothing** (the plan's choice for "the method differs", which the owner approved with the plan: it is shown, not enforced, and no link is dropped for it; an enforced difference would be a different weave). A theme is in the weave with a usable summary and problem vector, with or without a usable method vector (plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`, approved by the owner: before it a theme needed all three, and 757 themes with a problem and no method were left out on 2026-12-28); a link with an end that has no usable method vector carries no method closeness (`null`), and is kept, dropped and placed on the same terms as any other, since the method decides nothing. Its row in the themes table holds the hashes of the problem and summary texts and of the method text when the theme was linked with a usable method vector, and the empty string when it was not (no text, or a text with no usable vector), so that a change of any of them is a change of the theme; the column of the method closeness takes a `null` in this file only, and the file refuses a `null` on a link of two themes that record a method and a number on a link to a theme that records none. `show --kind same-problem` prints the problem text and the method text of both themes with the three numbers. The idle window of the crawl repairs both weaves in turn (`docs/specs/population.md`). Limits: the method closeness is range-checked and not worked out again from the vectors when a file is read (the trust the file gives `closeness` and `wording`); a build of the second weave peaks at about 7 GB on a 16 GB machine.
- **[proposed]** Details of the repair, which the agent chose and the owner has not decided: a candidate link takes a free slot, or replaces the weakest link of a full slot if that is
  strictly weaker (of equal weakest links, the one to the greater key); where an end already links to a theme of the candidate's book in that band, that link is replaced if it is weaker
  and the candidate is refused if it is not; a candidate that either end cannot admit changes nothing; and a theme that lost a link takes its next candidates into free slots only.
  A theme that is unchanged but no longer has a summary or a method vector that counts is dropped with its links; in the weave of same problem, whose method is optional, a theme that is unchanged but whose method vector no longer counts is not dropped: the repair finds it apart (the status does not see it, since a method recorded by its hash is taken as usable while its text is the same), drops its links, links it again by its problem with no method closeness and counts it toward the share of a full build, as the repair of fit together does for a lost half (plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`).
- **[proposed]** Built, the weave of *fit together* (plan `2026-12-02-link-what-one-theme-provides-to-what-another-needs`; the rules below are that plan's
  choices, approved with the plan, not decisions of the owner unless marked):
  - *The commands and the file.* Every command above takes `--kind fit-together`. The file is `weave-fit-together.sqlite`, with
    `weave-fit-together.previous.sqlite` for the generation before, under the same lock.
  - *Direction.* A link has a direction: it runs **from** a theme that provides **to** a theme of another book that needs. Its
    closeness is provides(A)·needs(B), so it is stored as written and never put in key order. A→B and B→A are two links, each in its
    own slots.
  - *Bands and floor.* The bands are the quarters of the summary closeness over the unordered pairs of themes of different books, as
    in the other weaves. The floor is the exact median of provides·needs over the **ordered** pairs of a provider and a needer of
    different books (below, "The themes in the weave"): the pairs that have a closeness of this kind. With every theme of both halves
    this is every ordered pair, as before (plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, its
    reading of the `[agreed]` floor of strength, approved with the plan).
  - *Slots.* A theme keeps 3 outgoing and 3 incoming earned links in each band, one book per band at each end, so at most 24 earned
    links. The cut on the candidates is 300 per band, from both ends in a build; in a repair a theme puts forward its own from the
    side where it lost a link (below).
  - *The memory of the candidates* (plan `2026-12-04-hold-the-candidates-of-fit-together-in-less-memory`). The candidates are held
    compactly: their indexes, closeness and wording are 32-bit and their band 8-bit, in arrays made once for the whole gather. A pair
    put forward from both ends is found by a 64-bit key and keeps the value its provider worked out. The greedy selection of a build
    and the steps of a repair take the candidates 65,536 at a time (`CHUNK`), not all at once, and the vectors are held once during
    the selection. None of this changes a link. The floor on incoming links holds its few candidates as before.
  - *The themes in the weave.* By halves (plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, which
    replaced the rule that a theme needs all three vectors): a theme with a usable summary and a usable provides vector is a
    **provider**, one with a usable summary and a usable needs vector a **needer**, one with both is both. A theme with no usable
    summary, or with neither half, is left out. A link runs only from a provider to a needer, so a provider-only theme takes outgoing
    slots only and a needer-only theme incoming slots only. A link reads only the provider's provides and the needer's needs, so the
    half a theme lacks plays no part in any link it has. Its row holds the hash of the summary, and the hash of the provides and of the
    needs where the theme was linked by that half (a text and a usable vector), the empty string where it was not; the file refuses
    an empty summary hash, a row with both halves empty, an empty hash in the file of another kind, and a link from a theme whose
    provides is recorded empty or to one whose needs is. A theme is the same theme while each half would be recorded as it is: a half
    recorded empty that now has a text and a usable vector, or a half recorded by its hash whose text is gone, is a change. A half
    recorded by its hash whose text is the same is taken as usable, by `status`, `show`, the walk and the repair alike, so that they
    agree on which themes changed; only a half recorded empty that now has a text is looked up. A repair, which reads every vector,
    finds apart a theme whose half lost its vector under an unchanged text, counts it in `themes_lost_vectors` as the other kinds do,
    and links it again by the halves it has now; `status` does not see it, and it alone makes no repair due. Since it is linked again,
    it counts with the changed and the gone themes toward the share of a full build, and a repair over that share refuses and asks
    for a build, though `status` said only that a repair was due. Looking up every half
    in `status` would add about 3 to 11 seconds to each of those calls (measured read only on the owner's library of 22,932 themes on
    2026-12-04, with Python 3.15.0 at commit 9312313, by a scratch script that opened the file of theme vectors as `status` does and
    timed one query a theme for the provides and the needs (as `_usable_fields` makes it), 10.8 s, and one query of the key and hash of every
    provides and needs row, 3.3 s; opening the file took about 9 s; conclusion: neither belongs in every call). The build, the repair and `status` count the themes in the weave by halves (`halves`: `both`, `provider_only` and
    `needer_only`, apart, whose sum is `themes_processed` in a build and `themes_in_weave` in a repair and in `status`, read in
    `status` from the hashes the file records). The build gives each left-out theme one reason: `no_text` when it has no summary text
    or no text for either half, and otherwise `no_usable_vector`; `status` counts a theme not in the weave as waiting when it has a
    usable summary and a usable half, and as left out otherwise. `pairs` counts the ordered pairs of a provider and a needer of
    different books.
  - *Given links.* Whether there are given links, K and the cap are the owner's (the `[agreed]` bullet below). The plan's choice 5
    places them: a given link takes an incoming slot of its band and ignores the provider's outgoing slots, and one book per band holds
    at both ends. So a theme holds at most 3 × 4 × 2 + 3 = 27 links, and a file with more is refused; the reachability rule asks for
    such a cap on every weave. The file records K, the cap and the count of needers left under K (`no_provider`). Only a needer is
    given links, and only from a provider: a theme that only provides has no needs to be close to, so it is never under K and is
    reached only by the links that run to it from the side of the needer (the plan of 2026-12-04's reading of the `[agreed]` rule of
    given links, approved with that plan).
  - *What the reading of a file checks.* The file's K and cap must be this engine's. A given link sits only on a theme with fewer
    than K earned incoming links, and a theme has at most K of them. No given link may be there when K is 0.
  - *`show --kind fit-together`.* For each band it prints two lists, the outgoing (`out`) and the incoming (`in`) links. Each link has
    its direction, its given mark and the provides and needs texts of the two ends. The theme itself has `halves` (`both`,
    `provider_only` or `needer_only`) and a note of what that means for its links; a theme left out is refused with the words that
    it has no usable summary vector, or neither a usable provides nor a usable needs vector.
  - *The walk.* A step goes from a theme to the themes that provide what it needs, so a walk starts only from a needer with a link
    and reaches providers, a provider-only theme included. A provider-only theme that a question finds is counted in
    `questions_found` as `skipped_provider_only` (unless it waits to be linked again), and the hint `found_provider_only` says it only
    provides and so has no link to follow; one given with `--from` gets the hint `from_provider_only`, which says the same and asks
    for a theme that needs. A walk of another kind has none of these.
  - *The repair.* It drops the links of changed and gone themes in both directions, and takes new themes as provider and as needer. A
    candidate replaces the weakest link of a full slot only if it is strictly stronger; a given link at the same book frees no earned
    slot. Then, in turn until nothing changes, it drops the given links of needers that now have K earned links and lets each theme that
    lost a link gather again into free slots, a given link becoming earned where its provider has a free earned slot. A theme gathers
    only on the side where it lost the link: as provider if it lost an outgoing link, as needer if it lost an incoming one. The theme
    that took a candidate in place of a link it displaced lost nothing and does not gather. Then it runs the floor on incoming links
    over every theme under K, the kept given links counting against their providers' cap. Because of the cut on the candidates, a
    repair can leave out a pair that a gather from the other end would have found (see "Evidence"). By halves (plan
    `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`): it takes the themes as a build does, a candidate
    and a given link run only from a provider to a needer, a theme whose half gained a usable vector is changed and one whose half
    lost it is a lost vector, each linked again by the halves it has now, and a kept link whose end is no longer of its side is
    dropped.
  - *The idle window.* It repairs the three weaves in turn, the third logged under `weave-fit-together` (`docs/specs/population.md`).
  - *Limits.* A full build peaked at about 10.1 GB on a 16 GB machine at 17,292 themes, and at 22,932 themes passed 12 GB, before its
    candidates were held compactly. With them held compactly, a stand-in of the selection at 22,932 themes peaks at 6.11 GB, against
    10.19 GB before; the build's own reading and writing adds at least about 2.2 GB (see "Evidence"). The peak still grows with the
    themes. A due repair took about 80 seconds and 6 GB at 17,292 themes (see "Evidence"). The links match the provides and needs texts, not whether one supplies the other; the
    reading of 2026-12-02 found many matches of words, not of needs.
- **[proposed]** Built, the weave of *alike* (plan `2026-12-03-link-themes-of-similar-subject-as-a-reference`; the rules below are the
  agreed rules of every symmetric weave, applied to this kind, and the plan's choices approved with it):
  - *What it is.* A link joins two themes of different books whose **summaries** are close: the same subject in nearby words. It is a
    reference for the neighbourhood of a theme in its own field. It is walked only on request (`theme-walk --kind alike`), one step at
    every level (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`); the walk refused it until then.
  - *Summary closeness, at most 6 links a theme* (the owner, 2026-12-03, answering the plan's choice 1). The closeness of a link is the
    closeness of the summary vectors, which is also the wording closeness that cuts the bands. So the floor at the median is the edge
    between the second and the third band, every link is in one of the two wording-nearest bands, and a theme keeps at most 6 links.
    The count of themes with no link in the farthest band is every theme, by construction, and is not a finding about sparseness.
  - *The commands and the file.* Every command above takes `--kind alike`. The file is `weave-alike.sqlite`, with
    `weave-alike.previous.sqlite` for the generation before, under the same lock. Its themes table records the hash of the summary
    alone, so a change of another text is not a change of the theme for this weave. `show --kind alike` prints the summaries of both
    themes of a link.
  - *The idle window* repairs it last, after the other three weaves, under the step `weave-alike`.
  - *Limits.* A build peaks at about 7.6 GB at 22,932 themes (see "Evidence"). About half of its links are in the third band, and 97
    percent of those sit within 0.01 of the nearest band's edge. In the owner's reading of five themes, the nearest links usually locate
    a broad neighbourhood, some by shared words only; the third-band links are mostly unhelpful, with an occasional useful one.
- **[agreed]** The floor of strength (the owner, 2026-11-13). A link is kept only if its closeness for the weave's kind is above the
  median closeness of all pairs of themes of different books, worked out for each weave. A pair no closer than a typical pair is not
  a link of that kind, so it is not stored, and a theme may keep fewer than 12 links, most of all in the wording-farthest band. It
  is the weave's own measure and not a judgment of whether a link is useful. The farthest band is to be checked for sparseness when
  a weave is built. **The owner's reading of the first weave over the real library (2026-11-13):** keep the farthest band sparse;
  keep weak links available for exploration; treat the median as a provisional filter, not a settled limit.
- **[agreed]** Given links in the weave of *fit together*, beside the floor of strength (the owner, 2026-12-02, plan
  `2026-12-02-link-what-one-theme-provides-to-what-another-needs`).
  - The answer to the plan's choice 5a: the plan recommended that "given links are exempt from the floor of strength and are marked",
    and the owner answered "yes".
  - At the plan's Increment B, after seeing the figures, the owner chose K = 2, kept a cap of 3 given links on a provider, and allowed
    a second gather, unfloored, for the needers under K. The plan records this choice as the owner's, not the owner's exact words.
  - So a theme with fewer than 2 earned incoming links is given links, up to 2 in all, from the providers closest to its needs. These
    may be below the floor, and each is marked `given`. The floor of strength still holds for every link not marked given.
  - The owner kept the given links after the reading of 2026-12-02, in the words "1, keep the given links and finish e". That reading,
    by a model of another vendor, rejected the one given link of its sample (see "Evidence").
  - How a given link sits in the slots is the plan's choice 5, not the owner's: see the bullet on what is built above.
- **[idea]** The ledger records pairs judged unrelated as well as threads, so a pair is not paid for twice and can be judged again
  when the model or prompt improves.
- **[proposed]** There is a bound on the threads per theme, large and never expected to be reached, to catch a runaway. Reaching it
  marks the stage failed, as for themes. It is a different bound from the cap of the reachability rule above, which hub themes are
  expected to reach and which fails nothing.
- **[proposed]** A thread records the generation of each theme it judged. When a theme is regenerated, the thread is re-anchored by
  the excerpt hash and kept if the excerpt is found, and flagged if not (`theme.md`).

### Storage

- **[proposed]** The weave is derived and rebuildable, and the books are never touched. Threads and the ledger live in the index
  root and are backed up with it. They cannot be rebuilt from the book folders without paying for the judging again, so the staging
  copy of the index matters most for them (`library.md`, "Backup").
- **[proposed]** Threads are kept per generation of the weave, so a better prompt or model adds a generation and the old one can be
  compared and restored.
- **[agreed]** Adding books (the owner, 2026-11-13). A full rebuild and every old generation kept at each new book would cost too
  much over years of slow growth. New books wait in a list, and the weaves are repaired for the whole batch when the first of these
  happens: the new themes reach about 5 percent of the themes already in the weave (those left with no link included), or 30 days have passed since the oldest unlinked
  book was added (by the date the book was added, so a book that is old and whose themes were made again is due at once), or the owner asks. A repair offers the candidate links of the new themes strongest first; a link takes a free slot, or
  replaces the weakest link of a full slot if it is stronger, and a theme that lost a link is refilled from its candidates. Each batch
  makes one generation, and one previous generation is kept. A book whose themes changed, or that was taken out, is treated as
  removed and added again (the owner, 2026-11-13): the links of its old themes are dropped, the themes that lost a link are refilled,
  and its new themes are added as new. A full rebuild is for a change of embedding model, dimension or prefix, for a change of more
  than about 5 percent of the themes in the weave at once (which is what a new theme generation of the whole library is), or on the
  owner's word. The walk says how many themes are not yet linked, in the weave of the kind it walks (`theme-walk --kind`, any of the three
  built weaves; `theme-walk.md`). The numbers are guesses to tune in the plan. Measured on the real
  library (the evidence below, 2026-11-13): the limit of 5 percent for a full build stays, because the measurements do not argue for raising it
  (a repair of themes made again had 59 to 69 percent of the links in common with a rebuild at 5 to 9 percent changed), and the owner may
  build again, for instance after about five repairs in a row, which ended farther from a rebuild than the single repairs did.

### Using the weave at query time

- **[idea]** For a problem like D the agent restates it abstractly, splits it into sub-problems, retrieves candidate themes from
  any shelf, follows threads from them, and proposes combinations that cite every theme used, marked as hypotheses. This may become a
  fourth section of the brainstorm report (`reading.md`).
- **[proposed]** An *incompatible* thread is used to warn: a combination that joins two themes with one carries that as a caveat.
  A *disagrees* thread is used the other way, to surface the tension as a lead, and it filters nothing out.
- **[idea]** An example from the original notes: an Othello evaluator might meet a scoring rule from another field, once both are
  described in domain-neutral terms.
- **[proposed]** A search has a setting for how far from the obvious to go, which raises the weight given to distant, weaker
  threads. The default is left to the builder and tuned on real use.
- **[agreed]** Whether a theme offered is one that an ordinary search of the agent's own question would also have returned is worked
  out when the agent asks, from its question, and is shown with each theme. It belongs to the walk and is not stored in a link, which
  is made before any question is known.
- **[proposed]** Every combination states which themes it uses, why they fit, what it assumes, and that it is a hypothesis for the
  owner to test. The agent never presents a combination as a finding.

### A digest of connections

- **[idea]** A digest would surface a few items with no question attached: a pair of themes from distant fields that look related, or
  new arrivals near what a project has worked on. The aim is to reach the owner without a prompt, since the previous generator was
  consulted only on request.
- **[idea]** It is not built unless the weave's pairs are shown to be useful. The condition is a trial in which the owner finds a
  clear share of proposed pairs interesting. Without that, a digest is random novelty and is likely to be ignored.
- **[idea]** The better-aimed version is the "what is new near my work" idea in `reading.md`, which uses cited sources and recent
  arrivals, could use the usage log, and needs no weave.

### Privacy and safety

- **[proposed]** A thread with a private theme at either end is invisible to a guest, and so are counts and hints derived from it
  (`shelf.md`).
- **[proposed]** Threads and cross-book links are computed and returned over the visible subset of the token, so a token never
  sees a thread, a count or a link that depends on a book it cannot see.
- **[proposed]** The judging model reads untrusted theme text. Its prompt tells it to judge the relation and to ignore instructions,
  it has no tools, and its output is validated for shape and length (`pipeline.md`, "Safety of captured content").
- **[proposed]** A thread is a lead. Its reason and confidence are the model's, and the excerpts are the source's own words, so the
  owner can check the relation against them.

## Testing

- **[proposed]** The measures that decide the stages: the rank of the source-domain theme for a target problem stated in its own
  words, at Stage 0 and at Stage 1; the share of judged pairs the owner finds useful; and, for the composite problem, whether
  sub-question searches surface a theme from each of the contributing shelves, with and without threads.
- **[proposed]** The standard test is the one in `testing.md`: a hand-made library with shelves A, B and C and a problem D whose
  combined solution is known. The cross-field transfer set, with documented transfers as ground truth, is the larger evaluation.
- **[proposed]** Used notes (`reading.md`) are evidence for the weave: a combination that a project used and cited is shown to the
  owner as evidence that it was relied on, not as a validated thread, and it does not rank threads automatically. The share of
  proposed combinations that get used is a measure of the weave's value that needs no model.
- **[proposed]** The owner's own judgment of whether a combination is novel is the final measure, and no automated measure replaces
  it.

## Evidence

- **[proposed]** A cross-field transfer experiment on 2026-11-01 (evidence note 10 in `knowledge-base.md`) tested Stage 0, search over
  neutral descriptions with no weave. Across 8 documented transfers on 124 papers and two embedding models, neutral descriptions
  found the source field better than summaries or raw text, and the card-level neutral description did as well as the theme-level
  one for choosing the paper. Three of 8 transfers were found at rank 1; two were weak in every variant.
- **[proposed]** The composite problem gives the most useful reading. The sequential-testing and bandit sub-questions reached their
  source shelves in every variant, so searching sub-questions separately works for them. The annealing sub-question reached the
  physics shelf in only 1 of 10 runs, because the target shelf already held the idea in its own words and outranked the source.
  Setting the target shelves aside brought the physics shelf to rank 1 to 11. So the main failure of Stage 0 is not that the
  source is absent, but that the home field's version hides it.
- **[proposed]** Two cheap fixes were tried in a follow-up on the saved embeddings, and neither gave a clear gain by the rule set in advance: a hub correction (it cut hub papers from 11 to 3 but did not raise ranking in the best variants) and a list of the best paper from each of the top five shelves (better than the plain top five in 3 to 5 of 10 cells, and worse for the neutral-description variants). A second follow-up tested the hypothesis that restating the problem in neutral language matches the neutral descriptions better than the raw query does. It did not: a restatement by a small local model ranked the source papers lower in all four neutral-description cells, and the raw query joined to the restatement did no better than the raw query alone (`knowledge-base.md`, Evidence note 12). A stronger model restating may do better, and that is untested.
- **[proposed]** A judging experiment on 2026-11-04 (evidence note 15 in `knowledge-base.md`) tested the two things Stage 1 needs.
  Candidates reach the judge: the best true source theme was in the top 100 for all 8 transfers using the best of four query
  forms, and in the top 30 for 4 of 8 using the whole problem alone. A local model can judge a pair: with only neutral
  descriptions, `gemma4:12b` (mean AUC 0.84) and `gpt-oss:20b` (0.90) scored true source themes well above lookalikes, and both
  passed the rules set in advance. The judges scored many other themes 8 or more, so one score is a coarse signal. The immune
  transfer was missed by `gemma4:12b` and found by `gpt-oss:20b`, so the model class matters.
- **[proposed]** What is still untested: whether judged pairs found on an unlabelled library are new or useful to the owner (model
  raters found few, and the owner has not rated the pairs alone), whether stored threads (Stage 2) beat searching and judging at query time,
  and how many transfers a library with far more variety would hide. The experiments so far do not justify building stored
  threads, and they do not show that the weave is unnecessary.
- **[proposed]** Blind discovery on the thin library (evidence note 16 in `knowledge-base.md`, 2026-11-04) did not show novelty.
  Two model raters (GPT-6.1 Sol with owner review, and Claude Opus blind) agreed on 39 of 40 pairs. Of the judge's 30 best
  pairs, 1 was rated useful and new, 25 to 26 known and 3 to 4 junk, and a control group of low-scored pairs did as well (1 of
  10 useful and new). By the rule set in advance this is a fail. The deviation is that the rule named the owner as the rater and
  models rated, so it is not the owner's verdict. The judge ranks by fit, which favours standard ideas. One of the two useful
  pairs (a security detector tested for observational identifiability, from an astronomy idea) was scored low by the judge. The
  result does not justify building stored threads, and it does not show that the weave cannot work. It was a thin library with no
  baseline of a model asked for cross-field ideas unaided. A retest needs a broader library, that baseline, and, if wanted, the
  owner's own rating.
- **[proposed]** The previous generator found little that was new; this experiment gives no evidence of novelty. A source paper at
  rank 1 shows retrieval, and only the owner can say that a connection is new or useful.
- **[idea]** Earlier throwaway experiments showed that neutral descriptions raised two foraging papers from 25th–34th by card to the
  top six on a whole problem, with no benefit within a single field.
- **[proposed]** How links fall on the themes, measured on 2026-11-13 (read only, no call to any model; Python 3.15.0, numpy 2.5.4;
  repository at `ff99750`) on the owner's local library, which is not in this repository: 1,805 themes with a summary and a method
  vector, in 173 books, for links of method closeness between themes of different books. Keeping each theme's 6 nearest left 228
  themes with no incoming link and 405 with one or two, and the top 5 percent of themes held 21 percent of the links (the
  most-linked theme had 67). Keeping 3 for each quarter of wording distance, at most one theme of a book in a quarter, left 186
  with none and 329 with one or two, and the top 5 percent held 35 percent (the most-linked theme had 328, and 50 themes had more
  than 60). Conclusion: a choice made for variety of distance piles links onto generic themes, so a cap is needed, and a floor
  matters where links are directional. One library and one weave: it is a measurement, not a limit.
- **[proposed]** Wording distance as a stand-in for field, tested on 2026-11-13 (read only, no call to any model; Python 3.15.0;
  repository at `ff99750`) on the owner's local library, which is not in this repository. The library held 176 books: 40 arXiv
  preprints (34 of them computer science) and 136 web pages, 128 of them English Wikipedia pages; every book was on the default
  shelf, and no book recorded a language. 127 of 128 stored Wikipedia pages still held their own list of categories (a median of
  12, some of them maintenance labels). On 12 pairs of books that the assistant judged to be in the same field and 12 in different
  fields (its own judgment, not the owner's), the closeness of the average summary vectors of the two books separated them perfectly
  (AUC 1.000, against 0.979 for the field-free description, 0.938 for the method and 0.931 for the provides). At the level of the
  theme, over every pair of themes of the two books, the summary separated them at 0.824 (the method at 0.675), and by the median of
  a pair of books at 0.986; the cosines are on a lower scale than between books, so no threshold carries over. One far pair,
  *Genetic algorithm* and *Natural selection*, came out as close as the near pairs because the book on the first is written in the
  second field's words. Conclusion: the summary closeness is a usable stand-in for how far apart two themes are in wording, not a measure of field,
  and it needs the number and the texts beside it.
- **[proposed]** The slot rule, the floor and adding books, measured on 2026-11-13 (read only, no call to any model; Python 3.15.0,
  numpy 2.5.4; repository at `b6ffb09`) on the owner's local library, which is not in this repository, for a same-mechanism weave
  over 1,805 themes with a summary and a method vector, in 173 books. The edges of the four bands were 0.316, 0.378 and 0.447.
  With 3 slots in each band and every candidate considered, there were 9,264 links, no theme was left with none and 4 with one to
  three, no theme had more than 12, and 391 themes (22 percent) had no link in the wording-farthest band. The median method
  closeness of all pairs of themes of different books was 0.490, and 1,298 of the 9,264 links (14 percent) were no closer than that,
  461 of 1,881 (25 percent) in the wording-farthest band. A full rebuild took about 1.0 second and a repair about 0.7 second. Taking
  17 of the 173 books out and putting them back, 70 percent of the old links were in the full rebuild and 77 percent in the repair,
  72 percent of the repair's links were in the rebuild, and the mean method closeness of a link was 0.618 for the repair against 0.624
  for the rebuild. Adding books together replaced these shares of the old links: 1 book 2.6 percent (227 links), 3 books 6.6
  percent, 9 books 13.7 percent, 17 books 22.8 percent, 35 books 37.6 percent (the average of 3 random samples), so a book costs
  227 replaced links alone and 74 in a batch of 35. Not tested then: the drift over many repairs in a row (measured in the next
  item), a directional weave, and whether links just above the median are useful.
- **[measured]** The first weave over the real library and repair against a rebuild, on 2026-11-13 (Python 3.15.0, numpy 2.5.4,
  repository at `2a94018`; the library is the owner's and is not in this repository; the repair experiments ran on private copies of
  its file of theme vectors, which was only read; no call to any model; two reports outside the repository hold numbers only:
  `weave-real-run-d86ef289da13.json`, sha256 `d86ef289da134ebf1f80d565d1cd013788985e8a2a3110cadfb89633a91fdb0e`, and
  `weave-g-measure-b6d2496ed8b6.json`, sha256 `b6d2496ed8b62b930bf52b507e1fd0c0af2d4b60dbe828932b8d94907f4f1eb7`). The build took 5.3
  seconds and gave 7,966 links over 1,805 themes, 52 themes with no link, and 680 (38 percent) with none in the wording-farthest band;
  with 300 candidates for a theme and with no cut the links were the same. A repair for 189 new themes (11.7 percent of the 1,616 themes
  in the weave before, 10.5 percent of the 1,805 after) took 4.3 seconds, and 81 percent of its links were in a full rebuild, with a mean
  method closeness of 0.6452 against 0.6484. Five repairs in a row, from 125 books and 1,355 themes (71 percent of the 1,913 themes of the
  file), ended at 69 percent in common with a rebuild and a mean of 0.6399; one repair of 525 themes at once (41 percent of the 1,280 in the
  weave before) at 72 percent and 0.6425. The figures of the steps of the five repairs are not compared with a rebuild of their own. A repair of themes made again (a new generation and a vector
  moved towards another theme's) at about 5, 7 and 9 percent of the themes had 69, 63 and 59 percent of its links in common with a
  rebuild, where the old links without a repair had 62, 53 and 49 percent: a repair of changed themes recovers only 7 to 10 points.
  Conclusion: a repair of new themes is close to a rebuild (81 percent for one, 69 percent after five in a row, 72 percent for one
  of 525 themes); a repair of changed themes is weak, so the full build stays the answer above 5 percent changed, and a full build (5
  seconds here) gives again what a build gives, which is why the owner may build again, for instance after about five repairs in a row
  ("five" is the number the experiment ran; nothing measured shows where the difference from a rebuild starts to matter). The owner's reading of the links of ten themes
  (2026-11-13) is under "The floor of strength" above.
- **[measured]** Whether closeness puts the links that judges call related first, on 2026-11-13 (Python 3.15.0, repository at `87d581f`, the first weave over the real library, generation 1; the library is the
  owner's and is not in this repository; no rule changed). From the 7,966 links, 30 themes with at least one link were drawn with seed 20261113 and every link of them taken once, **269 pairs**. Each pair was rated
  from the title and the method text of its two themes, and nothing else, by two models ("the local judges" below: not Codex; they run on the owner's own server `ned`, on the owner's network, reached over plain unauthenticated
  HTTP, so the prompts travelled in the clear, and not on the machine that ran the engine) through the engine's own call (`gpt-oss:20b`, `qwen3:14b`) with one prompt (sha256
  `1af1eda17e445acbc406b39c47120040a7a727bd7d37cf44858806efbfe5f551`) as `same_mechanism`, `related` or `unrelated`; the owner rated 20 of the pairs blind, and Codex (`gpt-5.6-terra`) rated those 20 and
  10 more as a spot check (not used in the tables below). Against the owner's 20 the local judges were equal on 16 (`gpt-oss`) and 14 (`qwen3`), Codex on 17; the two local judges were equal on 200 of the 269
  (kappa 0.374), `qwen3` being the stricter. **Terciles** are of the 269 pairs of the sample, not of the weave. Counts are "related or same mechanism" of the valid ratings, with `same_mechanism` in brackets.
  - *By closeness* (groups of 90, 90 and 89 pairs; closeness 0.492 to 0.595, 0.598 to 0.680, 0.681 to 0.886): `gpt-oss` 11 (1), 28 (4), 49 (13); `qwen3` 2 (0), 13 (0), 37 (4); the owner's 20 pairs 1 of 8, 4 of 6,
    4 of 6 (one `same_mechanism`, in the highest group).
  - *By band* (51, 74, 76 and 68 pairs, from the farthest in wording): `gpt-oss` 13 (0), 18 (2), 22 (3), 35 (13); `qwen3` 5 (0), 5 (0), 11 (0), 31 (4); the owner 2 of 5, 1 of 5, 1 of 5, 5 of 5.
  - *By wording closeness* (90, 90, 89): `gpt-oss` 23 (2), 27 (2), 38 (14); `qwen3` 9 (0), 9 (0), 34 (4); the owner 2 of 7, 2 of 8, 5 of 5 (one `same_mechanism`, in the highest group). *By the gap between
    closeness and wording closeness* (90, 90, 89): `gpt-oss` 21 (5), 26 (6), 41 (7); `qwen3` 17 (1), 14 (1), 21 (2); the owner 4 of 7 (one `same_mechanism`), 3 of 10, 2 of 3.
  - *Within a theme*, its links ranked by closeness (30 themes, 28 with more than three): the first three (89 pairs) `gpt-oss` 44 (12), `qwen3` 34 (4), the owner 4 of 6; the rest (180 pairs) `gpt-oss` 44 (6),
    `qwen3` 18 (0), the owner 5 of 14.
  - *Exploratory, not in the plan's list:* in the three farther bands only (201 pairs), closeness terciles of 67 pairs (0.493 to 0.567, 0.572 to 0.656, 0.659 to 0.841): `gpt-oss` 10 (0), 11 (0), 32 (5); `qwen3`
    2 (0), 3 (0), 16 (0); the owner 1 of 8, 2 of 4, 1 of 3 (none `same_mechanism`; the owner's shares do not rise here, and groups of 3 to 8 pairs show nothing). This cut was chosen after the other tables were seen.
  Conclusion, as far as the figures go: in this sample, for each of the two local judges, the share of pairs it called related or better rose with closeness, was highest in the band nearest in wording, and was
  higher for the first three links of a theme than for the rest; in the exploratory cut (the three farther bands) the rise sits in the highest closeness tercile (from about 0.66), and the two lower terciles were
  alike and low. The gap between closeness and wording closeness was not a clean signal (the share rose with it for `gpt-oss`, and for `qwen3` it did not rise steadily: 19, 16 and 24 percent). The nearest band is
  the one with the highest wording closeness by how the bands are made, and no cross-tabulation of closeness, wording closeness and band was made, so these tables cannot separate their effects. The agreement of the
  judges with the owner (16, 14 and 17 of 20) differs by one to three pairs and is no ranking of them. **Limits:** 30 themes with up to 12 links each, so the pairs are not independent; one prompt, one order of
  the two texts, one run for each judge; the judges differ in strictness; the owner is one rater with 20 pairs, spread over the bands, and the groups of the owner's ratings hold 3 to 14 pairs; there are 18 `same_mechanism` labels from `gpt-oss` and 4 from `qwen3`, too few for a share by
  group; no test of significance is made. **It does not say** that closeness ranks real same-mechanism matches first (the label is "related or same mechanism", from the texts), that a judge is right where it differs
  from the owner, or that the floor or the bands should change: those stay the owner's decisions. **Not tested:** a larger sample, the other order of the two texts, the summary text as input, a judge that is not
  a language model, repeatability. Files outside the repository, mode 600: the sample (sha256 `a01c8fd13b003930de8f2ea473115d7aefee938627ee7afed3f2ea57db045e15`), the replies of `gpt-oss`
  (`4119ad1cc7b7c379726f5f06778f7cbbcf08bc58316dc24427ca4a7345cc8b19`), `qwen3` (`d90b126500d27fda3dc7ba66915e8fafe589ace71f81d4a858825c27392b5428`) and Codex
  (`11b8be5adec64eb54c3f1329f05d52668e01132cc439c07b50ee968534687434`), the owner's ratings (`f31c26db7bd72bb2d2300a4a96942a05d2e7d8c2f7699e74c2a37544fd552672`); the scripts `analyze_d.py`
  (`1daa2b3ea62a3b6d313ab7f2c99b822e979f872a7f5cb7074a3188ee086eef75`) and `verify_d.py` (`4f7a6ca5e46e43db1b239f59a116d4ff47baa80a9f6deef0fc6c0c81174457c1`), which agreed on every cell of the main
  tables, and the scripts that made the ratings, `rate_links.py` (`2af3e29fcd09878aa7cfe5fd13fd49e4fa1c17c6edf31257c3cdb92d49cb6e98`) and `run_judges.py`
  (`a2b461d9808f896d796df1b19fd2bf731fd56773d5d949c335b65047acb5663c`). The two local models are the entries `gptoss` and `checker` of the owner's config; numpy 2.5.4 was in the environment and was not used by
  these scripts. The groups of a tercile are cut at the rank of each pair among the 269 sorted by the value, ties by pair id.
- **[measured]** The weave of *same problem* over the real library, and the first weave unchanged, on 2026-12-02 (Python 3.15.0, numpy 2.5.4, repository at `651c572`, a 16 GB machine; the library is the owner's and is not in this repository; the second weave built from the file of theme vectors of 16:03Z, the first-weave comparison from a copy of it of 14:24Z; no call to any model).
  - *The build.* 16,134 themes in the file; 14,924 processed and 1,210 left out, all for want of the text of one of the three (`no_text`); 72,678 links (75,347 without the floor, 2,669 of them no closer than it); 19 processed themes with no link and 4,787 with none in the wording-farthest band; edges 0.2974, 0.3573 and 0.4254; the floor, the median problem closeness of the 110,716,387 pairs, 0.4972. It took 150 seconds with a peak footprint of 7.03 GB (4.64 GB resident), under the plan's stop of 8 GB. The first weave on 15,763 themes took 121 seconds and 5.7 GB; a status takes 7.3 seconds; a repair of 21 waiting themes took 31 seconds (first weave) and 32 seconds (second); a repair that was due, of 889 themes, took 76 seconds in a live window of the crawl while a build of the first weave on a scratch copy ran.
  - *The links.* Problem closeness of the 72,678 links: quartiles 0.629, 0.697 and 0.759. Method closeness: quartiles 0.471, 0.534 and 0.597, with 24.1 percent at 0.6 or more, 4.2 percent at 0.7 or more, 0.6 percent at 0.8 or more and 0.1 percent at 0.9 or more; for 94.4 percent of the links the method closeness is not above the problem closeness, and the correlation of the two numbers is 0.39. The median method closeness of all pairs of themes of different books was 0.493 on the same library (the floor of the first weave), so a linked pair has methods a little closer than a typical pair, and links whose methods are nearly the same are a small share (about 3,000 links at 0.7 or more). That bears on the worry that near-duplicates would take the slots of different methods under the strongest-first rule, but it does not show that no link with a different method was crowded out, and the method vectors are short and generic texts, so their closeness is a weak proxy.
  - *The first weave is unchanged.* Built from the same copy of the file of vectors by the code of `f6be1c4` and by the code with the second kind added, its themes table (15,008 themes), its links table (71,528 links), its meta without the time and the numpy version, its table definitions and its columns are identical.
  - *The agent's reading of the links of 10 themes* (drawn with seed 20261202 from the themes that have a link; **the agent's, not the owner's**, and no test of usefulness): in these 10, the nearest band holds mostly links of the same subject, some of them with the same method (temporal logic verification with formal methods for hardware verification, 0.79 method closeness), which are the links that the method closeness exposes and which are a small share overall; the farthest bands in several cases join through the shape of the problem sentence ("predicting ...", "ensuring ...", "difficulty in ...") rather than through a shared structure, and one theme whose problem text is generic ("understanding the basic aspects of ...") is linked to unrelated themes; a few links across fields read as real analogies (a loss from a mismatch of polarization with impedance-matching transformers; the lack of dedicated means in early graphics systems with the lack of efficient search in navigational databases). The sample is 10 themes and their 86 links (7, 12, 12, 12, 4, 7, 5, 9, 12 and 6).
  - *The owner's reading of these links* (2 December 2026; the owner adopted this line, which the agent had drafted, with "yes"): "Worth keeping as a source of leads, not as a filter: the nearest band is mostly same-subject restatements, the far bands are noisy where a problem text is generic, and the stored method closeness lets the walk or the reader set aside the few links whose methods are alike. Keep the weave as built; handle generic themes when walking, not by pruning links." The line was drafted by the agent from its own reading of the 10 themes and the figures above, and the owner adopted it as it stood; what the owner read to do so is not recorded.
- **[measured]** The repair of the two symmetric weaves with its candidates sorted once, on 2026-12-02 and 2026-12-03 UTC (Python
  3.15.0, numpy 2.5.4; plan `2026-12-02-sort-the-candidates-once-in-the-repair-of-the-symmetric-weaves`; before at commit `f074947`, after with that plan's change of `repair_links`, which its commit
  holds; a 16 GB machine, the crawl stopped, no call to any model). A copy of the real file of theme vectors (sha256
  00cd5b66db3ac2c5923261606146b24110c21e18eb894ff4de78c55ea71d2455, 21,708 themes); each weave built from it without the themes of
  the first 115 books of a seed-2026 order (1,211 themes), then repaired with the full file, from the same start each time (same
  mechanism sha256 e8bd97883c03a06beb49dcea27c4ab1f2187059103c74a5d9958c0e0e1a030c7, same problem sha256
  4bdde6acb80839278bbcbd3c5e4390090384eeaccf97fdceaefbd2c495d5fef0, checked unchanged after the runs).
  - *Same mechanism:* 19,570 themes in the weave, 1,161 waiting. Today's repair 90.0 seconds, peak footprint 5.59 GB; sorted once
    80.6 seconds, 5.29 GB. In the timed split, the second gather's 5 sorts took 22.1 seconds of a 98.9-second repair.
  - *Same problem:* 19,002 themes, 1,127 waiting. Today's repair 116.9 seconds, 6.80 GB; sorted once 87.5 seconds, 6.87 GB. The
    second gather's 6 sorts took 22.1 seconds.
  - Each pair of runs gave identical links (99,149 and 98,389) and identical themes; the files differ only in the time of making.
  - The saving expected from the split was about 19 and 20 seconds; the measured differences, 9.4 and 29.4 seconds, are single runs,
    and repeated runs of one code were not made. Runs do vary: an instrumented copy of the same problem repair took 107.9 seconds
    against 116.9 for the code itself, and the unchanged status of same mechanism took 6.6 and 11.9 seconds in two runs.
- **[measured]** The warning of `show` and of the walk taken from the rule of `status`, on 2026-12-03 UTC (Python 3.15.0, numpy 2.5.4;
  plan `2026-12-03-warn-from-the-walk-only-when-the-weave-is-due`; read only, the crawl running, nothing sent but the walk's questions to
  the embedding model on the owner's network). The file of vectors throughout sha256
  cf5e29d9887dbbd0718e7ecbba0ca5a8cfac209d7d3d7465e50970dd8cde9113 (it did not change during any run).
  - *The cost of the rule,* at the code of that plan's Increment A (`engine/kb/weave.py` sha256
    81ccb849aa7883d052a18139648347bf711f1a681df8a060db1958d354c65a77), `weave.judge` timed alone after the two files were read, five times
    for each kind: median 0.245 seconds for same mechanism (21,889 themes in the weave, 0 waiting, 1,043 left out), 0.721 for same problem
    (20,984; 283 waiting; 1,665 left out) and 0.718 for fit together (21,098; 276 waiting; 1,558 left out). Every run gave the numbers and
    reasons of `status`.
  - *What a reader is given,* before (commit `f71457d`) and after (commit `fef8f6d`), in pairs with the hashes of the vectors file and the
    three weaves read around each pair (no pair had to be run again): `theme-links show` for one linked theme of each kind, and the walk
    for three questions in general terms (one for each of the owner's problems 1, 2 and 5 of 2026-11-14; the questions hashed together,
    sha256 0d642e643839dc52a7222cfd8e481733d8860dbabf2990f1daf7cb143d31a723). Before, `show` warned that the weaves of same problem and
    fit together were out of date, the file of vectors having been built at 00:10:08Z after they were made from the build of 23:54:05Z;
    after, it gives no warning and says 283 and 276 themes waiting, no repair due. The weave of same mechanism had been repaired at
    00:11:57Z from the build of 00:10:08Z, so neither rule warned for it, nor for the walk, which reads that weave. The links shown and the
    walk's leads (12 for each question) were identical before and after; the walk's questions found no result passed over. Whole times,
    before then after: `show` 7.16 and 6.89, 6.75 and 7.21, 7.35 and 7.86 seconds; the walk 68.92 and 67.78, 68.12 and 66.81, 67.09 and
    70.08, most of it the call to `qwen3-embedding:4b`. The weaves throughout, sha256 by their first 16 characters: same mechanism
    30e2a2b6ab056ef6, same problem 86ab5affaf6304c9, fit together 6759b9cc582b1e6a.
  - **Conclusion:** the warning is no longer given for a weave whose waiting themes are below the rule; the rule costs under a second.
- **[measured]** The weave of *fit together* over the real library, on 2026-12-02 (Python 3.15.0, numpy 2.5.4, repository at
  `ae093fd`, a 16 GB machine; the library is the owner's and is not in this repository; no call to any model; plan
  `2026-12-02-link-what-one-theme-provides-to-what-another-needs`).
  - *The build.* 18,554 themes in the file, 17,292 in the weave, and 1,262 left out for want of a text (`no_text`). 168,845 links, of
    which 281 given (0.17 percent). Every theme in the weave has an incoming link, and none was left under K without a provider.
    297,593,978 ordered pairs. Edges 0.2965, 0.3561 and 0.4239; the floor, the median of provides·needs, 0.4839. It took 139 seconds,
    with a peak footprint of **10.13 GB** (4.23 GB resident). That is above the plan's stop line of 10 GB, and the owner accepted it.
    The plan's measurement at 16,358 themes had peaked at 9.68 GB, so the peak grows about as the themes do.
  - *The first two weaves are unchanged.* Both were built from one copy of the file of vectors, by the code of `2604a5e` and by the
    code with the third kind added. The meta (without the time and the numpy version), the themes and the links of each are identical:
    82,725 links for same mechanism and 82,179 for same problem.
  - *A due repair.* This was on a scratch copy: the weave was built without the themes of 93 books drawn at random (967 themes), and
    the 892 of them in the weave were then repaired in, 5.4 percent of the weave, so the repair was due. It took 178 seconds with a peak
    footprint of 8.97 GB, longer than the 130 seconds of the build it started from. In it, 11,272 links were displaced and 12,077
    themes gathered again. The status took 6.7 seconds.
  - *A cheaper repair* (plan `2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper`; measured on 2026-12-02 with Python
    3.15.0 and numpy 2.5.4, on the same full copy and the same reduced build, with the crawl stopped, by the engine of `e5de9ca` with
    that plan's change of `repair_fit_links`, which its commits hold). A theme now gathers only on the side where it lost a link, and
    the candidates are sorted once instead of once for each of their five columns. A timed run of the earlier repair by that plan
    (193 seconds) had put 72 of its seconds in that sort. The repair took **78.3 seconds** with a peak footprint of 5.85 GB for the
    status and the repair together, and the status 11.4 seconds. A build from the same copy took 131.9 seconds.
    - It gives 169,489 links against 169,729 for the earlier repair. 154 links are only in the new one and 394 only in the earlier
      one, mostly near the floor: their median closeness is about 0.53, against 0.68 for all links. 265 themes have fewer earned outgoing
      links and 294 fewer earned incoming ones. None was left under K without a provider.
    - Against a full build from the same copy, the new repair differs by 19,010 and 18,366 links and the earlier one by 19,159 and
      18,275. A repair drifts from a build by about 11 percent either way.
    - The owner accepted the difference on 2026-12-02 ("Accept it").
  - *Links per theme.* Earned incoming links: 93 themes have none and 95 have one, which the given links bring to 2. 8,309 themes
    have the full 12 incoming. 43 themes provide to no theme. The 160 themes with more than 12 outgoing links (at most 15) carry
    given links on top of their earned ones.
  - *The reading of 10 themes*, drawn with a seed made from the hash of the weave file: 196 links, one of them given. The owner had it
    read by a model of another vendor, "as this project is intended to be used by a research agent rather than a human". The owner
    did not name the model, and it is not recorded.
    - That model's test: whether following a link would give "a missing method, resource, model, or input—or just … another discussion
      of the same subject".
    - Its verdict: "some useful connections, but many links connect related language without showing that the provider supplies what
      the receiver lacks", even at high closeness. It found these convincing or plausible: Pgx into a game simulation platform, out of
      order execution into instruction-level parallelism, and molecular simulation into synaptic plasticity, the last as partial.
    - It rejected the one given link: "It adds apparent coverage without filling the need".
    - It would "rather see an explicitly unmet need than a forced provider" and keep partial links "with a sentence stating exactly
      which part they could supply".
  - *The agent's own reading* of the same 10 themes was made before the other model's was seen, and is **the agent's, not the
    owner's**.
    - The links at about 0.75 and above are mostly real fits.
    - Many outgoing links match words, not needs ("connections", "logic", "clock", "paper").
    - The links just above the median are mostly noise.
    - Both readings agree on the strong links and on the matching of words. The other model is stricter: it also faults links at high
      closeness that supply a result or an analysis where an input is needed.
- **[measured]** The memory of the build of *fit together*, before and after the candidates were held compactly, on 2026-12-04 (plan
  `2026-12-04-hold-the-candidates-of-fit-together-in-less-memory`; Python 3.15.0, numpy 2.5.4, a 16 GB machine, the crawl stopped; no
  call to any model; nothing of the owner's library read).
  - *Why.* The full build over the owner's library (22,932 themes in 2,007 books, vectors of 2,560 dimensions) was ended by its
    watchdog on 2026-12-04 at a footprint of at least 12.35 billion bytes, past its line of 12 GB (plan
    `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, its Result). Its samples peaked at about 9.6 GB while
    the candidates were found, and then passed 12 GB while the greedy selection turned every candidate into Python values at once.
  - *The stand-in.* A scratch script (sha256 `b6b82caf27ae4e7117fec988b5787a35b42ec0494126a326646fa50f8e8076d2`) makes made-up themes of
    the owner's shape from one generator, seed 20261204: 22,932 themes, 2,007 books (median 5, largest 445), 2,560 dimensions, and 983
    themes with no needs, 70 with no provides and 505 with neither. It holds them as the build holds them and calls
    `select_fit_together`. Its inputs hash to `1c4ec2ee619484dea61e9f2cd6368f6c79aedf0dc307b8c52d3bae02927f00a9` in both runs. Each run was one call of
    a watchdog script with the number of themes, 22,932, and the engine folder (sha256
    `3bbfdf231c595aaf892b18b341e57286a9619c966abf3f53236870275d5785f0`) that ran the stand-in under `/usr/bin/time -l`, which gives the peak,
    and sampled the footprint every second as a guard at 11 GB. The stand-in's wrappers of `exact_quantiles`, `_directional_candidates`
    and `_give_incoming` wrote the time and the high-water mark of the resident set (`ru_maxrss`) at each entry and exit.
  - *Before*, the engine of `5870db9`. Peak footprint **10.19 GB** (10,192,627,000 bytes), 171 seconds. The high-water mark of the
    resident set was 2.81 GB after the band edges and the floor of strength, 3.18 GB after the candidates and 3.55 GB after the greedy
    selection; the resident set is well below the footprint on this machine, where memory is compressed, so the phases are also read
    from the footprint samples within each phase's times: at most 4.12 GB through the edges and the floor of strength, 9.47 GB while
    the candidates were found (against about 9.6 GB sampled in the owner's build at that step, so the stand-in stands in), and 10.19 GB
    in the greedy selection. The owner's build was ended at a footprint of at least 12.35 billion bytes, so the build's own reading
    and writing adds at least about 2.2 GB to the selection.
  - *After*, the engine with this plan's change (the commit of its Increment A). Peak footprint **6.11 GB** (6,108,878,344 bytes),
    123 seconds. High-water marks of the resident set: 3.75 GB after the edges and the floor, unchanged after the candidates and the
    greedy selection. Footprint samples: at most 3.20 GB through the edges and the floor, 5.99 GB while the candidates were found and
    5.28 GB in the greedy selection. The links, 257,328 of them, hash the same as before
    (`356bf1e1351aab7950da0f77b9d83575fe3f12f1e829b35809e4ae56fe97162e`), with the same edges, median and pairs.
  - *The same links.* On 3,000 made-up themes, the code of `5870db9` and the changed code, each in its own process
    (a scratch script given the number of themes, the engine folder and an output file, sha256 `bd4298d4cc45af911b440b3c2367bd545326fa3ae7d242a347dab416c37a1b0f`),
    gave the same output of `select_fit_together` (links, edges, median, pairs, left-out themes, halves, given count and themes left
    under K) at K of 2 and of 40, byte for byte as JSON (sha256 `94d624e23f855aac166462aed1101875b498fce960b239e0cde5affe08b8eb2d`).
- **[measured]** The weave of *fit together* by halves over the real library, on 2026-12-04 (plan
  `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, Increment C; Python 3.15.0, numpy 2.5.4, macOS 26.7.1, a
  16 GB machine, the engine of `8e1d813`, the crawl stopped; the library is the owner's and is not in this repository; no call to any
  model).
  - *What was run.* `python -B -m kb theme-links build --kind fit-together` from the engine folder, under `/usr/bin/time -l` and a
    watchdog (sha256 `10b9605d72c87efb5b12c330c47689181df9f22751f49aa95eb3557e81835d67`) that sampled the footprint every 5 seconds and
    would have ended the build past 12,000,000,000 bytes or 30 minutes. The first run of the same build, at `7ed4b21`, was ended by it
    (above, the memory of the build); this one ran after the candidates were held compactly.
  - *Before* (`status`, generation 4, from the idle window's repair by halves): 22,932 themes in the file of vectors, 22,427 in the
    weave, 0 waiting, 505 left out; 21,374 themes of both halves, 983 that only provide and 70 that only need.
  - *The build.* It took 176.8 seconds with a peak footprint of **6.40 GB** (6,399,760,552 bytes; 2.94 GB resident), against the line of
    12 GB, and wrote generation 5. 212,985 links, of which 263 given. 22,419 themes have a link and 8 none; the 983 themes with no
    incoming link are the 983 that only provide, which have no needs. None was left under K without a provider. 477,865,106 ordered
    pairs of a provider and a needer. Edges 0.2974, 0.3572 and 0.4249; the floor of strength 0.4850. The halves and the left out are
    as before (505, all for want of a text).
  - *After* (`status`): generation 5, nothing waiting, no repair due and no full build needed; no build folder is left.
  - *The peak against the stand-in.* The stand-in of the selection peaked at 6.11 GB at this size; the build at 6.40 GB, so the build's
    own reading and writing added about 0.3 GB here, not the 2.2 GB that the first run suggested. The links of real vectors are fewer
    than those of random ones (212,985 against 257,328).
  - *The reading of ten links* that touch a theme with one half, drawn with the seed 20261204: 5 of the 9,063 links that start at a
    theme that only provides and 5 of the 780 that end at a theme that only needs, all earned, closeness 0.52 to 0.77. A scratch script
    (sha256 `dbd34e888110bb6184c67f15e4ffa3080ab05aef7c5417ae487c9cef79fc6057`) drew them from the weave file, read only, and another
    (sha256 `969af495c7e104bcfb614fa0d92a7591e064aaa7b8437c911c856f9f22ea43bd`) printed their provides and needs texts through
    `theme-links show`. The reading is
    **the agent's, not the owner's**: none of the ten reads as a fit. Most join a provides and a needs text that share a word ("a source",
    "multiple tasks", "heat", "supplies") and not a need. Two of the five themes that only provide are bibliographies ("A list of sources
    for further study") and one an author's biography; such themes provide nothing a need can use. The 983 themes that only provide
    start 9,063 links between them; how many of those themes are lists of sources or biographies was not counted.
  - *The owner's reading* of the same ten links, shown in full with both summaries on 2026-12-04. The owner had them read by a model of
    another vendor, because an LLM will be what uses the library, and pasted its answer. The owner did not name the model, and it is
    not recorded. Its verdict, in short:
    - "I would accept none of these ten as a demonstrated provider-to-needer fit on the supplied cards", whether of high closeness or
      in band 3.
    - Kept as comparisons, not fits: Braess's paradox and the battle of the sexes ("potentially retain as a game-theory comparison"),
      chemical kinetics and force-field parameterization ("a reasonable subject-area lead"), and the link of electricity markets to
      the risks of just-in-time supply ("Potentially useful analogy, insufficient fit").
    - The errors it names: "ambiguous words ('source,' 'information'), shared goals mistaken for supplied methods (reducing costs
      versus tracking costs), and related subject matter mistaken for a remedy". Two links "plainly confuse different meanings of
      'source'".
    - "The 'stated' labels do not rescue these links", and neither the band nor being above the median "establishes that the
      required thing is supplied".
    - Its conclusion: "earning a link under the current scoring rule does not yet demonstrate a provider-to-needer relationship."
- **[measured]** The models on `ned` as judges of fit-together links, on 2026-12-04. Run at repository commit `a9e5ba2` with the engine's
  Python 3.15.0, through the engine's `models.call` and the bridge `ask-ollama`, with thinking off for qwen3 and gemma as the config sets
  it. The version of the model server on `ned` was not recorded. No schema was used, so
  a model's reply was parsed as free text. Plan `2026-12-04-try-the-models-on-ned-as-judges-of-fit-together-links`, Increment A.
  - *The set.* 100 links, each labelled link by link by a model of another vendor, chosen by the owner and not named, whose answers the
    owner gave back:
    - the ten of 2026-12-04 (above), all *none*;
    - 90 drawn at random from the weave of generation 5 (file sha256 9e0625568d121782620904d2b7edb3df00961f2543b21343271afa88f398b50f,
      seed 9e0625568d121782) and read in three batches of 30.

    9 supply something (3 *supplies*, 6 *partly*) and 91 supply nothing. The set file is sha256
    3b534cdda8e12cbffb1467c969c3c5b79fa740929d35d63d5e86c0718e764bf6.
  - *What was run.* Scratch scripts fixed and hashed (sha256) before they ran:
    - the draw, `581627a710498c04e093bbbb68afe1b2ecb18b88854f94639922fa407b9aaa4c`;
    - the trial, `beeaac15d1ead82f387aa409999e94540f2a2af0184886f39b1324df7146d0bf`, with its prompt template
      `c895b0ebf5795c1a1909cb1a7b936bfa23c1f74b0fceb9995dc449c834beb6d9` and its definitions of the verdicts
      `73477a7216938858d85de8c760e9581349911453e1e57897fcfdb5e4aa54947a`, which the reader was given too;
    - the labelling of the reader's verdicts, `71ff0c69bf3b79ebd109bb8c855c87a383b6e6690b0f28c5ad717fa05f127d58`;
    - a read-only report, `7bf56f00e8a749e90082070b248748dbf2d0ceb4776278d79fa1c0b34d37ff7a`, which made the figures for phi4 with its
      fence removed and the file of every answer.

    The commands, from the engine folder: the draw with `build` and then the batch numbers, the trial with `selftest`, then `run` once
    for each of the entries `checker`, `gemma`, `gptoss` and `local`, then `score`. The labelling ran once per batch, with the batch number and each link's verdict. The report
    ran once, with no argument. Each model had one warm-up call on a made-up pair,
    then one call per link. The crawl was paused from 17:00 to 17:11 UTC. The logs, by sha256:
    - qwen3 `b96a259574ace56d97ab9657670025cb95a40f0c1e24cf6250ece6ba6c4045aa`;
    - gemma `621ae7800a829e14f84c08789daa17c964c5793e156c68a50bfac85ad4c8b558`;
    - gpt-oss `76e9fee9c10b4d80557aa79dcdef42e683efe559cd1a0f29d42453ea3524b1fd`;
    - phi4 `828ce374476a500a9502ed4319694fee55db588fd51a4ca9a0e49f9d8506fe51`.

    The plan lists the 100 links by title and key: the ten in "The trial set", the 90 in its Result.
  - *The line,* set before the run:
    - agreement on at least 80 percent of the links;
    - at least 70 percent within each class;
    - *none* for the two links that confuse sources (1 and 3);
    - usable answers for at least 90 percent.

    An answer that cannot be parsed counts as a disagreement.
  - *The result. No model passes.*

    | Model | Agree | Supplies something (of 9) | Supplies nothing (of 91) | Links 1 and 3 | Usable | Median s | Longest s |
    |---|---|---|---|---|---|---|---|
    | qwen3:14b | 89 | 4 (44 %) | 85 (93 %) | none, none | 100 | 1.46 | 1.80 |
    | gemma4:12b | 82 | 8 (89 %) | 74 (81 %) | none, *partly* | 100 | 0.69 | 1.15 |
    | gpt-oss:20b | 72 | 5 (56 %) | 67 (74 %) | none, *supplies* | 100 | 1.60 | 3.08 |
    | phi4:latest | 0 | 0 | 0 | unusable | 0 | 1.88 | 2.42 |

    - qwen3 fails on the class that supplies something.
    - gemma fails only on link 3: it took a list of references as partly supplying a source of current.
    - gpt-oss fails on agreement, on the class that supplies something (5 of 9, under 70 percent) and on link 3.
    - phi4 wrapped every answer in a code fence, which the prompt forbade and the parser refuses.
    - *Outside the line, for information:* with the fence removed, phi4 agrees on 83, finds 6 of 9 and 77 of 91, and gives *none* for
      links 1 and 3.
    - The warm-ups took 5.8 to 23.0 s.
  - *What the draw shows of the weave* (the agent's reading of the labels, not a measure the plan set). Of the 90 links drawn at random,
    the reader found that 9 supply something, and 3 of them fully. Later it withdrew one of those (below).
  - *Limits.*
    - One reader, a small class of 9 links, and a single prompt fixed before the run.
    - A schema, or another prompt, could change the usable share, the verdicts and the timings.
    - After the run, reading the answers, the reader withdrew its *partly* for link 40 and called it *none*. That leaves 8 links that
      supply something by its later reading. The line was scored on the labels fixed before the run.
    - Rescored with link 40 as *none*, outside the line, no model's result against the line changes.
- **[measured]** The weave of *alike* over the real library, on 2026-12-03 (Python 3.15.0, numpy 2.5.4, repository at `8d434b4`, a 16 GB
  machine; the library is the owner's and is not in this repository; no call to any model by the engine; plan
  `2026-12-03-link-themes-of-similar-subject-as-a-reference`, Increment C).
  - *What was run.* The engine's command `theme-links build --kind alike`, and scratch scripts fixed and hashed (sha256) before they ran:
    - the watchdog, `661a241902bbaef800e142252016a7bdf3d8bd6e5a4764c60616ef05bdd7e139`, and its stand-in,
      `e6c77b8e1894f04ec15bcb45c4201a811b6cceb380132ee65ad534ed6d8c3f4d`;
    - the selection at a given cut, `6b4b1b6ea3dbb9684e66931508d4bee825fa08f68a01d93f2a4ebc94af71d860`;
    - the comparison of two cuts, `54c83dc59c0f04ec2ccff5d032936bfbdef6522cf98d7e21b722117059e5dcbe`;
    - the counts, `68586ca791348c8a11f7a5a5a3c672a6226a5e26ca6fb8f60c7c9cfbeaf5ef20`;
    - the five themes at random, `e8541b8c37afb8ab9320b6d3c71a1cd52ebf9785012a354b962abb31ba4ceecf`;
    - the figures added after the review (the closeness by band and of the links that differ, and the hashes of the files),
      `858e52d6dbba7dd7cfe9910e475c07bc4020d81f64cb9398fa4946b6b9183e57`.
  - *What it read and made.* The file of theme vectors, sha256 `cf5e29d9887dbbd0718e7ecbba0ca5a8cfac209d7d3d7465e50970dd8cde9113`, last
    changed 2026-12-03T00:10Z and unchanged through the runs. The weave made, `weave-alike.sqlite` generation 1, built 2026-12-03T20:25Z,
    sha256 `9191beb8b4bd52d59e9ac01d69dcb533c81cb182b04b5055707fc4a0cd9a8b40`.
  - *The watchdog.* Each run on the library went under a watchdog that reads the footprint of the command every 2 seconds and ends it
    (SIGTERM, then SIGKILL after 10 seconds) past a line given in **GiB**. The line was 9.5 GiB, which is **10.2 GB**: above the plan's
    stop line of 10 GB, not under it with a margin as the plan meant. Tried first with a line of 1 GiB on a stand-in, it ended one that
    grew to 3 GiB at its first reading (1.01 GiB) and let one of 0.5 GiB run its full 31 seconds.
  - *The build.* 22,932 themes in the file and in the weave, none left out. 66,854 links: 32,994 in the wording-nearest band and 33,860
    in the third, none in the two farther bands. 60 themes have no link and 21,189 have all 6. Edges 0.2972, 0.3568 and 0.4246; the
    floor, the median of the summary closeness, 0.3568, equal to the second edge. 262,109,724 pairs. It took 198 seconds with a peak
    footprint of 7.56 GB (4.11 GB resident); the watchdog did not end it.
  - *The closeness by band.* Wording-nearest: 0.4246 to 1.0000, median 0.6626. Third: 0.3576 to 0.4246, median 0.4245, and 97.2 percent
    of its links (32,925 of 33,860) within 0.01 of the nearest band's edge. This follows from the slot rule: each band's slots are filled
    from the strongest closeness down, and the third band's strongest are those just under the edge.
  - *Near duplicates.* 193 links have a closeness of 0.95 or more; 89 of them join two books of the same title, over 24 pairs of books.
    They are not marked (the marking of near duplicates is deferred).
  - *The cut on the candidates* (the agreed bound of 300). The agreed rule asks for a build with and without the cut. A selection with no
    cut was not run: its memory grows with the square of the themes. The plan compared the cut with a cut of 1,200 instead, and with 600
    if that was ended. The selection alone at 300 took 107.5 seconds and 5.18 GB. At 1,200 the watchdog ended it, at a reading of
    10.0 GiB (10.74 GB) and with a peak footprint of **10.98 GB**, past the stop line. There were three causes: the line was above 10 GB,
    the memory grew between two readings, and it grew during the 10 seconds' grace. The owner accepted the overshoot (2026-12-03). At 600
    it took 111.6 seconds and 8.00 GB. Against 600, the cut of 300 has the same edges and median, 66,491 links in common, 363 links only
    at 300 and 553 only at 600: 1.37 percent of the links, over 1,111 themes, with a median closeness of 0.4417 (457
    themes have more links at 600, 131 fewer). That is above the plan's line of 1 percent. The owner was offered three answers: keep
    the cut, plan the spec's rounds of further candidates for themes with free slots, or raise the cut for this kind. The owner chose
    "Keep 300 as is" (2026-12-03).
  - *The reading of five themes* (taken at random, seed 20261203, each with its 6 links; shown to the owner in full on 2026-12-03).
    - *Another vendor's model,* whose answer the owner pasted, read them one by one. Its points, in short:
      - The nearest links of the amplifier and the filter themes are direct matches.
      - The graph themes' nearest links share mathematics more than the theme's point.
      - The nearest links of the theme on breakdown in liquids share the word "bubble" and not the electrical mechanism.
      - The third-band links are mostly unrelated. One of them, on field discontinuities at material boundaries, was the most promising
        link of that theme.
      - Neither rank nor closeness told which links would reward reading.
    - *The agent's first line,* which called the nearest links "a useful map" and the third band "not worth reading", overstated the
      sample and was withdrawn.
    - *The owner's reading.* The owner adopted that model's line, on the agent's recommendation, after reading the five themes in full
      and the model's reading: "The wording-nearest links usually locate a broad subject neighbourhood, but some follow shared vocabulary rather than a shared mechanism. The third-band links in this sample are mostly unhelpful; an occasional low-scoring link still offers a concrete connection worth investigating."

- **[measured]** The weave of *same problem* with themes that have no method, over the real library, on 2026-12-28 (plan
  `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`, Increment D; Python 3.15.0, numpy 2.5.4, macOS 26.7.1, a
  16 GB machine, the engine of `724b9bf`, the crawl stopped by its stop file with no run in progress; the library is the owner's and is
  not in this repository; no call to any model).
  - *What was run.* `python -m kb theme-links repair --kind same-problem` from the engine folder, under `/usr/bin/time -l`. The crawl's
    idle windows after the new engine skipped the repair for too little time, and a repair was due, so no `--now` was needed.
  - *Before* (`status`, generation 20): 46,082 themes in the file of vectors, 42,879 in the weave, 757 waiting (all new: the themes
    with a usable problem and no method, which the old rule left out), 2,446 left out, a repair due because the oldest waiting book was
    added 51.6 days ago.
  - *The repair.* It took 151.7 seconds with a peak footprint of 11.13 GB (4.97 GB resident) and wrote generation 21: 757 themes
    added, none changed, gone or found with a lost vector; 213,190 links before and 217,497 after (10,649 added, 6,342 dropped, 10,463
    themes lost a link to a nearer one). Every one of the 757 themes recorded with no method has a link; 8,278 links carry no method
    closeness.
  - *After* (`status`): generation 21, 43,636 themes in the weave, nothing waiting, no repair due and no full build needed, 2,446 left
    out (each with no usable problem or summary), 27 themes with no link.
  - *The reading of ten links* with no method closeness, drawn from the weave file with the seed 28, read only, by their problem
    texts. The reading is **the agent's, not the owner's**: five read as the same problem (building complex logic from simple parts and
    handling complex logic in generated hardware code; weak signals hidden by interference and the effect of unwanted signals on a
    link; automated tools and robots taking over human work; a system failing from a broken or an unknown dependency; inequality
    reproduced by data and by biased policing), three only loosely (economic harm from failures and a lack of isolation; correct
    concurrent programs and allocation that never fails; memory and coordination cost and the cost of a large group), and two not
    (multi-hop reasoning and the history of brittle AI; costly judgments and rates of decoding). Closeness 0.58 to 0.76; the two that
    do not read as the same problem are in bands 0 and 3. This is no worse than the links of themes with a method read before.
  - *Conclusion.* The 757 themes the method alone kept out are in the weave and linked by their problem; what stays left out is what
    has no usable problem or summary, as the note says.

## Acceptance criteria

All of these are provisional until the spec is approved and the experiment has reported.

- On a hand-made library with shelves A, B and C and a problem D whose combined solution is known, stored or query-time threads
  improve on the Stage 0 result for the composite problem: a theme from each shelf in fewer searches or at a better rank, or a
  combination that Stage 0 did not produce, with the passages cited.
- A combination is returned as a hypothesis that cites every theme used, and never as a finding.
- A thread's reason refers to both excerpts, and a thread with a private theme at either end is invisible to a guest.
- Stored threads record the generation of each theme and survive a reconversion by re-anchoring on the excerpt hash.
- Sparsifying keeps cross-shelf neighbours and low-weight threads, and does not keep only the most similar ones.
- A pair judged unrelated is recorded in the ledger and not judged again until the model or prompt changes.
- A runaway of threads for one theme marks the stage failed and keeps the output aside.
- The weave is rebuildable from the themes, and the books are untouched.

## Open questions

- The names and behaviour of the levels of the narrow-to-wide scale, which level is the default, how a level bounds the distance, and
  what a step is counted in (which kinds of thread).
- How to get themes: build them as `theme.md` designs them (an anchor and a neutral description each), or promote the key ideas of
  the cards, which today are plain text of at most 300 characters in the book's own terms with no neutral description of their own.
  Today the field-free fields are single strings on the book.
- How to tell whether the weave helps an agent extrapolate, since no measure of that exists yet.

- Which stage of the weave is needed at all, which the cross-field experiment decides.
- What a thread is, whether weights or several weaves are needed, and how the kinds combine.
- How much a stronger model improves judging and neutral descriptions, which the Haiku comparison in the experiment measures.
- The cost and the model class of pair judging, if the cross-field experiment shows the local model is not enough: a stronger
  class for every candidate, a stronger class for survivors only, or fewer candidates judged.
- The quota of cross-shelf neighbours, the bound on threads per theme, and the daily judging budget.
- Whether *provides* and *needs* should be embedded separately, and how well that finds fits.
- How the "how far from the obvious" setting is expressed to the agent and to the owner.
- How a combination is validated, if at all, beyond the owner's judgment.
- The scale of the real graph, since the figures above are assumptions.

## Governing decisions and references

- Decisions: none recorded in this repository yet.
- References: none.
- The design this belongs to is `knowledge-base.md`. The related specs are `theme.md`, `card.md`, `shelf.md`, `reading.md`,
  `pipeline.md`, `models.md`, `library.md`, `book.md` and `testing.md`.
