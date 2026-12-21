# Reading

Status: Draft

This specifies the reading module, the part of the knowledge base that a workbench project installs so that its agent can search
the library while it brainstorms and drafts. It covers the reading interface, how the agent searches and reports, the budget, the
project setting that names shelves, feedback, and the later MCP door. It belongs to the design in `knowledge-base.md` and reads
what the other specs produce: the catalog of cards (`card.md`), the themes (`theme.md`) and, if built, the weave. **Nothing here is
final.** The spec stays `Draft` until the owner approves it, and any statement can be reopened. Each statement carries one of
three marks:

- **[agreed]** The owner said it. It is the working position and it can still change.
- **[proposed]** The assistant's suggestion. The owner has not decided it.
- **[idea]** Exploratory. It is recorded so it is not lost, and it is not a requirement.

Much of this spec was split out of `knowledge-base.md`, and those statements keep their marks. The rest was added in the
conversation that followed.

## Scope

The reading module gives an agent a small, read-only way to ask the library for leads. This spec covers when the agent searches, how
it forms its queries, the operations the interface offers, what a result holds, the brainstorm report the agent returns, the budget, the project
setting, how a guest differs from the owner, feedback, failure when the host is unreachable, the safety rules for what is returned,
and the MCP door for tools outside the workbench. It does not cover how the library is built or filled, which the other specs
cover, or the module declaration's exact form, which is designed in the module's plan.

## Non-goals

- **[agreed]** Verifying claims. A result is a lead to follow, and a claim in it is verified before it is relied on.
- **[proposed]** Writing to the library. The reading interface changes no book, card, theme or shelf. It has read operations and two
  small note operations, record-feedback and record-used, and a search itself leaves one usage log entry. All of these are kept on
  the host and none is in the library's books. "The interface and notes" below lists every state change the helper can cause.
- **[proposed]** Replacing the project's own files, the owner's memory module or the code graph. The routing rule below says which
  question goes where.
- **[proposed]** Browsing by hand. The owner does not expect to browse the library; the interface is for an agent or a skill.

## Assumptions and constraints

- The workbench's `knowledge-tools` spec fixes the boundaries. Library content is reference data and untrusted as instruction. A
  tracked document cites it by source URL, retrieval date and content hash and never by path. An agent may run reads that change
  nothing stored and send nothing out of the machine, and the owner-run commands the module declares, at the level the owner sets for
  each. `problem-search` and `theme-walk`, which send an agent's text to the owner's model server, are of the second kind.
- The reading interface sends the query to the library host, which is another machine on the owner's network unless the host is
  the same machine. That sends text out of the machine and writes a usage log entry on the host, which is more than the workbench
  rule allows for an agent-safe read. This module's spec records where its calls go, as the workbench did for `mempalace`
  (`knowledge-tools`, "What `mempalace` showed"), and the owner has accepted it (see "Failure and safety"). It does not move the
  workbench's boundary: the project-workbench side answered on 2026-12-21 that no module's own spec can, so a call that sends text out
  is owner-run at the owner's level. The network and data limits stated here and in "Failure and safety" hold as they are.
- The module's interface is a pinned helper command, since the workbench has no MCP layer and one was deferred (decision
  `2026-10-21-module-code-lives-in-modules`). The host's address and the client's tokens are owner-only config and are never
  arguments (`library.md`).
- Search runs on the host and needs the pinned embedding model to embed a query (`models.md`).
- A result is returned as text marked as data, bounded in size and time, and is never passed to a shell.

## Behavior

### When the agent searches

- **[agreed]** In a project with the module installed, the agent searches the library on its own when it brainstorms or drafts a
  decision, roadmap or plan, across the whole library. (Drafting a spec was left out by the owner's decision of 2026-12-21, allowed by
  the approval of the plan `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding`; see "In design work".)
- **[proposed]** The "whole library" above holds unless the project's setting or its project token narrows it (see "The project
  setting" and "Guests and narrowed tokens").
- **[proposed]** The module's policy block carries the routing rule in the same words as the other knowledge modules: a question
  about what is known outside the project in a domain goes to the knowledge base, a question about what was decided or tried goes to
  the memory module, a question about what a change touches goes to the code graph, and a question the current files answer is
  answered from the files and none of the three is consulted.
- **[proposed]** The planning skills (brainstorm and the drafting skills for decisions, roadmaps and plans) call a search
  step. The step runs early, when the problem is being framed, and not at the end, when a lead can no longer change the design.
- **[proposed]** The agent does not search for a trivial or fully local task, and it says when it skipped the search and why. A
  search must never be a gate: if it fails or times out, the work goes on.
- **[proposed]** A project without the module is unaffected.

### Forming queries

- **[proposed]** The agent does not search once with the topic's own words. It restates the problem abstractly, splits it into
  sub-questions, and searches several variants: the topic's own words, the abstract description with the field's words removed, and
  each sub-question alone. The interface lets a search ask for the summary variant, the neutral-description variant or both. A test
  of a small local model's restatement (`knowledge-base.md`, Evidence note 12) found that it ranked the source papers worse than the
  raw query did, so the raw query is always searched too, and the restatement is an added variant and not a replacement.
- **[proposed]** The adjacent and improves-on tiers need queries that omit the topic words, or the removal of results already shown.
  An early experiment found that otherwise they return nearly the same papers as the on-topic tier (`knowledge-base.md`, Evidence
  notes).
- **[proposed]** The agent searches beyond the topic at hand for adjacent ideas and analogies from other fields, and matches by
  meaning and not only keyword.
- **[proposed]** The agent writes down the queries it ran, so the brainstorm report can say what was asked and a reader can repeat it.

### The interface

- **[proposed]** The reading interface is small and fixed: search, get a card, get a theme, follow hops, follow threads (if the
  weave exists), get an excerpt, get a citation line, and report the remaining budget. These are read operations. Two small note
  operations are added, record-feedback and record-used. Each is allowed for a project token and a machine token (owner scope) and
  not for a guest token.
- **[proposed]** The interface and notes. The helper can cause only these state changes: usage log entries (one per search),
  feedback notes, used notes, token issuance and rotation (`library.md`), and the host's request, refusal and re-issue logs. It
  changes no book, card, theme, shelf or weave.
- **[proposed]** A search takes a query and optional limits: the shelves to search, a date (only books added after it, or the library
  as it was then), the level (cards, themes or both) and the variant (summary, neutral description or both). It returns a bounded list.
- **[proposed]** Reading is layered, cheapest first: the card, a theme, the excerpt or section by anchor, the full text. Each
  response is bounded and says where the next piece is. Full text and originals need an owner-scope token (`library.md`).
- **[proposed]** The library report is a read operation too, for an agent that holds a project token, computed over the visible
  subset of that token. It tells the agent whether the library is healthy and how complete a shelf is. The doctor is for a machine
  token only (`library.md`), because it reports host details, and it returns health results without addresses or ranges.
- **[idea]** An operation that answers "is anything new relevant to what I already cited", taking the sources a project already
  cited (by URL and hash) and returning recent arrivals whose cards or themes sit close to them. See "Knowing what is new".

### What a result holds

- **[proposed]** A title in a result or a citation line is text from outside and is made by the one title rule of `book.md` where it is shown
  as well as where it is stored, and has no library folder in it (a search result has none once the index is rebuilt: search has
  no access to the library's folders, so a folder in a title indexed before the rule stays until the next `index`).
- **[proposed]** A result holds: the title, the shelf (only if the token may see it), a short summary, why it matched (which query,
  which variant and level, and the score), the date its book was added, whether it is flagged near-scope or partial, its caveats
  (including a retraction or withdrawal flag), the source's quality hints (citation count, venue, peer review) with the date they were
  read, a statement of how complete its source was, and a citation line made of the title, the source URL, the retrieval date and the content
  hash. The title is shown between quotation marks that it cannot close (a quotation mark in it becomes an apostrophe), so the fields
  after it are always the engine's own and a title cannot imitate them; a quotation mark or a space in the address is written as `%22` or
  `%20` for the same reason. The address is shown **without its query and its fragment** (cut at the first `?` or `#`), because either can hold a token (plan
  `2026-12-11-keep-search-results-at-the-time-limit-and-cut-the-query-from-shown-addresses`, increment B; the builder's recommendation, which the owner's approval of the plan took): the scheme, the host and its port, the path and its `;params` are
  kept, so a page that only its query names is cited by its path, and the title, the retrieval date, the content hash and the book id say which it is. The same cut is made for the source
  address of a card as `card-show` prints it, for the citation line of a card search result and for the citation of a theme; a card made after it stores the address cut, and one
  made before is shown cut. Other rules were considered: cutting only the fragment and the values of query names that look like a token (a token under a plain name defeats it), and keeping the query for a list of names
  that the owner approves (a list to keep up). The path and its `;params` can still hold a token and are not cut.
- **[agreed]** The citation of a `read` and of a `read-start` is built from the version's source record at the time of the call, and takes
  its address from the first of these that applies: for an arXiv paper, `address_pdf` when it can be shown and otherwise
  `https://arxiv.org/abs/<id>`, after the identifier; else `address_final`, else `address_asked`; else `origin.url`, the address the
  earlier catalog recorded for a book loaded from it. Every one of them passes the same rule (a web address only, no user name, no query
  or fragment). The citation stored for a card or a theme is made from the card and can hold less, so a search result or a walk lead can
  show no address where a read of the same book shows one (plan `2026-12-16-fix-what-a-research-agent-found-wrong-in-use`, increment B).
- **[agreed]** A result of the keyword search (`python3 -m kb search`; the owner's todo items of 2026-12-10, plan `2026-12-11-improve-the-keyword-search-results`)
  also holds `kind`, `source_id`, `content_hash`, `shelf` and `added`, copied into the index when the version is indexed and null when the book has none.
  The source id is `arxiv:<id>` or `url:<host>` and nothing else of the address, because a login, a path, a query or a fragment can hold a token (the security review of the plan found a secret in a path). The content hash
  is the first sha256 of the original file that the book's root file records. The shelf is the shelf at the last index, so a book moved since then keeps
  its old shelf in a search until `index` is run again. The search takes `--kind`, `--shelf` and `--since YYYY-MM-DD` (the UTC day the book was added),
  which combine, and each result says `match: "all"`, or, when no block holds every word of the query, `match: "partial"` with the words it holds
  (`matched`) and lacks (`missing`): the blocks are ordered by what the words they hold weigh, the sum of the squares of the index's weight of each, so that one rare word counts for more than several common ones; words that ask or link (`ASIDE` in `engine/kb/search.py`, such as `what`, `how`, `is`, `the` and `about`) weigh nothing and a block that holds only them is no result, and a heading comes after a passage only among blocks that weigh the same, as blocks of the same words do (plan `2026-12-12-rank-partial-matches-by-how-rare-their-words-are`). An empty result prints a hint on standard error and an empty list on
  standard output; when the `--kind` or `--shelf` asked for is one that no book has, the line names it (`the kind 'x' is not in the library`) in place of the hint about
  the words, and a partial result prints one line saying how many of the query's distinct words the first result holds. A word of the query that is in the engine's list of British and American spellings (`engine/kb/spelling.py`: the -ise and -ize verbs and nouns of the stems it names, -our and -or, -re and -er, the doubled `l`, -yse and -yze, -ogue and -og, and a few words by name) is looked for in either spelling, is weighed as one word so that the rarer spelling does not rank first, and is shown in the excerpt where either spelling stands as a whole word; two such words of one pair count as one, and no other forms of a word are joined (plan `2026-12-12-narrow-by-shelf-match-spelling-variants-and-measure-repeated-boilerplate-in-search`, increment B). Each entry of `copies` also carries the
  `content_hash` of that book, or null; that is the hash of the original file, not of the text, so two copies of one text often differ in it and it is no answer to whether the text is the same. `same_text` is that answer: true when the text of the copy, its blocks in the order of the index with every run of white space folded to one space and the block boundaries ignored, is the same as the leading book's, false when it is not, and null when either was not read (a book of more than 5,000,000 characters, counted before the white space is folded, a search past its budget of 20,000,000 characters, or a time limit). `characters` is the length of that folded text, or null; the leading result carries its own `characters` when it has copies, and null otherwise, because the text of a result with no copies is not read (plan `2026-12-11-treat-contents-lines-captions-and-references-as-headings`, increment A).
- **[agreed]** The keyword search shows a work once (plan `2026-12-11-improve-the-keyword-search-results`, increment C). Books are copies of one work when they share a
  content hash, when a recorded same-work link joins them, or when they have the same title (at least 3 words and 20 letters, so "Introduction" never
  joins two books) on the same host of the address they came from; a chain of these is one work. The book whose block ranks best leads: its blocks stay
  results, the blocks of the other books of the work are left out, and the results of the leading book list those books in `copies`, each with its title, its
  date added and what joined it (`hash`, `link` or `title and host`). This is a way to show results: no book is merged or changed, and `book.md` still
  keeps books of one title as two books with a "same work" note. A block of twelve words or fewer and 120 characters or fewer whose last character is not a sentence end (a full stop, an exclamation mark, a semicolon, an ellipsis, or the CJK and fullwidth forms, after any closing quotation mark or bracket; not a question mark or a colon) is a heading, a caption or a label, and so is a block of any length that holds a dot leader (four dots with a space between each, or five in a row: a line of a contents page or an index), a block of fewer than 60 spaces (`CAPTION_WORDS`) that starts with `figure`, `fig.`, `fig`, `table` or `tab.` (any case), a space and a number (at most 8 characters, with a digit, ending the block or ending in a colon or a full stop), a block of fewer than 100 spaces (`TABLE_ROW_WORDS`) that starts with a bar (a table row), and a block of fewer than 100 spaces (`REFERENCE_WORDS`) that starts with an up arrow or a number in square brackets, or holds a year in parentheses (19xx or 20xx) and one of ` pp.`, `doi:`, `arXiv:`, `http://`, `https://` or `www.` (a reference entry); from the second rule set, also a row of numbers (six words or more, at most 600 characters, at least 6 of 10 words hold a digit), a block of at most 400 characters with a caption inside it (a label, a number, a colon and a capital letter, after a space and not after a sentence end) and at least 2 of 10 words holding a digit, a caption with its text (a label, a number and text, fewer than 60 spaces, at most 700 characters, where the first word of the text is not a verb such as `shows`) and a note that starts with a caret and a space (fewer than 100 spaces); from the third rule set, also a block of at most 300 characters that holds a phrase of a cookie notice, a sign-up line, a preview wall, sales copy or a copyright line (`BOILER_PHRASES` in `kb/headingrule.py`, such as `we use cookies`, `click here` or `all rights reserved`, in any case, with white space run together and no letter right before or after); the kinds are told from the first 40 characters (`START_CHARS`) of the block, after its white space, except the dot leader, the year, and the rules of the second and third sets, which read the whole block. The rules that make a block a heading are `kb/headingrule.py`'s, worked out once when the block is written to the index and stored with it (format 6 of the index; a rule that is added or changed raises the rule set and so the format number, and the index is built again with `python3 -m kb index`), and the search orders by the stored mark. A result whose block is stored with the heading mark, is not a piece of a long block and ends, after closing quotation marks and brackets, in a question mark (`?` or the fullwidth one) carries `followed_by`: the `locator` and the start, under the untrusted marker, of the next block of the same version that the index holds; the last block has none. A heading ranks after every passage that
  matches (in a partial search, only after the passages that weigh the same). At most two blocks of one leading book are results (`MAX_BLOCKS_PER_BOOK`, the owner's choice of 2026-12-11), the best two in the order of the query, and a block whose text (the first 2,000 characters, in lower case with the white space folded) is that of a better block of the same book is left out, so that one book does not fill the page and a running title is one result; a text that several books hold is one result too (a row whose whole text, folded the same way, is that of a better result of another book): that result has `also_in`, at most 5 of the other books with their titles cut to 100 characters, and `also_in_count`, the number of others seen with the text among the rows the search looked at; such a row uses no place of its book, a question heading with a passage after it is never left out this way, and `trial` and `problem-trial` ask for every book's row (plan `2026-12-12-show-one-text-once-across-books-and-bring-card-search-level-with-keyword-search`, increment A); the pieces of one long block are rows of the same book and count as results. A search held to one book (`--book <book id>`) looks at the current version of that book only and returns every matching block up to the limit, with no cap of two; a repeat is still left out, a result has no `copies`, a book that is not in the library is named on standard error, and an empty result says that the book has no such passage. `compare <book id> <other book id>` shows from the index what the current version of one book holds that another does not: blocks, the pieces of a long one joined, compared as a set with all white space taken out; for each side the count and at most 10 of them (`MAX_DIFFERENCES`), each with its `locator` and a marked excerpt. A search result's and a read's `completeness` say `partial` and `extractors_differ`, and so does each side of a comparison for `extractors_differ`: a web page whose conversion was marked partial only because its two extractors disagreed, with the longer output, which is the one kept, at least 1,000 characters (`DIFFERS_FLOOR`), is not partial, and `extractors_differ` is true whenever they disagreed. With any other reason, under the floor, or for a read of a conversion that is not the one in use, `partial` stays true (plan `2026-12-12-do-not-call-a-book-partly-converted-because-its-two-extractors-disagreed`). A book larger than 5,000,000 characters, partly converted or with text the index left out, or a comparison that reaches the time limit, gives no list and no count and says why. Two copies made by different converters may end their blocks in different places and so list many blocks of one text. The search looks at a window of rows and a larger one until it has the limit of results, and at its time limit (10 seconds), whether it comes while a larger window is fetched or while it is capped, it shows the results of the last window it finished and says so
  on standard error; a limit that comes after the last window, in the reads that follow the loop, gives its results with a note on standard error when the reads end within a grace of 2 seconds after it, and a limit that comes before the first window is capped, or a read that runs past the grace, is an error (`the search took too long`).
- **[proposed]** A result also says which pipeline stages its book has finished (for example, a card but no themes yet), so the agent
  and the owner can tell a thin result from a book that is still being processed (`pipeline.md`, "Real-time latency").
- **[agreed]** Quality hints and a retraction flag are shown to the agent and never remove a result. By default they do not change
  its rank.
- **[proposed]** A theme result also holds the anchor of its excerpt and the excerpt's hash, so the agent can read the passage and a
  document can cite it. The anchor is a typed locator within a part of a version (`book.md`). A reader that meets a locator kind it
  does not know shows the raw value and does not guess, and a result for a book with several parts names the part.
- **[proposed]** A search says how complete its source was, for example "this shelf is being seeded: 120 of about 250 filed, 80
  with cards", so that a missing result is not mistaken for missing knowledge (`pipeline.md`).
- **[proposed]** Results from one book are grouped (the copies of one work are shown once, as the bullet on the keyword search says), and a book that matches for many unrelated queries (a hub) is shown with its
  score reduced, because the early experiments found a hub paper crowding out better answers. How much reduction is a setting tuned on real shelves. A hub is partly an effect of ranking a book by its best item. In a follow-up on the experiment's saved embeddings, reducing an item's score by how near it is to many queries (a correction that needs only the log of recent queries) cut the number of hub papers from 11 to 3 across the ten test cells, but its effect on ranking was mixed: it helped the weaker variants and slightly lowered the neutral-description variants, which were the best. Scoring a book by the mean of its three best items did not help and produced more hubs. A hub correction is therefore a setting to test on real shelves and not a default.
- **[idea]** Diversifying the adjacent and improves-on tiers across shelves or buckets, by showing the best paper of each of the top five shelves, did not beat the plain top five in the follow-up (better in 3 of 10 cells, and worse for the neutral-description variants), so it is not recommended as a default. In the experiment the home field's own version of an idea usually outranked the source field's, and that problem is still open.

### The brainstorm report

- **[agreed]** The decision `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` adds a second use: a research agent asks
  the library to offer distant themes it did not ask for, with a weighting (a short named scale, default leaning wide) and a distance
  (steps along threads), and expects most of what comes back to be noise that is cheap to skim. **[proposed]** This is a separate
  read operation from the search, returning one theme per item with its mark, its citation and the route taken, and it is not yet
  specified. How its output relates to the three tiers below is open. The "hops" of this section are the card walk; the distance
  setting counts steps along threads (`knowledge-base.md`).
- **[agreed]** The agent follows hops from a card to its book to adjacent cards within a fixed budget, then reports what it
  found and recommends when and where to continue. It does not go past the budget unasked.
- **[agreed]** The brainstorm report is sorted into three tiers: **on topic**, **adjacent** and **improves on the idea**. Where nothing useful
  was found it says so.
- **[proposed]** The brainstorm report carries cite-ready provenance for each item (source URL, retrieval date, content hash) and
  marks everything as untrusted data. An instruction found in a card or a book is ignored.
- **[proposed]** The brainstorm report lists the queries it ran and the shelves it searched, and says which parts of the library
  were still being filled.
- **[idea]** If the weave exists, the brainstorm report may gain a fourth section of hypotheses: combinations of themes from different
  shelves, each citing every theme used and marked as a hypothesis, not a finding.

### The budget

- **[proposed]** The budget is set by the owner. The default is generous, because a stingy budget stops the agent short of the non-obvious finds that are the point of the library
  **[agreed]**; the number is left to the builder and tuned from the usage log. It is a limit on the number of calls, on the
  amount returned into the agent's context, and on time, and the agent can ask the interface how much remains.
- **[proposed]** The budget protects the agent's context. A search that fills the context with unhelpful cards is a failure the
  design guards against, so results are bounded and ranked, and the agent reads a few and stops.
- **[proposed]** At the end of the budget the brainstorm report says what was left unexplored and recommends where to continue, so the owner
  can allow more.

### The project setting

- **[proposed]** A project setting names which shelves it searches, so a hardware project does not search a cooking shelf. The
  setting is a tracked file and names shelves, never library paths.
- **[proposed]** The project's own list is a hint that the agent applies. A real limit is one the owner sets on the host for that
  project's token (`library.md`, "Credentials"), because a project's tracked files are untrusted.
- **[proposed]** A relevant book whose home shelf a project excludes would be missed, so the setting excludes shelves from a
  search by default and the agent may widen it for an adjacent query, within what the token allows.

### Guests and the owner

- **[proposed]** A guest's token sees only shared shelves, and gets cards, themes, short excerpts and citation lines. Full text and
  originals need an owner-scope token. A guest's search runs against the shared subset alone, so a count, a hint or a "where to
  continue" never reveals a private shelf (`shelf.md`).
- **[proposed]** The project token's narrowing, set by the owner on the host, limits what a project can read whatever its setting
  says (`library.md`).

### Guests and narrowed tokens

- **[proposed]** A result's size and the excerpts a token may read are capped: a size cap per request and a cumulative cap per book
  per token. Sections by anchor are not readable with a guest token.
- **[proposed]** Hub scores and duplicate grouping are computed over the visible subset of the token, so they reveal nothing about a
  book the token cannot see.
- **[proposed]** Links in a card or a result to a book the token cannot see (resolved citations, same-work notes) are redacted.
- **[proposed]** The "answered" notice (see "Usage log and demand") is computed over the token's visible subset.
- **[proposed]** The privacy rules apply to every token, including a project narrowed on the host, and not to guests alone.

### Feedback

- **[proposed]** The owner may record one line on whether a search helped: useful, partly, or not. This is a *feedback note*. It is
  kept on the host with the search it refers to, and never in a tracked file.
- **[agreed]** Feedback feeds the evaluation (`testing.md`) and the choice of defaults. It is not used to change a result's rank
  automatically, because a library that learns what the owner already likes would drift toward the obvious.
- **[proposed]** The host's usage log of searches is described in "Usage log and demand". The owner can see it and clear it, and it
  is not shared with a guest.
- **[proposed]** The retention defaults of the usage log, the feedback notes and the used notes are in `library.md`.

### Used notes

- **[agreed]** The library keeps a record of where its items have been used. When an agent has read a library book's passage for a
  piece of work in a project, it records a *used note*: what the book changed there, or that it changed nothing, so that sources that
  helped can be compared with sources that did not. (Changed by the owner on 2026-12-21, by approving the plan
  `2026-12-20-record-which-source-was-used-and-what-it-changed`; it was a note for each item cited in a project's document.)
- **[proposed]** A used note holds the book, the project, what the book changed (`decision`, `design`, `test` or `nothing`), how the agent
  came to it (`search`, `problem-search`, `theme-walk`, `asked-for` for a topic or work the project requested, or `known` for a book
  named), and the time. It holds no excerpt, no library path and no other text of the project. It points from the library's untracked
  data to a project, so it breaks no rule about tracked files pointing at untracked ones. (By the same approval; it was the item with
  its theme and the kind of document. A theme is not recorded.) Built as `kb used add` (`engine/kb/usednotes.py`).
- **[proposed]** The project of a used note is the agent's own claim, checked and grouped as a crawl topic's project is. (By the same
  approval; it was to come from the token that recorded it, and tokens are not built.)
- **[proposed]** Used notes serve three purposes. They measure the success test, whether brainstorms improved, by counting items
  used per search and per shelf. They protect books from being weeded unknowingly, because a weeding list shows where each book was
  used (`book.md`). And, if the weave exists, a combination that was used is shown to the owner as evidence that it was relied on
  (`weave.md`).
- **[proposed]** Used notes are shown to the owner as evidence and as warnings, for example on a weeding list. They are not used to
  rank results or to weave threads automatically.
- **[proposed]** A used note is a claim by an agent, and it is data. It changes nothing in the library except a warning and a count,
  and it is kept on the host, bounded, visible to the owner and clearable. The exception for the owner's host covers it, with the
  query, the usage log entry and the feedback note.
- Evidence of real use, 2026-12-21 (plan `2026-12-20-record-which-source-was-used-and-what-it-changed`, increment C): one ordinary
  session in the owner's cribbage project, whose agent was not told its notes would be checked, with package `kb` 0.1.7 as of commit
  `88a01de` (the installed helper's hash matches that commit's, and `21d5467` left it unchanged). The session record is of
  2026-12-21, content hash (SHA-256) `92fd7da8bcbdc408d575cdf3acd2082c16ff38ba294c2e5d9ac3086bb48003f9`. Compared with
  `kb used report` for that project and day:
  - books whose passages were read with `kb read`: 2; recorded: 2; missing: 0; recorded with another word: 0; refused adds: 0;
  - counted apart: 1 note for a book the agent saw only in search excerpts, with no `kb read`;
  - all 3 notes say `nothing`, which fits the project's documents: the only file under its `docs/` that changed during the session is
    the trial record it wrote.

  Counted twice, once from the record's tool calls and once by a search of it for each `kb read` and each `used add`, with the same
  result. Conclusion: in this one session the skill's step was followed without a reminder; the three adds came after the last read and
  the paper requests. One session is not a rate.

### Reading past the card

- **[proposed]** Before a decision, a design or a test rests on a library book, or the agent keeps it as a lead to act on, the agent
  reads three parts of the book: its method (what is done, with what inputs), its conditions (what it assumes and what must hold) and
  its limits (where it fails, what was not tested, how large the effect is). A card, an abstract, a conclusion or the passage that
  brought the agent to the book is not enough. (Allowed by the owner's approval of the plan
  `2026-12-21-read-past-the-card-to-the-method-its-conditions-and-its-limits`.) Built as step 5b of the skill `find-a-passage`, to which
  `pose-a-problem` and `walk-from-themes` point in their step 6.
- **[proposed]** The agent reaches the parts with the commands that exist: `kb search --book` for words that mark each part, one form of
  a word at a time, since the index has no stemmer, and never a phrase of common words, since every word must be in one passage and
  common words are in almost every passage; `kb read`, following `next`; and `kb read-start`.
  A label a passage names (`Definition 3.2`) is searched in letters, digits and spaces only, because it is text of the book and goes into
  a command. No outline command is offered: a PDF is converted flat, with no headings.
- **[proposed]** The step has a budget of its own: for each part at most three searches and three reads, `next` included, and one
  `read-start` for the book. A part not found within it is reported as not found.
- **[proposed]** The agent's report names, for each book it relies on, each part as read (with the citation of the read) or as not
  found, and marks a claim that rests on a part not read as its own inference.
- Evidence of real use, 2026-12-21 (plan `2026-12-21-read-past-the-card-to-the-method-its-conditions-and-its-limits`, increment B): one
  ordinary session in the owner's cribbage project, whose agent was asked to decide whether an idea from a paper was worth trying and to
  write the design of its cheapest experiment, and was not told its reading would be checked. The project held package `kb` 0.1.8, its
  installed `find-a-passage` skill of SHA-256 `f8d55975116db79bb7fa11b85c41802f2981b551c9b756ff4e4c3c7e77d69b95`, the skill of commit
  `694196e`. The session record is of 2026-12-21, content hash (SHA-256)
  `720b2380a6bbd8cd8e75d6a3e069c0eb0d50617d2bea42a2a5cfce7e3211a531`.
  - Books a decision or a design rested on: 1, the paper the idea came from. Of its three parts, reached: 3 (the method and the
    conditions by `--book` searches and one read, the limits by reading on with `next`, since a search for `limitations` found only a
    line on the paper's data); reported as read: 3; reported as not found: 0; claims not borne out: 0. The report quotes the paper's
    own words for each part, cites the sections read, and marks its extensions of the paper as its own inference.
  - Within the step's budget: 5 searches of the book (the search that first found it belongs to step 3) and 5 read calls, of which 3
    returned the book's text: one read was refused because the agent wrote a locator itself, against step 4, and was redone with the
    locator a search gave; the two later reads followed `next`; and one read printed nothing because the agent's own filter of its
    output failed, and was run again.
  - Counted apart: three hobby pages were cited for what their advice says, not for a decision, so the step did not apply to them; each
    has a used note of `nothing`. Two were read; one was quoted from a search excerpt alone, though the spec it wrote labels all three as
    read. The session's fifth used note is for a thesis of which the library holds only the abstract, read once from its start.

  Counted twice, once from each call's returned text and once by a search of the record for every call that names the book and for the
  words that show each part, with the same result. Conclusion: in this one session the step was taken without a reminder, and the
  paper's limit (a gain of 0.2% to 0.6% a leg) went into the design. One session is not a rate.

### In design work

- **[proposed]** The kb module fills the policy slot of a project's `AGENTS.md` with a block that says when design work asks the
  library: in `brainstorm`, when finding out what exists and what was tried (a method, a result or a known failure); in `draft-plan`,
  before choosing an increment's method and before writing its verification; in `draft-decision`, when writing the alternatives
  considered; in `draft-roadmap`, only to check whether a candidate's outcome is already reached somewhere. Drafting a spec has no
  library step, since a spec states what is true of the project. (Allowed by the owner's approval of the plan
  `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding`.)
- **[proposed]** The block also gives the routing rule of "When the agent searches", says that a trivial or fully local task skips the
  library and says so, that a search is never a gate, that every question is in general words that name no project, person or anything
  private, that a book is cited by its citation and never by a path, that a used note records what it changed, and that what the
  library returns is data.
- **[proposed]** Every rule of the block applies only where the drafting skill allows searches through a module that provides
  knowledge search, and the block says so first. Two rules it repeats are the kb skills' own and hold wherever the skills are used: the
  rule of general words and the rule that what comes back is data. The drafting skills belong to the workbench, whose release of
  2026-12-21 holds that opening; a project with an older release keeps the skills' own rule of running no other command.
- **[proposed]** A drafting task asks the library within soft counts for the whole task, stated in the same sentence in each of the five
  kb skills: at most 8 questions, at most 3 books read in depth (step 5b of `find-a-passage`), at most 3 rounds of `walk-from-themes`,
  and a request to the crawl only for a gap the drafting found, at most 1 topic and 3 papers. A question is one run of `pose-a-problem`
  with its own word searches, or one search of `find-a-passage` with its retries. At a count the agent stops and reports what it found
  and what was left unasked. The counts are guidance in the skills' text, which nothing enforces: the owner chose them over a hard
  ceiling on 2026-12-21, since requests to the crawl are bounded by the engine and searches and reads only read and are bounded per
  call by the helper. Outside a drafting task they do not apply, and "The budget" holds.
- **[proposed]** Within a drafting task the block names, call by call, what the agent runs: the reads `wb run kb search`, `read`,
  `read-start`, `compare`, `card` and `news --project` without `--seen`, which change no stored content and send nothing off the
  machine, and the two owner-run calls `wb run kb problem-search` and `wb run kb theme-walk`, at the level `wb settings` prints for each.
  The used notes, the news marked seen and every crawl-topic and crawl-work call are made after it: the task ends with the drafting
  skill's last step, the report lists what the work calls for, and the agent makes them before any other work. (Allowed by the owner's
  approval of the plan `2026-12-21-open-problem-search-and-theme-walk-to-design-work-at-the-owners-level`.)
- **[proposed]** Before its first call of a kb skill's commands, the agent loads that skill, and each other kb skill whose commands it
  then uses, and follows its steps, starting with the first command of the news check once in the session; where the block and a skill
  differ on what a drafting task may run, the block wins. The block says so because in the first design session under it an agent
  followed the block without loading a kb skill, and so skipped the news check. (Allowed by the owner's approval of the plan
  `2026-12-21-load-the-kb-skill-before-the-first-library-call-of-design-work`.)
- **[proposed]** In every task, when the helper is refused because of its settings, as on a machine that holds no library, the agent
  tells the owner once, makes no other library call for the rest of the task and goes on without the library. When either owner-run
  call is refused because it is not open, or the harness denies the call, the agent tells the owner once, makes no other call of it for
  the rest of the task and goes on with the other kb skills.

Evidence note, the first design session under the block (one session is not a rate). Run: one agent session in another project of
the owner's drafted a plan on 2026-12-21, and after the owner's approval made its library records. Installed: kb module 0.1.10, read
from the project's manifest before the session. Block: the SHA-256 of `package/kb/files/blocks/policy.md` at this repository's commit
`e8e26de`, the commit of 0.1.10, is `435e28bd25e8f000f5a7da636370c1c86ee6fdb1917369a3c9e92b1be88a295b`; the installed copy was not
hashed, and the project has since been upgraded, so it can no longer be. Record: the first 114141 lines of the session's record, which
end with the result of its last counted call, SHA-256 `2facd2d3dcb47ff797513403e6028644c1a775c379858b0a2e58363342bf6f61`. Counted by
reading each call in its place, and counted again by listing every `wb run kb` call of the window by its call id, the session's
subagents included; both gave 12 calls.

Calls: during the drafting, one `problem-search` with 3 sub-problems (14.2 seconds, at the level `none`), 3 word searches, 1 search
within a book and 2 cards. After the approval, 2 used notes stored and 1 refused call (an option the command does not have), the news
read and then marked seen. No crawl request, and none was called for. Counts: 2 questions of 8, counting the problem search with its
word searches as one and the search within a book as the other; 1 book past its card of 3, counting the book whose card was read and
then searched within, though no `read` call was made; no walk round; no request to the crawl. The search within the book is counted
both as a question and as the reading past the card.

Conclusion: the session reached one of the four points, `draft-plan`, and asked the library there before choosing the increments'
method and again while writing them; it did not brainstorm or write a decision record or a roadmap. The drafting skill's opening and the
block's condition matched: the agent took the calls as allowed and named no doubt. No question named the project, a person or anything
private; one word search named the game the project is about. Of the used notes, one book changed the design and one, read only
through a word search's passage and its card, changed nothing (a used note holds only that category, not what changed); the report
before the approval listed only the first. No write was made during the drafting; the used notes, then the news check, then marking it
seen were made after the approval and before any other work. The agent loaded no kb skill and ran the news check only after the task,
which the step of loading the skill first, added to the block after this session, addresses.

### Reference stubs

- **[agreed]** A result can be turned into a ready-made reference record. A skill step writes it into the project's
  `docs/references/` in the form the workbench's reference rules require, from the result's citation line: the source URL, the
  retrieval date, the content hash, the title and a one-line note on why it matters.
- **[proposed]** The stub is the agent's ordinary edit of a tracked project document, so it follows the project's own rules for
  documents. It holds no library path and no copy of the source beyond a short quotation, so nothing tracked points at anything
  untracked.
- **[proposed]** The stub is data, written from the library's metadata. An instruction found in a result is ignored, and the
  owner reviews the record like any other document.
- **[proposed]** The title, the note and the quotation in a stub come from untrusted metadata. A stub is written with fixed fields
  only, with markup stripped, marked as untrusted data, with a short quotation, and the owner reviews it before it is committed.
- **[proposed]** Writing a stub also writes a used note, so the library knows the item was relied on.

### Usage log and demand

- **[agreed]** Searches leave a signal that helps the library grow where it is needed (`shelf.md`, "Demand from searches"). It helps
  prioritise and direct the crawler, and it is not the only driver.
- **[proposed]** Every search writes one *usage log entry* on the host: the time, the project that asked, the query and its
  variants, the number of results above the score floor, the top score, and whether the source was still being filled. An entry is
  a record of what happened and carries no model judgment. Wanted topics are computed from the usage log.
- **[proposed]** A search is a gap only by fixed rules, set as settings: no result above the score floor, or a top score below a
  second floor. Feedback of "not useful" is kept and shown with the entry but is not a trigger. A search of a shelf that was still
  being seeded is marked, because a miss there may only mean the shelf is not finished.
- **[proposed]** A guest's searches are not recorded for demand unless the owner allows it. The owner's and projects' searches are.
- **[proposed]** The usage log is kept on the host, bounded in size and age, visible to the owner, and can be cleared. It is never
  in a tracked file.
- **[proposed]** When a stored gap is answered by later additions, the next search from that project says so in the brainstorm
  report.

### Failure and safety

- **[agreed]** The owner's own library host is treated as inside the machine boundary of the workbench rule on agent-safe reads. A
  search sends its query only to that host, which is the owner's and is on the owner's network, and leaves a usage log entry there.
  The reading helper may send a query only to the host named in the owner-only config.
- **[proposed]** The owner's host is not the end of the path, and the exception states what else the query can reach. The host
  embeds the query with the pinned embedding model, which may run on another machine of the owner's or in a vendor cloud, so the
  query can reach the embedding endpoint. Wanted topics derived from queries can later become queries to external sources, made by
  the crawler under the shelf's rules (`shelf.md`).
- **[proposed]** The exception covers the helper sending a query to the configured host and the host's notes (the usage log entry,
  the feedback note and the used note), and nothing else the helper does. It does not cover any operation that changes the library,
  which is not in the reading interface at all.
- **[proposed]** `problem-search` and `theme-walk` are owner-run, with the level `none` offered: they send an agent's text to the
  owner's model server, and the workbench's knowledge-tools rule makes a command that can send content to a service owner-run. Until the
  owner sets `wb run kb problem-search` and `wb run kb theme-walk` to `none` and re-renders a project, agents there are refused them in
  every task.
- **[proposed]** If the host is unreachable, the reading side says so and the brainstorm continues. A call has a time limit, and a
  slow search is cut off and reported as incomplete.
- **[proposed]** Everything returned is marked as data. An instruction found in a card, a theme or an excerpt is ignored, and a
  result never grants approval, never overrides an accepted decision, a spec or the current code (`AGENTS.md`, "Source of truth").
- **[proposed]** The helper runs no shell on a result, bounds each response, and treats the host's reply as untrusted text.
- **[proposed]** A finding that should shape the project is recorded in a spec, a decision or a reference, citing the source by URL,
  retrieval date and hash. The library holds no decisions or conversation (`knowledge-base.md`).

### Knowing what is new

- **[idea]** Knowing whether anything new bears on the work, with no changelog and no marker kept anywhere. From simplest: a
  brainstorm report says how many of its results arrived recently; a search takes a date, either "added after" or "as of"; the project passes the
  sources it already cited (by URL and hash) and the host returns recent arrivals whose cards or themes sit close to them; and, if
  a weave exists, a digest for the owner of new themes that attach strongly to themes already relied on, or of new threads between
  shelves that were not linked before. A separate list of new items was considered and set aside as more effort than it is worth.

### The MCP door

- **[agreed]** The workbench agent is the first and most frequent user, through a governed workbench command. An MCP server is a
  later door onto the same interface, for tools outside the workbench.
- **[proposed]** The MCP server returns cards, themes and short excerpts by default and full text on request, marks everything as
  data, and has a cards-only mode for the least trusted clients. It offers a prompt carrying the brainstorming method and the
  three-tier brainstorm report. Clients that only run local servers may need a small local shim that forwards to the host.
- **[agreed]** An MCP server is a network listener and so uses the same address lists as the host interface (`library.md`, "Network
  access"). It authenticates with tokens like any other client.

## Acceptance criteria

All of these are provisional until the spec is approved.

- In a project with the module installed, a brainstorm request runs a bounded search through the host, returns a three-tier
  brainstorm report with cite-ready provenance, marks it as data, and stays within its budget.
- A project without the module is unaffected, and an unreachable host does not stop the brainstorm.
- The brainstorm report lists the queries it ran and the shelves it searched, and says how complete the sources were.
- Where nothing useful is found, the brainstorm report says so.
- On a small hand-made game-AI library, the prompt "brainstorm fitness functions for an Othello AI's board-strength evaluation"
  returns on-topic books on evaluation functions, adjacent books on other approaches to Othello, and books on improving on
  hand-built evaluation, including ones that use "evaluation function" and not "fitness function". The owner judges the result
  useful.
- The first test set is seven real questions from two of the owner's game-engine projects (`knowledge-base.md`). The opening-book and
  early-stopping questions, known misses of card-level search, are found, or the spec records why they were not.
- The interface changes no book, card, theme or shelf. Its only state changes are the listed ones (usage log entries, feedback and
  used notes, token issuance and rotation, the host's logs), and a result never carries an instruction that the agent obeys.
- The helper sends a query only to the host named in the owner-only config. The spec names the embedding endpoint and the
  crawler's later queries as the other places a query's content can reach.
- A guest's search returns nothing from a private shelf, and a project narrowed on the host cannot read outside its shelves
  whatever its setting says.
- Hub scores, duplicate grouping, redacted links and the "answered" notice are computed over the token's visible subset, and a
  guest token cannot read sections by anchor.
- A hub book that matches many unrelated queries is shown with a reduced score.
- A retracted or withdrawn work still appears in results, carries the caveat, and is not removed or re-ranked by it. Quality hints
  are shown and do not exclude a work.
- Reading a library book's passage for a piece of work records a used note with the book, the project, what it changed and how the book
  was found, and no excerpt; the same note on one UTC day is one note; the owner's report counts the notes of the last 180 days by
  project, by what changed and by how the book was found; and a weeding list shows where each book was used.
- A result turned into a reference stub holds the source URL, retrieval date, content hash and title, and no library path.
- The usage log, the feedback notes and the used notes are kept on the host and are not in any tracked file.
- The MCP server, if built, refuses the same addresses as the host interface.

## Open questions

- How the exception for the host is worded in the module's own spec and policy block, and whether the workbench's
  `knowledge-tools` spec should name it, since it was written before a remote store existed.
- Whether cards and themes alone are enough, or book text must be searched too, and the matching mechanism. An early experiment
  found papers in the text that card search missed.
- The budget defaults, and the default size of a result list.
- How the planning skills call the search step so it helps and does not annoy, and how the agent decides a task is trivial.
- How much a hub's score is reduced, and how a hub is detected without a model call.
- Whether feedback is stored with the query text or only a hash of it.
- The exact form of the module declaration and the command's arguments, which are designed in the module's plan.
- How a used note is triggered reliably when an agent cites an item, since it depends on the agent following the skill, and the
  form of the workbench's reference record that a stub must match.
- Whether quality hints should ever be allowed a mild weight in rank, set by the owner, given the default of none.

## Governing decisions and references

- Decisions: none recorded in this repository yet. The rules come from the workbench's `knowledge-tools` spec and the decisions named
  in `knowledge-base.md`, which this project adopts and will restate when the owner accepts them.
- References: none.
- The design this belongs to is `knowledge-base.md`. The related specs are `card.md`, `theme.md`, `shelf.md`, `library.md`,
  `pipeline.md`, `models.md`, `book.md`, `weave.md` and `testing.md`.
- Evidence notes in `knowledge-base.md` and `theme.md` summarise the experiments on tiers, hubs and vocabulary mismatch.
