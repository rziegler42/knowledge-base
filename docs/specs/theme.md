# Theme

Status: Draft

This specifies the theme, the unit of meaning that the weave connects and that theme-level search finds. It belongs to the design in
`knowledge-base.md` and builds on the book in `book.md`. **Nothing here is final.** The spec stays `Draft` until the owner approves
it, and any statement can be reopened. Each statement carries one of three marks:

- **[agreed]** The owner said it. It is the working position and it can still change.
- **[proposed]** The assistant's suggestion. The owner has not decided it.
- **[idea]** Exploratory. It is recorded so it is not lost, and it is not a requirement.

The size of a theme (idea-level) is agreed; the kinds of theme are still open, so both come first.

## Scope

A theme is a derived chunk of meaning inside a book that points back to an excerpt, for citing. This spec covers what a theme is,
what it holds, how it is extracted from a converted book, how it stays stable across reconversions and versions, where it is stored,
how it is searched and cited, and how it is tested. It does not cover the threads between themes (the weave), the card of a book,
or conversion; they have their own specs.

## Non-goals

- **[agreed]** Verifying claims. A theme is a lead to follow, not a claim to rely on.
- **[proposed]** Threads, weights and the choice of weaves. A theme is useful without a weave, because searching at the theme level
  can find a passage that a card or a whole-book description would bury.
- **[proposed]** Changing a book. Themes are derived and never touch the book's primary source.

## Assumptions and constraints

- Themes are built from the converted text of a book version, using the anchors and the structure-quality label that `book.md`
  specifies. In this spec an **anchor** is the typed locator of `book.md` (a page, section, line range at a commit, time range or
  comment id) together with the part of the version it lies in. A paper has one part, and the examples here, which speak of
  sections and paragraphs, are the paper case.
- Every theme is model output, so it is untrusted data and is returned marked as such. The excerpt it points to is the source's own
  words.
- The costly model output of a book is kept in the book's own folder in generations that are never overwritten (`book.md`).
- The local model does the bulk of the work and a cloud model is used sparingly, within subscription quotas (`knowledge-base.md`).
  An experiment found a modest edge for a cloud model on domain-neutral descriptions, and none within a single field.
- Nothing tracked points to anything untracked, so a theme is cited by source URL, retrieval date and content hash, plus its anchor.

## Behavior

### What a theme is

- **[agreed]** The word is *theme*: a derived chunk of meaning inside a book that points back to an excerpt, for citing. It was
  chosen over unit, passage, idea and concept.
- **[proposed]** A theme belongs to one version of one book and to one generation of model output. A new version gets its own themes,
  and the themes of earlier versions are kept and marked historical.

### Size and kind

- **[idea]** Three granularities were considered, meaning what one theme holds. Section-level themes are cheap and stable but blur
  ideas together. Idea-level themes hold one technique, finding or concept each, anchored to a stretch of text. Claim-level themes
  are precise but expensive, noisy and hard to keep stable. The leaning is idea-level.
- **[agreed]** Themes are idea-level: one technique, finding, problem or concept each. A theme is the right size if its neutral
  description makes sense without the rest of the book; if it does not, it is too small and is merged into its parent idea, and if
  it needs "and also", it is too big and is split. A theme has one contiguous anchor range, themes may overlap, and the anchor also
  records the section path so a reader can step up to the section. The type is a hint for the weave and never a filter, and a theme
  without a clear type is kept. The extraction test on real papers passed its acceptance test (see the evidence note), and a second
  check on a more varied corpus is still wanted before relying on it for cross-field finds. The criterion that was passed: the two
  questions that card-level search missed were found at rank 1 to 6 by theme-level search in the first test. The corpus and the
  limits of that test are in the evidence note.
- **[agreed]** The number of themes in a book is not targeted or fixed. Book content and size lead to vastly different counts that are
  known only when a book is processed, and a fixed number would add noise to small books and drop information from large ones.
- **[proposed]** Quality is kept by checks and not by a count: near-duplicate themes within a book are merged; the share of a book's
  text that lies under some theme (coverage) and the number of themes per thousand tokens (density) are recorded for each shelf
  and model, so that a model that produces too few or too many shows up; a generous safety cap per book breaks only runaway output
  and is never a target; and a weak theme is kept and weighted down by its confidence.
- **[agreed]** There is an upper bound on the number of themes per book, one never expected to be reached and small enough to catch
  a runaway.
- **[proposed]** The bound scales with the book: the larger of a floor and a generous number of themes per thousand tokens, with an
  absolute ceiling above both, all settings. The defaults are chosen after the first real runs, at several times the highest normal
  density observed. Reaching the bound does not truncate: the stage is marked failed with the reason "runaway", the output is kept
  aside for inspection, and repeated hits pause the shelf through its circuit breaker.
- **[idea]** Each theme has a type, such as *problem*, *method*, *finding* or *concept*, because the weave's "fit together" idea needs
  to match a method that provides something with a problem that needs it. The set of types is open.

### What a theme holds

- **[proposed]** A theme holds: its id; the book id, version and conversion it came from (tool and version); its part and its anchor
  (the locator kind and a start and an end), and a hash of its excerpt; a short title; a type; a summary in the source's own vocabulary; a domain-neutral
  description; a confidence; and a generation record (model, prompt version, date).
- **[proposed]** The domain-neutral description has five parts, as used in the experiments: the problem it solves, the method in
  general terms, what it needs, what it provides, and where it would not work. It avoids the names of any field, game, product or
  person, and it avoids the field's jargon.
- **[proposed]** A description that holds a word of its book's field is flagged (`field_words`, with the words found) and kept: the flag is a reason for the owner to look, not a verdict.
  A word counts for the flag only if fewer than 5 percent of the books of the library hold it, whatever its source (the title, the card's topics or the book's own frequent words); a
  word that many books hold is still a word the extraction is told to avoid, but a description that uses it is not flagged for it. The 5 percent is a judgement, not a measurement: a count
  over the 1,913 themes in the owner's local library on 2026-11-12 (the library is not in the repository) shows that it would flag about 27 percent of them, where the earlier rule flagged 77 percent, with no ground truth of leak or no leak yet. The themes
  already made keep the earlier flags until they are flagged again by the rule, which `themes-reflag` does without a call to a model: for each active book with a card, a conversion in use and themes,
  the flags other than `field_words` are kept and the flag of the rule is put after them, and a book whose flags change gets its themes filed as the next generation, with all else as it was
  (`made` included, so a run over the library still skips it). It can be run again and then files nothing.
- **[proposed]** The two descriptions serve different searches. The summary in the source's vocabulary serves search within a field and
  citing. The domain-neutral description serves matching across fields. Each is embedded separately, and a search can use either or
  both. In the experiments, neutral descriptions helped for a problem written in one shelf's own vocabulary and did not help within a
  single field.
- **[agreed]** Keep both descriptions and embed both. The owner errs toward whatever helps find novel concepts, so an embedding is
  dropped only if a test shows that doing so loses nothing for finding novel concepts. The texts are the costly part and are always
  kept; which are embedded can be changed later because embeddings are cheap to rebuild.

### Extraction

- **[proposed]** Themes are extracted after the card, as a later pipeline stage in priority order, section by section within the
  model's context budget (pieces of about 8,000 to 16,000 tokens). The model proposes themes, each with an anchor.
- **[proposed]** An excerpt may be at most 6,000 characters. A theme whose blocks span more is not dropped but cut to the longest run of blocks from its first block that fits, and it carries a flag
  `span_cut` that says what was named and what was kept; its anchor is over the cut span and the check of support reads the cut excerpt, so a part that only the cut-off blocks supported stays `inferred`. A theme whose first block is over the limit alone,
  or whose longest run that fits has no words, is dropped. A trial on 12 of the PDFs of the owner's local library (not in the repository) found that the spans the model named over the limit were 1.02 to 2.3 times the limit. The themes made before the cut keep their drops.
- **[proposed]** Every anchor is checked against the text: the excerpt must exist at the anchor, and its hash is recorded. A theme
  whose anchor does not hold is rejected, so a theme cannot cite text that is not there.
- **[proposed]** The model does not quote its own start and end. It names the section or paragraph a theme comes from (or, for another kind of source, the equivalent that its profile gives: a line
  range, a time range or a comment), and code finds the exact span and records the excerpt hash. In the extraction test, asking a 12-billion-parameter local model for start
  and end quotes failed to anchor 44 percent of its themes, mostly because the end quote was missing or did not match.
- **[proposed]** The prompt tells the model to skip proofs, lemmas and a paper's own local definitions. In the test these appeared
  as themes with full confidence, so a confidence floor does not remove them.
- **[proposed]** A flat conversion falls back to windows of text with page markers, and its themes count for less. A pointer-only book
  gets themes from its captured snapshot only, marked partial.
- **[proposed]** Near-identical themes within one book are merged, and themes of books marked as the same work or as duplicates are
  marked so that they do not create strong, useless "alike" threads.
- **[idea]** When a new version leaves a section unchanged, as shown by the excerpt hash, its themes are reused and not re-extracted.

### A run over the library

What is built now, from the plan `2026-11-11-run-the-theme-extraction-over-the-library` (the commands are in the engine README).

- **[proposed]** A run is planned, then run. The plan makes no model call: it lists the books to make themes for (active, with a card that can be read and a
  conversion in use) and the others with a reason, counts the pieces, and estimates the time. The run makes, checks and files a new generation of themes for
  each book as soon as it is made, one book at a time, and saves a record after every book. Its records are derived and can be deleted without losing a theme.
- **[proposed]** A book is skipped when the newest valid generation of its current version was made with the prompt version and the model now set for the extraction. The
  model and prompt version of the check are not in a generation, so the skip rule cannot see them; the record of each book names them, and the plan lists the skipped
  books whose check is another or not known, so that the owner can ask for them again.
- **[proposed]** A book that fails does not end the run, and is tried once more after the last book. Three books in a row failing for a reason that is not a refused answer
  stop the run (a server that is down would fail every book), and the books not reached stay waiting. A book that is no longer active, or whose conversion changed since
  the plan, is dropped and reported. A run stopped at any point and run again makes no book twice whose record was saved.
- **[proposed]** A book whose prompt does not fit the window of the model, which the bridge says as `vendor_error: context_overflow`, is not tried again: the same piece and prompt overflow again. The book fails for good at the first try with the reason `overflow` (it is not retried after the last book, does not count among the three in a row that stop the run, and the idle window of the crawl asks no model entry about it), and a note is kept in the index root (`card-runs/theme-set-aside/<book>-<version>.json`: the model, the prompt version and the piece size of the extraction it overflowed with, and no text). A later plan leaves the book out with the reason `set_aside` while its version, the extraction model, the prompt version and the piece size (`themeextract.PIECE_BYTES`) are the same, or until it is planned with `again`. The window of the model and its estimate of bytes per token are the bridge's and are not seen here: after changing them, plan with `again` or delete the file. The note is made for an overflow of any call of the book's making, a check of its themes or the retry of a refused answer included, and is keyed by the extraction: a change of the check model does not release the book (plan with `again`). A refusal of the server that depends on what else it holds may set a book aside for a time that is not the book's fault: plan with `again` or delete the note. The note is derived data and may be deleted: the book is then tried once more.
- **[proposed]** The answer for each piece of a book that the extraction accepted is kept in a journal in the index root (`card-runs/theme-journal/<book>-<version>.json`) as soon as it is
  accepted, so that a book that fails, or a run that is stopped, loses no piece that was answered: the next go asks the model only for the pieces with no answer. A saved answer is used only
  for the same title, words to avoid, text, piece number and number of pieces, the same model entry and model, and the same prompt version of the extraction, and only if it passes the
  checks a fresh answer passes; the first piece for which it does not hold, and every one after it, is asked for again. The journal is removed when the generation of the book is filed or the
  book is dropped, and kept when the book fails. It is derived data, and the check of the themes is not kept in it.
- **[proposed]** The theme run and the card queue share one lock, so they never run together against one index root. The lock does not guard a second index root
  or another machine that uses the same model server.

- **[agreed]** A theme is described in English whatever the source's language. The excerpt stays in the source's own words, and the
  citation shows the language. The embedding model should be multilingual (`card.md`).

### Stability

- **[proposed]** A reconversion can shift anchors. A theme is re-anchored by its excerpt hash and is kept if the excerpt is found, and
  flagged if not.
- **[proposed]** Themes are kept in generations. A better prompt or model adds a generation, the index uses one active generation, and
  an earlier one can be restored. Threads record which generation of themes they judged.

### Storage

- **[proposed]** A book's themes are kept in its own folder, per generation, with the model, prompt version and date. The embeddings
  and keyword indexes are kept in the index root, so searching never touches the bulk drive, and they can be rebuilt from the book
  folders.

### Search and reading

- **[proposed]** Theme-level search is a reading operation. A result gives the theme id, the book, the excerpt's anchor, the summary,
  and a citation line, and it says how complete its source was (for example that the shelf is still being seeded).
- **[proposed]** Built: the themes are searched by meaning (`python3 -m kb theme-search`) over a file of vectors in the index root (`theme-vectors.sqlite`, made by
  `theme-vectors` from the cards and the themes alone). For each theme up to seven texts are embedded, with the embedding model the config names for `card-embed`: the summary, the
  whole neutral description as one text, and each of its five parts (the needs and the limits too, since an embedding is dropped only if a test shows that doing so loses nothing).
  A theme is ranked by its closest text, and a page holds at most 2 themes of one book unless the caller says another number or none (`--per-book`; the reply says how many themes were left out for it); a result gives the theme id, the book, the whole anchor (its headings shown as every text of the file is: cleaned, and withheld whole if they hold the words of a marker), the summary, the text that matched with its mark (`stated` or `inferred`), a citation line, the flags and the
  generations, between the untrusted-text markers. The citation shows the section and the language, and says `Language: not recorded`, because no card or theme records the language of its source yet. The file shows the themes as of its build.
  A whole build writes a new file in a private folder and renames it into place. A bounded build over a usable file, the crawl's idle window's, patches a private clone of the file
  (an APFS clone, or a copy) in one transaction, writing only the rows that change, and renames it into place under the writers' lock, only if the file is still the one it read;
  so a reader keeps the whole file it opened in either case (the plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`).
  With numpy (in the engine's environment) the search scores the vectors in blocks and scores again exactly, in plain Python, the themes at and near the cut of its page, so that its
  page, scores and counts are the ones the search without numpy gives; without numpy it runs as before, slowly. On the owner's library on 2026-12-03 (143,524 vectors) a search took
  7.3 to 9.8 seconds with numpy and 57 to 63 without, with the same 40 pages. The walk searches all its questions in one pass over the file, with or without numpy (the plan
  `2026-12-03-make-the-theme-search-fast-enough-for-the-walk`).
- **[measured]** The speed of the theme search and of the walk, on 2026-12-03 at `2dc54d4`, with Python 3.15.0 and numpy 2.5.4, on the
  owner's library (143,524 vectors of 2,560 numbers, 22,932 themes searched), by a script whose SHA-256 is
  `f8bb1bd01f814cae69f36333014014330ef2325ac4a0f0f2f8f13d9e8ac77b8e`, with the embedding replaced by five vectors stored in the file, so that
  nothing was sent; each figure is one timed run: one search with a limit of 50 took 7.47 s; a walk of one question took 9.61 s (same
  mechanism), 9.62 s (same problem) and 10.51 s (fit together), and of five questions 9.64 s, 9.98 s and 10.99 s. One live walk of the kind
  same mechanism through the `kb` helper, from a scratch project into which the package was installed with the `walk-from-themes` skill of
  `2dc54d4` (workbench 0.1.0), with five general questions sent to the embedding model `qwen3-embedding:4b` on `ned` (in the clear), with
  the helper's Python an environment made with `--copies` that holds numpy, took 16.9 s end to end (one run) and gave 12 leads (8
  follow-through, 4 exploration), against the helper's limit of 60 s. Conclusion: the walk fits the helper's limit with numpy, and its time
  grows little with the number of questions; where its time goes was not split in this run (an earlier split, in the plan, found about
  5 s of each search in reading the theme rows).
- **[proposed]** Reading is layered, cheapest first: the card, a theme, the excerpt or section by anchor, the full text. Each response
  is bounded and says where the next piece is.
- **[proposed]** Everything returned is marked as untrusted data, and an instruction found in a theme or an excerpt is ignored.

### Citing

- **[proposed]** A theme yields a citation line made of the source URL, the retrieval date and the content hash of the version, plus the
  anchor and the excerpt hash.

### Privacy

- **[proposed]** A theme is visible to a guest only if its book's shelf is shared.

### Confidence

- **[proposed]** A theme carries a confidence that reflects the structure quality of its conversion, whether its anchor verified, and
  how the model rated it. Low-confidence themes are kept and weighted down, not dropped.

## Acceptance criteria

All of these are provisional until the spec is approved.

- Extracting themes from a converted book gives themes whose excerpts exist at their anchors, and a theme with a false anchor is
  rejected.
- A reconversion that shifts anchors leaves the themes re-anchorable by their excerpt hash.
- A new model generation adds themes without changing the earlier generation, and the active generation can be switched back.
- Theme-level search returns results with a citation line, marks them as data, and says how complete its source was.
- Two questions that card-level search missed in an earlier experiment, finding the paper with an opening-book framework and finding
  the sequential-test papers for stopping a matchup early, are found by theme-level search, or the spec records why they were not.
- On a hand-made library with shelves A, B and C and a problem D whose combined solution is known, searching the neutral descriptions
  of the problem's sub-questions surfaces a theme from each shelf, with the excerpts cited.

## Open questions

- The kinds of theme, and whether the type set (problem, method, finding, concept, other) is right once themes from a more varied
  corpus exist.
- Whether one model pass over a whole section, or a pass per candidate theme, extracts themes better. The first test used one
  pass per piece of about 10,000 tokens, and anchors are now found by code from a section or paragraph pointer.
- Which embedding model is pinned. Both descriptions are embedded (agreed above).
- Whether theme extraction needs a stronger model than the local one, which only an experiment on real books can show.

## Governing decisions and references

- Decisions: none recorded in this repository yet.
- References: none.
- Evidence (a throwaway experiment, 2026-10-31, scripts and data not kept): idea-level extraction by a 12-billion-parameter local
  model over 48 papers, mostly game AI, in 102 pieces of about 10,000 tokens, took 39 minutes. 593 themes were proposed and 331
  survived the anchor check. The median was 0.42 themes per 1,000 tokens, two pieces returned invalid output, none hit a
  runaway cap, and 4 of 331 had a near-duplicate in the same paper. Theme-level search put the paper with an opening-book
  framework at rank 1 or 2 among the 48, against 9 to 18 for card-level search, and put at least two of four sequential-test papers
  in the top six for most variants, against 17 to 31 for card-level search apart from one at 2. The other five questions were
  mixed. Limits: a small corpus that is mostly one field, the right papers chosen by text search, the stands-alone check made by the
  model that wrote the themes, and no section-level or claim-level variant tried.
- Evidence (a second throwaway experiment, 2026-11-01; evidence note 10 in `knowledge-base.md`): with paragraph pointers and code finding the exact span, 98.6 percent of 1,677 themes had a valid anchor, against 56 percent for quoted anchors, and the median was 10 themes per paper. On 8 documented cross-field transfers, theme-level search with neutral descriptions did not beat card-level search with neutral descriptions at ranking the source paper (mean reciprocal rank 0.43 and 0.48 against 0.47 and 0.45), and a paper with many themes was favoured. Themes add the pointer to the passage and a finer match, not a better paper ranking.
- The design this belongs to is `knowledge-base.md`, and the book it builds on is `book.md`. The related specs are `shelf.md`,
  `card.md`, `library.md` and `testing.md`. The pipeline is in `pipeline.md`; the models are in `models.md`, the reading module in `reading.md` and the weave in `weave.md`.
