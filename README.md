# knowledge-base

A personal library of outside information (papers, web pages and later other kinds of source) that AI agents in other projects
search while they brainstorm and write specs, decisions, roadmaps and plans, to find ideas and analogies from other fields that
they would not otherwise reach.

> **Status:** experimental, built in small reviewed steps. The engine can capture a web page or an arXiv paper, scan and convert
> it, search it by keyword and read a passage back, from the command line. Models you name write a card for each book, with a
> description of its problem and approach in words of no field, and each point of a card is marked as found in the book or as the
> model's own inference. The cards can be searched by keyword and by meaning. A workbench package, `kb`, lets an agent in another
> project search by keyword, read a passage, put a problem to the library by meaning and walk from themes along their links, with
> skills that say how (see [Where the work stands](#where-the-work-stands)). Themes (the ideas of a book, each described in words of
> no field) are made for each book with `themes-run`. They can be searched by meaning from the engine's command line (`theme-search`,
> which the package does not offer) and are linked in three weaves, of same mechanism, same problem and fit together, which the walk
> follows (a fourth, of alike, links themes of a similar subject as a reference, which the walk follows only on request and one step): the one way an agent in another project reaches themes. An unattended crawl adds
> sources by itself, at the pace your crawl plan sets, and a trial of cross-field search and a trial of the walk on problems you chose
> have been run (see [Where the work stands](#where-the-work-stands)). Not built yet: judging pairs of ideas that a search returned.

**The library is not in this repository.** The books, cards, themes and indexes it holds are the owner's local data, kept outside this
clone (`docs/specs/knowledge-base.md`, "Where things live"). A clone of this repository has none of them. Where a document here gives a
figure about the library's contents, or names a book or a result from it, that is the owner's figure, measured on the owner's library on
the date the document gives, and nothing in the repository holds the data behind it.

## What it does now

- **Holds sources as books.** A book keeps the original bytes unchanged with a manifest (where it came from, when, and its
  hash), so everything else can be rebuilt from it. Web pages and arXiv papers (with their versions) can be captured.
- **Scans and converts.** Each capture is scanned for things a reader should know about (scripts, hidden text, links that run
  code, a PDF it could not read to the end), then converted to text by tools you have approved, run in a macOS sandbox with
  no network. A web page goes through two extractors and the results are compared, so a page that one of them read badly is
  marked partial. A PDF goes through `pdftotext`, and a PDF is always scanned and converted under a limit of resident memory
  (2,048 MB unless the caller gives another; a tool above it is killed, and where the memory cannot be read the PDF is not processed).
- **Searches by keyword.** A local SQLite index finds the blocks of text that hold every word of a query. A long block is
  indexed in pieces, so a hit in a long page leads to the passage and not to the top of the page.
- **Reads by locator.** A locator names a place (a section, a page, or an offset) and carries a hash of the words there, so it
  is found again even if the text is converted another way. A read returns a bounded passage with a citation line.
- **Marks everything from outside as untrusted.** Search results and reads are flagged, their text sits between markers, and
  titles and other fields are cleaned of hidden and control characters. The text is data, never instructions.

- **Calls a model you list.** The engine can send one prompt to a model in your config through the workbench's Ollama bridge and
  take back one answer checked against the shape a job expects, marked as untrusted, with a record of the model, prompt version
  and date (`python3 -m kb models` and `model-try`; see [engine/README.md](engine/README.md)). Which model does which kind of work
  is a setting of the config, not a preference of the engine.
- **Writes cards, on command.** `python3 -m kb cards --book ID` has the models your config names write a card for each named
  book: a short, plain-English entry of what the book is about and useful for, and a description of its problem and approach in
  words of no field. A long book is read in pieces. A card is kept in the book's folder as a generation that is never overwritten;
  `card-show` prints it between the untrusted-text markers. Book text goes to the models you name. If a model's answer is refused
  for its shape, no card is made and the answer is kept in a file for you to read. `card-index` builds a catalog of the cards and
  `card-search` finds them by keyword; the catalog is not updated as cards are made.
- **Grounds a card in its book.** A card is made from notes that each carry a short quote the engine has checked against the
  book, and a second model confirms that a note supports the point that cites it. Each topic, key idea, caveat and neutral limit is
  marked `stated` (found in the book) or `inferred` (the model's own inference), and a point with no support is dropped, not
  padded. How accurate the cards are was measured on blind samples, and the numbers are in the plans' Results: the card is a
  model's description of a book and can be wrong, which is why a result shows its marks.
- **Searches the cards by meaning.** `card-vectors` turns three neutral fields of each card (what the book is about, its approach
  and what it provides) into vectors with the embedding model your config names for `card-embed`, and `card-search QUERY --meaning`
  ranks the cards by closeness to a sentence or two about a problem. The library uses `qwen3-embedding:4b`, chosen over two others on
  eight searches, with an instruction put before the query. A vector is used only while its text is unchanged. **The text of the
  fields, and each query, go to the embedding model's server.**
- **Takes a problem in sub-problems.** `python3 -m kb problem-search -- 'sub-problem' ...` takes one to five sub-problems, which the
  caller has put in general terms, and prints each one's ranked books and one list of the books found. The engine sets nothing
  aside by field, because no card says which field a book belongs to: the caller decides from what the owner asked for. For ideas from
  other fields the caller sets aside the books of the problem's own field, for a question in a field the library is mainly about it
  keeps them as the answer, and when it cannot tell it keeps both groups and says so (step 5 of the skill `pose-a-problem`).
- **Gives an agent in another project a way in.** The workbench package `kb` offers `wb run kb search`, `read`, `compare`, `card`,
  `problem-search`, `theme-walk`, `crawl-topic`, `crawl-work`, `used` and `news` to an agent in a project you install it into, and five skills that tell the agent how to use them.
  It also puts a policy block in the project's `AGENTS.md` that says when design work asks the library: in a brainstorm, when finding
  out what exists and what was tried; in a plan, before choosing a method and writing a verification; in a decision record, for the
  alternatives; and for a roadmap candidate, whether its outcome is reached somewhere. Drafting a spec has no library step. These
  rules hold only where the workbench's drafting skill allows a knowledge-search module, and the five skills give the soft counts of a
  drafting task (`docs/specs/reading.md`, "In design work"). A drafting task runs only the reads and the two owner-run calls, at your
  level, and makes its used notes and crawl requests after it; on a machine that holds no library the agent says so once and goes on
  without it. The agent loads the kb skill before its first call of that skill's commands, so that it follows the skill's steps; in a
  drafting task it runs only the news check's first command, marks the news seen after the task, and the block wins where it and a
  skill differ.
  Each skill first has the agent run `wb run kb news --project <name>` once, before its first library call of a session. That shows
  what became of the project's own crawl topics and paper requests since it last looked: a topic loaded, unserved or expired, with the
  books it brought in, a paper now in the library, a request that ended. The agent tells the user and then marks it seen with `--seen
  <cursor>`, which records the project's look in `crawl/request-looks.sqlite` in the index root and sends nothing out. The project is the
  agent's claim (`docs/specs/crawl-topics.md`, "What a project learns of its requests"). The skills:
  - `pose-a-problem`: put a problem in general terms, split it, set aside the books of its own field or keep them, as the owner asked
    (step 5 of the skill), give a reason from the matched text, read the book's card first and then a passage before relying on it,
    and before a decision rests on it, its method, conditions and limits, as step 5b of `find-a-passage` says;
  - `find-a-passage`: search by words, read the passage back and quote it with its citation (and `card` for what a book is about);
    before a decision rests on a book, read its method, its conditions and its limits with `--book` searches and reads, and say for
    each part whether it was read or not found (step 5b); and, when the work is settled, record a used note for each book whose
    passage was read with `wb run kb used add`: what it changed (`decision`, `design`, `test` or `nothing`) and how it was found.
    The other two skills point to both steps. Through the helper, `used report` and `used clear` are refused: `python3 -m kb used
    report` shows you the counts of the last 180 days, by project, by what changed and by how the book was found, and `used clear
    --before <day>` deletes old notes. The counts are agents' claims;
  - `walk-from-themes`: walk from the themes that match a problem along one kind of link, chosen with
    `--kind same-mechanism|same-problem|fit-together|alike`, to leads from other fields (or, with `alike`, from your own), read a lead's
    card first, and read them as leads and not findings, and before a decision rests on one, its book's method, conditions and limits,
    as step 5b of `find-a-passage` says;
  - `suggest-topics`: when a search found a gap, add a topic for your crawl with `wb run kb crawl-topic add`, in general words that
    name no project, person or anything private, within the bound your crawl plan sets (by default, outstanding topics that would take
    at most 3 days to serve, at most 30 in all and 15 from one project, each lasting 30 days), after listing the topics agents already
    added and renewing one rather than adding it again. Through the helper, `crawl-topic list` shows a topic's text, state (outstanding,
    loaded, unserved or fulfilled) and dates and never its project or reason (and a removed topic with no text). An agent that got what its
    project asked for marks the topic fulfilled with `crawl-topic fulfill`, which frees its place in the bound, and
    `remove` is refused: only you remove a topic, with `python3 -m kb crawl-topic remove`. `python3 -m kb crawl-status` shows every
    topic, yours and the agents', with its project, reason and weights (`docs/specs/crawl-topics.md`);
  - `ask-for-a-paper`: when the work needs one paper the library does not hold, ask your crawl for it with `wb run kb crawl-work add`, by
    its arXiv id, its DOI or its title, and see what became of it with `crawl-work list --project <name>`, which shows that project's
    requests only. A DOI or a title is sent to OpenAlex. `remove` is refused: only you remove a request, with
    `python3 -m kb crawl-work remove --id <id>`; `python3 -m kb crawl-work list` shows you all of them.

  The package must be installed again in a project before its agents get a changed skill or helper. The package finds the engine only
  through `~/.config/knowledge-base/helper.json`, which you make. For `theme-walk` its `python` needs
  numpy, and the helper follows a link to its target, so an ordinary environment's `python` (a link to a Python without numpy) is too slow.
  In short: make an environment with `python3 -m venv --copies`, install `engine/requirements.lock` into it by hash, set `python` to its
  `bin/python3.15` as a full path, and check that running that path with
  `-c 'import os, sys, numpy; print(os.path.realpath(sys.executable) == sys.executable, sys.prefix, numpy.__version__)'` prints `True`;
  check again after Homebrew changes its Python. The engine's README, "A Python with numpy for the `kb` helper", gives the two places to
  make it (one of them stops the crawl first) and why. What each argument sends: `problem-search` and `theme-walk` send the
  sub-problems or questions an agent wrote, in the clear, to your embedding model's server and nowhere else; `crawl-topic add` sends a
  topic's text, from the crawl's next run, to the query model on your server and as search words to the search services your plan has
  on; `crawl-work add` sends an identifier or a title to outside services (a DOI or a title to OpenAlex, an arXiv id to arXiv) when the
  crawl looks for the work. An agent may also write records: `crawl-topic add`, `renew` and `fulfill` write to the crawl's store of agent
  topics, `crawl-work add` to its store of requests for a paper, `used add` to the store of used notes and `news --seen` to the store of
  looks; the last two send nothing out.

  `problem-search` and `theme-walk` are owner-run, and agents are refused them in every task until you open them. In each project
  that uses the package, in this order: approve the new kb package; upgrade both kb and the workbench there (a workbench release whose
  drafting skills hold the clause for owner-run commands, or those skills allow reads only); set `wb run kb problem-search` and
  `wb run kb theme-walk` to `none` in your personal settings, once per machine, since that one file is shared by every project on it;
  re-render the project's harness; and see `wb check` say the rendering is current.
  `problem-search` and `theme-walk` have been run through the package by an agent in another of your projects, and `card` with them
  (`docs/specs/theme-walk.md`, "Reported, not measured").

Built since: a trial on problems chosen ahead that compared a keyword search of the text and of the cards, search by meaning and the problem search (the plan
`2026-11-10-trial-of-cross-field-search`; on its result you decided not to go on to judging pairs of ideas now), and an unattended crawl
that adds sources at the pace your crawl plan sets (`docs/specs/population.md`). A trial of the walk from themes on five problems you
chose was run too (the plan `2026-11-14-try-the-walk-on-the-owners-problems`): whether a wide walk adds anything over asking an ordinary
search for more came out unclear (`docs/specs/theme-walk.md`, "The agent trial was run"). Planned, not built: judging pairs of ideas that a
search returned. The roadmaps are in [docs/roadmaps/](docs/roadmaps/).

The design and its reasons are in [docs/specs/knowledge-base.md](docs/specs/knowledge-base.md).

## Quick start

Requirements: macOS (the sandbox is `sandbox-exec`) and Python 3.15, the version the engine was written and tested with. The
engine's own code uses only the standard library, except that building a weave uses numpy and the theme search uses it when it is
there, as the decision [the engine may use numpy](docs/decisions/2026-11-13-the-engine-may-use-numpy.md) allows; every other command,
and the theme search, runs without it.
Two of the converters need more:

- the article extractor needs a virtual environment built from hashes: `python3 -m venv engine/.venv`, then
  `engine/.venv/bin/python -m pip install --require-hashes --no-deps -r engine/requirements.lock`. The same lock pins numpy, which
  `python3 -m kb theme-links build` and `theme-links repair` need, for any kind of weave (`--kind same-mechanism`, the default, `--kind same-problem`, `--kind fit-together` or `--kind alike`; run them with `engine/.venv/bin/python`; a build of the second kind peaks at about 7 GB, one of the third at about 10 GB and one of alike at about 7.6 GB, so run them with other large programs closed); `theme-search` and `theme-walk` run without it, with the same results, but only with it
  fast enough for the `kb` helper's limit (300 seconds by default for the commands that ask the model server, which a caller can change with `--timeout` up to 600; the helper's local reads keep 60); no other command needs it;
- PDFs need poppler: `brew install poppler`.

Then, from `engine/`:

```sh
python3 -m kb setup /absolute/path/to/bulk /absolute/path/to/index   # once: two roots, one for books, one for the index
python3 -m kb describe-tool all      # print the entries of the tools; read them, then paste them into approved_tools in the config
python3 -m kb tools                  # whether each approved entry still matches its hashes
python3 -m kb capture-url https://example.org/some/page
python3 -m kb capture-arxiv 1706.03762
python3 -m kb process                # scan, convert and index everything that is not done
python3 -m kb search 'attention heads'
python3 -m kb read BOOK_ID 'LOCATOR_JSON' --version v1    # the text at a locator a search returned
python3 -m kb cards --book BOOK_ID   # write a card; the book text goes to the models in your config
python3 -m kb card-index             # build the catalog of cards
python3 -m kb card-vectors           # vectors of the neutral fields; their text goes to your embedding model
python3 -m kb card-search 'a problem in a few sentences' --meaning
python3 -m kb problem-search -- 'first sub-problem' 'second sub-problem'
python3 -m kb shelf-vectors --check  # the vectors of the shelves of the schema: what would go to your embedding model (nothing is sent by --check)
python3 -m kb place-propose --check  # propose a home shelf for each book still on `default`: what would go to your models (nothing is sent by --check)
python3 -m kb place-review           # go through the proposals one book at a time and answer each; needs a terminal; moves no book
python3 -m kb place-apply            # print the list of books your answers would move onto their shelves, with a digest of it; read only
python3 -m kb place-apply --digest HEX   # make exactly those moves, in your own terminal, if the list still has that digest (the last line of the list you read)
```

The model commands need a model registry in the config (`python3 -m kb models` lists it and makes no call); the section "Calling a
model" of [engine/README.md](engine/README.md) says how.

A tool runs only if you have put it on the approved list yourself; the engine prints what to put there and never does it for
you. The full description of each command, its refusals and what it does not cover is in [engine/README.md](engine/README.md).
An index written by an older version of the engine is refused, and the search says to run `python3 -m kb index` to build it again.

## Running the crawl unattended

The unattended crawl takes candidates from a queue to books on shelves in small, bounded batches, with no one at the keyboard. Starting it is your own act: nothing in this repository installs it or starts it. This is the checklist of the
supervised run, in order. Run every command from the `engine` folder (`cd engine`), as [engine/README.md](engine/README.md) does, and read it for what each command refuses.

**PDF files are off.** The crawl takes web pages and arXiv abstract pages only, unless the plan has a `[pdf]` section with `pdf_max_mb` above 0 (the default is 0; the most is 200). Then it also takes a PDF of at most that many
megabytes, scans it before it converts it, and runs the scan and the converter with at most `tool_rss_mb` of memory (default 2,048; the sandbox kills a tool above it, and a run that cannot read memory takes no PDF). The summary that
`crawl-approve` prints says which it is, in the line that begins `PDF files:`. To turn it off again, set `pdf_max_mb` to 0 and approve the plan again. Take the first PDFs under your eye: a small `pdf_max_mb`, one run by hand, and read
the books and their cards before the agent is left to run with it.

1. **Approve the plan, at a terminal.** `python3 -m kb crawl-approve` prints a plain summary of your crawl plan and a digest and changes nothing. Read it. Then `python3 -m kb crawl-approve --digest DIGEST`, with the digest from the last line, stores the approval; it needs your own terminal.
2. **A dry run.** `python3 -m kb crawl-run --dry-run` shows each check and what a run would do. It takes no lock, writes nothing and makes no request.
3. **The first run, on a small ceiling.** Set the ceilings in the plan low (for example `batch`, `fetches_per_day`, `filed_total` and `cards_per_day` of a few each) and approve it again, since any change of the plan changes its digest. Make the bytecode folder, `crawl-pycache` under the index root,
   a folder that only you can use (`mkdir -m 700 <index root>/crawl-pycache`), and run once by hand with Python told to use it: `python3 -X pycache_prefix=<index root>/crawl-pycache -m kb crawl-run`. A run refuses to start without that folder. The exit code is 0 for done (or another run is going), 3 for refused and 4 for a tripped breaker.
4. **Read the log and the report.** `python3 -m kb crawl-status` prints the state, the counters against their ceilings and the last run as one JSON object, and `python3 -m kb crawl-report` writes the day's report (every book filed, by address) and prints its path. The log is `<index root>/crawl/log/crawl-YYYY-MM-DD.jsonl`.
   Both commands only read.
5. **A tripped breaker.** A run that trips the breaker is followed by refused runs until you have read why and run `python3 -m kb crawl-clear --yes` in your own terminal. It does not remove the stop file. One cause is a model that stays down: the run keeps a clock for each model entry it uses, and a step whose model call fails asks that entry one short call before it charges a book a try, so a model that is found down does not cost the book a try; an entry that has not answered for longer than `model_down_minutes` trips the breaker, and the start of each run asks again each entry that an earlier run found down. A healthy run makes no such call.
   A public list whose download failed or was refused at three refreshes in a row is an alert in `crawl-status` and in the day's report, with its last reason; a failed list is asked again after an hour. If its stored copy should go (for example after you changed the list's address and want no trace of the old one), run `python3 -m kb crawl-list-reset <name> --yes` in your own terminal, with `phishing_domains` or `public_suffix` as the name: it removes that list's copy, its record and its attempt record, so the next run downloads it afresh, and it refuses while a run holds the run lock.
6. **The stop file.** Create a file named `crawl.stop` in the index root (`touch <index root>/crawl.stop`) and the runner stops at its next look, between requests, model calls and moves; it marks no source off. Remove the file to let runs go on.
7. **The agent.** Only when the first runs and their reports read well: `python3 -m kb crawl-schedule-text` prints the text of a launchd agent with the label `local.knowledge-base.crawl-run`, and it installs nothing and writes nothing. The agent starts one run every 900 seconds from the `engine` folder, with
   Python's bytecode folder set to the `crawl-pycache` folder of step 3 (the text names it and says to make it private, mode 700, before you install) and its own output in `crawl-agent.log` under the index root, outside the crawl's log. Pass `--python /full/path/to/python3` if launchd cannot find `python3`. The text also sets the agent's `PATH` to the folder of the `wb` that your own shell finds, followed by launchd's default path, because launchd's default path has no `wb` and the model calls need it; pass `--path /folder/that/holds/wb` to name another folder, and read the `PATH` in the text before you install it. If no `wb` is found the text says so and sets no `PATH`.
   Save the text to `~/Library/LaunchAgents/local.knowledge-base.crawl-run.plist`, read it, and install it yourself: `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.knowledge-base.crawl-run.plist`. A start while a run is going exits at once, because of the run lock. **After the agent's first firing, read `crawl-agent.log` under the index root:** a model call that cannot find `wb` is written there, and the log of the crawl says a model does not answer.
   The computer and the model server must be up for a run to work; the log says when one cannot.
8. **Stopping the agent.** `launchctl bootout gui/$(id -u)/local.knowledge-base.crawl-run` stops it from starting runs, and removing its file from `~/Library/LaunchAgents` keeps it from coming back. A run that is going stops at its next look when the stop file is there.

### Before the first run

- **The models.** Model calls need the models switched on and these tasks set in the config: `card-embed`, `place-embed`, `card-notes`, `card`, `card-check` and `place` (`card-more` is optional), and `model_pick` on in the plan if the books are to be moved. `python3 -m kb models` lists the entries, the tasks, the switch and whether the `wb` launcher is found; it makes no call. The model server answers on your network and the calls travel in the clear, so check that it is up (`wb run ask-ollama check`) before the first run: a run that cannot reach it is refused at its start (exit 3).
- **The same `wb` under the agent.** launchd gives a run its default `PATH` (`/usr/bin:/bin:/usr/sbin:/sbin`), which has no `wb`, so the text of the agent sets a `PATH` that holds the folder of the `wb` your shell finds (see step 7). Print the text with `python3 -m kb crawl-schedule-text` from the shell where `wb` works, and read the `PATH` in it. `wb` is itself a script that starts `python3`, and under the agent that is the first `python3` on the agent's `PATH` (`/usr/bin/python3` unless the folder of `wb` holds another), which may not be the Python of your shell; if the workbench needs another, give `--path` a folder that holds it. A folder name with two hyphens in a row, or a colon, is refused. It has not been tried under launchd: read `crawl-agent.log` after the first firing.
- **A small first run, by hand, with you watching** (step 3), and the dry run first (step 2). Keep the ceilings low until the report reads well.

### What to look at in the first runs

- **`crawl-report`** compares what the log says with what the queue says: kept (the books filed that no rejection names, against the queue's rows that say kept; a held book's row says kept), rejected and failed. A row that says DIFFERENT is worth reading; a healthy run says the same. It compares counts, not books, and a book filed on one day and rejected on the next differs on the first day.
- **Books that need your eye.** The report lists every book filed, by address; the books the scan held (kept as weeded, with the kinds), the books judged out (kept as weeded, with the reason and score; a page whose card has no sentence at all in its six written parts, such as a record with only metadata, is judged out after its card; a card that lost only some parts to the grounding checks is kept), the books left on `default` (the model said none fits) and the books moved by the model's pick, with their shelves. Nothing is deleted; every book is `auto_filed`, the mark that you have not reviewed it.
- **Books kept by their topic.** With `topic_keep_closeness` set, an agent topic's book that no shelf keeps but that is close to its topic waits on the `holding` shelf; the crawl makes a shelf for such books (3 close books, a finished topic, or 30 days of waiting) and moves them. With `topic_floor_closeness` set, a book of an agent topic that a shelf keeps, or that the keep rule above would keep, and whose closeness to its topic and to its test questions is under that number, is weeded with the reason `closeness to its topic <n> is under the floor <f>`. A kept book of an agent topic that is under a closeness you give can be withdrawn with `python3 -m kb withdraw-kept --below N --book ID [--book ID ...]`, which lists the books you name and writes nothing; with `--digest D`, the digest of the list you read, it withdraws exactly those books, in your own terminal. The move needs the crawl's run lock, so the crawl is stopped (the stop file) or between runs, and the list is read before the digest is given (`engine/README.md`). `crawl-status` shows how many wait and for how long, and the shelves made today (`engine/README.md`, "Books kept by their topic, and shelves made for them").
- **Signs of a model that is down.** `propose` or `card` lines that say `failed`, a book parked after failed tries, or a breaker tripped as `model_down`. The run asks the model entry that failed before it charges a book a try, so a model that is down should cost no book a try; if books are parked, read the log before clearing the breaker.
- **Signs of a run that is stuck.** `crawl-status` shows the lock, the counters against their ceilings and the last run; a run that ends by its time budget says so.

### Known limits of the first version

- **Leftovers of old captures** in the incoming folder are not swept: a capture that died after fetching can leave files there, and nothing removes them yet.
- **The card pass looks at the stop file between passes**, not inside one: a stop file can wait for the pass that is running to end.
- **A card step cut short by the time budget in every run** would give a book a card unit each run and no failed try; the daily card ceiling bounds it. It has not been seen.
- **The start of a run asks the model entries that an earlier run found down**, one short call each, before the time budget begins; a model server that hangs can hold the run for the entry's timeout.
- **Pages are converted without a memory limit** (up to the size limit of a capture); a hostile page can use a lot of memory for a while.
- **The fetches go first to the rows of the topics agents added and the crawl has not yet served**, within every ceiling, and your seed topics' side keeps `seed_share` of a day's fetches (0.2 by default); the rest go **to the topics in turn, in proportion to their weights** (core 10, exploratory 5, low 1), the oldest candidate of a topic first; **candidates found by following citations are not given a share** of each batch yet and come after every topic's candidates.
- **A redirect to a site that refuses it counts as that site's refusal, and not the resolver's that led to it** (so publishers that refuse robots do not stop `doi.org`): a hostile page could point up to three redirects a day at a strict site and stop it for the day. It costs a site's availability only, and the attacker cannot force the refusal.
- **A site can see up to twice its daily fetch limit in candidates**, because the candidates that reach it by a redirect are counted apart from its own candidates' fetches, with the same limit, and a candidate counts once however many requests it makes there (a DOI address that goes on inside a publisher is one paper); the pacing gap per site applies to every request.
- **The index folder** is checked to be a real folder that is yours and that others cannot write, but not its parent folders, and not an access list that grants write to someone else.

## Where the work stands

The table lists the plans up to 2026-11-10. The plans after it, each with its status and result, are in [docs/plans/](docs/plans/).

| Plan | What it covers | State |
|---|---|---|
| [First slice](docs/plans/2026-11-05-first-slice-capture-search-read.md) | setup, the book store, capture, scan, conversion, search and read, then the workbench package and a live walk-through | everything up to read by locator is built; the workbench package `kb` was built and installed in a scratch project (it has since gained `problem-search`, see the last row); the walk-through has had two batches (nine web pages and three papers in all) |
| [Fixes from the first walk-through](docs/plans/2026-11-06-first-walk-through-fixes.md) | page encoding, page titles, long pages indexed in pieces, large images in a PDF, converting a book again, and applying the fixes to the first four books | completed: all six fixes are committed and applied to the first four books |
| [Hardening the PDF scan](docs/plans/2026-11-06-scan-hardening.md) | no way to hide an object stream from the scan without saying so: streams behind a predictor are decoded, objects are read forward with strings and comments known, and bytes after a stream's data are reported | completed: all five increments are committed and the four books were scanned again |
| [Title safety](docs/plans/2026-11-06-title-safety.md) | one rule for a title where it is stored and where it is shown, and a citation line that a title cannot imitate | completed: all four increments are committed and the index was rebuilt |
| [Model calls](docs/plans/2026-11-07-model-calls.md) | a registry of models in the owner's config, one call through the Ollama bridge, a checked answer with a record of how it was made, and two commands | completed: all three increments are committed and one live call was made |
| [The card of a book](docs/plans/2026-11-07-card-stage.md) | the model for each kind of work set in the config, the card file kept as generations, reading a book in pieces, the `cards` and `card-show` commands, and cards for three real books | completed: all five increments are committed and cards were made for three books |
| [Two fixes from the first live run of cards](docs/plans/2026-11-07-card-live-run-fixes.md) | a flat conversion no longer makes a card partial, and a model answer refused for its shape is kept aside in a file | completed: both increments are committed |
| [Searching the cards by keyword](docs/plans/2026-11-07-card-catalog.md) | a catalog of the cards built from the book folders, a keyword search of it with a summary side, a neutral side and a named book, and the `card-index` and `card-search` commands | completed: all three increments are committed and the three real cards were indexed and searched |
| [Scan false alarms](docs/plans/2026-11-06-scan-false-alarms.md) | ordinary figure-heavy PDFs no longer get a false "scripts" or "incomplete" alarm | completed |
| [Close the deferred items of the PDF scan](docs/plans/2026-11-07-scan-deferred-items.md) | a bound on memory for hostile name escapes, the file-attachment caveat, one ceiling for match counts, and no false "incomplete" for data that only looks compressed | completed |
| [Making the cards accurate](docs/plans/2026-11-07-card-grounding.md) | notes with verified quotes, items marked stated or inferred, a second model that confirms support, and a measured accuracy | completed |
| [A trial of whether the cards help](docs/plans/2026-11-07-card-trial.md) | the search of the cards compared with the search of the full text on questions you chose, and a report on the cards themselves | completed |
| [Card lists that follow the book](docs/plans/2026-11-08-card-lists-that-follow-the-book.md) | one more round by a second model for a list that was cut off or lost most of its items, and reading a long book in every piece | completed |
| [Cards for the library, one model at a time](docs/plans/2026-11-08-cards-for-the-library-one-model-at-a-time.md) | one run that makes a grounded card with a neutral description for every book without one, works through the models one at a time, and can be stopped and started again | completed: 79 books have a card |
| [Ground the summary and the neutral fields](docs/plans/2026-11-09-ground-the-summary-and-neutral-fields.md) | the summary and the neutral fields as sentences that each cite and carry a mark | built and measured on nine books; the supported share did not rise enough, so the old form was not replaced and the library was not carded again |
| [Check each clause of a sentence](docs/plans/2026-11-09-check-each-clause-of-a-sentence.md) | cut a sentence back to the clauses its notes support | stopped after the first increment: the check cut or dropped more supported sentences than the plan allowed |
| [Search the neutral descriptions by meaning](docs/plans/2026-11-09-search-the-neutral-descriptions-by-meaning.md) | vectors of three neutral fields, `card-vectors` and `card-search --meaning`, a security review, and a comparison of three embedding models | completed; the library keeps `qwen3-embedding:4b` |
| [A query prefix for embedding models](docs/plans/2026-11-09-query-prefix-for-embedding-models.md) | an instruction before the query, recorded with the vectors | completed: on eight searches 12 of 18 expected books ranked higher, 5 the same and 1 lower |
| [Pose a problem to the search by meaning](docs/plans/2026-11-10-pose-a-problem-to-the-search-by-meaning.md) | `problem-search` in the engine and in the `kb` package, the `pose-a-problem` skill, and one live run | completed: all four increments are committed and the helper ran once, in 3.2 seconds |

Each increment of a plan is one verified, reviewed local commit. A plan needs the owner's approval before anything is built, and
the plan, not the conversation, is the record of what was done and checked.

## Development

Tests are run from the repository root. The conversion, search and read tests use the pinned environment:

```sh
python3 -m unittest engine.tests.test_setup engine.tests.test_store engine.tests.test_stages engine.tests.test_textutil \
    engine.tests.test_capture_url engine.tests.test_capture_arxiv engine.tests.test_scan engine.tests.test_convert_run
engine/.venv/bin/python -m unittest engine.tests.test_convert engine.tests.test_search engine.tests.test_read
python3 -W error::ResourceWarning -m unittest engine.tests.test_card engine.tests.test_catalog engine.tests.test_models \
    engine.tests.test_vectors engine.tests.test_problem
KB_WORKBENCH_CHECKOUT=/path/to/a/workbench/checkout python3 -m unittest engine.tests.test_package   # skipped without the variable
```

The soak of the unattended crawl (simulated days on temporary libraries, with no network and no model) is `python3 -B -W error::ResourceWarning -m unittest engine.tests.test_crawlsoak`: it takes about 2 minutes on Linux, the long-span method alone about 67 seconds.

The documents and plans are checked with the workbench:

```sh
wb check
wb run code-work check
```

Project conventions for people and coding agents are in [AGENTS.md](AGENTS.md).

| Path | Contents |
|---|---|
| `engine/` | The engine (`engine/kb/`), its tests (`engine/tests/`) and its own README with every command |
| `docs/` | Project documents, indexed in [docs/README.md](docs/README.md): specs, decisions, plans, roadmaps and references |
| `.workbench/` | The project workbench's modules and records for this project, managed by the workbench and not edited by hand |

## Documentation

All project documents are indexed in [docs/README.md](docs/README.md). The decision that the knowledge base is a standalone
project with a thin workbench package is
[docs/decisions/2026-11-04-knowledge-base-is-a-standalone-package.md](docs/decisions/2026-11-04-knowledge-base-is-a-standalone-package.md).

## Contributing

This is a personal project. Changes follow [AGENTS.md](AGENTS.md): small and reviewable, with a plan approved by the owner before
implementation.

## Security

The library holds and parses untrusted content, and the engine is built on that assumption:

- a captured file is never changed, and every tool that reads it runs only if you approved its exact program and scripts by hash,
  inside a sandbox with no network and no access to your config, library or home folder;
- what a tool hands back is checked in full before it is used, and text from outside is cleaned of control, direction and hidden
  characters and is flagged as untrusted wherever it is shown;
- each increment is reviewed independently before it is committed, and the parts that take untrusted input (capture, the tool
  runner and scan, conversion, search and read) have each had a security review whose findings and fixes are recorded in the
  plan's Result;
- an agent in another project may read, may write its own records (crawl topics, paper requests, used notes and its looks at the
  news), and sends text out through `problem-search` and `theme-walk`, which are owner-run at the level you set, and through its crawl
  requests: the sub-problems or questions it wrote go, over plain HTTP, to the embedding model that your config names (on your network,
  in the clear), a topic goes to the query model and as search words to outside search services, and a paper request's identifier or
  title to outside services. The helper finds the engine and the workbench launcher only in a settings file that is yours alone.
  Nothing checks those texts for private text, and the server is trusted.

Limits that are known and documented in [engine/README.md](engine/README.md): the sandbox is macOS only, and `sandbox-exec` is
deprecated by Apple; memory is not limited; a title or a text can still carry misleading words that no cleaning removes, which is
why a result is flagged untrusted as a whole. Rights and legality of what you capture are yours; the tool does not judge them.

## License

MIT. See [LICENSE](LICENSE).
