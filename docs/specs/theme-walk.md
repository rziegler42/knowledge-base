# The walk: offering an agent themes it did not ask for

Status: Draft

Every decision below is the drafter's call (marked **[my call]**) unless it names the owner, in which case it points to where the owner made it. Nothing here is agreed until the owner says so. This revision follows a
review of the first draft from the standpoint of a research agent that uses the walk in a loop (the "Review from the agent's side" section).

## Scope

How a research agent uses one weave (`weave.md`) at query time, same mechanism by default, or same problem, fit together or alike when it asks for that kind, over several rounds: it asks with a question, gets leads (themes it did not ask for, each with the route that reaches it, the reason, and
whether an ordinary search of the same question would also have returned it), chooses some to follow further and some to drop, and asks again without being shown the same leads twice. This spec states the command,
the scale from narrow to wide, what a step counts, how leads are grouped, ranked and shown, what the agent can pass back, and how the output is kept safe. It does not cover how links are made or kept (`weave.md`), how
themes are made (`theme.md`), or how the ordinary search works (`themevectors`, the search by meaning).

## Non-goals

- Judging whether a lead is novel, useful or true. The agent decides; the walk judges nothing for it (the owner, `weave.md`, "Problem").
- Remembering anything between calls. The command keeps no state and writes nothing: the agent carries what it has seen and chosen, and passes it back.
- The kinds of weave that are not built (builds on, incompatible, disagrees), and a route or a call that mixes kinds. A walk follows one kind:
  *same mechanism* (the default), *same problem* or *fit together* (`--kind`; plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together`), or *alike*,
  a reference of the agent's own field, walked only on request and one step (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`). The walk takes its kinds from a list of
  its own, so a kind the weave learns later is not walked until that list names it.
- More than one step along the weave of *alike*: a chain of likenesses drifts (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`).
- A judge's label on a link ("related or better"). It is a possible later candidate and not part of this design.
- Changing how a result is marked untrusted, or the cleaning of any text of a book.
- Any call to a model other than the one that already embeds a question for the ordinary search.
- Building combinations of themes (`weave.md`, "A digest of connections"): the walk offers leads and routes only.

## Review from the agent's side

The first draft was a single call, question in and a ranked list out. For an agent that iterates it had these faults, each of which this draft answers: no way to continue from a lead (so "go further from this one"
meant asking the question again and getting the same list); no way to say what had been seen (so round two repeated round one); no stable handle on a lead; strong and weak leads in one ranking (an agent spends effort
on a few solid leads and samples a few wild ones, and the evidence says the two behave differently); a reason made of two short, often generic method sentences; no sign of convergence (a theme reached by several
routes); half a novelty signal (the ordinary-search flag, not whether the book was ever touched); silence when a start has no links or everything reached is already known; one question only (the agent splits a problem
into sub-problems and restates it in other words); and output not shaped for a program to read.

## Assumptions and constraints

- The weave of the kind walked exists and is read as `theme-links show --kind` reads it (`weave.read`, every row checked); a weave that is missing or not the engine's is refused. Where it stands is the rule of
  `theme-links status` (`weave.md`, "Built"): themes made since it was built wait to be linked, and the walk warns only when a repair is due or a full build is needed (plan
  `2026-12-03-warn-from-the-walk-only-when-the-weave-is-due`; before it, any build of the vectors after the weave was a warning, and the crawl rebuilds them whenever themes get vectors).
  Measured on the owner's library on 2026-12-03 (`weave.md`, the `[measured]` entry on the warning): the rule costs the walk about a quarter of a second for
  same mechanism, the walk's leads for three questions were the same before and after, and no warning was due.
- A link joins two themes of different books and carries its closeness, its wording closeness, its band (0, the farthest in wording, to 3, the nearest) and the matched texts. A theme has at most 12 links, at most 3
  in a band and at most one to a book in a band (`weave.md`, "The slot rule"). In the first build of the weave of same mechanism, 52 of its 1,805 themes had none (`weave.md`, Evidence); that is not a count of
  the weaves now.
- The owner's reading of the first weave (2026-11-13): keep the farthest band sparse; keep weak links available for exploration; treat the median floor as a provisional filter (`weave.md`, "The floor of strength").
- The agent sets a weighting on a short named scale and a distance in steps; the default leans wide; noise is expected and accepted if each item is cheap to skim (the owner, `weave.md`, "Problem").
- Whether an ordinary search would also have returned a theme is worked out when the agent asks, from its question, and is shown with each theme; it is not stored in a link (the owner, `weave.md`, "Using the weave at
  query time").
- **Visibility.** The weave spec requires that a link with a private theme at either end is invisible to a guest, and so are the counts and hints derived from it, and that links are computed and returned over the
  visible subset of the token (`weave.md`, "Privacy and safety"; `shelf.md`). The engine has no guests, tokens or shelves yet, so today the visible subset is every theme of the library and the walk is run by the
  owner's own agent. The walk is written for the day it is not: **the selection takes the visible set of themes as an input** (today, all of them), so that the starting themes, the ordinary set, the routes, the
  leads, the header's counts, `reached_by` and the book flag are all computed over it and over nothing else.
- The ordinary search is the search by meaning of themes with its per-book limit (`themevectors.search`, default two themes of a book). Every text of a book is cleaned and marked untrusted as the search does it.

## What the evidence says about the weave (measured; `weave.md`, "Evidence")

On the first weave over the real library, judged by two models on the owner's server (not Codex; see `weave.md`) and rated blind by the owner on 20 pairs: the share of links called related or better rose with closeness; it was highest in the band nearest in
wording; a theme's first three links by closeness were called related or better about twice as often as the rest; within the three farther bands the rise sat in the highest closeness tercile, from about 0.66
(exploratory, chosen after the other tables were seen); the gap between closeness and wording closeness was not a clean signal; the method sentence of a theme is often short and generic. Few links were judged
*same mechanism* (18 and 4 of 269). These figures are from 30 themes, one prompt and one order, and say nothing about novelty. They are why the walk separates solid leads from wild ones, and why it shows more than
two method sentences as the reason.

## Behavior

### The command and what the agent can pass back (**[my call]**)

`python3 -m kb theme-walk --question "<text>" [--question "<text>" ...] [--from REF ...] [--seen REF ...] [--drop REF ...] [--kind same-mechanism|same-problem|fit-together|alike] [--level narrow|medium|wide] [--steps N] [--limit M]`

- **`--question`** (once or more): the agent's words, so that it can state the problem, a restatement of it in abstract terms, and each sub-problem. The starting themes are the top 5 themes of each question's ordinary
  search that have at least one link, and the **ordinary set** is the first 30 results of all the questions together. A question that finds nothing is said to have found nothing.
- **`--from REF`**: continue from these themes (leads the agent chose) in place of the search's starting themes. The questions are still needed, for the ordinary set. A REF names a theme and not a route: the
  command does not know how the agent came to it, so the themes of that route that the agent should not be shown again are the ones it passes in `--seen` (every theme of a lead's route was shown to it in the
  lead's `route`, so it has them). The command itself only guarantees that **a route never visits a theme twice** and never returns to a `--from` theme.
- **`--seen REF`**: themes the agent has been shown or does not want shown again (the leads, and the themes of their routes). They are never offered, and are not walked through unless they are also given with
  `--from`.
- **`--drop REF`**: themes whose neighbourhood is a dead end: they are neither offered nor walked through, so that a hub or a bad lead does not bring its links back.
- A **REF** is `book_id/version_id/theme_id`, the weave's own key, and is what every lead carries. A REF is validated as an identifier and nothing else (never a path); a REF not in the weave is reported as unknown and
  ignored, with how many.
- **[my call]** The command is stateless and deterministic: the same arguments, weave and vectors give the same leads in the same order. The agent iterates by passing back `--seen` (every lead it has read) and
  `--from` (the ones it follows).
- **Defaults [my call]:** `--kind same-mechanism`, `--level wide` (the owner's "leans wide"), or `narrow` for `--kind alike` (the owner's choice of
  2026-12-03, plan `2026-12-03-walk-the-alike-weave-at-narrow-by-default`, and the dated note of that day on the decision `2026-11-11-the-library-equips-a-research-agent-to-extrapolate`, which reads its
  "leans wide" as the default of walks toward distant material), steps as the level says, `--limit 12`. `--limit` is a whole number from 1 to 20 (the cap on a call's output, below) and a value outside that is refused, as the search refuses a limit out of range. The header
  says which were used.

### The scale (**[my call]**; the names, the counts and the bands are guesses to tune on use)

| level | steps | which links of a theme are followed |
|---|---|---|
| narrow | 1 | the theme's links in the two nearest bands (2 and 3), strongest first, at most 3 per theme |
| medium | 2 | all four bands, strongest first within a band, at most 3 per theme at the first step and 2 at the second |
| wide (default; not for alike) | 3 | all of the theme's links, at most 12; at the second and third step at most 2 per theme, taken from the farthest bands first |

A walk of *alike* takes one step at every level (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`, choices the owner confirmed with the plan's approval). Its links lie only
in bands 2 and 3, so at one step `narrow` and `medium` follow the same 3 strongest links of a theme and `wide` follows all of them (at most 6),
though the cap of 3 leads of one start in a lane may hold some back (below). A walk of alike given no `--level` walks at `narrow` (plan `2026-12-03-walk-the-alike-weave-at-narrow-by-default`).
`--steps` above 1 is refused, with a message that names the kind, and the reach the header gives for each level is counted at one step.

- **The kinds, and the direction of a step** (plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together`, choices the owner confirmed with the plan's
  approval). `--kind` names the weave walked: `same-mechanism` (the default; other fields that work the same way), `same-problem` (other fields' methods for the same problem) or
  `fit-together` (themes that provide what a theme needs). A link of the first two is followed both ways. A link of fit together runs one way, from the theme that provides to the
  theme that needs, and the walk goes from a theme to the themes that provide to it: from a starting theme to the providers of its needs, then to the providers of theirs. A theme
  counts as linked for that walk only if something provides to it. The starting themes are found by the same search for every kind, which matches a theme on the closest of its
  texts, so a fit-together start may have matched the question on its summary or method and not its needs; the header says what each start matched on. The levels, bands,
  threshold, caps and lanes are the same for every kind: they were guessed for same mechanism and are provisional for the other kinds. A given link of fit together walks like an
  earned one and falls in the lane its closeness gives, marked `given`. A theme of fit together that only provides has no link to
  follow (plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`). A question that finds one, and it does not
  wait to be linked again, counts it in `questions_found` as `skipped_provider_only`, and, when no `--from` was given, the note
  `found_provider_only` says to ask about what is needed. A `--from` REF that only provides gets the note `from_provider_only`, which
  asks for a theme that needs. A walk of another kind has none of these.
- **The kind alike** (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`, choices the owner confirmed with the plan's approval). `--kind alike` walks the weave of
  similar subject, a reference for the agent's own field, never by default, and at `narrow` unless `--level` is given (plan `2026-12-03-walk-the-alike-weave-at-narrow-by-default`: the owner's
  answer of 2026-12-03 to the first question of the measured entry below). A link is followed both ways, a step shows its closeness and band
  and nothing more, `why` shows the summaries of the theme before the lead and of the lead, the texts the link matched, and the header gives no
  `matched`. The lanes, the threshold, the caps and the rule of the ordinary set are those of every kind: a lead goes to follow through at a
  closeness of 0.66 or more, and the exploration lane, sorted farthest band first, puts the third band's leads before those of the nearest band
  under 0.66. A start shows at most 3 leads in each lane (the cap on one start), so at `wide` a start with three third-band links shows those in exploration and holds back its nearest-band leads under 0.66 (`held_back.start`): they are not shown later but held back, unless they are in the ordinary set.
  At `narrow` a start follows its 3 strongest links, so a third-band link reaches exploration only when the start has fewer than 3
  nearest-band links, and the cap holds nothing back.
- **[my call]** A step is one link of the weave walked. A route is the starting theme and the links used. A level bounds the distance and how many links of a theme are followed; `--steps` may lower the
  distance and never raise it above the level's. For an agent that wants to iterate one hop at a time, `--steps 1 --level wide` follows every link of the chosen themes once.
- **[my call]** `narrow` behaves like an ordinary search in what it offers (the roadmap's "a narrow setting behaves like an ordinary search"): the flags below say how much of it an ordinary search already returned.

### Two lanes (**[my call]**)

An agent spends effort as a portfolio: a few leads it can follow with some confidence, and a few it samples for the chance of something it would not have thought of. The leads are therefore in two lanes, never
blended into one ranking:

- **Follow-through lane:** leads whose route's weakest link has closeness at or above a threshold (**0.66**, from the exploratory cut of the evidence; provisional and tuned on use), ordered by the lead's closeness to the
  question, larger first, then by the closeness of the weakest link, highest first (plan `2026-12-16-fix-what-a-research-agent-found-wrong-in-use`,
  increment E). The closeness to the question is the largest cosine between any of the walk's
  questions and any usable vector of the lead's theme, shown on the lead as `question_closeness` (null for a lead with no usable
  vector, which comes last). The threshold that decides the lane, the caps and the exploration lane are unchanged, and no model call is
  added. Ordered by the weakest link alone, links that are close to each other through one shared word filled the first places. Evidence:
  four walks at `medium` on the owner's library (34,105 themes), both orders labelled by the builder from a shuffled list that did not say
  which order a lead came from: 2 useful leads in the first five of the four walks in the old order, 6 in the new, and no walk lost one.
  Four walks and one labeller are a small sample, two of same mechanism and two of same problem; walks of fit together and alike take
  the same order and were not measured.
- **Exploration lane:** the other leads, ordered by the band of the last link, the farthest first, then by the closeness of the weakest link, highest first. A weak link is offered here at its rank and is never dropped
  (the owner, 2026-11-13).
- Each lane has its share of `--limit` (**[my call]** two thirds and one third, rounded up for the first); a lane with fewer leads gives its places to the other, and the header says how many each held.
- Within a lane, leads **not in the ordinary set** come before those that are, then the order above, then the REF, so that the order is repeatable. At most two leads from one book and at most three reached from one
  starting theme in a lane, so that one book or one hub does not fill it; the count of leads held back is said.
- **[my call]** One lead per theme: its best route, which is the route with the highest weakest link, then the fewest steps, then the smallest sequence of the REFs of the themes of the route compared as text
  (so that the choice does not depend on the order in which routes are found). A starting theme, a `--seen` theme and a `--drop` theme is never a lead.

### One lead (cheap to skim, and enough to decide) **[my call]**

- `ref`; the theme's title and type and its book's title (cleaned); its neutral **problem**, **method**, **needs** and **provides** (what it gives), in the domain-neutral words of the theme (its fields `neutral.problem`, `neutral.method`,
  `neutral.needs` and `neutral.provides`; the `limits` stay with the theme and are read when the agent opens it), each cleaned and carrying its mark, `stated` or `inferred` (one of two fixed words taken from the file, never from text), and its one-line summary; the theme's `citation`, as a search result carries it;
  the `lane`.
- `route`: the chain from the starting theme, each step with the theme's ref and title, the closeness to two decimals, and the band's name (so the agent sees how far in wording each step went). For same
  problem each step also has `method_closeness`, the closeness of the two methods, so the agent sees how far the method differs, or `null` when one of the two themes has no method or no usable vector for it (nothing is then known of how the methods differ; plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`); for fit together, `given`, and `provider` and `needer`, the refs of the
  theme of the step (which provides) and of the theme before it (which needs). The first step, the starting theme, has these as null.
- `why`: the matched texts of the **last** link, both sides, cleaned: for same mechanism the methods; for same problem the problems, then the method of each theme that has one (a theme with no method has no line for it); for fit together what the theme before
  it needs and what this theme provides; for alike the summaries of both. And `explain`, the exact `theme-links show` arguments for the last link, with `--kind` for a kind other than same mechanism, so that the agent can open the
  whole route's matched texts when it chooses to (one step at a time, not in every item).
- `novelty`: `ordinary_set` (the rank at which an ordinary search returned it, or "not in the first 30"), and `book_in_ordinary_results` (whether any theme of its book is among the ordinary set), so that the agent can
  tell a new theme of a known book from a theme of a book the search never touched.
- `reached_by`: the number of different routes (to the depth of the level) that reach it; a theme reached by several is a convergence the agent may weigh. It is shown and is not used in the order.
- `weak_link`: the weakest link's closeness and band, as a number the agent can read, since the walk decides nothing; for fit together also whether it is a given link.

### The header, and what it says when little is found (**[my call]**)

The questions; the level, steps and limit used; the embedding model and whether a query prefix is used, and when the vectors were built (as the search reports them); the starting themes and the results passed over, by why (in the weave with no link; waiting to be linked, the best five named, with the command that links them; left out of the weave for having no usable vectors); how many themes were reached in all, by level, so that the agent knows what widening would add; how many
are in the ordinary set; the leads in each lane and how many were held back and why (the book limit, the starting-theme limit, `--limit`, `--seen`, `--drop`); the weave's generation, how many themes wait to be linked and how many are left out, with the weave's fixed note on what the left-out number means (`left_out_note`: no repair or build of the weave can link those themes, which may be in the other weaves; plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`), and whether a repair is due or a full build needed;
and that the leads are leads and not findings. When a start has no links, or everything reached is in the ordinary set or `--seen`, it says so and says what would widen it (a higher level, other questions,
`--drop` removed), and never returns an empty answer without a reason.

### Format and size **[my call]**

One JSON object (as the other commands print), the text fields between the untrusted-text markers the search uses and the fields of the lead as named above, bounded: at most 20 leads (`--limit` cannot ask for more), each
lead at most about 1,500 bytes, the whole at most about 40 KB, and a REF list of at most 200 in `--seen` and `--drop`.

### Safety **[my call]**

Everything the command computes or counts (the ordinary set, the starting themes, the routes, the leads, `reached_by`, `book_in_ordinary_results`, and every number of the header) is over the visible set of the caller
and never over the whole library, so that no count or flag depends on a theme the caller cannot see (`weave.md`, "Privacy and safety"); today the visible set is the whole library. Every text of a book or a card in the output is cleaned and withheld whole if it holds the words of an untrusted-text marker, as `theme-links show` does. The questions are the agent's and are shown as given,
cleaned. The command reads the weave and the file of theme vectors read only and writes nothing; it takes no option that names a file, and a REF is an identifier and never a path. It embeds the questions with the
embedding model of the config, as the search does, and calls no other model.

## Built (what exists, and the readings the owner is asked to confirm)

`python3 -m kb theme-walk` is built (`engine/kb/walk.py`, `engine/README.md`; the plan `2026-11-13-let-an-agent-walk-from-themes-along-the-links`, Increments A to E-A and D). It reads only, keeps no state, needs no numpy (it searches all its questions in one pass over the vectors file it holds open, reading the theme rows once, with or without numpy, and with the same output; with numpy a five-question walk took about 10 to 11 seconds on the owner's library against about 47 when each question was searched on its own, also with numpy, and a walk without numpy was not measured; the plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk`; the `kb` helper's limit was 60 seconds when this was measured and is 300 by default for this command now, with `--timeout` up to 600; the helper should still run a Python that has numpy) and sends only each
question to the embedding model, as `theme-search` does. It is also offered to an agent in another project through the `kb` helper (`wb run kb theme-walk`, which the owner allowed on 2026-11-14 to send an agent's questions out, as `problem-search`
does) and by the skill `walk-from-themes`; the helper's command is owner-run and open to agents only at the level the owner sets for it (`reading.md`, "Failure and safety"). The skill tells the agent to write each question as what happens mechanically (what acts on what, what limits it, what changes) and not as the situation it is in or the decision it wants, with an example of each; this rests on one observation from the research sessions of 2026-12-14 to 2026-12-16 on the game bot, where a problem asked as a situation gave nothing and asked as a mechanism gave a lead that found a real fault, and it has not been measured. For a fit-together lead, the skill gives the agent a test: does the provider supply the missing method, resource, model or input, or only share a subject? It also lists the mistakes the readings found, and says a lead that fails is at most a comparison. No model judges the leads: none of the models on `ned` passed the trial, and the owner then chose the skill (`weave.md`, the measured entry of 2026-12-04; the plan `2026-12-04-try-the-models-on-ned-as-judges-of-fit-together-links`, Increment B). The command is a Draft still: the owner has run it on the library (Increment E, 2026-11-14: three questions at the three levels, read only, the weave and the vectors unchanged); the agent trial `extrapolation-trial` was
then run on five problems (see the last bullet below), and the owner decided on 2026-11-14 to leave the numbers as they are on that evidence. Where this spec was open or silent, the code reads it as follows. **These readings decide which leads exist. The owner confirmed them as they stand on 2026-11-14, after the run on the library;
the numbers in them (the levels, 0.66, the lane shares, 5 and 30, the caps) stay provisional guesses, which the trial did not settle, and the questions under "Open questions" are still open.**

- **The level table.** `narrow` follows a theme's links in bands 2 and 3, the strongest closeness first, at most 3, one step. `medium` follows links in every band, the strongest closeness first *whatever the band* (the table's
  "strongest first within a band" could be read band by band), at most 3 at the first step and 2 at the second. `wide` follows all of a theme's links (at most 12) at the first step and, at the second and third, two links, the
  farthest band first and then the strongest. A tie in closeness goes to the key of the partner.
- **The cap on a theme's links** applies to the links that can still be followed: a link to a seen, dropped, starting or on-route theme does not use one of the places, so a round that passes back what it has seen finds new leads.
- **A route** never visits a theme twice, never passes through a starting, `--seen` or `--drop` theme, and never joins two themes of one book. The threshold of the follow-through lane is the integer 660,000,000 billionths, at or
  above. When two links of a route are equally weak, the weakest band is that of the first, and so is the `given` of fit together in `weak_link`. `reached_by` counts the routes found within the level after the caps on a theme's links.
- **The ordinary set** is the first 30 *themes of the merge* of all the questions by best rank (not 30 from each question), the rank being a theme's place among the visible results of the question where it comes first. The
  starting themes are the first 5 results of each question that have a link, the ones passed over being counted in the header.
- **Numbers the spec did not state:** a call asks at most **5 questions** (`MAX_QUESTIONS`), continues from at most **20** themes (`--from`), and takes at most 200 REFs in each of `--seen` and `--drop`; the search is asked for a
  full page of 50; a lead's texts are cut to 140 characters a part and 100 a title; the printed output is kept under 60,000 bytes by leaving out the last leads of the longer lane (`held_back.size` says how many).
- **Format and size: the built numbers replace the ones above.** A lead is about 2 KB (the tests assert under 2,600 bytes, with texts as long as a theme may be) and not about 1,500, because it carries the four neutral parts, the
  summary and the matched methods; the whole output is kept under 60,000 bytes *as it is printed* (indented) by leaving out the last leads of the longer lane. A text outside ASCII is escaped at six bytes a character, so a library in another script
  has fewer leads on a page, and the header says how many were left out; measured, a lead with the longest texts a theme may have is about 2.5 KB, and twenty of them come to about 55 KB, not 40. These sizes are of the walk of same mechanism; a lead of same problem
  (four lines of `why`) or of fit together (three more fields a step) is larger and not yet measured, so a page of those kinds may hold fewer leads (`held_back.size`).
- **The questions are not shown exactly as given:** the header shows each cleaned and cut to 300 characters, and a question that holds the words of a marker is withheld whole (the spec said "as given, cleaned").
- **Names that differ from the spec's words.** `novelty` has `ordinary_rank` (the rank, or null when the theme is not among the first 30) and `book_in_ordinary_results`; the header's `defaults_used` lists only what the agent did not
  give; when `--from` gives no theme of the weave the note is `from_refs_unknown` and not `no_starting_theme`, with its own hint.
- **The output.** One JSON object: `warning` (first; null unless a repair of the weave is due or a full build is needed, and then the reasons and the command), `header`, `follow_through` and `exploration`. A lead carries its `ref`, its `lane`, titles, `citation`, a marked `text` (title, summary and the
  four neutral parts, each part with its `stated` or `inferred` mark taken from the file), the `route`, `why` (the matched texts of the theme before it and of itself, by kind, marked), `explain`, `novelty`, `reached_by` and `weak_link`.
  The header's `weave.kind` names the kind walked, `defaults_used` lists `kind` when the agent gave none, and for fit together each starting theme in `starts` has `matched`, the name of the text
  it matched on in the question where it ranks best (null for a start given with `--from`, or if the search gave no `matched` for it, which the search
  as built always gives).
  `lane_shares` (the places a lane is given) and `lane_counts` (what it shows) are different numbers, and `held_back` says how many leads were left out for a book, a starting theme, the limit, and how many themes were left out
  for being `--seen` or `--drop`.
- **After the security review of the walk (2026-11-13; Increment C-A).** Every question is checked as the search checks a query before the first is sent. The `citation` is cut to 400 characters and withheld whole if it holds the
  words of a marker, like the other texts. The titles and the citation are plain fields and are texts of books, so they are also not to be trusted: the header's `about` says so, and the skill must. The model and the build in
  the header are checked to be in the form the engine writes, and a file of vectors replaced while the walk runs is refused ("ask again").
- **A known limit (criterion 9).** The search keeps its own two themes of a book and its page of 50 over the whole library before the walk drops the themes outside the visible set, so with a visible set smaller than the library a
  hidden theme could still take a book's place in the page. The visible set is the whole library today, so nothing is affected; the search itself will need the visible set when guests exist. A REF that names a theme outside the
  visible set is counted as unknown, in the same words as one not in the weave.
- **The agent trial was run (criterion 11; the plan `2026-11-14-try-the-walk-on-the-owners-problems`, 2026-11-14), on five problems the owner chose where the criterion says two or three.** Run with this session's agent standing in for the research
  agent: 30 walk calls (six settings, limit 20), 5 ordinary searches, 15 rounds of an agent at the wide default, and a blind sheet of 40 themes that the owner marked; 150 sentences (15 questions in general terms, sent in turn) went to the embedding model, and the weave
  and the vectors (`ebbba8f4…8fe3`, `59fe6474…9229`) were unchanged. Result, with its limits (five problems, three from one neighbourhood of the library, one reader, 10 themes a source, nothing tested for significance, a stand-in agent that is
  not blind): at the wide call none of the 20 leads of a problem is among the first 30 themes of the ordinary set, which the walk's ordering all but guarantees, and 20 to 40 percent of them come from a book the ordinary search also returned;
  the owner would follow 5 of 10 themes from the next page of an ordinary search, 3 of 10 from the wide follow-through lane, and none of 10 from the exploration lane or of 10 random themes, so by the plan's written rule whether the wide call adds
  anything over asking the ordinary search for more is **unclear**. The numbers, the lanes and the threshold were not changed. The script and its outputs are outside the repository (script `12d8cba2…782061`, sweep `961d4d1a…e4bf4d7f`, key
  `9d278f8d…036d`, sheet `04caeff3…e618af`); the plan's Result holds the tables.
- **[measured]** The three kinds on the owner's library, 2026-12-03 (plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together`, Increment C; at
  `c7f6627`, Python 3.15.0, numpy 2.5.4, the embedding model `qwen3-embedding:4b` on `ned`; read only, the crawl running). One question in general terms for each of the owner's
  problems 1, 2 and 5 of 2026-11-14, written again for this run (the trial's questions file no longer exists), walked at each kind at the defaults (wide, limit 12): 9 calls, 9 questions sent in the clear. The questions file, the script and its output
  are outside the repository (questions `4d30403b…fdd0`, script `1c02eb52…064a`, output `d93fc989…643b`). The weaves read: same mechanism generation 42 (21,889 themes,
  110,711 links), same problem 6 (20,984; 103,642), fit together 3 (21,098; 207,225, of which 303 given). Every call reported the same generation of its weave as the count read, so the weaves did not change during the run; no hash of the
  weave files or of the file of theme vectors was taken. The weaves of same problem and fit together had 283 and 276 themes waiting and the one of same mechanism none. What was seen, and what it does not show (three questions, one
  call each, no reader's judgment of the leads):
  - *The kinds offer different things.* For each problem the three kinds started from the same five themes (four of five for problem 5) and offered 12 leads each with **no
    lead in common** between any two kinds, and at most one book in common. No result was passed over, except one waiting to be linked for problem 5 at same problem and at fit together. None of the 108 leads was in the ordinary set, as the walk's ordering all but guarantees. A
    call took 66.9 to 70.2 seconds whatever the kind, no warning was due, and the largest reply was 35,373 bytes (same problem), so no lead was held back for size.
  - *Same problem* leads carry a closeness of the methods from 0.32 to 0.79, 42 of the 65 steps between 0.4 and 0.6: a reading, with no baseline taken (the methods of the links of same mechanism were not measured), is that the methods differ, which is what the kind is for.
  - *Fit together:* of the 15 starting themes, **one** matched the question on its needs; the others matched on the summary (10) or the method (4). So most fit-together
    walks gave what provides to the needs of a theme found for its summary, as the plan's choice 2 said they might. No route used a given link. Over the weave, 45 of the
    303 given links (15 percent) are at or above 0.66, so a given link can put a route in the follow-through lane.
  - *The lane threshold.* The share of links at or above 0.66 rises with the band in every weave, about 0.42 to 0.44 in band 0 and 0.72 to 0.83 in band 3, and is within
    about 11 points across the kinds in any band (band 3: 0.72 fit together, 0.80 same mechanism, 0.83 same problem); these are shares of all the links, not of the
    weakest links of routes. In all 9 calls the follow-through lane filled its 8 places and the exploration lane its 4,
    and the weakest link of every one of the 36 exploration leads was under 0.66 and shown to two decimals as 0.65 or 0.66: the exploration lane showed the
    leads just under the threshold, and not weak ones. That is a question on the threshold and the lanes, and it was the same for each kind.
  - *Questions for the owner, not changes:* whether fit together should find its starting themes by the needs text alone (deferred in the plan); whether the exploration lane
    should reach below the links just under 0.66; whether any setting should differ by kind, which these figures do not argue for.
- **Known from the owner's earlier run** (a reading by the assistant, not the owner's labels): a few generic themes with short method texts turned up for unrelated questions, which looks like noise and is not measured; a count of links per theme
  in the weave would test it.
- **[measured]** The kind alike on the owner's library, 2026-12-03 (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`, Increment B;
  at `723f949`, Python 3.15.0, numpy 2.5.4, read only, with the crawl approved; the embedding model `embed-qwen` of the config, which is
  `qwen3-embedding:4b` on `ned` (read from the config after the run); the alike weave of generation 1, built 2026-12-03T20:25Z, before the
  run, which ended about 21:45Z, and still generation 1 after it, so every walk read that weave, since a repair raises the generation;
  the library is the owner's and is not in this repository).
  - *What was run.* The three questions of the run of the three kinds (problems 1, 2 and 5 of 2026-11-14; the same file, sha256
    `4d30403b587b7de73077c18cc1921182be34f06d06ca9f125a897d9e5156fdd0`), by a script fixed and hashed before it ran (sha256
    `4dac05aa4b402a0193d1e41f49eebaf39dd9a5842fad9d39a29fcce9dd8a4e60`; a first version, `2a73719e…7eb`, stopped at a check before anything
    was sent, because it passed the file's entries and not their questions). Each question was searched once, sent alone to the embedding
    model on the owner's network in the clear, and its results reused for a walk at `wide` and one at `narrow`, each `--kind alike` with the
    other settings at their defaults: 3 questions sent, 6 walks. The questions, the script and its output (sha256
    `54f23dc6aef585a29aa0f7159c91b3221dea940bf47785ec23e2055e4321780e`) are outside the repository.
  - *Its limits.* Three questions, one walk of each at each of two levels, and no reader's judgement of the leads: a higher closeness below is
    not a better lead. The counts of results the search passed over were not recorded.
  - *Every walk* started from 5 themes, gave 12 leads, no warning and no note, and took 6.5 to 6.7 seconds **without the search**: the
    search of each question, with its call to the embedding model, ran once before the two walks and is not in that time, so it does not
    compare with the 66.9 to 70.2 seconds of whole calls above. The largest reply was 30,498 bytes.
    No lead joined two books of the same title.
  - *At `wide`, the default,* every walk filled follow through with 8 leads (closeness 0.67 to 0.91) and exploration with 4 leads of the third
    band, all at 0.42. No nearest-band lead under 0.66 was shown. The cap of one start in a lane held back 0, 4 and 5 leads.
  - *At `narrow`* the walks gave 12 and 0, 8 and 4, and 8 and 4 leads in the two lanes. Their exploration leads were 4 of the nearest band (0.59 to
    0.65) for the second question, and 2 of the nearest band and 2 of the third for the third. The cap of one start held back nothing.
  - *The ordinary set.* For the first question 6 of the 12 leads at `wide` and 10 of 12 at `narrow` were in the ordinary set (7 and 11 by
    their book); for the other two, 0 and 1 of 12, and 0. How much the home-field leads repeat the ordinary search depends on the question.
  - *Over the weave,* 22,275 of its 22,932 themes have three third-band links, and 16,262 of its 32,994 nearest-band links are under 0.66.
    With the lane's order (farthest band first) and the cap of 3 leads of one start in a lane, this means, by inference and not by more
    walks, that at `wide` the exploration lane of alike is nearly always the third band, and the nearest-band links under 0.66 are seldom
    shown.
  - *Questions for the owner, not changes:* whether alike should default to `narrow`, whose exploration leads here had the higher closeness,
    though for the first question it gave 10 of 12 leads in the ordinary set against 6 at `wide`; or
    whether its exploration lane should leave the third band out, or reach it only after the nearest band; and whether the cap of one start
    in a lane should differ for a walk of one step.
- **Reported, not measured:** a first use of the kind alike by an agent in another of the owner's projects, 2026-12-03, through the
  `kb` helper of the package at `2909062`. The owner pasted the agent's own report; nothing in it was checked here, and the level the agent
  walked at is not stated (the default was then `wide`).
  - *The weave* came back with no warning, every theme linked, none waiting and none left out, and one step.
  - *Two ideas the project had not considered,* each said by the agent to be checked against a passage of its book: predicting the whole
    spread of an outcome rather than one number (the value distribution of the Rainbow agent, in *The Hanabi Challenge*, Bard et al. 2019),
    and searching old games again with each new model instead of playing fresh ones (Reanalyze, in EfficientZero and LightZero). The
    agent marks the application of each to its own problem as its own idea.
  - *The rest of the alike leads* were general pages of the agent's field with nothing specific to add, or already in its references.
  - *The exploration lane was all noise* in the agent's words (steel manufacturing, compiler loops, electromagnetic interference), as the
    measured entry above expects of `wide`, where that lane is nearly always the third band.
  - *The same walk at same mechanism,* the agent's comparison, gave mostly leads it already had and one partial one it did not add.
  - This is one agent's reading of one session; it bears on the questions for the owner above and decides none of them.
- **Reported, not measured:** a second use by an agent in the same project, 2026-12-04, through the `kb` helper of the package at
  `13f2855`, the first with `card`. The owner pasted the agent's report; the list of its calls was read, read only, from the session's own
  record on the owner's machine, and nothing else in the report was checked here.
  - *The calls:* 11 between 13:16 and 13:17 UTC, all of which finished: one `problem-search`, two `card`, four `search`, three `read`
    and one `theme-walk` at same mechanism.
  - *One idea the project had not considered,* from the problem search and the walk: testing each new version of the agent against an
    opponent built only to beat it (local best response, Lisy and Bowling; adversarial policies, Wang and others 2023, with its follow-up,
    Tseng and others 2024). The agent says it checked each against a passage of its book, and marks the application as its own.
  - *The cards* were read for the two books of the problem search, before any passage: one kept, one set aside (the agent's reason, a
    need of 128 GB of memory, is of the kind a card states; the record does not show where it came from). No card was read for a lead of
    the walk: the agent read one passage after it and dropped the rest unread.
  - *The exploration lane was all noise* in the agent's words (solid-geometry modelling, network benchmarks, digital humanities), as in
    the first use.
  - *The weave:* the agent reports 1,043 themes left out of the links of same mechanism, so no lead could come from them.
  - The other three sub-problems returned only what the project already had. One session again; it decides nothing.

## Acceptance criteria

1. For a question, the command returns starting themes and leads, each lead with a route of at most the level's number of steps in which every link is a link of the weave and every theme is of a different book
   from its predecessor; no lead is a starting, `--seen` or `--drop` theme.
2. At `narrow` no route has more than one step and no link of a band below 2; at `medium` no more than two steps; at `wide` no more than three; `--steps` never exceeds the level's. A walk of alike has no
   route of more than one step at any level, and refuses `--steps` above 1. A walk with no `--level` is at `wide`, except a walk of alike, which is at `narrow`; both list
   `level` in `defaults_used`.
3. The same arguments, weave, vectors and **embedding configuration** (the model and the query prefix the config names for the search) give the same leads in the same order, provided the embedding model returns the
   same vector for the same text; the command writes nothing and keeps no state. As the search does, it refuses a file of theme vectors made for another model, dimension or document prefix than the config's, and
   a reply for a question from another model than the one that made the vectors, before any lead is made; so a change of the configuration is a refusal and never a different answer under the same header.
4. **Iteration:** passing a call's leads and the themes of their routes back as `--seen` gives a second call with none of them; `--from` a lead gives leads reached from it, none of them a `--from` or `--seen`
   theme, and no route visits a theme twice; `--drop` a lead removes it and what is reached only through it.
5. Every lead carries the ordinary-search flag and the book flag, computed from the questions; within a lane, leads not in the ordinary set come before those that are.
6. The leads are in two lanes by the threshold, each with its share of the limit, never blended; a lane that is short gives its places to the other and the header says so.
7. A start with no links, or a call in which everything reached is known, says so and says what would widen it.
8. A text of a book or a card holding the words of an untrusted-text marker is withheld whole; a deliberately hostile theme text, title, question or REF does not change the structure of the output, and a REF
   that is not an identifier is refused.
9. **Visibility:** with a visible set that leaves out some themes (a test fixture; the engine has no guests yet), no starting theme, route, lead, count, `reached_by`, flag or ordinary-set rank depends on a theme
   outside it, and a link with a hidden theme at either end is never followed; a deliberate break that computes any of them over all themes is caught.
10. A weave that is missing or not the engine's is refused with the command to run; one whose repair is due or that needs a full build is said to be, with the reasons and the command, by the
    rule of `theme-links status`, and themes waiting below that rule are counted and are no warning; the command needs no numpy.
11. **An agent trial (the roadmap's `extrapolation-trial`, run with this session's agent standing in for the research agent and the owner reading):** for two or three problems the owner chooses, an agent runs the
    walk for several rounds, passing back `--seen` and `--from`, and the owner reads what it did. The written result **reports, for each level and each step distance used, the share of offered leads that an ordinary
    search of the agent's own question would already have returned** (the roadmap's finish line for `extrapolation-trial`), and may add how many leads were new to the agent (not in the ordinary set of any of its
    questions, not seen before) and how many the owner, reading them, would have followed; the walk judges neither.
12. **The kinds** (plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together`): without `--kind` the walk is of same mechanism and gives what it gave
    before, `defaults_used` listing `kind`; `--kind same-problem` and `--kind fit-together` read their own weave, with its rule, warning and hint, and a missing weave of a kind is
    refused with that kind's build command; any other word is refused before anything is sent. A link of each kind is read whole: a step of same problem shows the closeness of the
    methods, or `null` where one of the two themes has no method or no usable vector for it, and a walk of fit together travels only from the theme that needs to the theme that provides to it (against the stored direction of the link), shows `given`, `provider` and `needer` on each step and `given`
    in `weak_link`, puts a route through a given link in the lane its closeness gives, and gives in the header what each starting theme matched on. `why` shows the texts the
    kind's link matched, and `explain` names a kind other than same mechanism. `--kind alike` (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`) reads its own weave,
   takes one step, shows no number of another kind on a step, and its `why` shows the two summaries; with no `--level` it walks at `narrow` (plan `2026-12-03-walk-the-alike-weave-at-narrow-by-default`), and every other kind at `wide`.

## Open questions (for the owner)

- The names, the counts and the bands of the three levels in the table, and whether three steps at the wide level is too far to skim.
- The threshold of the follow-through lane (0.66, from an exploratory cut) and the shares of the two lanes (two thirds and one third).
- Whether the best route is the one with the highest weakest link, or the shortest.
- Whether the ordinary set should be 30 results and the starting themes 5, per question.
- Whether `reached_by` should one day weigh in the order (it is only shown now).
- Whether the judged label of a link (a possible later candidate) should wait until the owner has read the walk's output.

## Governing decisions and references

- Decisions: `docs/decisions/2026-11-13-the-engine-may-use-numpy.md` (the walk runs without numpy, and with it its search is fast).
- Specs: `weave.md` (the links, the slot rule, the floor, the evidence), `theme.md` (themes), `library.md` (where files live), `models.md` (the embedding model of the search).
- Roadmap: `docs/roadmaps/theme-weave.md`, the candidates `theme-walk` and `extrapolation-trial`.
