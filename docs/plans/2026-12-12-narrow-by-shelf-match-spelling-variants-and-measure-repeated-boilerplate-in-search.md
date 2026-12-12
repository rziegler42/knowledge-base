# Narrow a search by shelf, match spelling variants and measure repeated boilerplate

Status: Proposed
Created: 2026-12-12
Candidate: none (follow-ups to the measurements of the keyword search, which the owner asked to have planned together)
Specs: reading

## Goal

A researcher knows how to narrow a word with two senses, a keyword search finds a word in either of its British and American spellings, and it is known whether short blocks that many books repeat spoil search results enough to be ranked lower.

Why, measured on the real index on 2026-12-12: of blocks, 7,891 hold `optimization` and 562 `optimisation`, 6,328 `behavior` and 1,298 `behaviour`, 4,366 `modeling` and 1,413 `modelling`, and a search for one spelling does not look for the other. A shelf guessed before a search lost most wanted results, while the shelf of a wanted result narrows well. Of the short blocks that are not marked as headings, 58 distinct texts stand in ten or more books; in a sample they were list numbers, punctuation, references and site notices. Those in three to nine books (1,168 texts) were mostly real sentences and references of books that share a source.

Joining two spellings with OR is not enough: the index weighs the rarer word more, so British spellings took 7, 8 and 3 of the top ten for `optimization`, `behavior` and `modeling`, though only 6%, 16% and 23% of the matching blocks held no American one. Weighing both as one word gave 0, 2 and 1, in under 0.05 seconds.

Provenance: the search index of 2026-12-12 read only, engine at commit `920162f`, SQLite 3.54.1: word counts from the vocabulary table of the full-text index; short blocks (at most 300 characters) grouped by their text in one case and with runs of white space as one space, counted by book and by host; the top ten in the order of the search with at most two per book. Conclusion: the numbers above.

## Scope

- A sentence in the skill `find-a-passage`: narrow by the shelf of a result of the sense wanted.
- A fixed list of British and American spellings that the keyword search expands each query word with, when it asks the index, and weighs as one word.
- A measurement, with no code, of how often a short block that ten or more books repeat, or that many books of one site repeat, is among the results of real queries.

## Non-goals

- Stemming, plurals or other forms of a word, typing errors, and words that differ and are not two spellings of one (`analog` for `analogue` is in; `prolog` for `prologue` is not, being the name of a language).
- A rule by the ending of a word: it would join `filled` with `filed` and `suffices` with `suffixes`.
- Search by meaning, the search of cards, and `compare`.
- A change to the format of the index or a rebuild of it.
- `meter` and `metre` (a measuring instrument is a meter in both), `programme`, `spectre` (also the name of an attack), `tyre`, `storey`, `draught`, `prise`, `timbre`, `grey` (also a name), and plurals in -yses (also the plurals of -ysis words).
- Ranking repeated blocks lower. Increment C only measures: the count does not separate boilerplate from shared passages below ten books, and what is above it is small.

## Assumptions and constraints

- A form is joined only with the same form of the other spelling (`behaviour` with `behavior`, not with `behaviors`).
- Increment B changes `engine/kb`, which voids the approval of the crawl: it is built in the main checkout only while the stop file exists and no `kb` process runs, and the owner approves the crawl again. A changes only the package and C changes no code.
- A and B change the skill, so the owner approves the package and brings each project that uses it up to it.
- **Builder's choices, for the owner to accept with the approval of the plan:** the search expands the spellings by default, with no option to turn it off; the list is the builder's, written out below; the two spellings are weighed as one word.

## Completion criteria

1. The skill says to narrow by the shelf of a wanted result, and the Result records it tried on `flush` and `peg`.
2. A query in either spelling of a listed word returns the blocks that hold either, on a test index, with the excerpt around the spelling found, taken as a whole word.
3. A word that is not listed searches as before, and no result of a query without a listed word changes.
4. On a test index where one spelling is rare, a block of the common spelling that holds the word more often ranks above one of the rare spelling that holds it once. On the real index the Result records, for each of the ten queries of increment B step 1, before and after the change on the same index: the count of matching blocks, the time of the search (under 10 seconds) and the top ten. In each top ten after it, the number of results that hold only the rarer spelling is at most its share of the matching blocks, rounded up to whole results, plus two.
5. The Result of C records the queries with their limit, how many of their top ten results were repeated blocks of each kind, the two halves of the queries apart, and a recommendation.
6. The spec, the README of the engine and the skill say which spellings the search joins.

## Increments

### Increment A — Say how to narrow a word with two senses

**Outcome:** the skill `find-a-passage` says that when a word has another sense in the library, search again with `--shelf` set to the shelf a wanted result shows; that the shelf `holding` is a catch-all and not one to narrow to; that with no wanted result among those shown, add a second word of the sense first; and that a shelf guessed beforehand may hold none of the wanted results.
**Dependencies:** none.
**Affected areas:** `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. Write the sentence after the paragraph on the filters.
2. Try it, read only, on the words `flush` and `peg` of the measurement, with `--limit 10`, and record what the second search returned.
**Verification:** `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-narrow-by-shelf-match-spelling-variants-and-measure-repeated-boilerplate-in-search#A`.

### Increment B — Search both spellings of a word

**Outcome:** a new module `engine/kb/spelling.py` holds the pairs of spellings below, form by form. A query word that is in a pair (compared in lower case with accents removed, as the index folds them) is asked of the index as `("british" OR "american")`; the groups and the other words are joined by an explicit `AND`, or by `OR` in the search for some words. Two words of a query that are one pair count once, in every expression; `matched` and `missing` name the first of them as typed, in lower case. A word in no pair is asked as before.

The two spellings are weighed as one word. For each listed word of the query, the part of a block's measure that comes from a spelling (the measure the index gives for that spelling alone) is multiplied by `idf(blocks holding either) / idf(blocks holding that spelling)`, with `idf` as the index's own measure defines it; a block holding both takes the better of the two parts, not their sum. The results are ordered, and `rank` says, the measure so corrected. The tiers of the order (words held, heading) and the cap of two per book stay. The correction applies before the window of rows is cut.

The excerpt and the mark of which words a result holds take a listed form as a whole word; a word in no pair keeps the rule of today. The change is at the calls in `search.search` and the functions it alone uses: `words_of`, `quote_words`, `match_expression`, `spells` and `excerpt_of` keep their behavior for the card search, the themes and the vectors.

The pairs, British first (a slash lists forms; each British form pairs with the American form in the same place):

- -ise and -ize, for each of the stems optim, maxim, minim, general, character, organ, real, normal, regular, initial, special, decentral, central, recogn, util, serial, token, parameter, priorit, summar, synthes, emphas, visual, standard, custom, categor, formal, local, stabil, linear, discret, memor, synchron, author, capital, harmon, individual, ideal, modern, rational, symbol, vector: the stem followed by ise/ised/ises/ising/isation/isations/iser/isers, against ize/ized/izes/izing/ization/izations/izer/izers.
- behaviour, behaviours, behavioural, behaviourally; colour, colours, coloured, colouring; favour, favours, favoured, favouring, favourable, favourably, favourite, favourites; neighbour, neighbours, neighbouring, neighbourhood, neighbourhoods; labour, labours; rigour; flavour, flavours; honour, honours, honoured; harbour, harbours, harboured; humour; rumour, rumours; vigour; endeavour, endeavours; armour, armoured; odour, odours; tumour, tumours; vapour, vapours: each against the same form with `or` for `our`.
- centre/centres/centred/centring against center/centers/centered/centering; fibre/fibres against fiber/fibers; litre/litres against liter/liters; theatre/theatres against theater/theaters; calibre against caliber.
- modelled, modelling, modeller, modellers; labelled, labelling; signalled, signalling; travelled, travelling, traveller, travellers; cancelled, cancelling; levelled, levelling; channelled, channelling; tunnelled, tunnelling; fuelled, fuelling: each against the same form with one `l`.
- analyse/analysed/analysing/analyser/analysers, catalyse/catalysed/catalysing, paralyse/paralysed/paralysing, each against the same form with `yz` for `ys`.
- analogue/analogues against analog/analogs; catalogue/catalogues/catalogued/cataloguing against catalog/catalogs/cataloged/cataloging; dialogue/dialogues against dialog/dialogs.
- defence/defences against defense/defenses; offence/offences against offense/offenses; licence/licences against license/licenses; artefact/artefacts against artifact/artifacts; judgement/judgements against judgment/judgments; ageing against aging; sceptic/sceptics/sceptical against skeptic/skeptics/skeptical; aluminium against aluminum; sulphur against sulfur; haemoglobin against hemoglobin; paediatric against pediatric; oestrogen against estrogen; manoeuvre/manoeuvres against maneuver/maneuvers.

**Dependencies:** none.
**Affected areas:** `engine/kb/spelling.py`, `engine/kb/search.py`, `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. Before changing `search.py`, take the baseline on the real index, read only: for the ten queries `optimization`, `behavior`, `modeling`, `color`, `center`, `analyze`, `normalized`, `modelling cognitive`, `behaviour emergent` and `optimisation convex`, record under Result the date of the index and its count of current blocks, the count of blocks matching the query as typed and as expanded, the time of one call of the search, and the books and locators of its top ten (`--limit 10`). The crawl is stopped from here until step 5 is done, so the index does not change.

   A count is the number of rows of the full-text table that match an expression, joined to the blocks and to the current version of each book, with no other filter: `SELECT count(*) FROM blocks_fts JOIN blocks b ON b.id = blocks_fts.rowid JOIN versions v ON v.book_id = b.book_id AND v.version_id = b.version_id WHERE v.is_current = 1 AND blocks_fts MATCH ?`, on the index opened with `mode=ro`; the count of current blocks is the same without the last condition. As typed, the expression is each word of the query in double quotes, joined by `AND`. As expanded, each listed word is instead `("british" OR "american")`; the baseline writes these out by hand from the list below. The share of criterion 4 is, of the blocks matching as expanded, those that hold no word in the more common spelling: the count as expanded less the count with the listed word in the common spelling alone, over the count as expanded.
2. Write the tests first: each spelling finds the other; a capital and an accent; a word not listed, and `prologue`, `filled` and `suffices`, search as before; a listed word with a second word (the expression is accepted); two words of one pair; a partial match, with `matched` and `missing`; the ranking case of criterion 4; a block holding both spellings; the excerpt around the other spelling, and not around a longer word that holds it; a word of the query language (`OR`, `NEAR`) is still only a word; every form of the list is one lower-case word, stands in one pair only and differs from its partner.
3. Add the module and use it in the search.
4. Say it in the spec, the README and the skill.
5. Repeat step 1 with the change, the same queries and limit, and record it beside the baseline.
**Verification:** `python3 -m unittest engine.tests.test_search`; `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-narrow-by-shelf-match-spelling-variants-and-measure-repeated-boilerplate-in-search#B`.

### Increment C — Measure how often repeated blocks are results

**Outcome:** the Result says, for twenty queries, which of the top ten results are repeated short blocks, whether each is boilerplate or a passage, and whether ranking them lower should be planned. No code. A short block is a row of the index of at most 300 characters, the last piece of a long block included, that is not marked as a heading; two are the same text when they are equal in one case with runs of white space as one space. The two kinds do not overlap: in ten or more books; and in fewer than ten books, but in five or more books of one host.
**Dependencies:** B (the queries are run on the search as it then is).
**Affected areas:** this plan's Result, and the todo list.
**Steps:**
1. Record the twenty queries in the Result before running them. Ten are the words of the measurement of two senses (`peg`, `run`, `flush`, `discard`, `agent`, `policy`, `token`, `kernel`, `tree`, `transcription`). Ten are phrases of repeated blocks found by the grouping: `loading`, `we are hiring`, `community and excellence`, `framework for collaborators`, `click to enlarge`, `free or open source components`, `theoretical but also practical`, `bridges this divide`, `Stanford Encyclopedia of Philosophy`, `Journal of Philosophical Logic`.
2. Read only: run each with `--limit 10`, look up each short result's count of books and hosts with a query of the index written for this, and mark it.
   Each repeated result is marked by what it would give a researcher who asked that query. **Boilerplate:** it says nothing about a subject by itself: a site notice, navigation, an advertisement or a button, a list number or punctuation, or a stock sentence that any page could carry. **Passage:** it states something about a subject, defines or quotes it, or cites a work, however many books repeat it. **Unclear:** neither can be said from the block and its two neighbours; it counts as a passage for the recommendation. The Result lists each marked block once, with its first 100 characters, its counts, its mark and one line of why.
3. Recommend ranking them lower only if, among the first ten queries, three or more have a boilerplate block in their top ten; report the two halves apart, since the second half is chosen to meet repeated blocks, and say what a rebuild of the index and the upkeep of the counts would cost.
**Verification:** the counts in the Result, with the date of the index; `wb run code-work check`.
**Evidence:** the one local commit of the Result, with the trailer `Plan: 2026-12-12-narrow-by-shelf-match-spelling-variants-and-measure-repeated-boilerplate-in-search#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B changes the skill after A, so `engine.tests.test_package` runs with B. No whole-suite run: of the engine only the keyword search changes, and its test file is run whole.

## Risks and sensitive actions

- A search returns more blocks for a listed word, so the order of its results changes, and a recall trial run on a query with a listed word is not comparable with an earlier run.
- A listed word costs one more read of the index for each spelling; B measures the time.
- No new input, permission or network access.

## Review record

- Reviewer agent, one round: blocking findings, all applied: whole-word excerpts for listed forms; the spellings weighed as one word, measured first; the list written out; a trial word with no wanted result replaced; the two kinds of repeated block made disjoint and "same text" defined. Applied as well: where the expansion sits, the explicit `AND`, pairs left out, the shelf `holding`, the queries of C and its method.
- Codex through the review engine, three rounds of three: round 1 (`gpt-5.6-terra`), on the draft before the reviewer's changes, three findings on the spelling list, the baseline and the result limit; round 2 (`gpt-5.6-terra`), two findings on the counting query and the rule for marking a block; all five applied. Round 3 (`gpt-6.1-sol`), no findings.

## Deferred work

- Ranking repeated blocks lower, if C recommends it: its own plan.
- The same spellings in the search of cards.

## Result

### Increment A

- Done: the skill `find-a-passage` says to narrow a word with two senses by the shelf of a wanted result, not to narrow to `holding`, and to add a second word when no result shown is of the sense.
- Trial on the real index of 2026-12-12, read only, engine at commit `1d50043`, limit 10: for `flush` the first search returned 10 results, 2 on `holding`, then 4 of cribbage books among others of batteries, DNA and sensors; the second, on the shelf of a cribbage result, returned 4 results, all of cribbage books. For `peg` the first returned 10, 6 of cribbage books; the second, on their shelf, returned 6, all of cribbage books.
- Verification: `engine.tests.test_package` 242 OK; `wb run code-work check` no problems.
- Review: reviewer agent, no blocking findings, four others: the wording on `holding` and the two on this Result applied; naming `default` as well was tried and taken out again, being past the outcome above, and is left for the owner. Codex (`gpt-5.6-terra`), 2 rounds: one finding on that naming, applied; then none.
