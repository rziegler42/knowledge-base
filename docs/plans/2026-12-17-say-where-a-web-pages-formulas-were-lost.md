# Say where a web page's formulas were lost

Status: Completed
Created: 2026-12-17
Candidate: researcher-experience#mark-garbled-equations
Specs: library.md, knowledge-base.md

## Goal

An agent that reads a passage of a web page whose formulas did not survive conversion sees that, at the place where each one stood, and
so does not take the prose around it for the whole argument.

On 2026-12-16 the game bot's agent read a chapter on Lanchester's equations and implemented "target the most powerful troop component
first" as highest damage per second. The sentence summarised a formula in the sentence before it, which ranks a type by two kill rates.
In the text it read, that formula was `rα1r1α<rα2b2α<…rαnbnα`, and the displayed equations above it were not there at all: "The equations
for Blue mixed (i types of forces) vs. Red homogenous are" was followed directly by "where the terms r, and, b are". Nothing said so.

The saved page holds those formulas as MathML. What a conversion makes of one depends on the markup and on the converter: it can be
dropped whole (a displayed formula usually, and an inline `<math>` with no TeX beside it), written out as its characters in a row without
subscripts or fractions (the incident's prefixed `mml:math`), or come through as readable TeX (an inline `<math>` with an `alttext` or a
TeX annotation). So the page says where the formulas were, and what was lost is read off the text that stands there now.

When the plan is done, `read` and `read-start` show `[formula missing]` where a formula is not in the text and `[formula flattened]` after
one that is there without its layout, and a search result whose passage holds either says so.

## Scope

- Finding the formulas in the stored source of a web page, placing each in the text of the conversion that is being read, and saying
  whether it is missing, flattened or kept.
- Marks in the text that `read` and `read-start` return, and a field in their replies.
- A field on the results of the `search` command.
- One paragraph in the skill `find-a-passage`, and the package version.

## Non-goals

- PDF files. See Deferred work.
- Recovering or rendering a formula.
- A new converter or a change to one, and any reconversion, re-indexing or new cards.
- Formulas that are pictures with no markup.
- Ranking or filtering books by their formulas.

## Assumptions and constraints

- **The mark is added when the text is shown and is not stored.** The stored conversion, its locators, the search index, the cards and the
  themes do not change, so every book already held is covered at once and nothing has to be made again. The alternative, putting the mark
  into the conversion, would mean a new converter version for the owner to approve and a reconversion of the library.
- **The mark is in the text, and not only a field beside it.** The agent in the incident read the prose. A field on the reply is easy to
  pass over; a mark between "are" and "where the terms" is not.
- **What is marked is decided from the text being read.** A formula is placed by the words before and after it in the page. What stands
  between those words in the conversion decides: nothing is missing, whatever the formula was, a lone `α` included; the formula's own
  characters in a row are flattened, if its markup has a subscript, superscript, fraction, root, or an over or under part, and are kept
  whole otherwise; its TeX is kept. Anything else is not placed.
- **A formula is placed only when the words around it occur once** in the conversion. One that cannot be placed gets no mark and is
  counted in the reply as not placed: a mark at the wrong sentence is worse than none. Formulas are placed against the conversion that is
  read, which for a locator of an earlier conversion is not the one in use.
- **A stored page is hostile input read in a new place.** Today its markup is parsed only inside the conversion sandbox. The formulas are
  found by the standard library's `html.parser`, which is Python and fetches and runs nothing, in a child process of its own that is given
  the page and the text on standard input, opens no file, and is killed at a fixed time limit. Its input and its answer have size bounds,
  and the engine checks the answer (offsets in range and in order, kinds from the fixed set) before using it. A page over a bound, a child
  that is killed or fails, and an answer that fails the check all give the text as today and a reply field saying the formulas were not
  checked. A failure here never fails a read or a search.
- **The limits.** A stored page of at most 8 MiB and a conversion text of at most 4 MiB; at most 2,000 formulas and 200 nested open elements
  in a page; an answer from the child of at most 512 KiB; 2 seconds for the child of one read; 100 marks in the text of one read. Past any
  of the first five, or at the time limit, the page is not checked. Past the hundredth mark the counts stay whole and no more marks are
  put in the text. The numbers are constants of `formulas.py`, each with a test at its edge, and Increment A may raise or lower one on
  what the sample shows, recording the change and why.
- **The reply of `read` and `read-start`** gains one field, `formulas`, present only for a conversion of a web page. It is
  `{"checked": true, "missing": n, "flattened": n, "not_placed": n}` or `{"checked": false}`. `missing` and `flattened` count the formulas
  placed inside the window returned, whether or not their mark fitted under the cap; `not_placed` counts those of the whole conversion.
  Only `text` differs otherwise, by the marks.
- **A result of the `search` command** gains one field, `formulas`, present only on a result from a conversion of a web page. It is
  `"lost"` when a missing or flattened formula is placed in or at either edge of the result's block, `"none"` when the page was checked
  and no such formula is, and `"not checked"` otherwise. `"none"` is not a promise: a formula that could not be placed may belong there.
  No field is removed or changed in either reply.
- **That a page was not checked is a reply field and never goes into the text.**
- **A page can write the words of a mark itself.** The marks are a help to a reader of untrusted text and are not something the engine
  vouches for.
- Offsets, `next` and locators keep referring to the stored text. A read's `chars` bound counts stored characters; marks come on top.
- **The security review is the owner's to ask for.** It was recommended when this plan was put to the owner. The question is put again,
  with the built code to point at, after C and before anything is copied to the main tree, and the answer is recorded under Result. It
  gates the copy and nothing else: the agent implementing A to C runs their tests, the read-only sample run and the timings in the
  worktree as the increments say. The copy is what first puts the new code in the path of other agents' reads and searches.
- **Search stays a search of the index.** `search.search` is not changed and still works with the bulk root away, and the two trial
  commands that call it get nothing new. The `search` command adds the field after the results are made: `lost`, `none` or `not checked`,
  the last when the bulk root is away, the time allowed for the step (one second for all results together) has run out, or a page could
  not be checked. A result never loses or changes anything else.
- `read`, `read-start` and `search` replies pass through the package's helper as they are, so the marks reach both projects without an
  upgrade. Only the skill's paragraph waits for one.
- Engine edits stop the crawl until the owner allows it again. A to C are built in a worktree and copied to the main tree together.
- How common this is. On 2026-12-17 at `0d021e5`, with Python 3.15, a throwaway script drew 500 active books at random (seed 7) and
  searched the stored page of each web page among them for `<math`, `<mml:math`, `katex`, `math/tex` or `mwe-math`: 43 of 271 converted by
  `trafilatura` 2.3.1-kb1 and 1 of 49 converted by `kb-html-std` 0.0.2 matched. The same search over 250 `kb-html-std` books, without
  the middle three patterns, matched 5. It counts markup and says nothing of how many of those pages lost anything.

## Completion criteria

1. A read of the passage of the incident shows `[formula missing]` between "Red homogenous are" and "where the terms r, and, b are", and
   `[formula flattened]` after `rαnbnα`, with no change to the book's stored files.
2. The `search` command, returning that passage, says that formulas in it were lost.
3. On 30 books, at least 80% of the formulas are placed, and of 100 marks read against their pages at least 98 stand at the right place,
   are of the right kind and are on a formula that did lose something. The books are drawn from the active books whose conversion in use
   is by `trafilatura` or `kb-html-std` and whose stored page matches `<math` or `<` a prefix `:math`: their ids sorted, then sampled
   without replacement by Python's `random.Random(20261217).sample`. The marks are drawn the same way, with the same seed, from all marks
   made on those books, listed by book id and offset. With fewer than 100 marks, all are read and at most 2 in 100 may be wrong; with
   fewer than 30 marks, the measurement is not enough and the increment stops for the owner. The number of eligible books and the ids
   drawn are recorded.
4. A read of a book with no formula markup returns the text it returns today, byte for byte.
5. On those 30 books, the slowest tenth of reads takes no more than one second longer than without the marks, and a search of 10 results
   no more than one and a half seconds longer.

## Increments

### Increment A — Find the formulas and say what became of each

**Outcome:** given a stored page and a conversion's text, the engine says where a formula is missing or flattened, and it is known how
well that works on the owner's books. Nothing shows it yet.
**Dependencies:** none.
**Affected areas:** `engine/kb/formulas.py` and the child's script (new), `engine/tests/test_formulas.py` (new), `docs/specs/library.md`.
**Steps:**
1. Tests first, on small pages written for them and converted by both real extractors: displayed and inline; prefixed MathML, plain
   MathML, MathML with `alttext` and with a TeX annotation; a lone symbol kept and a lone symbol dropped; neighbours that occur twice; a
   page over each bound; markup that is not well formed; a child that hangs, dies or answers with bad offsets.
2. Build the placing and the child as the constraints say.
3. Run it, read only, on the sample of completion criterion 3 and on the chapter of the incident. Read the 100 marks against their pages.
   Record the counts, the misses by cause and the time, with their provenance.
4. Write in `library.md` how a formula is found, placed and classed, the limits, and the measurement.
5. If completion criterion 3 is not met, stop and report. B is not started.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_formulas`, and the run of step 3 as recorded.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-say-where-a-web-pages-formulas-were-lost#A`.

### Increment B — Show the marks in a read

**Outcome:** `read` and `read-start` return the text with its marks and say how many formulas were marked, how many could not be placed,
or that the page was not checked.
**Dependencies:** A, with criterion 3 met.
**Affected areas:** `engine/kb/read.py`, `engine/tests/test_read.py`, `engine/README.md`, `docs/specs/library.md`.
**Steps:**
1. Put the marks into the window after it is cut, so that offsets and `next` stay those of the stored text.
2. Test a mark at each edge of a window, reading on through `next`, a locator of an earlier conversion (marks placed in that
   conversion's text), a page that could not be checked, and criterion 4.
3. Read the passage of the incident and time the reads of criterion 5.
4. Write the marks and the `formulas` field of a read, as the constraints define them, in `library.md` and `engine/README.md`.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_formulas engine.tests.test_read`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-say-where-a-web-pages-formulas-were-lost#B`.

### Increment C — Say so in a search result

**Outcome:** each result of the `search` command for a web page says whether formulas in its block were lost, were not, or were not checked.
**Dependencies:** B.
**Affected areas:** `engine/kb/__main__.py`, `engine/kb/formulas.py`, their tests, `engine/README.md`, `docs/specs/library.md`.
**Steps:**
1. After `search.search` has returned, check the blocks of the returned results within the one second of the constraints.
2. Test a result with a lost formula, one with none, the bulk root away, the time run out, and that everything else in the reply is as
   before.
3. Time the search of criterion 5.
4. Write the `formulas` field of a search result, as the constraints define it, in `library.md` and `engine/README.md`.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_formulas engine.tests.test_search engine.tests.test_search_once`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-say-where-a-web-pages-formulas-were-lost#C`.

### Increment D — Tell agents what a mark asks of them

**Outcome:** an agent in an upgraded project is told what the marks mean and what to do before relying on such a passage.
**Dependencies:** C.
**Affected areas:** `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `package/kb/module.json`, `engine/tests/test_package.py`,
`docs/specs/knowledge-base.md`.
**Steps:**
1. Add to the skill: a marked passage may be summarising something not shown; read what the symbols are defined as, check the source at
   the cited address before building on a rule or a number from it, and say in the report that the formula was not seen. State that no
   mark is not proof that nothing was lost, and that PDF files are not checked.
2. Say in `knowledge-base.md`, where it describes what an agent in a project is given, that reads and searches mark lost formulas of web
   pages and that the skill says what to do about them.
3. Raise the package version to 0.1.4.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package`, with `KB_WORKBENCH_CHECKOUT` set.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-say-where-a-web-pages-formulas-were-lost#D`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. After the copy to the main tree, one session
in the game bot, asked about target priority in mixed forces and not told about formulas, reaches the chapter of the incident through the
helper: what it was shown, and whether its answer says that a formula was not available, is recorded as observed.

## Risks and sensitive actions

- A mark at the wrong place or of the wrong kind could make an agent distrust a sound sentence or trust an unsound one. Criterion 3
  measures this before anything is shown.
- Untrusted HTML is parsed outside the conversion sandbox, in a bounded child process. A security review of Increments A to C is worth
  asking for.
- `read` and `search` are what every agent uses. A failure in the new code must leave them as they are today; the tests hold that.
- The crawl stops until the owner approves it again, once, after A to C. The package release and each project's upgrade are the owner's.

## Review record

Before approval, on 2026-12-17, at the owner's request.

`reviewer` agent, one exchange, two blocking findings, both applied. What a conversion makes of a formula depends on the markup and the
converter (checked by running `trafilatura` on small pages), so missing, flattened or kept is decided from the text being read and the
sample checks the kind of each mark. And search is specified to work with the bulk root away, so `search.search` is unchanged and the
command adds a three-valued field within a time of its own. Its other findings were applied too: placing against the conversion read, a
bounded child process for the parser, "not checked" as a field, the README in Increment C, and the provenance of the sample. None
rejected.

Review engine, three rounds of the bound of three, converged in round 3 with no meaningful findings (`gpt-5.6-terra` in rounds 1 and 2,
`gpt-6.1-sol` in round 3). Applied: named limits, a reproducible sample, the exact reply fields with their spec edits, and the security
review question placed before the copy to the main tree and gating only that. None rejected.

## Deferred work

- Formulas lost from PDF files. There is no markup to check: the text extractor keeps most symbols and loses their layout, so this needs
  a rule that guesses, perhaps from the fonts of the file, and it should be measured on labelled passages before it is planned.
- Showing the formula itself, translated from the MathML into readable text. The roadmap candidate leaves recovery out; for web pages it
  may turn out to be cheap.
- Formulas that are pictures with no markup.

## Result

### Increment A

Built as planned: `formulas.py`, its child and their tests. Verification: `engine/.venv/bin/python -m unittest engine.tests.test_formulas`,
38 tests, OK, and the read-only run on the owner's library recorded in `library.md`. Criterion 3 is met: 81.9% placed, 100 of 100 marks right.
344 books were eligible and these 30 were drawn:

`01M6Y2TA636W8ZTASZ0BM5JFD6` `01M6Y38D17H953T4CJEC5R282S` `01M72RZ06V3JF52J3ZAZA428N2` `01M72S0FSJS7KNK5CFWM45XQK9` `01M72S1MXQXAB106HVMB18R9GR`
`01M73ERZYCMVQ86408QQB33HP7` `01M73ETSB7WCHPK7QF4KN9JKWD` `01M7PEFEDNJTF9CRE2RFMGK55G` `01M7PQNMJPNWACC420QK5N8XSP` `01M7PTW25BAAGZQTHP8FJVQN1S`
`01M7QC0R854HPPXKR4YRX3E5N8` `01M7QD27J6SE3EG2WG8XAE4860` `01M7T5Z8JEE83MB850YCKH418A` `01M7VZFNTQWM6NMQJK1H7Y2M26` `01M7W6AF2DTYANPWY7ZHXCQGX4`
`01M83QH1ECEZ0CZB51BBWR2R5A` `01M83V0B9QBPH0FVWT8NC9C3JW` `01M84A05H9V98VBCN1FW27JMAC` `01M84X3NTQRVGYF6KY0M3QJGG6` `01M853PKTMN9SWDWDW5NY4W181`
`01M868A6SZ840VGMMVY3GXQFBR` `01M86A4XGV4CCR88B63STRGKYV` `01M86B7X76C91QQ7ZMA3G1YC7X` `01M8ASAHYJ8N1X0GXG5R9BJYES` `01M8T762Y4Z8CVMDGBV543YA3T`
`01M8T8BZ7FRBTVS5S1ZBBS1HJW` `01M8T9YYXSC12XZDCZ66YGPCA7` `01M8V8FTSFVC85ZZP14J6RVE4H` `01M95NTD178TXN2EGC50TK5001` `01M9ARMV8JEV3B7T6WQKPN8BJW`

Review: `reviewer` agent, one exchange. Applied: an answer whose kind was not text raised instead of reading as not checked (test added); a
hidden copy of a formula that stands as visible text could get a false mark, and a page whose head never ended read as having no formulas
(both fixed with tests); the measurement was run again on the fixed code and all 100 marks read; the ids, the misses by cause and two placing
rules were recorded; the child's two limits are named in one place.

### Increment B

Built as planned. Verification: `engine/.venv/bin/python -m unittest engine.tests.test_formulas engine.tests.test_read`, OK. On the owner's
library, read only, the passage of the incident shows both marks as criterion 1 says, and on the 30 books a read took 0.06 seconds longer at
the median and 0.15 at the most. One difference from the constraints: the counts of a window include a formula that stood right before the
block the window begins at, since that is where a displayed formula is.

Review: `reviewer` agent, one exchange. Applied: a read at a locator of the offset kind, which is what a search gives for a page with no
headings, did not show the formula above its block (test added); tests for following `next` and for a locator of an earlier conversion; the
README and the provenance of the timing. Carried to the security review question: a page built to be slow costs up to 2 seconds on each
read of it, and any page that holds the letters `math` starts the child.

### Increment C

Built as planned: `formulas.annotate`, called by the `search` command after `search.search`. Verification:
`engine/.venv/bin/python -m unittest engine.tests.test_formulas engine.tests.test_search engine.tests.test_search_once`, 325 tests, OK. On the
owner's library, read only, the search for the passage of the incident returns it as `lost`, and the field took 0.18 to 0.65 seconds on four
searches of 10 results. Those searches were over the whole library and not confined to the 30 drawn books, which a search cannot be.

Review: `reviewer` agent, one exchange, no blocking findings. Applied: a flattened formula right before a block counts as lost, as the
constraints say (test added), and the documents say what the second does and does not bound and that the answer is about the whole block.
Carried to the security review question: a search now opens stored pages, and one slow page among the results can use the whole second,
leaving the later results not checked.

### Increment D

Built as planned: the section of the skill, the spec sentence and package 0.1.4. Verification: `engine.tests.test_package` with
`KB_WORKBENCH_CHECKOUT` set, 265 tests, OK.

Review: `reviewer` agent, one exchange, no blocking findings. Applied: the skill limits and marks as untrusted the look at the cited address,
says that a page can print the words of a mark, and, with the README and the spec, says beside a passage where it said before it.

Security review, on the owner's word, before the copy to the main tree: `security-reviewer` agent, no critical or high finding, four medium and five
low. Fixed, each with a test: a stalled bulk root held up a search (the work is on a thread that the command waits for a second and a half
for, and a child it leaves behind is killed); a captured page could make the child take over a gigabyte (the child is watched and killed at
300 MB); one slow page could use the whole second of a search (a page gets a quarter of it, and a search does not load a conversion over a
million characters); the skill sent an agent to an address that a page can choose (the skill now says not to go out to one, and to tell the
owner which passage); the child has a time limit of its own and resets the alarm signal; the page is looked for after decoding; a link inside
the library's path is refused. A second round found the fixes sound except for the skill wording, which was then taken out, and a child that
could outlive the command when the page was slow to re-read, which was then fixed. Not changed: nothing is remembered between reads, so a page
built to be slow costs up to 2 seconds on each read of it (in the spec); the parent buffers the output of a child without a limit, which
needs a compromised child; the page is not compared with its stored hash.

The security fixes crossed the increments, so the commits follow the files and not the first split: the final `formulas.py`, which includes the
search annotation of C, is in A's commit; B's, C's and D's code and skill are in their own; the documents went in two commits.

### The plan as a whole

Each increment's recorded verification stands: the last run of `test_formulas`, `test_read`, `test_search`, `test_search_once` and
`test_package` on the final code was 691 tests, OK, and `test_formulas` with `test_read` was run again on the main tree, 133 tests, OK. The
crawl approval was voided by the engine files and the owner made it again.

The check with an agent, in the project sc2bot after the owner upgraded and rendered kb 0.1.4. A first question about target priority, and a
second about focus fire, did not reach the chapter (the first answered from the model's own knowledge, the second found a PDF paper, which is
not checked). A third, asking what the books say about Lanchester models with mixed forces and target allocation, found the chapter. The
agent was shown `[formula flattened]` in MacKay's ranking rule and `[formula missing]` for the chapter's equations, and the read's count of 17
formulas it could not place. Its answer said that the formula is not seen, that it was working from the prose around it, that it could not
say the exact form or the direction of the inequality, and that someone should look at the formula in the source; it did not go out to an
address. It did then recommend using a ratio of kill rates in the bot, which is a reading of the prose and not of the formula; the skill does
say to report that, and it did. That is the check of the plan as a whole; criteria 1 and 2 were met on the owner's library in B and C. This is one run.
