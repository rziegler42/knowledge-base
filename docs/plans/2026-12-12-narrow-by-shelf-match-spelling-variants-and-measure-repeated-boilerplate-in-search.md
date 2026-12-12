# Narrow a search by shelf, match spelling variants and measure repeated boilerplate

Status: Completed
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

### Increment B

Baseline, before `search.py` changed: the index of 2026-12-12, 1,002,921 current blocks, engine at commit `ba74709`, read only, the crawl stopped. Counts by the query of step 1; the time is of one call of the search.

| Query | As typed | As expanded | Share of the rarer spelling | Seconds |
|---|---|---|---|---|
| `optimization` | 7,891 | 8,414 | 6% | 0.03 |
| `behavior` | 6,328 | 7,567 | 16% | 0.02 |
| `modeling` | 4,366 | 5,701 | 23% | 0.01 |
| `color` | 1,342 | 1,613 | 17% | 0.01 |
| `center` | 3,032 | 3,425 | 11% | 0.01 |
| `analyze` | 1,711 | 2,116 | 19% | 0.01 |
| `normalized` | 1,347 | 1,469 | 8% | 0.01 |
| `modelling cognitive` | 34 | 125 | 26% | under 0.01 |
| `behaviour emergent` | 10 | 86 | 12% | under 0.01 |
| `optimisation convex` | 16 | 910 | 1% | under 0.01 |

Top ten of each, as book and place (the headings of the locators, text of the books, are left out):

- `optimization`: 01M82YW0KQTMDXTW9K2MPKF62Q paragraph 4; 01M7TH20K9WY1EXBE472R91S2A page 9 block 26; 01M7W2CQQ9GH8CK8MCG9DG2Q0X paragraph 4; 01M7TPRF9F6RWRC1G7F9KRC3R5 page 8 block 56; 01M72RZAJ0KPX6DW0B2XJE9176 paragraph 3; 01M7VREAEHPFAET5J7VM6X122R paragraph 16; 01M7YCZHPVCH61VMPCETQPTWNJ paragraph 1; 01M8TN185SRA6GZ572ADW027SC paragraph 34; 01M8TV9AE0M9S69V1WQJXQGBCX paragraph 15; 01M7SY6136R78ZCMM3HRN6D41E page 1 block 9
- `behavior`: 01M7TPRFBN00NNY64YKPXHX04Z page 17 block 1; 01M82QTWP35JZVC6EVYRSKN94F paragraph 20; 01M7TPRFBN00NNY64YKPXHX04Z page 10 block 2; 01M7TPRF886QZKJJ5HRZJKV0W3 page 11 block 11; 01M7WBHKANAJE805A8KVNBF8H3 paragraph 60; 01M7SY4P9NZMDFQJZ5ACXARA5J page 3 block 4; 01M8V6D1AMNAP9SB07XHBQJHR6 paragraph 1; 01M9F7S7A90KS6073YEMX654D4 page 6 block 37; 01M7SY4P9NZMDFQJZ5ACXARA5J page 4 block 38; 01M94BA7B38WPPV8QRYA2PGM26 page 22 block 14
- `modeling`: 01M7TH1Z8SVFYTAC2ASDVGZKKP page 2252 block 1; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 29637; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 9426; 01M7TH1Z8SVFYTAC2ASDVGZKKP page 1189 block 8; 01M6Y386EV0QQG1AK3FM5MRWA7 paragraph 3; 01M8MMMXHCWCQFF094NBR5KEZX paragraph 95; 01M8C5E72S2NHRYPYB3T0DBH5A paragraph 14; 01M8CQPJJ32EEMGX3N18DMMB2T paragraph 3; 01M84SVPK1JVSSJRS6BP3Y030V paragraph 762; 01M8BAXNQE15DV9W734KK7QMAP paragraph 1
- `color`: 01M7T6CY17NNN4Y0RKZBKP3CZ3 paragraph 10; 01M7TH1Z30K1V3XYNR37BN37S1 page 2386 block 4; 01M7TH222HMANTJX95JPK29321 page 143 block 13; 01M7TH1Z8SVFYTAC2ASDVGZKKP page 2018 block 13; 01M7TH222HMANTJX95JPK29321 offset 552117; 01M7TH1Z30K1V3XYNR37BN37S1 page 2417 block 8; 01M84X3NTQRVGYF6KY0M3QJGG6 paragraph 2; 01M6SST374G52470J579QK6WRQ page 39 block 9; 01M6Y39E7Z7GF7375YB2R1AY17 paragraph 11; 01M6Y39E7Z7GF7375YB2R1AY17 paragraph 19
- `center`: 01M9FSCMP5GBTA7XFWX8V5VR7T page 5 block 3; 01M7TH222HMANTJX95JPK29321 page 122 block 6; 01M7TH222HMANTJX95JPK29321 page 121 block 16; 01M7WMCNJ7AR454D4N4KMW9MPM paragraph 2; 01M83TZN6XENSCQSWTF3E71HDE paragraph 9; 01M9FSZG1MY2YAQ1SYEZJSJYJP page 5 block 10; 01M89YCMM5RKVK9E16JH0GC1Q7 paragraph 55; 01M92H8HB81A753GJEE5SMCZDJ page 1 block 4; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 42808; 01M8TDD37D3QKWY1QA0VNA1M30 paragraph 2
- `analyze`: 01M8HGYDKH0PEMRAF3XRTWNJH7 paragraph 2; 01M8HGYDKH0PEMRAF3XRTWNJH7 paragraph 10; 01M8V6D1AMNAP9SB07XHBQJHR6 paragraph 10; 01M8VD6ED4BP08RHDB28CFZ4X9 offset 1548; 01M8TDD3R16M0T3DGHEYJX3G9A paragraph 9; 01M8V6D1AMNAP9SB07XHBQJHR6 paragraph 3; 01M8VD6ED4BP08RHDB28CFZ4X9 offset 1343; 01M7QZ30ZHJ8VB8F9K91CS0B2G paragraph 7; 01M7VV1VG1E6Z71WSKENP6ZM61 paragraph 19; 01M844582BGDRF4HDXV25SF25B paragraph 6
- `normalized`: 01M7TH1YVP1XSQHG6A147B22AC page 283 block 48; 01M6SST374G52470J579QK6WRQ page 27 block 2; 01M6SST374G52470J579QK6WRQ page 15 block 3; 01M7T2C4FZ1PP9ZJ4CM4TENABD paragraph 10; 01M7TH20B0F9N64XPEQN7WH76M page 101 block 12; 01M7TH1YVP1XSQHG6A147B22AC page 258 block 14; 01M84D14XKW7ACQK2BSW8NYRM6 paragraph 9; 01M9E0E82EB0QGJE6YSQ03EDE3 page 34 block 34; 01M7TH2158RRRKPZPF3CBVGGDX page 464 block 5; 01M9F9T03BVZDDPTF7QEF6GDWW page 5 block 112
- `modelling cognitive`: 01M875FVTR30V2EQE012S01H5G paragraph 19; 01M875FVTR30V2EQE012S01H5G paragraph 20; 01M7TH207KVWYCBHG8YF2G71XZ page 10 block 10; 01M7TPRF30WQZM0NTEK152EPEZ page 142 block 7; 01M7TCTJ0M0G99S5XMC6VH46XS paragraph 4; 01M7TH207KVWYCBHG8YF2G71XZ page 213 block 3; 01M95Q6WWBAC0NEWRJ2TQSMF4C offset 22490; 01M86CJZP5SN0993BFATAK63XR paragraph 4; 01M85ZNMTW8X7Y58N4W0VTSWZ4 offset 0; 01M85GACMY8N6AXRCDENRF5DJ0 offset 10487
- `behaviour emergent` (nine results): 01M73EYJKPX2M65V6X8BKB59JH paragraph 18; 01M73EYWM6MV433MAS0QH1N26V paragraph 3; 01M9F6BT40KR1667WZBP844FW4 paragraph 3; 01M73EYWM6MV433MAS0QH1N26V paragraph 1; 01M7TPRP4HPSK4YBCKR0P6WV8J page 2 block 6; 01M7TPRF5EZY6GY4XWKRCAWVTJ page 29 block 2; 01M91WS4XJHVHWYGSP9AHKSM6Y offset 40103; 01M7TPRFZGR74XKGNHQZBJ8VRY offset 8148; 01M83ABWYN8CF1N0TH10YQ5HJX paragraph 40
- `optimisation convex`: 01M7TPRF26E7E8JAZS0V6B9EQ2 page 138 block 26; 01M9ABNTJ2RVWPGF6VVCA2766Y page 28 block 4; 01M7TH221G1TXR01AHHRR0JJPD page 225 block 3; 01M9ABNTJ2RVWPGF6VVCA2766Y page 26 block 11; 01M7TH221G1TXR01AHHRR0JJPD page 310 block 6; 01M8AF4ZS922X0TAVSDADTW2SX offset 192577; 01M8HH0AVDVHQ91C6XYY25QSB8 page 36 block 3; 01M94QH1EVN26ZM5E5V959VVCF page 4 block 10; 01M7TPRGCJK735CNWPBTZ7PYEW page 22 block 1; 01M8G17GC07T6A02TCRXEDKQRA offset 5403

After the change, the same index and queries, limit 10. "Rarer only" counts the results whose excerpt holds the rarer spelling and not the common one; the limit is that of criterion 4; "kept" is how many of the baseline's results are still in the top ten.

| Query | Matching | Rarer only | Limit | Kept | Seconds |
|---|---|---|---|---|---|
| `optimization` | 8,414 | 0 of 10 | 3 | 10 | 0.12 |
| `behavior` | 7,567 | 2 of 10 | 4 | 8 | 0.04 |
| `modeling` | 5,701 | 1 of 10 | 5 | 9 | 0.03 |
| `color` | 1,613 | 1 of 10 | 4 | 9 | 0.02 |
| `center` | 3,425 | 1 of 10 | 4 | 9 | 0.03 |
| `analyze` | 2,116 | 0 of 10 | 4 | 10 | 0.02 |
| `normalized` | 1,469 | 0 of 10 | 3 | 10 | 0.02 |
| `modelling cognitive` | 125 | 4 of 10 | 5 | 4 | 0.02 |
| `behaviour emergent` | 86 | 1 of 10 | 4 | 1 | 0.02 |
| `optimisation convex` | 910 | 0 of 10 | 3 | 0 | 0.03 |

Criterion 4 holds for all ten. A rare spelling typed with a second word now mostly shows the common one: `optimisation convex` had 16 matching blocks as typed and 910 as expanded. The slowest of further queries with several common listed words took 0.74 seconds.

- `optimization`: 01M82YW0KQTMDXTW9K2MPKF62Q paragraph 4; 01M7TH20K9WY1EXBE472R91S2A page 9 block 26; 01M7W2CQQ9GH8CK8MCG9DG2Q0X paragraph 4; 01M7TPRF9F6RWRC1G7F9KRC3R5 page 8 block 56; 01M72RZAJ0KPX6DW0B2XJE9176 paragraph 3; 01M7VREAEHPFAET5J7VM6X122R paragraph 16; 01M7YCZHPVCH61VMPCETQPTWNJ paragraph 1; 01M8TN185SRA6GZ572ADW027SC paragraph 34; 01M8TV9AE0M9S69V1WQJXQGBCX paragraph 15; 01M7SY6136R78ZCMM3HRN6D41E page 1 block 9
- `behavior`: 01M7TPRGVB5R4SJCGB5D5Y6Q7D page 36 block 9; 01M7TPRFBN00NNY64YKPXHX04Z page 17 block 1; 01M82QTWP35JZVC6EVYRSKN94F paragraph 20; 01M7TPRFBN00NNY64YKPXHX04Z page 10 block 2; 01M8TG3CZE0RK2Y0JV2XP69P1S paragraph 145; 01M7TPRF886QZKJJ5HRZJKV0W3 page 11 block 11; 01M7WBHKANAJE805A8KVNBF8H3 paragraph 60; 01M7SY4P9NZMDFQJZ5ACXARA5J page 3 block 4; 01M8V6D1AMNAP9SB07XHBQJHR6 paragraph 1; 01M9F7S7A90KS6073YEMX654D4 page 6 block 37
- `modeling`: 01M7TH1Z8SVFYTAC2ASDVGZKKP page 2252 block 1; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 29637; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 9426; 01M7TH1Z8SVFYTAC2ASDVGZKKP page 1189 block 8; 01M6Y386EV0QQG1AK3FM5MRWA7 paragraph 3; 01M8MMMXHCWCQFF094NBR5KEZX paragraph 95; 01M8M9GRXMJMP2BD68DG6484GF paragraph 40; 01M8C5E72S2NHRYPYB3T0DBH5A paragraph 14; 01M8CQPJJ32EEMGX3N18DMMB2T paragraph 3; 01M84SVPK1JVSSJRS6BP3Y030V paragraph 762
- `color`: 01M7T6CY17NNN4Y0RKZBKP3CZ3 paragraph 10; 01M7TH1Z30K1V3XYNR37BN37S1 page 2386 block 4; 01M7TH222HMANTJX95JPK29321 page 143 block 13; 01M7TH1Z8SVFYTAC2ASDVGZKKP page 2018 block 13; 01M7TH222HMANTJX95JPK29321 offset 552117; 01M7TH1Z30K1V3XYNR37BN37S1 page 2417 block 8; 01M8CVMPBBC4BKDD9SEMXTVBSE offset 4796; 01M84X3NTQRVGYF6KY0M3QJGG6 paragraph 2; 01M6SST374G52470J579QK6WRQ page 39 block 9; 01M6Y39E7Z7GF7375YB2R1AY17 paragraph 11
- `center`: 01M9FSCMP5GBTA7XFWX8V5VR7T page 5 block 3; 01M84A2X1B3HHJ9671X3T05FX9 paragraph 277; 01M7TH222HMANTJX95JPK29321 page 122 block 6; 01M7TH222HMANTJX95JPK29321 page 121 block 16; 01M7WMCNJ7AR454D4N4KMW9MPM paragraph 2; 01M83TZN6XENSCQSWTF3E71HDE paragraph 9; 01M9FSZG1MY2YAQ1SYEZJSJYJP page 5 block 10; 01M89YCMM5RKVK9E16JH0GC1Q7 paragraph 55; 01M92H8HB81A753GJEE5SMCZDJ page 1 block 4; 01M8JZZX01EKZ5WC9CGC9Q6WQS offset 42808
- `analyze`, `normalized`: the same ten as the baseline.
- `modelling cognitive`: 01M875FVTR30V2EQE012S01H5G paragraph 19; 01M875FVTR30V2EQE012S01H5G paragraph 20; 01M83ABWYN8CF1N0TH10YQ5HJX paragraph 7; 01M7TH207KVWYCBHG8YF2G71XZ page 10 block 10; 01M7WKRX8RNWR5JWS4R89HZ6FB paragraph 37; 01M8BMGFZAZG8NSV9PZZG8S5D8 paragraph 1; 01M86YEW9A0WG2GFWGG3XGQ5ZG paragraph 5; 01M8AF2S1JTGWX3VWK8DKAEPS6 page 1 block 7; 01M8BMGFZAZG8NSV9PZZG8S5D8 paragraph 1; 01M7TPRF30WQZM0NTEK152EPEZ page 142 block 7
- `behaviour emergent`: 01M73EYWM6MV433MAS0QH1N26V paragraph 3; 01M73EYJKPX2M65V6X8BKB59JH paragraph 18; 01M73EYWM6MV433MAS0QH1N26V paragraph 5; 01M73EVMDJ2987AQCX853PH2D3 paragraph 1; 01M73ETJC5VK2CS2YTNYFKFDZN paragraph 2; 01M83ABWYN8CF1N0TH10YQ5HJX paragraph 6; 01M7TPRGN3DK0RJECHHB08YEFE page 15 block 10; 01M8T7S4PFF91NVF13155CGZMK paragraph 1; 01M7SGCPE03CC04BA74CNR515G paragraph 4; 01M8JWZ64V78N6P5GHRTX14D9X paragraph 1
- `optimisation convex`: 01M8VDMMMH1KHDA8Z6HFKPDXF5 paragraph 2; 01M73EXQQMTN8Q5MVRX5AD58G6 paragraph 1; 01M73EXQQMTN8Q5MVRX5AD58G6 paragraph 1; 01M8A1HH384XTJVDTAHMV5RXM4 paragraph 37; 01M7PTWAKBR9WMV7JVK0CS93X1 paragraph 17; 01M875F7B9NJJK733EM3B4MG36 paragraph 1; 01M7TATHJM69Y0H6GQRH9T1J40 offset 1248; 01M97QZ614Q0NFEEQ67ZF57SYC paragraph 2; 01M8DB7GESECR1ME3PPWDDYRAG paragraph 26; 01M9J101XX9MTRZZRE5N6SCH4P paragraph 5

Done: `engine/kb/spelling.py` holds the list; `search` asks each listed word in either spelling, weighs them as one and cuts the excerpt around a listed form as a whole word; the card search is unchanged.
Verification: `engine.tests.test_search` 261 OK; `engine.tests.test_package` 242 OK; `wb run code-work check` no problems. The run on the real index above came before the last fix, which changes only where an excerpt is cut.
Codex (`gpt-5.6-terra`), 2 rounds: one finding, that an accented spelling was found but not shown in the excerpt, applied with a test; then none.
Review: reviewer agent, two blocking findings (this record of the run after the change; the skill said more than the list does), both applied, as were the module docstring and the weight on a damaged index. Left as it is: the reads of one search are not one transaction, so a re-index in the middle of a search can misorder a block once.

### Increment C

The twenty queries, set before they were run (the two halves of step 1): `peg`, `run`, `flush`, `discard`, `agent`, `policy`, `token`, `kernel`, `tree`, `transcription`; and `loading`, `we are hiring`, `community and excellence`, `framework for collaborators`, `click to enlarge`, `free or open source components`, `theoretical but also practical`, `bridges this divide`, `Stanford Encyclopedia of Philosophy`, `Journal of Philosophical Logic`.

Run on the index of 2026-12-12, read only, engine at commit `8c234e1`, limit 10. A result counts when it is not marked as a heading, is at most 300 characters and is of one of the two kinds.

- The first ten: 100 results, **none** a repeated block.
- The second ten: 25 repeated results of 3 distinct blocks, in `loading` (all 10), `community and excellence` (all 10) and `Journal of Philosophical Logic` (results 6 to 10). The other seven had none.

| Block, its start | Books | Of one host | Mark | Why |
|---|---|---|---|---|
| `Loading...` | 79 | 71 | boilerplate | a notice of a page, on no subject |
| `Both individuals and organizations that work with arXivLabs have embraced and accepted our values of` | 75 | 75 | boilerplate | a notice of one site, on no subject of the books |
| `Röper, P., 1980, “Intervals and Tenses”, Journal of Philosophical Logic, 9: 451–469.` | 9 | 8 | passage | it cites a work |

By kind: of the first ten, 0 results of either kind. Of the second ten, 20 results in ten or more books, all boilerplate (`Loading...` for `loading`, the arXivLabs sentence for `community and excellence`), and 5 of fewer than ten books and five or more of one host, all passages (the Röper citation).

A boilerplate notice did fill a whole page twice. `loading` matches 808 blocks of 652 different texts, and all ten results were the same `Loading...`; `community and excellence` matches 76 blocks of 2 texts. The limit of two results a book does not stop one text that many books hold.

**Recommendation: do not rank repeated blocks lower.** The threshold was a boilerplate block in the top ten of three or more of the first ten queries; there was none. A rank by repeats would need a count stored in the index: a new format and a rebuild (scratch builds of the library took 66 to 73 seconds on 2026-12-11), the crawl stopped and approved again, and searches refused until the owner has built it. The counts would have to be kept as books are added. Counting them all afresh read 152,833 short blocks of 135,383 texts in 0.8 seconds, twice, on the 3,072 current books (the file likely in the system's cache; a first read after a restart was not timed), so recounting after each indexing run would cost about a second now and grow with the library; the code and the table to hold the counts are not estimated. By count alone it would also lower citations that many books share. A cheaper answer to the full page, showing one text once across books when the search is run, needs no rebuild and was not measured; it is left as deferred work, on the owner's list of things to do.
Review: reviewer agent, two blocking findings (the reason given for the two boilerplate blocks; the counts by kind), both applied, as were the cost and the provenance; the counts leave headings out, which changed no figure. Codex (`gpt-5.6-terra`): two findings, the cost of keeping the counts and the missing todo item, applied; a second round found nothing.

Provenance: the index of 2026-12-12 with 1,002,921 current blocks, read only; engine at commit `8c234e1`; SQLite 3.54.1. The current blocks of at most 300 characters that are not headings, grouped by their text in one case with runs of white space as one space, counted by book and by host; each result then matched to its block.
Verification: the counts above; `wb run code-work check` no problems.
