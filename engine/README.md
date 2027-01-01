# Engine

The knowledge-base engine, a standalone Python program. It holds the library on disk. It does not depend on the project
workbench except for model calls, which this first slice does not make. The design is in
[`docs/specs/`](../docs/specs/README.md) and the build plan is
[`docs/plans/2026-11-05-first-slice-capture-search-read.md`](../docs/plans/2026-11-05-first-slice-capture-search-read.md).

The engine sets up a library, captures web pages and arXiv papers, scans them, converts them to text, indexes the text, searches
it by keyword and reads a passage back by locator. Requirements: Python 3.15 (the version it was written and tested with); the engine itself uses only the standard library, except that building a weave uses numpy (the decision `docs/decisions/2026-11-13-the-engine-may-use-numpy.md` allows numpy where it helps, first to build the weaves; only `kb/weave.py` and the search by meaning of the themes in `kb/themevectors.py` (used by `theme-search` and `theme-walk`) import it, inside the functions that need it, so that every other command runs without it, and those two run without it too, slowly, with the same results; it is pinned by hash in `engine/requirements.lock`, in the same environment as the packages below, and
only `theme-links build` and `theme-links repair` need it). Two
of the converters need more, and the conversion section below says what: the pinned packages in `engine/.venv` for the article
extractor, and poppler for PDFs.

## Run the tests

From the repository root:

```sh
python3 -m unittest engine.tests.test_setup engine.tests.test_store engine.tests.test_stages engine.tests.test_textutil \
    engine.tests.test_capture_url engine.tests.test_capture_arxiv engine.tests.test_scan engine.tests.test_convert_run engine.tests.test_shelfschema engine.tests.test_shelfbuild engine.tests.test_shelfmatch
engine/.venv/bin/python -m unittest engine.tests.test_convert engine.tests.test_search engine.tests.test_read   # these use the pinned environment
```

## Set up a library

A library has two roots, chosen once: a bulk root for books and an index root for the search index. The owner-only config goes
to `~/.config/knowledge-base/config.json` (mode 600), outside both roots. Set the environment variable `KB_CONFIG_DIR` to use
another folder, as the tests do.

```sh
cd engine
python3 -m kb setup /absolute/path/to/bulk /absolute/path/to/index
python3 -m kb check
```

- `setup` prints `{"library_id": "..."}`. It writes a marker file with the id into the bulk root, records the bulk root's
  device in the config, and creates the index root. Running it again with the same roots changes nothing.
- It refuses, with `refused: <reason>` and exit code 2: a relative path, a symlink in a root's path, the same folder for both
  roots, a bulk root that holds another library's marker, a second library with other roots, and a bulk root on the main disk
  unless you pass `--allow-main-disk`.
- The first setup that creates a library also prints a one-line notice on the error stream that rights and legality are the
  owner's responsibility. The tool does not judge them. A repeated setup, a refusal and `check` print no notice.
- Roots that differ only in letter case count as the same folder. If setup fails part way, it removes the files it wrote, so
  running it again works. A system error such as a permission failure prints `failed: <reason>` and exits with code 1.
- `check` is the guard that runs before any later write. It refuses when the bulk root or index root is not reachable or has
  become a symlink, the marker is missing or holds another id, the bulk root is on a different device than at setup, or it is on
  the main disk and setup did not allow that.
- The config is read only if it is a plain file (never a symlink) owned by you with mode 600, in a directory that others cannot
  write.

## The book store

`kb.store.Store.open()` opens the library named by the config; opening to write runs the write guard first. A book is stored
under the bulk root as `books/<last two characters of its id>/<id>/`:

| Path | Contents |
|---|---|
| `book.json` | The root file: id, library id, title, authors, year, kind, language, identity keys, shelf, date added, state, current version |
| `v/<version>/version.json`, `stages.json` | Small mutable files, rewritten with a temporary file and a rename |
| `v/<version>/original/` | The source as captured: its files and a `payload.json` with the sha256 and size of each |
| `v/<version>/derived/<tool>/<n>/` | A tool's output, one folder per generation |

- A book id is a ULID: 26 characters that sort by time. The shelf is a field of the root file, so a reshelve moves no bytes.
- A payload is built in `incoming/` inside the bulk root, re-read from disk and checked against its hash list, renamed into
  place in one step and marked read-only. A folder left in `incoming/` by a crash is never read as a book or a payload.
  Filing a payload that already exists is refused.
- `stages.json` holds the stages found, fetched, scanned, converted and indexed, each pending, done, failed or skipped. A stage
  cannot be done before its inputs are, a failure needs a reason, and a done stage is not run or changed again.
  `stages.reconcile` handles a stop between filing a payload and marking its stage. It calls `Store.adopt_payload`, which checks
  the filed payload against its hash list, marks it read-only if the stop came before that, and brings the version file (the
  payload list and the primary file, both kept in the hash list) up to date. Then the stage is marked done. A payload that
  fails its check marks the stage failed with the reason, and a payload whose stage inputs are not ready is left alone
  (`blocked`). Nothing here overwrites a payload.
- Nothing here takes a lock. Two programs changing the same book at the same time are not supported yet.

## Capturing any address

```sh
cd engine
python3 -m kb capture https://example.org/some/page          # a page, a PDF, a plain text or a Markdown file
python3 -m kb capture https://arxiv.org/abs/2101.00001       # an arXiv paper
python3 -m kb capture https://github.com/owner/repo          # a GitHub repository, as its archive at a commit
```

The fetcher that claims the address takes it (`docs/specs/fetchers.md`): `arxiv` for a paper of arXiv (an `/abs/` or `/pdf/` address on `arxiv.org`, any host
under `.arxiv.org` such as `de.arxiv.org`, or `xxx.lanl.gov`; the version the address names, as `2101.00001v1`, is the one captured, and with none the latest),
`github-repo` for a repository root, and `web` for everything else. It prints one JSON line with the capture's own fields and `fetcher`, and exits 0 on `filed`, `held` or `duplicate`, 1 on `failed` (the reason is
recorded in the book, and a run again retries into it) and 2 on a refusal, before or during the fetch, which records nothing.

- **One policy for every fetcher.** The honest generic user agent, whatever the crawl plan's `user_agent` says; the crawl plan's pacing (`min_gap_s`, `jitter`,
  and `min_gap_arxiv_s` for arXiv); and on every hop the stop file, the owner's blacklist and the stored copies of the public lists, as the crawl checks them,
  with the hosts another fetcher holds. The plan is `crawl-plan.txt` in the config folder; with none, the spec's defaults, and the blacklist and allow file are
  looked for in the config folder. The lists are not downloaded here: with no stored copy (the crawl's lists step stores them), only the blacklist applies and the
  output says `"lists": "owner blacklist only"`. When the plan turns URLhaus recent mode on, the URLs the crawl kept from it are checked too (their saved state
  is read; the key is not, and nothing is asked of URLhaus). The plan and the allow file read are the current files, not the copies `crawl-approve` approved. The
  pacing spaces the requests of one run of the command; it does not wait for a crawl running at the same time, or for another run of the command.
- **Sizes**, in MiB and KiB as in the crawl plan: `--page-max-mb` (20), `--pdf-max-mb` (50), `--text-max-kb` (2048, at most the page limit) and `--repo-max-mb`
  (50). A request's cap is the larger of the page and PDF limits. A value of 0 turns that kind off: a PDF or a text is then refused, an arXiv address is refused,
  and a repository root is taken as a page. `--timeout` and `--total-timeout` are as for `capture-url`; `--allow-private` allows this machine and private networks.
- **Liquipedia's wikis** (`https://liquipedia.net/<wiki>/<title>`) are taken only by the fetcher `liquipedia-api`, through the site's API,
  with the git `user.name` and `user.email` of this checkout in the User-Agent its terms require (and sent to no other site); without both,
  nothing is asked. It keeps to one request per 2 seconds and one parse per 30 across processes, and files the page as `page.html` with the
  API's answer as `api.json` (licence CC-BY-SA 3.0, attribution Liquipedia). Every other address of `liquipedia.net` is refused.
- **A fetcher that waits to be named** (`named_only`) is taken here whatever the crawl plan says. The crawl, and the add of an agent's request by address, take
  it only while the plan's `fetchers` key, in `[fetchers]`, names it, and otherwise end the row, or refuse the request, with "the crawl plan does not turn this
  fetcher on". The key is empty by default and may name only such fetchers; `crawl-approve` shows the names. No fetcher of today waits to be named.
- **What it refuses that `capture-url` takes:** an address in a form with no canonical form, such as a host label with an underscore or a port other than the
  scheme's default; and a response of a type the policy does not take (`capture-url` records that as a failed book instead).
- **What it takes that `capture-url` does not:** PDFs, plain text and Markdown, and repositories. They are filed even where the conversion sandbox cannot limit a
  tool's memory; `kb process` then says why a book stays unconverted.
- A repository root the library already holds as a page (from `capture-url`) is answered `duplicate`, and the archive is not taken. The arXiv fetcher drops a
  version named in an address (`…/abs/2101.00001v1` takes the latest); `capture-arxiv 2101.00001v1` takes v1.
- Every version a fetcher files records the fetcher's name in its source (`fetcher`), and so does every crawl `fetch` line in the log.

## Capturing a web page

```sh
cd engine
python3 -m kb capture-url https://example.org/some/page
```

It prints one JSON line with a `status`: `filed` (fetched and stored), `held` (the library already holds that address, so
nothing was downloaded), `duplicate` (fetched, but the same final address or the same bytes are already held, so a sighting
is added to the existing book) or `failed` (the reason is recorded; running the command again retries into the same book and
exits with code 1 on failure).

- One plain GET: an honest user agent, no cookies or credentials, the page asked for unencoded, at most 5 redirects, only to
  http and https, a size cap (`--max-bytes`, default 20 MB), a timeout for each read (`--timeout`) and a deadline for the
  whole fetch (`--total-timeout`, which also covers connecting and the headers). Only HTML pages are taken: another content
  type is refused, and so is a response that arrives encoded (gzip and the like, in any of its headers), because none was
  asked for. A page that ends before its declared length is refused too, and so is a `Content-Length` that is not plain digits
  or that conflicts with another, and a body that is compressed or binary under a page's name.
- The page is stored unchanged in `original/page.html`. The version file records the address asked for, the final address
  after redirects, the retrieval date, the HTTP status, a short list of response headers (never cookies) and the sha256.
- An address with a user name or password is refused, so no secret is stored, and so is a host written with percent escapes
  (urllib decodes them when it connects, so a check on the written form would not see what they spell). Addresses on this
  machine or a private network are refused too, and so are redirects to them, unless you pass `--allow-private`. The check and
  the connection are one step: the name is looked up by the connection itself, every answer must be a public address, and the
  connection goes to one of the addresses that was checked, so a name that answers differently the second time cannot send it
  elsewhere, and a name that cannot be looked up is not fetched. An IPv6 address that carries an IPv4 one (mapped, compatible,
  NAT64 or 6to4) is judged by the address inside it, and Teredo, site-local and NAT64-local ranges are refused. Public hosts on
  any port are allowed.
- A book's identity keys are its address (`url`), other addresses it has been seen at (`url_alias`) and the hashes of its raw
  bytes (`sha256`). An index of them in the index root (`identity.sqlite`) is looked up before a download and can be rebuilt
  from the books. A book's `events.jsonl` is its append-only log (`found`, `filed`, `sighting`).
- A capture that stopped half way is resumed by the next call for the same address, from the filed copy if there is one,
  without downloading it again. The overall deadline runs the fetch in a thread and, when time is up, closes the sockets it
  opened, so a server that trickles its answer cannot keep the thread alive. A name lookup that is stuck in the system resolver
  cannot be cut and ends when the resolver gives up. The reason recorded for a failed fetch is cleaned of control and direction
  characters, because it can carry text the server chose.
- A page that turns out to be one the library holds is a sighting on that book. A different page at a held address is also
  recorded as a sighting, not as a new version: comparing the text of versions comes later.
- Nothing downloaded is parsed here. Conversion comes later.

## Capturing an arXiv paper

```sh
cd engine
python3 -m kb capture-arxiv 2101.00001v2     # one version
python3 -m kb capture-arxiv 2101.00001       # the latest version
```

An id is the new form (`2101.00001`, with an optional `v2`) or the old form (`cs/0112017`, `math.GT/0309136v2`), with an
optional `arXiv:` in front. Whitespace and anything else is refused before any request. The output has the same `status` as
`capture-url`: `filed`, `held` or `failed`.

- A paper is a book and each arXiv version is a version of it. The file is stored unchanged as `original/paper.pdf`. The
  book's title, authors and year come from arXiv's own record and follow the current version, which is the newest label that
  was fetched (not the last one filed). The arXiv id and the hash of each file are identity keys.
- A version already stored is held without any request at all. With no version in the id, the metadata is asked for first to
  learn the latest label, and the file is downloaded only if that version is not stored.
- The metadata answer is untrusted text: it is size-capped, refused unless it is plain UTF-8 (a UTF-16 answer could hide an
  entity declaration from the check), refused if it declares entities (`DOCTYPE` or `ENTITY`), and then parsed with the
  standard library. Its title, authors, abstract, categories and DOI are cleaned (whitespace collapsed; control,
  direction-mark and zero-width characters removed), bounded and checked before they are stored in the version file. Digits
  from other scripts are not accepted in ids, years or DOIs. The file must have a PDF content type and start with `%PDF-`.
- A DOI comes from that untrusted answer, so it is kept in the version's source record as a claim and is not an identity key
  or an index entry: a hostile answer could otherwise claim a DOI before the real paper does. The arXiv id decides which book a
  paper belongs to.
- Every title the store files, from any source (an arXiv record, a page, a later import), is made by one rule, `textutil.title`: it
  is cleaned and cut to 500 characters like other text from outside, and it is empty when its letters hold the words of an
  untrusted-text marker (see the page title under Conversion for what is folded and what is not). `Store.create_book` and
  `Store.set_metadata` apply it, and so does the arXiv parser, so the book's title and the version's `source` record agree. A true title that holds both words side by side (a paper about "untrusted text") is stored empty too,
  because the guard cannot tell it from an imitation; an arXiv book has no second source to fill it, a web page does.
- The book's title, authors and year are copied from the current version once, and the version they came from is noted in
  the root file, so an edit of them is not undone by a later request; a newer version replaces them. The default API
  address is https, which has not been tried against the real service.
- The two address prefixes are settings (`--api-base`, `--pdf-base`), so a mirror or a test server can be used. They get the
  same checks as any address: http or https only, no credentials, and no private or local host unless `--allow-private`.
- A withdrawal flag is not read yet.

## Loading PDF files from your disk

```sh
cd engine
python3 -m kb capture-file '/path/to/folder'
python3 -m kb capture-file '/path/to/one.pdf' '/path/to/another-folder' --max-bytes 50000000
python3 -m kb process        # then scan, convert and index the new books
```

Each path is a file, or a folder whose `.pdf` files (any case, directly inside it; not its subfolders) are taken in name order.
It prints one JSON line for each file (`filed`, `duplicate`, `refused` or `skipped`, with the cleaned name of the file and, for a book, its id) and a last line `filed N, duplicate N, refused N, skipped N`. A refused file is also named on the standard error, and the exit code is 1 if any was refused (2 if the whole call was refused: a limit below 1, another run holding the lock, a crawl run holding the run lock, or an empty book left by a stopped run that cannot be set aside).

- A file is read as bytes and never parsed. It is opened without following a link, must be a regular file of at most `--max-bytes` (default 100 MB) and must begin `%PDF-`. It is filed as a book of the kind `paper` on the shelf `default`, as your own book (not marked as the crawl's, so the crawl never moves it), with the file as `original/paper.pdf` and its sha256 as an identity key.
- A file whose bytes the library already holds is a `duplicate`: nothing is filed, and the line names the book. Two runs at once are kept apart by a lock; a run that was stopped is finished by the next run of the same files.
- The title and the name shown are one cleaned form of the file name without `.pdf` (control and direction characters removed, at most 200 characters). The path of a file or a folder is stored and shown nowhere: only cleaned names are shown. A folder that cannot be read is one refused line with its own cleaned name. A folder given as a link is followed (you named it); a link inside a folder is not, and is refused if it is named `.pdf`. Zip files and other kinds of file are skipped: unpack them first.
- It also takes the crawl's run lock, and is refused while a crawl run holds it: write the stop file, wait for the run to end, then run it again. At its start it sets aside an empty book that a stopped run left before its hash was claimed. One rare case can still leave a duplicate book: the same bytes captured by an address command during a load.

## Approved tools, the sandbox and the scan

The engine runs a program on a captured file only if you have put it on the list. The list is `approved_tools` in your config
(`~/.config/knowledge-base/config.json`, mode 600). Nothing in the engine writes to it, and a config that is not owner-only is
refused. An entry names a tool and its exact version, the program (by its real path, not a link), the sha256 of that program and
of every script it runs, the folders it may read besides its input, the formats it may be used on, and its time and output limits.
A program or script that differs from its recorded hash is refused.

To put the scan tool that ships with the engine on the list:

```sh
cd engine
python3 -m kb describe-tool     # prints the entry; read it, in particular the program path and the readable folder,
                                # then paste it into the approved_tools list in the config
python3 -m kb tools             # lists what is on the list and whether each entry still matches its hashes
```

`describe-tool` and `tools` only read. A tool on the list runs like this (`kb/convert_run.py`):

- It is started under `sandbox-exec` with a profile that denies everything and then allows only: running that one program,
  reading system libraries, its runtime folders, its pinned scripts and its input folder, and writing in its own output folder.
  It has no network, cannot start or signal another program, and cannot read the config, the library or your home folder.
  Tests run hostile tools under this profile and check each of those, and they fail when the profile is replaced by an allow-all one.
- It runs with an empty environment, no standard input, a time limit, a file-size limit and an output limit (bytes, 200 files,
  100 folders, 8 levels deep), in its own process group that is killed whole when it overruns. Its output folder is inventoried
  without following links while it runs, so a tool cannot hide data by locking its own folders: a folder that cannot be listed
  stops it, and removal restores the modes and clears the file flags first (the profile also denies setting flags). Its output
  must be plain files with plain names (letters, digits, dot, dash and underscore); a link, a pipe or any other name is refused.
  What it wrote to standard error, and any name it chose, is cleaned or quoted before it appears in a message, and called
  untrusted.
- A small watchdog process, outside the sandbox, is started beside the tool. If the engine dies, however it dies, or the tool is
  still running ten seconds after its limit, the watchdog kills the tool's process group, so a tool cannot outlive the engine.
- Its output is read back, filed as a derived payload through the incoming area (`derived/<tool>/<n>/`) and marked untrusted.
- Not covered: memory is not limited (macOS does not enforce it); the profile lets a tool see whether a path exists, though not
  read it; `sandbox-exec` is deprecated by Apple but ships with macOS; a program could be swapped between the hash check and the
  start of the run by someone who can already write where it lives, and the runtime folder (the Python install) is not pinned,
  only the program and the scripts are. `reads` and pinned files are your decision: the engine refuses one that covers or lies
  inside the config, the library or your home folder, or is the whole disk, comparing paths without regard to letter case or
  Unicode form, because the default macOS volume ignores both.

The scan (`kb/scan.py`, `kb/scan_tool.py`) is the first tool. It runs under `python -I -S`, so nothing in the runtime folder runs
at start-up. It looks at the stored original and not at what it says: in a PDF for encryption, scripts, embedded files, launch
actions and XFA forms (also inside compressed streams, and for names written with `#xx` escapes), in a page for script elements,
event-handler attributes, `javascript:`, `vbscript:` and `data:text/html` addresses, a meta refresh, frames and objects, and text
hidden by the `hidden` attribute or an inline style. A repository's archive (`repo.tar.gz`, the format `repository`, from 0.0.11) is read as a
stream with its own gzip and tar readers and never unpacked: an absolute or `..` path, a member outside the one top folder, a special member, too
many members (20,000) or unpacked bytes (500 MB), a ratio over 100 to 1 past the first 10 MB, a header over 64 KB, a gzip stream or a tar that is
not whole and alone, and running out of time are each an `archive_` kind, which the crawl holds whatever its plan lists; links are counted and never
followed; the README in the top folder and the text files under `docs/` or `doc/` (up to 200 files and 2 MB) go through the text scan. It runs
under the memory limit of a PDF. It records counts and fixed sentences as caveats on the version, never text
from the file. They never stop a book being filed. A count is written up to 1,000,000: a file with more matches gives 1,000,000, which
means "at least that many", and the reader of the scan's output takes no larger number. A scan that cannot run marks the stage failed with the reason.

**No caveat does not mean the file is safe.** It is a pattern scan and not a PDF reader, and it says only what it found. It reads
the file forward, object by object (below), takes the whole dictionary of each stream, decodes deflate, ASCII85 and hex filters (also layered),
and reports `scan_incomplete` for anything it could not read: a filter it does not decode (LZW, run-length, crypt), a predictor
it does not undo or parameters it cannot read with certainty (below), deflate data that is damaged, cut short or compressed again inside (what comes out begins like a zlib stream of any window size and a trial decode of its first 16 bytes does not fail: random pixels or a font that only begin like a header are not that), a filter
declared that it did not tie to a stream it read, or a file or page larger than its limits. A deflate image stream that says it
is an image (its dictionary holds `/Subtype /Image`, and `/Type /XObject` wherever a type is given and at least once, and none of
the keys that an object stream or a cross-reference stream cannot be read without: `/N`, `/First`, `/Extends`, `/W`, `/Size`,
`/Index`; the scan does not parse dictionaries, so the words may sit in a string or a nested dictionary, and a dictionary can say
what it likes, but a real container cannot leave those keys out) and holds more than two million bytes once decoded
is not called incomplete, because a large figure is not where a script is: it is counted as `large_image_streams`, and the first
two million bytes of it are scanned like any stream. Only when deflate is the one and last of its filters, so that nothing after
it was left undone, when the dictionary names a filter once (a second `/Filter` might be the real list), and when what comes out
does not begin like deflate data of any window size, and when its bytes do not hold the word `stream` (an honest compressed image
never does; a file that hides a stream marker in a string, so that the scan takes the bytes of two streams for one, does). An
object stream or a cross-reference stream cannot pass as an image, by carrying the words or by forging its type; an image may leave out
its `/Type` (the format makes it optional), and one that gives a type other than `/XObject` is not an image. **What this leaves:** a script placed after the
first two million bytes of a stream that only claims to be an image (an XObject with `/Subtype /Image`) is reported as a large
image and not as a script, which is why the caveat says that code after the first part would not be found. A damaged image, one
in a filter the scan does not read, one with other filters after deflate, one that is compressed again inside, and images beyond
the limit on the work the scan does on what it decodes (see below), are still `scan_incomplete`. **Limits.** The scan decodes at most 2,000,000 bytes of one stream, 500,000 streams and 2,500 million units of work on what it
decodes in all, reads through at most 8 filters on one stream (each layer is a decode, and only the last one's output is charged: a
longer chain is `scan_incomplete`), and undoes a predictor over at most 20 million bytes in a file (that work is slow Python: 0.15 s a
megabyte with Paeth rows). Every filter that comes after a deflate costs 20 units for each byte it reads, because its output may be nothing (a
layer of two million bytes of empty deflate blocks takes 0.1 s and gives no bytes; ASCII85 or hex first, as in old files, is not
charged: it is bounded by the stream), and the scan stops between streams after 25
seconds, as `scan_incomplete` (the sandbox ends it at 60). A unit is a byte, a `#` costs 135 units more and a `/` 35 more: a piece of nothing but escapes takes thirty
times as long to unescape as ordinary text, and one that is all matches ten times as long to collect, so the limit holds the time to
some ten seconds whatever the content (the worst of the pieces measured took 3.8 ns a unit; a 50 MB file of escapes, of matches, of
Paeth-predicted figures, of large images, of tiny streams and of expanding streams was measured at 12 s at most and 180 MB at most). A
file past the limit on streams or work is `scan_incomplete`. When the predictor budget is spent, a picture is not an incomplete scan
(pictures with PNG predictors are common): what was decoded before the predictor is read, and the picture is counted in
`large_image_streams`, of which only the first part was checked; a stream that is not a picture (an object stream behind a
predictor) is `scan_incomplete`. What each piece matches is counted as the matches come and the piece is dropped, so memory does not
grow with the number of figures or of matches.
**Predictors.** A stream is
decoded whatever its dictionary says it is, and its predictor is undone before it is read: the PNG predictors (10 to 15; each row
says its own filter, so the number does not matter) and the TIFF predictor (2, at 8 bits), with the colours, bits and columns in the
parameters (the defaults where they are not given). A real viewer reads an object stream through a predictor, so a dictionary that
says `/Type /XRef` or `/Subtype /Image` is not taken at its word and its stream skipped, as it was before. Anything else is
`scan_incomplete`, never a skip and never a guess: another predictor, bits or colours that make no sense, a row type that is no PNG
filter, a row longer than four million bytes, more than two million passes over rows of predicted data in a file (a row is charged one for each byte of a pixel, so that wide
pixels cannot make a cheap file slow), and parameters that are a
reference, given twice, not a whole number, not direct, or more entries than filters. What was decoded before a predictor that could not
be undone is still read for the patterns, and so are the bytes from before a predictor that was undone, because the scan reads a
dictionary as text and a decoy `/DecodeParms` in a string would otherwise make it undo a predictor that a viewer never applies. The structure of a dictionary is read from its text with `#xx` read as the letter it spells, except where that letter is white
space, a delimiter, `%` or `#` itself: `/A#3E#3E` is one name, not a name and the end of a dictionary, and a reader that turned it
into the brackets would see a structure no viewer sees. A comment (`%`) in the parameters is
`scan_incomplete`, because a comment can hold the brackets that end the dictionary or sit between a number and `0 R`, and a number that
runs into letters or a hash is not a number; and a list of filters that holds anything but names (a comment, a string, an array, a
number, an escaped bracket) is `scan_incomplete` too, because the list read ends at the first bracket the text shows, which any of
those can put before the real end. A dictionary with more than one `/Filter` key is `scan_incomplete` too: the text is read without knowing strings, so a decoy
in a string could say an image codec, which the scan does not look into, ahead of the real filter. A picture with a predictor counts against the scan's limits on streams, work and bytes undone, as any stream does (a test builds twenty
figures of 950,000 bytes and 1,500 and 2,500 small ones that give no caveat).
**Where a match sits.** The patterns (`/JS`, `/JavaScript`, `/Launch` and the others) are three to eleven bytes, and in the compressed
bytes and the pixels of a large file they turn up by chance, or are spelled by a flat patch of one colour (#2F4A53 is `/JS`). So a
match is named by where it sits. The **binary places** are the raw and the decoded bytes of an image (a stream with `/Subtype
/Image` and none of the keys of a container, whatever its `/Type`), the raw bytes of a stream with an image codec (`DCTDecode`,
`JPXDecode`, `CCITTFaxDecode`, `JBIG2Decode`), the raw and the decoded bytes of a **font program** (a stream with `/Length1`, none of the
keys of a container, no `/Type` of `ObjStm` or `XRef`, and neither the word `stream` nor the three bytes `obj` in its bytes (in any spelling: a stream that lacks its own `endstream` swallows
the next objects, and every object header and end holds `obj`; a picture has no such refusal, as before); the key can be written into any stream, as
`/Subtype /Image` can, so the safety rests on those refusals and not on the key), and the raw bytes of a stream the scan decoded (to its
end, or as far as its limits allowed, and, for a picture or a font program, also when it was damaged or cut short, which is still
reported as not read to the end); every other place (the file outside streams, a stream dictionary, an unfiltered stream that is neither
a picture nor a font program, the decoded content of a stream
that is not a picture, such as an object stream, and the bytes of a stream the scan could not decode or did not reach) is a **text
place**. A match in a text place is reported as its own kind. A match in a binary place is too if it has **the
shape of a use**: the twelve bytes before it (after escapes are undone) are printable ASCII or white space other than a null, as in a dictionary, and the
byte after it is white space, `(` or `<` (the start of its value; a digit cannot follow, it would continue the name; a slash, `>` or `[`
does not count, which is what keeps a flat patch of the colour that spells `/JS` weak). Any other match in a binary place is
counted in **`pattern_in_binary_data`**: "usually a coincidence, and not read as a viewer would". Nothing is dropped: the two
counts together are what the scan counted before. The start of the data counts as printable and the end of it is not a value start;
neighbouring streams do not lend each other a shape. What this leaves: a real action placed in image bytes behind bytes that are
not syntax (a stream extent that a viewer does not see the way the scan does), or written compactly with no white space after the
name (`<</S/Launch/F(x)>>`), is reported under the weaker name, never as nothing. The extent is the case to know: the scan ends a
stream at its first `endstream` and a viewer goes by `/Length`, so a real object stream whose data holds a fake stream header (in a
string) is read as two streams, and its actions as the bytes of the second; if that one has the key of a picture (`/Subtype /Image`) or
of a font program (`/Length1`), they are reported under the weaker name. A test records it (`FontProgramTest`); a reader that went by
`/Length`, direct and indirect, would close it for both, and is not built. And an object swallowed by a font stream that has no
`obj` in it at all (an object header is what a viewer reads it by) is a binary place too;
and a flat patch of the colour that spells a pattern, followed by a byte that begins a value, keeps its own kind (the end of such a
patch is a space or a black pixel only by luck).
**How it finds a stream.** The scan reads the file forward. In the space between objects it looks for an `N G obj` header (and for
`trailer`); from a header it reads the object's value with a reader that knows literal strings (nesting, escapes, octal), hex
strings, comments, names, arrays and dictionaries, takes the exact text of the dictionary, and, if the word `stream` and a line end
follow, the data up to the first `endstream`. So a bracket, the word `stream` or `endstream`, or text that looks like an object
inside a string or a comment of a dictionary is part of that string and no longer steers the scan (it used to: a string holding a
fake `>>`, `stream` and a small deflate stream made the scan read the fake one and take the real stream for part of it, and an
object stream with a script in it gave no caveat at all). It is `scan_incomplete` when the scan cannot account for something: the
word `stream` and a line end where no object it read is (in the space between objects, not in a string or in data); an object it
cannot read to its end, or whose brackets nest more than 100 deep, or whose value is the next object's header; an object value or
stream dictionary that holds the word `obj` or `endobj` (every object header holds `obj`, however its numbers are written, and a
viewer does not need an `endobj`: this is what a real object swallowed into a string looks like); a stream dictionary longer than
16,384 bytes; a stream with no `endstream` or with the word `stream` and no line end after it; a `/Filter` key that is not in a
dictionary it read; more than a million objects; or more than twelve million steps in all. It stops reading after 20 objects it
could not finish, and says so (a file of broken objects would otherwise have it read the same long stretch again and again: 4 MB of
them took 44 seconds). A real compressed stream swallowed into the data of a fake one is found by the check on `/Filter` keys.
**What this leaves:** the scan does not follow the cross-reference table or `/Length` as a viewer does; a viewer that finds an object
by its offset and the scan that reads the file in order can disagree about where an object is in a file written to make them
disagree, and the cases found are the ones above. The data of a stream ends at the first `endstream`, so a stream that holds that
word in its middle, with its real end after it, is cut there: a deflate stream cut there is `scan_incomplete`, and so is an
ASCII85 stream with no `~>` or a hex stream with no `>` in what the scan has (the letters of the word are ASCII85 digits). A stream whose data goes on after its end (after the end of
the deflate data, after `~>`, after `>`) with anything but white space is `scan_incomplete` too: its length is not what the scan took it
to be. A stream needs an `N G obj` header: a dictionary and `stream`
without one is `scan_incomplete`.
A page's hidden text is found only when it is hidden by the `hidden` attribute or an inline style, not by a stylesheet, by
position or by colour.

`python3 -m kb process` runs the scan (`scan.scan_version(store, book, version)`) for every book, with conversion and indexing after it.

## Process, index and search

```sh
cd engine
python3 -m kb process                 # every version of every active book through scan, convert and index (or --book ID)
python3 -m kb search 'ocelot habits'  # keyword search (`python3 -m kb compare ID ID` shows what one book holds that another does not); all words first, else the passages that hold some; --limit 1 to 50; --kind K --shelf S --since YYYY-MM-DD --book ID
python3 -m kb index                   # build the whole search index again from the books
python3 -m kb reconvert [--book ID] [--scan]   # make the conversion (and the index) of books again at the next `process`
python3 -m kb read BOOK_ID 'LOCATOR_JSON' --version V1 --chars 2000   # the text at a locator a search returned
python3 -m kb read-start BOOK_ID [--version V1] [--chars 2000]   # the start of a book's text, with no locator
```

`process` (`kb/process.py`) takes each version through the stages it has not finished, in order, and prints what it did. A
stage that is done is not run again; a result filed just before a stop (a scan, a conversion, the index rows) is adopted on
the next run and not made again; a stage that failed is tried again. A failed scan does not stop conversion, a failed
conversion stops that version only, and a system error in one book, or a book whose files are damaged, is reported and the
others go on. A version that has not been fetched, and a book that is not active (removed, weeded or a duplicate), are left alone.
Writing to the index takes a lock (`search.lock` in the index root) that other writers wait for, so a rebuild and a `process`
can run at the same time; the rest of `process` has no locks, so do not run two of them at once.

**Making a book again** (`python3 -m kb reconvert [--book ID ...] [--scan]`, `stages.redo_books`). A stage that is done is not run
again, so after a tool was changed and you approved the new entry, the books already in the library keep what the old tool made.
`reconvert` puts the conversion and the index of the active books named (all, if none is named) back to pending, with `--scan`
the scan as well (and so all three), and prints what it put back, version by version. It deletes nothing: the next `process` makes
the conversion again, and each tool is run again only if its **version** is not the one that made the output already filed; the
output of another version is not adopted, it is kept beside the new one as the next generation (`derived/<tool>/2`), and a tool
whose version did not change is not run again. So a tool whose script changes must carry a new version: the plain extractor carries
the engine's version (`kb.__version__`, now 0.0.2), the scan tool a label of its own (`approvals.SCAN_VERSION`, now 0.0.12, so that
changing the scan does not re-label and re-convert the extractor), the article extractor's wrapper the number after `kb` in its
version, and a test fails when a script's text changes without a new label. A version that has not been fetched, and a book that is
not active, are left alone; a book named that is not there is a refusal before anything is changed; a version whose state cannot
be read is reported (exit code 1) and the others go on. Every version of a book is put back, not only the current one. **Put the new
tool entries in the config first** (`describe-tool all`, then `tools`), and replace the list rather than add to it: the conversion
uses the first entry of that name that handles the kind of file, so an old entry listed first would be used and fail. `reconvert`
warns on the error stream when the first `kb-html-std` entry is not at this engine's version (or, with `--scan`, when `kb-scan` is
not approved at the scan tool's own version), because `process` would then finish the stage with the other extractor alone, as it does with any tool that
is not approved, and you would have to run `reconvert` again. If the new conversion cannot be made (the tool is not approved, or
it fails), `process` marks the stage failed and says so in its report, the old conversion stays the one in use and its rows stay
searchable until a rebuild (`index`) takes the version out of the index; read the report. Not covered: the old outputs stay on disk (the cost is their size); between
`reconvert` and `process` the search still answers from the old rows, which name the old conversion (a read from one of their
locators finds the passage by its words in the new one), but a rebuild (`index`) leaves the books put back out of the index until
`process` has run; the locators of the old conversion are found again by their words in the new one
(`found_by_text`), not by their place.

The index (`kb/index.py`) is one SQLite file in the index root, `search.sqlite`, with a row for each block of the conversion in
use of each converted version (a block longer than 2,000 characters has a row for each piece of it, cut at a word, each with an
`offset` locator for its own start, so a hit in a long page is read from there and not from the top of it), the heading mark of the row (1 for a heading, a caption, a table row, a row of numbers (six words or more, at most 600 characters, at least 6 of 10 words hold a digit), a block with a caption inside it (at most 400 characters, at least 2 of 10 words hold a digit, a label, a number, a colon and a capital letter, not after a sentence end), a caption with text (a label, a number and text, fewer than 60 spaces, at most 700 characters, the first word not a verb such as `shows`), a note that starts with a caret and a space (fewer than 100 spaces), a block of at most 300 characters that holds a phrase of a cookie notice, a sign-up line, a preview wall, sales copy or a copyright line (`BOILER_PHRASES`, such as `click here` or `all rights reserved`, with no letter right before or after) or a reference entry, which ranks after the passages; `kb/headingrule.py` works it out when the row is written, so a search asks no rule of any block, and the format number of the file is `3 + headingrule.RULES`, so an index built under other rules is refused until it is built again), and everything a result shows copied in, so a search needs the index root and nothing else (the
bulk drive can be away). It can be thrown away: `index` writes a new one beside the old and renames it into place, and gives the
same results; a rebuild that fails to write leaves the old one, so does a library that is not there (the library's marker is
checked first), and a book or version that cannot be read is left out and counted as `failed` (the command then exits with 1).
A block, or a piece of one, whose text grows too much when normalised has no locator and is not indexed (it is counted, for each
piece). The counts of a rebuild name the `blocks` indexed and the `rows` written. An index file that holds
a trigger, a view or anything else this engine did not put there is refused when read or written, and a rebuild replaces it; an
empty file, which a crash can leave, is treated as no index. The index is derived and not a book format: one written by an older
version of the engine (the format number is in the file) is refused, searching or writing, with the instruction to run
`python3 -m kb index`, which builds it again. Every word of a query must be in one row, so for a block longer than a piece, in one
piece of it: two words 3,000 characters apart in the same long block do not match together. A piece is cut at a space or a line
break; a run of text with none (a very long word or address, or Chinese or Japanese written without spaces) is cut at 2,000
characters wherever that falls, so a query for a run that crosses the cut does not match.

A word with a British and an American spelling is looked for in either (`kb/spelling.py` lists the pairs, form by form: -ise and -ize for
the stems it names, -our and -or, -re and -er, the doubled `l`, -yse and -yze, -ogue and -og, and a few words by name). `modelling` finds
`modeling` and the other way round; `behaviour` joins `behavior`, not `behaviors`, and no plural or other form is added. The two spellings are
weighed as one word: the index's own measure weighs a word by how few blocks hold it, so the rarer spelling would otherwise rank first. A
query of two spellings of one word asks for it once. The word search of the cards asks both spellings too.

`search` (`kb/search.py`) treats a query as text, never as syntax: it takes the words (letters and digits in any script, at most
20 of 100 characters each), puts each in quotes and passes the result as a bound parameter, so `OR`, `NEAR`, `col:word`, a quote
or SQL in a query is only a word to look for. Case, accents and compatibility forms do not matter. Results are ranked best first
with a fixed tie order, at most 50, and a short block with no sentence end (a heading, a caption), a block that holds a dot leader (a contents or index line), a caption that starts with a label and a number (`CAPTION_WORDS`), a table row that starts with a bar (`TABLE_ROW_WORDS`) and a reference entry that starts with an up arrow or a bracketed number or holds a year in parentheses with a page, doi, arXiv or web address (`REFERENCE_WORDS`), and the further kinds of `kb/headingrule.py` (a row of numbers, a caption with text, a caret note, a line of boilerplate), rank after every passage that matches (in a partial search the weight of the words held comes first, so the heading mark decides only between blocks that weigh the same, as blocks of the same words do). At most two blocks
of one book are results, and a text that several books hold is one result, the best one, with `also_in` (at most `MAX_ALSO_IN`, 5, of the other books, `book_id` and `title`) and `also_in_count` (how many others were seen with it); a book left out this way is reached with `--book`, and a question heading with a passage after it is never left out (`MAX_BLOCKS_PER_BOOK`; the blocks of the books that are copies of it are left out, and the copies are listed in `copies`), and a block
whose text, in lower case with the white space folded, is that of a better block of the same book is left out, so that a running title on every page is one
result; more of a book is reached with `read-start` or with `--book`, which searches the current version of one book only, with no limit of blocks a book (a repeat is still left out) and no `copies`; a book that is not in the library is named on standard error, and an empty result says that the book has no such passage. `compare <book id> <other book id>` reads the index only and gives, for the current version of each book, the blocks the other does not hold (pieces of a long block joined, compared as a set with all white space taken out): the count for each side and at most 10 (`MAX_DIFFERENCES`), each with its `locator` and a marked excerpt. It gives no list and no count, with the reason, when a book is larger than `MAX_COMPARE_CHARS`, is partly converted (`partial`, as a search says it; each side also says `extractors_differ`) or has text the index left out, or the time limit stopped the reading. Copies made by different converters may split blocks differently and so differ in many blocks. The index is opened read-only and a search is stopped after 10 seconds: a limit that comes while a larger window of results is fetched or capped gives the results of the last window that was finished and says so on standard error, and one that comes after the last window, in the reads that follow the loop of windows, gives its results with a note when the reads end within 2 seconds of the limit (`GRACE_SECONDS`; the reads took at most 0.015 s on the real index); one that comes before the first window is capped, or a read that runs past the grace, is an error. Each result is one
block, with the book id, title, version, the locator to find it again, an excerpt that begins with the untrusted marker (and
`untrusted: true`), for a result that is a heading (not a piece of a long block) ending, after closing quotation marks and brackets, in `?` or the fullwidth mark, the next block of the version, if there is one, as `followed_by` (its `locator` and an excerpt under the marker), the date the book was added, whether this is the book's current
version, the scan caveats of the version, how complete its conversion was (`structure` full, partial or flat, and `partial`, `compared`,
`extractors_differ` and `reasons` from the extractor-size rule; `partial` is false for a page marked only because its two extractors disagreed, when the longer output, which is kept, has at least 1,000 characters), and the conversion it came from. When no block holds every
word, the results are those that hold some (`match: partial`, with `matched` and `missing`) and the command prints on standard error how many of the query's
distinct words the first result holds. They are ordered by the sum of the squares of the index's weight of each word they hold, so that one
rare word counts for more than several common ones; words that ask or link (`ASIDE`) weigh nothing, a block that holds only them is no result,
and an excerpt is not cut around them. Each entry of `copies` carries the `content_hash` of that book, or null (the hash of the original file, not of the text), and `same_text` and `characters`: whether the white-space-folded text of that book, with block boundaries ignored, is the same as the leading book's (null when it was not read), and its length; the leading result has its own `characters` when it has copies. The reading is bounded by `MAX_COMPARE_CHARS` (5,000,000 characters of a book, counted before the white space is folded) and `COMPARE_BUDGET_CHARS` (20,000,000) a search, and by the time limit. A `--kind` or `--shelf` that no book has is named
on standard error (`the kind 'x' is not in the library`, the value written as an escaped literal) in place of the hint about the words.

After the search, the command gives each result from a conversion of a web page the field `formulas`: `lost` when a formula of the page is missing or flattened in the result's block or stood
right beside it, `none` when the page was checked and no such formula was placed there (one that could not be placed may belong there), and `not checked` when the bulk root is away, the
page could not be checked or the second allowed for all the results together has run out (a page gets at most a quarter of it, and the command waits at most half a second past it, so a drive
that does not answer cannot hold the results back). It is about the whole block: on a long block the lost formula may be far from the excerpt. `search` itself reads the index only and still works with the bulk root away (`kb/formulas.py`).

The excerpt is cut by the engine from the stored text: at most 400 characters on one line, around the first place a word of the
query is spelled, a word with two spellings in either and as a whole word (or from the start of the block), so a block of any size gives a short result and cannot put a line of its own
after the marker. The title is made by the title rule (`textutil.title`) when it is indexed, with the library's folders taken out
of it before and after cleaning, and again when a result is built, so a title already in an older index, or one in a book file that
was edited by hand, shows empty if it holds the words of a marker; the folders are taken out of an indexed title when it is
indexed, so an older index shows one after `python3 -m kb index`.

`read` (`kb/read.py`) gives the text at a locator, as a search result's `locator` and `version_id` name it (the version defaults
to the book's current one). The text is a window of at most `--chars` characters (100 to 20,000, default 2,000) of the converted
text, from the start of the block found, cut at a word, between a first line that is the untrusted marker and a last line that
is an end marker; a page can print those words itself, so the first and last lines are the ones that count. `next` is a locator
for where the following piece begins (`null` at the end), so reading on is following `next`; each is a locator of kind `offset`.
`status` says how it was found: `found` (the conversion the locator names is still recorded for the version, and its place
holds), `found_by_text` (the place no longer holds, or that conversion is gone: the passage was looked for by the words the
locator carries, in the conversion it names if that is still recorded and otherwise, or if it is not there, in the conversion now
in use, and `locator` is then a new one for the conversion read; a recorded conversion whose files have changed since it was
filed is a refusal and is not passed over), `not_found` (no text is given) or
`unknown_kind` (a locator of a kind this reader does not know: its raw value is shown, cleaned and cut to 500 characters, and
nothing is guessed). `citation` is one line, `"<title>". <address>. Retrieved <date>. sha256 <digest>`: the title between ASCII quotation marks (a
quotation mark in the title becomes an apostrophe, so the title ends at the next quotation mark whatever it says, and what follows is
the engine's own fields; a book with no title shows `"untitled"`), the source address (or `arXiv:` and the id), the date retrieved, and the
sha256 of the file that was captured, from the version's records and cleaned; where a record is missing it says so, and an
address that is not a web address is shown as "non-web address", so a path on this machine cannot get into a citation; a web address is shown without its query and its fragment (cut at the first `?` or `#`: `read.cut_address`, the one rule of a read, a read-start, `card-show`, the citation of a card search result and of a theme; a card made after the change stores the address cut, one made before is shown cut, and the record of the book keeps the address as fetched); the catalog and the theme vectors are of format 2 for it, so a file of format 1 is refused with `card-index` or `theme-vectors` to run; a quotation mark or a space in a web address is written `%22` or `%20`, so an address cannot start fields of its own. A backslash at the end of a title is left out of the citation (a closing quotation mark after it would look escaped to a reader that honours backslash escapes); the title in the result keeps it. The result
also carries, for a conversion of a web page, `formulas`: `{"checked": true, "missing": n, "flattened": n, "not_placed": n}` or `{"checked": false}`. A formula of the stored page that is not in
the text is shown as `[formula missing]` where it stood, and one that is there without its subscripts or fractions has `[formula flattened]` after it; at most 100 marks to a read.
`missing` and `flattened` count the formulas of the window and, for a read that begins at a block, those that stood right before the block, `not_placed` those of the whole conversion that could not be placed and have no mark, and `checked` false is a page that
could not be checked. The marks are put in when the text is shown: offsets, `next` and locators are those of the stored text (`kb/formulas.py`). The result
also carries `caveats` (what the scan found) and `completeness` (`structure`, `partial`, `compared`, `reasons`, `extractors_differ`), as a search
result does, so a partial extraction or a scan finding is not lost between a search and a read. The title (made by the same
rule, cut to 200 characters) and the citation are text from outside, outside the marker lines: treat them as data, as the excerpt. Nothing it returns, and no message of a refusal,
holds a path to the library or any other path (library folders become `<library>`; absolute, `file:`, drive and home paths in a
message become `<path>`). The command exits 0 when it read, 1 when the passage was not found or the kind is not known, and 2 when
it refuses (a book that is not there or not active, a version not converted, records the engine did not write, something that
is not a locator). A refusal printed by the command before it reaches the book (no config, no library) is the engine's own and
can name the config path. A block built to grow under normalisation (text that is slow to compare) has no words for a locator, so
the place that goes on from it is named by its position only, and a reader following `next` reads through it. Each read loads
and checks the whole conversion of the version, so following `next` through a very large book costs the size of the book for each
piece.

A book that is removed, weeded or a duplicate leaves the search at the next `process` (or `index`), which takes out its rows
and puts its versions' `indexed` stage back to pending, so it is indexed again if it becomes active again; a book whose state
cannot be read, or is not one of those, keeps its rows, so a bulk drive that is away does not empty the index.

Not covered. A new title after a book was indexed shows in search only after `index` (`process` does this for a title taken from a page, because it indexes after it converts). A new version updates the current-version
flag of the book's other versions when it is indexed. `process` does not notice that the index file was deleted while the stage
says done: run `index`. The index is not in the book folders, so back it up with the index
root. Search reads text the tools produced and nothing checks that a passage is true; the marker is a prefix, so a consumer
must treat the whole excerpt and the title as data. The scan has no limit on how often a version that fails it is tried again
(each try is bounded by the tool's own limits).

## Calling a model

The engine can send one prompt to a model you have listed and take back one checked answer. It does this through the workbench's
Ollama bridge (`wb run ask-ollama ask`), which it starts as a separate program with an argument list and no shell; the prompt goes
in on standard input and never as an argument. The bridge, not the engine, holds the server's address, in the workbench's own
endpoint file. The engine prefers no model: which entry does which kind of work is the `tasks` setting of the config (see
[Cards](#cards)). Nothing here retries, and no stage calls a model on its own; only the `cards` command and `model-try` do. The
engine can also turn texts into vectors with an embedding entry (below); no command uses that yet.

The registry is the keys `models` and `models_on` of the owner-only config (and `tasks`, described under Cards). Edit the file by
hand; nothing in the engine writes it:

```json
"models_on": true,
"models": {"local": {"bridge": "ask-ollama", "server": "<server name>", "model": "<model name>",
                     "max_output": 500, "thinking": "off", "timeout": 120}}
```

- A name is lower-case letters, digits, `_` and `-`. `server` and `model` are the names the bridge's endpoint file knows (a model
  name may have `/`-joined parts, up to 128 characters). `max_output`, `thinking` (`on` or `off`) and `timeout` (1 to 3600
  seconds) are optional. Every value is checked against a strict pattern before it reaches the command line, and one wrong entry
  refuses the whole registry. With `models_on` missing or anything but `true`, model work is off.
- `python3 -m kb models` lists the names, the options, the switch and whether the `wb` launcher is found. It makes no call and
  prints no server or model name.
- **An embedding entry** has `"kind": "embedding"` and a `dimension` (a whole number from 1 to 8192: the length of the vectors
  its model returns), and may have `timeout`; it may not have `max_output` or `thinking`, and a chat entry (the default `"kind":
  "chat"`) may not have a `dimension`. The kind of work `card-embed` in `tasks` names an embedding entry, and a card task cannot
  name one:

  ```json
  "models": {"emb": {"bridge": "ask-ollama", "server": "<server name>", "model": "<embedding model name>", "kind": "embedding", "dimension": 1024}},
  "tasks": {"card-embed": "emb"}
  ```

  In code, `kb.models.embed(cfg, name, texts)` sends the texts to `wb run ask-ollama embed` (embedding contract 1) as one JSON object
  on standard input, in as many calls as the bridge needs (at most 100 texts and about 200 KB a call, and fewer when the vectors
  are long, so that a reply can be read), and returns the model the bridge reported, the dimension and one vector of floats for
  each text, in order. A text must have a character that is not white space and be at most 32768 bytes. Every reply is checked:
  the same model for each call, as many vectors as texts, the entry's `dimension` for each, finite numbers of a size below a
  million, and no vector of zeros (it has no direction) or of numbers all smaller than `1e-30` (their squares vanish). One wrong
  reply refuses the whole call. A call whose vectors (texts times the dimension) would be more than 10 million numbers is
  refused before anything is sent. The vectors are model output and
  are untrusted data; this only checks their shape.
- **A prefix for an embedding entry.** Some embedding models are made to take text in front of a query, or of a stored text, and give
  better vectors with it. An embedding entry may therefore have `"query_prefix"` and `"document_prefix"`, each text of 1 to 400
  printable characters (a line break is written `\n`; a control character, a zero-width or direction character, a lone surrogate, a
  private-use character and a non-breaking space are refused; a combining mark, a variation selector or a letter that looks like another
  is allowed, so the check does not make a prefix certain to be what it looks like). A chat entry may not have either. In code, `kb.models.embed(cfg,
  name, texts, kind="query")` (or `"document"`, the default) puts the entry's prefix for that kind in front of each text before its
  size is checked, so a text that fits alone may be refused with its prefix, and the vector is made from the text with its prefix. An
  entry with no prefix for the kind sends the text as it is, as before. The prefix is your own text in the config: it goes on standard
  input as part of the text and is never an argument of the command, and `python3 -m kb models` does not print it. As an example of the
  form (not checked at its source), `qwen3-embedding` is described as trained for `Instruct: <a task>`, a line break and `Query: <the
  query>` before a query and for a plain document. A change of the document prefix means the vectors must be made again. `card-vectors`
  sends every stored text with the document prefix and records a hash of that prefix in the file of vectors, and `card-search
  --meaning` sends its query with the query prefix (see [Searching the cards](#searching-the-cards)).
- `printf '<prompt>' | python3 -m kb model-try <name>` sends the prompt (at most 256 KB of UTF-8) and prints the answer. The answer
  is the model's text, so it is printed between the untrusted-text markers, with a record of the model the server reported, the
  registry name, the prompt version, the UTC date and the token counts. If the answer holds the words of a marker it is withheld.
  `model-try` asks for one JSON object with one text key, using the schema `engine/kb/schemas/model-try.json`.
- In code, `kb.models.run_job` takes a `Job`: a name, a prompt version, the shape of the JSON object it expects (each key a
  `string`, `strings`, `integer`, `boolean` or `items` with its limits) and optionally a schema file name. An answer is refused unless it
  is one JSON object with exactly those keys; its text is cleaned of control and hidden characters, and a value that is too long
  is refused and not cut. `items` is a list of objects that each hold exactly a `text` and a `support`, so that a text and its support
  are written together and two lists of different lengths cannot be written; the program reads it into two lists of strings, the texts
  under the key and the supports under the key with `_support` (a job's `stored_shape` is that form, and a saved answer is checked
  against it). A schema is a tracked file in `engine/kb/schemas/`, passed to the bridge by its path relative to the
  project root; the bridge reads that one file and nothing else, and refuses a path with a link in it.
- A call that runs past its time limit (the entry's `timeout`, 600 s by default, plus 15 s), or prints more than 2 MB, is killed
  with whatever it started. So is a call whose engine is killed (for example by the `kb` helper's time limit): a watchdog
  that the engine starts beside the launcher, outside its process group, kills the launcher's group when the engine dies. The
  guarantee starts when the watchdog says it is ready, a few milliseconds after the launcher starts; an engine killed before that
  leaves the launcher to the entry's own timeout. A reply must be bridge contract version 2: `contract` the integer 2, `ok` a real boolean, `vendor`
  `ollama`, a valid model name, non-empty text and both token counts.

Not covered. Starting the bridge costs about a tenth of a second, and a call is dominated by the server loading and running the
model. A server on plain HTTP without authentication gets the prompt in the clear over your network; the bridge warns of such a server
(`wb run ask-ollama check` prints the warning and makes no connection). Text between the markers is still the model's text: a program that shows it must keep the markers
around it. The check of a schema file and the bridge's read of it are two steps, so a file swapped between them is checked
again only by the bridge.

## Cards

A card is a short entry for one book, written by a model: what the book is about, what it is useful for, key ideas, and a
description of the problem it addresses and its approach in words of no field. The engine makes one on command, for the books you
name. It does not make one when a book is filed, and `process` does not make one. They can be searched by keyword (below).

```sh
cd engine
python3 -m kb cards --book BOOK_ID [--book BOOK_ID ...] [--again] [--form earlier|sentences]
python3 -m kb card-show BOOK_ID [--version v1] [--generation 1] [--agent]
```

- **The form of the card.** `--form` chooses the form of the card call for the run: `earlier` (the default) asks the model for the
  summary and the neutral parts as plain text and marks only the topics, key ideas, caveats and the limit as stated or inferred;
  `sentences` asks for the summary and the neutral parts as sentences and keeps a sentence only if a verified note supports it (a
  part with no sentence left is empty, and the card is partial). The value is one of the two words; no option takes a path, an
  address or a model. Each report names the form. A card in the making (see "A card in the making can be stopped and taken up again")
  belongs to the form it was started in, and a saved state of the other form is refused. In the earlier form (card call `v5`) the model
  writes each topic, key idea and caveat as an object with its `text` and its `support`, so a support cannot be missing or belong to
  another item; the sentence form keeps its support lists beside its lists (`v6`). The second round (`v2`) writes its topics and key
  ideas as objects in the same way, in both forms.
- **Which model does which work is your setting.** The config key `tasks` names, for each kind of work the engine knows, the
  entry of `models` that does it. The kinds are `card-notes` (the notes on one piece of a book), `card` (the card itself) and
  `card-check` (whether the note an item cites supports it). The engine names no model and has no default: a kind of work with no
  setting, a setting that names an unlisted entry, or the switch `models_on` off is refused before anything is sent, with the key
  to set in the message. Another user sets other models, or one model for all. There is no option on the command line to name a
  model, a server or a class.

  ```json
  "tasks": {"card-notes": "<name of an entry of models>", "card": "<name of an entry of models>", "card-check": "<name of an entry of models>"}
  ```

- **What is sent.** The text of each named book goes to the models you set, over the link the registry names, which for an
  unauthenticated server on plain HTTP is in the clear on your network. Nothing is sent for a book that is skipped or that gets a
  card from its metadata. `cards` needs at least one `--book`; there is no way to cover the whole library with one command.
- **Reading a book.** The converted text is cut into pieces of at most 20,000 bytes that end at a block boundary. Every piece,
  of a book of one piece too, gets notes from the `card-notes` task, and then the `card` task makes the card from the title, the
  outline of the headings and the notes (a book of one piece is also given its text). A book of more than 12 pieces is sampled
  (12 evenly spaced ones, always the first and last) and the card says so. The number is the config key `card_pieces`, a whole
  number from 1 to 20 (default 12, which this setting does not change; with 1 only the first piece is read, with more the first and the
  last always are); a larger number reads more pieces of a long book and costs one notes call for each piece more. The card call is
  given all the notes (at most about 1.6 KB for a piece: six points of at most 240 characters, 1,547 bytes with their labels), so 20 is
  the largest number that keeps the card prompt inside the window of a model of 16,384 tokens. Measured with the real prompt, a title of
  500 characters, an outline of the largest size and every point at its longest, the notes alone come to 18.6 KB at the default of 12
  pieces and 31.0 KB at 20, and the whole prompt, with the rules and the outline, to 26.8 KB and 39.8 KB (about 6,700 and 9,950 tokens
  at 4 bytes a token); a test holds the 12-piece case under 30,000 bytes. With a smaller window the bridge may refuse the call and the
  book is reported as failed. `cards` refuses a wrong value before it tries any book. The report has `pieces`
  (read) and `book_pieces` (the book has), and a card that did not read every piece says so in its reasons. A block larger than a piece is cut into pieces of 5,000
  characters, so a page that converts to one very large block makes more calls than its size needs.
- **Notes with quotes.** The notes on a piece are up to four points, each with a quote of the piece that supports it: two lists
  of the same length (a reply with lists of unequal length is refused like any other badly shaped reply). The engine checks each
  quote against the piece it names (`kb/quotes.py`): both are put in one form (Unicode compatibility form, case folded, the soft
  hyphen taken out, other hyphens made the plain hyphen, white space made one space), a word broken at the end of a line (a hyphen
  between two letters followed by white space, which is how a reply shows a line break) may be joined or kept, and the quote must
  be at least 12 characters in that form with at least 8 letters or digits in it (so a run of dots or dashes proves nothing), at
  most 240 as written, and occur in that piece and no other. A point whose quote occurs is marked `verified`, any other
  `unverified` (a quote longer than 240 characters, up to 600, makes its point unverified and does not refuse the reply; an empty
  quote does refuse it), and the card call is given the points with these marks and their numbers (`[2.1 verified]`) and not the
  quotes. The prompt tells the model not to quote the title or a heading, but a heading is a block of the piece, so a quote of a
  heading occurs. A verified quote shows that a point is in the book, not that it is right.
  The report of `cards` gives `points` and `verified`, the counts over the notes of the book (none for a card made from the
  metadata).
- **Marks on the card (format 2).** The card call is told the kind of source (paper, page, book) and uses its word, and is asked
  for a support for each topic, key idea and caveat: the one or two notes that best state it (such as
  `1.1 3.2`), or `inferred` if it is the model's own inference, or `none`. The summary and the five neutral fields are asked for as
  sentences, in three lists of the same length: the part each belongs to (`summary`, `problem`, `approach`, `needs`, `provides` or
  `limits`), the sentence, and the notes that state it. The prompt asks for at most 5 sentences of the summary and 3 of each other
  part, each saying one thing (the first live run found that a part for which the model wrote one sentence was emptied by one
  refusal), a reply with more than 8 and 4 is refused, and only the first 5 and 3 are put to the check (the card call is version
  `v6` and the check `v2`, so a journal made with the earlier prompts is stale). Only a sentence of `limits` may say `inferred`; every other sentence must cite
  notes, and `none` for a sentence is refused, except for `limits`, where it is accepted and the sentence is dropped. A support in any other form refuses the answer, and so does a list of supports or
  of sentences of the wrong length. The engine then marks each item: `stated` if its checks confirmed it (the next
  bullet; the card keeps the confirmed note and its quote, up to 240 characters), which the model's word alone cannot make it;
  `inferred` if the model said so, which is its own word and is not checked; and an item with neither is dropped (a dropped limit
  leaves its field empty). A sentence is kept when its check confirmed it and it does not repeat a sentence kept before it in its
  part (the same rule as the second round's) and the part still fits the limit of its length; the sentences kept for a part, joined
  with a space, are the part, and a part that keeps none is empty, which the card says in its reasons and so is partial. The
  report of `cards` gives, for each of the six parts, the sentences asked for and kept and why the rest were dropped (cut past the
  first few, `none`, no pair, not confirmed, a repeat, or too long), and `empty`, the parts that kept none. The prompts ask for at most 7 key ideas and 12 topics (the limits are 8 and 20). A card with fewer than
  three key ideas left is marked partial and says why, and nothing is added to make up the number. The card holds a `grounding`
  record with a mark, the notes and the quote for each kept item and the number dropped for each field, and its generation records
  carry the counts of points and verified points of each piece's notes, and of items checked and supported by each check call.
  `card-show` prints the mark after each topic, key idea, caveat and limit (`[stated]` or `[inferred]`), and the quote of a stated
  key idea, caveat or limit under its item, as untrusted text. A card of format 1, made before this, is read, searched and shown as
  it was, with one line saying `grounding: not checked`.
  A card may also carry `grounding.sentences`, a record for the summary and the five neutral fields: for each, the sentences kept
  (the text, the mark, the notes and the quote of a stated one) and the number dropped, so that the sentences joined with a space are
  exactly the field. With it, the limit has no entry of its own, any of the six fields may be empty (a card with no summary is
  partial and says why), `card-show` prints a mark after each sentence and the quote of a stated one under it, a result counts the
  marks of the sentences with the others, and `card-sample` takes a sentence as an item. The card call makes this form.
- **Is the note about the item? The check (task `card-check`).** A verified quote shows that a claim is in the book, not that the
  note it belongs to supports the item that cites it: in the first live run one note was cited for nearly every item. So each item
  that cites notes is paired (a sentence of the summary or a neutral field is paired with the first two verified notes it cites, which
  the check reads together and which the card then lists (with the quote of the first), with no word in common required, since a
  neutral description is written without the words of a field; the rest of this paragraph is the
  pairing of a topic, key idea or caveat) with the verified note it cites that shares most content words with it (words of four letters or
  more, compared by their first five letters; the first cited on a tie; an item with no content word of its own is paired with the
  first verified note and left to the model). An item with no such note is dropped. The pairs go ten to a call to the model that
  the config names for `card-check`, as the item, the note's point and its quote in a section of data; it answers `supports`,
  `partly` or `no` for each, and any other word, or a list of a different length, refuses the answer (kept aside, as the others).
  Only `supports` makes the item stated; `partly` and `no` drop it. An item the model calls an inference is not checked, and a
  card with no item that cites a note makes no check call. The check model should not be the one that writes the card. Set it
  with the others:

  ```json
  "tasks": {"card-notes": "<name>", "card": "<name>", "card-check": "<name>"}
  ```

  `cards` refuses before it tries any book, and sends nothing, if any of the three tasks has no setting. The report of `cards` has,
  for each book, `checked` (items put to the check), `supported`, `partly`, `no`, and `unpaired` (items that cite notes but had no
  pair, so were dropped without a model being asked). Aliases of a topic that share no four-letter word with the note it cites are
  among those dropped; expect fewer topics than before.
- **A second round for a list that was cut off or lost most of its items (task `card-more`, optional).** Some cards fill a list to
  the number asked, so there may have been more; some lose most of a list to the check. If the config sets `card-more`, a card is
  offered one more call, to that model, for its topics and key ideas when (`full`) the card model gave as many items as were
  asked (12 topics, 7 key ideas), or (`lost`) the checks kept fewer than half of the items it gave and dropped at least two, or
  (`thin`, key ideas only) fewer than three key ideas were kept, and the list has a free place (the ceilings are 20 and 8). The
  call is given the title, the outline, the notes and the items already kept, and asks for at most 8 more topics or 4 more key
  ideas, each citing the notes that state it. An item the round adds is kept only as a `stated` item: it goes through the same pairing
  and the same check as every item of the card call, it must not repeat a kept item (three quarters of its content words, counted as
  the pairing counts them, are in the other, whichever has fewer) and it must fit in the free places. The round asks for no
  `inferred` item and refuses a reply that marks one. A card is offered one round at most. If the call fails, or its reply is
  refused, the card is made as the first round left it, and the report says so (a refused first reply of the round is kept aside, as a
  card's is, and the second is not). The
  grounding record of a card names the items the round added (`added`: the positions in the topics and in the key ideas), so that
  `card-sample` can draw them. Without a setting for `card-more` the card is made as before and the report says the round was off; a
  name that is not in the registry refuses `cards` before anything is sent. The report has `more`: `status` (`off`, `not needed`,
  `ran`, `refused` or `failed`), a `reason`, and for each list offered the round why, how many items the model gave and the checks
  kept, the free places, how many were asked, how many were added and how many were dropped (`unpaired`, `repeat`, `not_confirmed`,
  `over`; a reply with more items than were asked is cut at the number asked before the check, and the cut ones count as `over`).
  The book's `checked`, `supported`, `partly`, `no` and `unpaired` include the round's items; the per-list counts of `more` show the
  round's share.

  ```json
  "tasks": {"card-notes": "<name>", "card": "<name>", "card-check": "<name>", "card-more": "<name>"}
  ```

- **A card in the making can be stopped and taken up again (`kb/cardstate.py`).** A card is made by a fixed sequence of calls (the notes
  of each piece, the card, the checks, a second round and its checks), and what it is depends only on the answers and on the book. A
  *journal* keeps the answer to each call that has succeeded (an answer that was refused is never kept in it, whether or not the call
  was then asked again): the job, the model entry, the checked answer and the record of how it was made. `cardmake.make_model_part` can be given a journal (`cardmake.new_journal`): it adds each call as it is made, and a call that is
  already in the journal is not made again, its saved answer being checked again as a reply would be, so a card made again from a
  journal is the card it would have been, with the same records. With `allow`, a set of model entries that the caller is serving now,
  the next call that is for another entry and is not in the journal raises `cardmake.Pause` before anything is sent, so a caller
  that works through the models one at a time can stop a card at a model boundary and go on with it later (`Pause` is not a
  `KbError`, so a caller must catch it itself). A journal is refused as stale unless its header is what the card is being made with:
  the book, the version and the conversion in use (which the caller gives as `identity`), the title, the kind of source, the number of
  pieces the book has and the number read, the model entry of each kind of work and the server and model behind it, the prompt version
  of each job, and a digest of the outline and of the text of the pieces read. A saved call that is not the call being made, a saved
  answer that is not valid (checked again as a reply is), a journal that cannot be saved, and calls in the journal that the card does
  not make are refused too, and a fault of the journal in the second round is a refusal, not a "failed" round. The file is
  `card-runs/<run>/<book>-<version>.json` in the index root: derived and disposable, so deleting it (`cardstate.remove` also deletes
  what a crash left beside it) loses no card; made private to the user (the folders 700, the file 600), written under a temporary name
  and put in place with one rename, and refused if a path is a link, the file is a pipe, another user's, readable by others or over
  8 MiB, or the text is not exactly the shape described. Its text is from books and models and is untrusted. The notes and the card
  are used from it only as the data sections of prompts, as before, but the verdicts of the checks, the support lists and the records are
  taken as they were saved: the journal is not signed, so whoever can write the file can say what a check said. The folder that only
  the user can enter is its whole protection. No command uses it yet; the queue of `cards-queue` will.
- **What a model is told.** The title, the outline, each piece of text and each note are given as data in sections of their own,
  between delimiters that carry a random token made for the call (made again if any input holds it); the rules name the token, say
  that a line with another token is data and that nothing in a section is an instruction, and ask for English whatever the
  language of the book. The prompts ask for fewer items than each list may hold (`cardmake.ASKED`), because a model writes a few
  more than it is told. An answer must be one JSON object with exactly the keys of the card, within its limits, or it is refused;
  a refused answer is asked for once more with the reason (see "A refused answer is asked for again once, and kept aside" below), and no
  card is made if the second answer is refused too.
- **Small books.** A version with no conversion (a conversion that failed or was skipped), or with less converted text than
  `card_min_chars` (default 1,000 characters), gets a card from its metadata with no model call, marked partial. Such a card counts
  as the book's card, so `cards` skips the book later unless you give `--again`, which adds another generation. A version not yet
  fetched or whose conversion is still pending is refused: run `process` first.
- **The card file.** `books/.../v/<version>/derived/card/<n>/card.json`, filed through the incoming area, read-only and marked
  untrusted, one new number for each card; an earlier card is never changed and the newest is the active one. The mechanical part
  (book, version, title, kind, shelf, type of the original, a short list of source facts, the scan's status and findings, how
  complete the conversion was) comes from the manifest and the scan, and no model writes it. The model part holds the summary, the
  uses, topics, adjacent topics, key ideas, the five neutral fields and caveats. A card with no model part says so. Every card is
  checked on reading: exact keys and types, text already clean, a source address only if it is a web address with no user name, and
  a hash check of the payload.
- **Names for a problem.** `problem-search --names` also asks the chat model of the task `problem-names` what fields call each
  sub-problem, searches the words of each name and adds the books found as `by_name`. The sub-problems go to that model, which must be on
  the server of `card-embed`. `--within SECONDS` is the caller's time limit for the whole command; the part takes what is left of it, at
  most a minute. Without `--names` no chat model is called.
- **Partial and the extractors.** A conversion marked partial only because the two extractors of a page disagreed, with the longer output kept, does not make a card partial: a new card lists no such reason, and `card-search`, `problem-search` and `card-show` say `partial` false for an older card whose reasons are only of that kind, though its printed text still lists them. `card-search` by words finds either the British or the American spelling of a listed word.
- **When a card is marked partial.** The mark means the card describes less of the work than the book holds, and its reasons are
  listed with it: there is no conversion of the text, the conversion is partial (the extractors disagree, or the text was cut), a
  long book was sampled, the converted text is below the cutoff, or the card has no model part. A conversion with no headings
  (`flat`, which every PDF is) is not a reason: the card records the structure as `flat` and `card-show` prints it, and an agent
  can weigh it. Cards made before 2026-11-07 for a flat PDF carry the older reason and stay as they were made.
- **`card-show`.** It prints the facts that cannot hold free text (ids, shelf, the counts and the models used) as JSON, and the text
  of the card between the markers of a search result. A piece of text that holds the words of an untrusted-text marker is withheld.
  With `--agent`, the form the `kb` helper asks for, it keeps the rules of `read`: a book that is not active is refused ("the book is
  not active"), and the address asked is left out of the source whenever the version records a final address, as a citation would show
  that one (the address asked before a redirect can hold a token); a capture with no final address shows the address asked. For an
  arXiv paper the card can still show its abstract address, which a citation gives as the arXiv identifier. With `--agent` the JSON
  also gives the text of the card first, then its facts, and of how the card was made only `support_check` (the items put to the
  support check and how many it found supported, or `not checked`); the records of the model calls (`made`) are left out, as an agent
  often reads a bounded piece from the top. **From a project, through
  the `kb` helper** (`wb run kb card [--version v<N>] BOOK_ID`): the helper checks the book identifier and the version as it does for
  `read`, starts `card-show --agent [--version V] BOOK_ID` and nothing else, never passes the launcher (a card sends nothing out), and
  frames, cleans and cuts the reply as for its other arguments. The package must be installed again in the workbench before
  `wb run kb card` exists.
- **`cards` reports** one line of JSON for each book: carded, skipped or failed, the generation, whether the card is partial, the
  pieces and calls, the model of each kind of work, the reason, and `kept` (see below). It never prints card text. One book failing
  does not stop the others, and the exit code is 1 if any failed.
- **A refused answer is asked for again once, and kept aside.** When a model answers and the answer is refused for its shape (a list
  longer than its limit, lists of different lengths, a missing key, text that is not JSON), the call is made once more with the same
  prompt and one more section, `LAST REFUSAL`, that holds the program's note on the fault: marked as data, cut at 300 characters and
  written in ASCII only (any other character is an escape), with a token that neither the prompt nor the note holds. This is done for
  the notes, the card, the checks and the second round, in both forms, and it costs one more call only when an answer is refused, so
  any call can be made twice. A call that fails (no answer) is not asked again. If the second answer is refused too, no card is made.
  Every refused answer, the first and the second, is written to a file in the folder `refused` of the index
  root, so you can read what the model wrote. The failed report names the file of the second answer in `kept` (the name, not the folder);
  a card that was made after a first refusal names none, but the first answer's file is there. The refused attempt is not one of the
  card's calls: only the answer that was accepted is recorded, counted in `calls` and saved in a journal. The file is
  JSON with the book, version, job, the model entry and prompt version, the date, the reason and the answer; everything outside
  ASCII is escaped, so a control or escape character in the answer cannot reach your terminal when you read the file with `cat`; and
  an answer is cut at 256 K characters. It is written with mode 600 in a folder with mode 700, never over a file that exists, and
  without following a link at the last step of the path to the index root and to `refused` (the library's roots are checked for
  links when it is set up). The folder must be yours with no access for group or others in its mode bits; an access list that macOS
  can add is not looked at. A file that cannot be written whole (the disk is full) is removed. At most 200 files are kept and
  nothing deletes them; delete them as you like. If the answer cannot be kept (the folder is a link, others can enter it, it is
  full, the write failed), the report says so in its reason and the refusal stands. Only a refused shape keeps an answer: a failed
  call, a missing setting or a skipped book keeps nothing.

### Cards for many books: a queue that works through the models one at a time

`cards` goes through every model for one book before it starts the next. For many books that loads each model again and again.
`cards-queue` makes the cards of many books by visiting each model once for all the books that are waiting for it.

```sh
cd engine
python3 -m kb cards-queue plan [--book BOOK_ID ...] [--again] [--form earlier|sentences]
python3 -m kb cards-queue run RUN [--passes N]
python3 -m kb cards-queue status RUN
```

- **`plan`** takes a snapshot: the active books whose version is converted and has no card (with `--again`, those that have one too;
  with `--book`, only the books named) and writes it as a *run* in the index root (`card-runs/<run>/manifest.json`). It makes no call
  and sends nothing. It prints the name of the run, the number of books, how many were left out and why, the order of the models by
  their entries in your config (no server or address), and the calls that can be counted before the answers are known. A book that
  arrives later is not in the run; the next `plan` has it. Two plans are two runs with their own state. `--form` (default `earlier`)
  is the form of the card call for the whole run (see "The form of the card" above); it is kept in the manifest, used for every call,
  and named in what `plan`, `run` and `status` print. A manifest made before the forms has no form and is read as `sentences`, which is
  what it was made with.
- **`run`** works through the run in passes (at most `--passes`, 1 to 10, default 3). A pass visits the models in the order of the
  stages (the notes, the card, the checks, and, if `card-more` is set, the second round and its checks). At each visit it takes every
  waiting book as far as the calls of the model it is serving go, using the journal of the book (see "A card in the making can be
  stopped and taken up again"), and a book that comes to a call for another model waits for that model's visit. The visits are
  grouped by the server and model your config names for the stages, not by entry: two entries that name the same server and model are
  one visit, and each call keeps the options of its own entry. So the number of times a model is changed does not depend on the number
  of books. A model stays loaded between its calls only if the `keep_alive` of its record in the workbench's endpoint file (see
  "Calling a model") is more than 0; the queue sets none of its own.
  A card is filed as a new generation as soon as its last call is made, so a run that is stopped leaves the cards already made. A
  call that fails, an answer that is refused twice (each call is first asked again at once, and both answers are kept aside as `cards`
  keeps them) and a card that cannot be filed are tried again in the next pass, and the book is reported as failed after one more
  try; the other books go on, so a card can be asked for up to four times at the one call before the book is reported failed. (The second round is an addition: if
  its call fails or is refused the card is filed without it, as with `cards`, and it is not tried again.) A book is dropped and
  reported if it is no longer active, if the conversion in use is not the one the plan saw (or has gone, or has less text than the
  cutoff now), if the book has a newer version than the plan saw, if its saved state cannot be read (it is left as it is, for you to look
  at), or if its saved state was made with other settings (another model, a prompt of another version, another number of pieces); to
  make its card, plan again. An error the program did not expect in one book fails that book and shows only the kind of error, and
  the other books go on; a failure to keep the manifest of the run stops the run. `run` exits with 1 when a book failed. A book whose card was filed after the plan (a run that was stopped as the card was filed, or a
  `cards` run) is marked done and no second card is made. At the end the catalog is rebuilt if a card was made now; if none was, but
  the run has cards from before, the report says so in `catalog_note`. The report has the counts (`done`, `failed`, `dropped`,
  `waiting`), each book with its status, generation, reason (cut at 200 characters) and number of tries, the passes made and the result
  of rebuilding the catalog. A small book gets a card from its metadata with no call, as with `cards`. A run holds at most 10,000 books.
- **A run can be stopped at any point** (an interrupt, a crash, the machine going off) **and run again**: the saved calls are not
  made again. One run works at a time, whatever its name: `run` takes the lock `card-runs/queue.lock`, a second `run` of any run is
  refused, and the lock is released when the holder ends or is killed. A run that is finished does nothing when run again. Nothing
  deletes a run's folder; it holds only disposable state (the manifest and, for a book that failed, its journal) and can be deleted
  whenever you like. A `cards` run at the same time is not stopped by the lock; the card it files is noticed by the queue.
- **`status`** prints the counts and, for each book, its status, and for the waiting books how far their calls have got (not started,
  notes, card, check, round, round check). It prints no text of any book.
- Book text, notes and items go to the models your `tasks` setting names, as with `cards`, and only when you start a `run`. No option
  names a model, a server or an address.

### Searching the cards

```sh
python3 -m kb card-index                       # build the catalog from the book folders
python3 -m kb card-search 'stopping rule' [--in all|summary|neutral] [--book BOOK_ID] [--limit N]
python3 -m kb card-search 'a few sentences about a problem' --meaning [--limit N]
```

- **The catalog.** `cards.sqlite` in the index root holds the newest card of each version of each active book, the whole card as
  JSON, and a full-text table with a column for each text field of the card (title, summary, uses, topics, adjacent topics, key
  ideas, the five neutral fields, caveats). It is separate from the search index of the text, which it does not touch. It is built
  from the book folders alone, by `card-index`, which reads every card with its hashes checked and leaves out and counts any that
  fail; the file is private to you, can be deleted, and a rebuild gives the same catalog. **It is not updated when a card is made**:
  run `card-index` again after `cards` (a card made after the last `card-index` is not found). A search does not say how old the
  catalog is.
- **A search** is words, never syntax, like `search`: put the query in quotes as one argument; each word is quoted for the
  full-text table and bound as a parameter, so an operator, a column name, a quote or SQL in a query is only a word. Every word must
  match in one card, in any field, without regard to case or accents. `--in summary` looks at the card in the words of its source
  (title, summary, uses, topics, adjacent topics, key ideas, caveats), `--in neutral` only at the five neutral fields, and
  `--book` at one book's cards. At most 50 results (10 by default), ranked by the table's measure and then by book and version, so the
  same library gives the same order after a rebuild. A search reads only the catalog, so it works with the bulk root away, and it is
  stopped after ten seconds.
- **A result** gives the card: its text, rendered as `card-show` renders it, between the untrusted-text markers (a field that holds
  the words of a marker is withheld); an excerpt of the first field that matched, on one line behind the marker (for topics and key
  ideas the excerpt is the one item that holds a spelling of a query word, found as a substring in any case (a word with a British and an American spelling is found in either, and only as a whole word), and not a window over
  the joined items); `excerpt_mark`, `stated` or `inferred`, the mark of that item, and `null` for an excerpt of any other field
  (caveats too), for a card that carries no marks, and when no item spells a word (the index also matches with accents ignored, and
  then the excerpt is cut from all the items as for any other field); which fields
  matched (on the side that was searched); the facts that hold no free text: the book and version, the generation of the card,
  whether it is for the book's current version, the date the book was added, the score (smaller is better), whether the card is
  partial, and `grounding`: how many of its items are `stated` and how many `inferred` (`{"stated": 4, "inferred": 6}`), or
  `"not checked"` for a card of format 1. The marks are shown and never used: they are not indexed, so a search for the word
  `stated` finds nothing, and they change neither the score nor the order. Card text that looks like a mark (`[stated]`, `[inferred]`,
  with or without spaces or capitals) is shown with round brackets, so that only the engine's marks read as marks. A result also has
  a citation line, which does hold text from the book, its title and its source address, cleaned, the title blanked if
  it holds the words of a marker, and printed outside the markers. Every search checks each row against the card it holds (the
  citation, the date, the generation and the version flag must be what that card gives), and a card with no model part is found by
  its title only.
- **The citation line** is built when the catalog is written, from the facts the card holds, in the form a read gives. It is the
  same as a read's line except where a card holds less than the source record: for an arXiv paper a card gives the identifier only,
  where a read adds the PDF address, or the abstract address when there is none; a card keeps only a web address with no user name (a
  read says `non-web address` for another); a card does not fall back, as a read does, to the address an earlier catalog recorded for
  a book loaded from it (`origin.url`); and a card keeps an address to 300 characters, a read to 500.
- **A damaged catalog.** A file of another format, with other tables, a trigger or a view, a stored card that is not a valid card
  (or is nested too deeply to read), or a row whose citation, date, generation or version flag is not what its card gives, is
  refused with the command to run (`card-index`). Nothing in the catalog is run.
- **The vectors** (for the search by meaning, below). `python3 -m kb card-vectors [--again]` makes a vector for three of the
  five neutral fields of the newest card of each version of each active book (problem, approach and provides; **not needs or
  limits**, most of whose sentences a sample found were not in the book), with the embedding model that your config sets for
  `card-embed` (see [Calling a model](#calling-a-model)), and writes them to `vectors.sqlite` in the index root. **The text of those
  fields goes to that model**, over the link the registry names, when you run it. **The idle window of the unattended crawl runs the same build too** (`kb/crawlidle.py`, the part `card_vectors`,
  first in the window, before the vectors of the themes and then the themes, within the vectors' share, the first quarter of the window: plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment B): it embeds only the texts that have no vector or whose text changed, in a batch of whole cards that fits half of that share, with a stop looked at before each call
  (`vectors.build` takes `stop`, `max_texts`, `group` and `lock_wait` for that, and `vectors.waiting_texts` counts what waits without a lock or a call); a window with nothing waiting costs a count, and a lock held by another writer
  skips the part. `--again` stays yours. The file is built in a folder of its own inside the
  index folder (mode 0700, a random name beginning `.vectors-build-`) and renamed into place under the catalog's lock, so no file
  at a name that could be guessed is opened or made private; a build that was killed leaves such a folder, and the next build
  removes it. **It removes every folder, file or link in the index folder whose name begins `.vectors-build-`** (a link as a link,
  never what it leads to) **and the old fixed names `vectors.sqlite.new` and its journal, and nothing else**. The build checks that the
  folder is still the one it made, owned by you and not a link, when it makes it and again before it puts the file in place; that
  narrows, and does not close, a race with someone who can write in the index folder and rename the folder in the moments between,
  since SQLite makes the file through the folder's name. The file is private to you, is derived from the cards alone, and can be deleted. A vector is kept
  while the text it was made from (its SHA-256 is stored with it, without any prefix), the model and the document prefix are the
  same, so a second run sends nothing; a
  card that changed has its vector made again. `--again` makes every vector again. The file says which model made the vectors (the
  name the bridge reported, and the name in your config), their dimension and a hash of the **document prefix** they were made with
  (see [Calling a model](#calling-a-model); the hash of an empty text if the entry has none); a file of another format, with other
  tables, a trigger or a view, a link, or made for another model, dimension or document prefix than the ones set, is **not reused:
  the run replaces it**, and the counts say `replaced`. The file is of format 2: **a file of the earlier format is refused by a
  search with the command to run, and the first `card-vectors` after this change replaces it** (every text is sent again). A change
  of the query prefix alone needs no rebuild. If the bridge reports another model than the one that made the vectors that are kept, the run is
  refused and asks for `--again`, so vectors of two models are never mixed. The counts printed are the cards read, the cards with no
  model part, those that could not be read (`left_out`; the exit is 1), the vectors, those `kept` and `made`, the texts sent, the
  model and the dimension. Nothing leaves your network except to the server of the embedding entry.
- **A search by meaning** (`card-search QUERY --meaning`) turns the query, which is any text of up to 2000 characters (a sentence or two
  about a problem, not keywords), into a vector with the same embedding model, and ranks the cards by the cosine between it and the
  closest of each card's three vectors (problem, approach, provides). **The query goes to that model**, and nothing else does. It
  needs `card-vectors` and `card-index` run first, and takes no `--in` and no `--book`. It prints one object:
  `{"meaning": true, "model", "query_prefix", "cards_searched", "stale", "without_vector", "results"}`. `query_prefix` is true if the
  entry has a query prefix, which was put in front of the query (a search never prints the prefix); a search is refused if the file
  was made with another document prefix than the entry has. A result is a keyword result (the same keys,
  the same card text between the untrusted-text markers, the same citation, grounding counts and checks of the row against its card),
  except that `score` is the cosine, **larger being closer** (a keyword score is smaller for a better match), `matched` and
  `excerpt_field` name the field whose vector was closest (`n_problem`, `n_approach` or `n_provides`), and the excerpt is the start of
  that field's text. At most 50 results (10 by default); ties are broken by the order problem, approach, provides for a card and by
  book and version between cards. **A vector is used only if it is still the card's:** its stored text hash must equal the hash of the
  field's text in the catalog, and it must be a vector of the entry's dimension, finite and not all zero. Any other is left out and
  counted in `stale` (a count of stored vectors, not of cards: a card changed since `card-vectors`, a book no longer in the catalog, a
  damaged vector), and a card with no vector that can be used is counted in `without_vector` and not searched. `cards_searched` is the
  number of cards with at least one vector that can be used, so the reply says how much of the library the search covered. As in the
  keyword search, a card is checked against its row only when it is in the results, so a damaged row of a card that is ranked below
  the limit goes unnoticed, and one in the results stops the search with the command to run. The
  search is refused, before the query is sent, for a file of vectors made for another model, dimension or document prefix than the
  ones set, of another format, with a trigger or a view, or with a row that is not what the engine writes; and refused if the model that answers for the
  query is not the one that made the vectors. It reads both files read-only and writes nothing. A closeness says how near a field is
  to the query and nothing of whether the field is right: see the `grounding` counts of the result.
- **A problem put to the search** (`python3 -m kb problem-search [--limit N] [--launcher PATH] [--names] [--within SECONDS] -- SUB_PROBLEM ...`) is for a caller that
  has put a problem in general terms and split it into one to five sub-problems (each text of at most 1000 characters; the caller does
  the restating and the splitting). Each is searched by meaning as above. **Each sub-problem goes to
  the embedding model of the config, with its query prefix, and nothing else does unless `--names` is given** (see "Names for a
  problem"). Give them after `--`, so that one that starts with
  a dash is text. `--limit` (1 to 10, 5 by default) is the number of books asked of each sub-problem. It prints one object:
  `{"meaning": true, "model", "query_prefix", "cards_searched", "stale", "without_vector", "sub_problems", "books"}`. `sub_problems` lists,
  in the order given, `{"sub_problem": n, "books": [{"book_id", "version_id", "rank", "score"}]}`. `books` holds each book once, best
  first (by its best score, then by book id): the result of a search by meaning as above, **without its `text`** (read the card with
  `card-show` and the book with `read`) and with `found_by`, a list of `{"sub_problem", "rank", "score"}` for each sub-problem that
  returned the book; its `score` is the best of them. The excerpt carries the untrusted-text marker and the citation starts with the
  book's title. **Nothing is set aside by field**: no card says which field a book belongs to (a shelf is not a field, and a card keeps
  the shelf its book had when the card was made, `default` on every card as of 2026-12-03: `docs/specs/card.md`), so the caller decides
  from what the owner asked for: for ideas from other fields it sets aside the books of the problem's own field, for a question in a
  field the library is mainly about it keeps them as the answer, and when it cannot tell it keeps both groups under two headings and says
  so (step 5 of the skill `pose-a-problem`). Everything that can be refused is refused before the first sub-problem is sent (the
  count, the length and the text of the sub-problems, the limit, the launcher, a missing or foreign file of vectors); a search that fails
  later fails the whole command and prints nothing. The reply is measured as it will be printed, and one of more than 61,000 characters
  is refused before anything is printed, with a lower limit named, because the helper that an agent calls reads at most 65,536
  characters and a cut reply is not valid JSON. If the cards or the vectors change between two sub-problems the command is refused.
  `--launcher` is the absolute path of an executable file, for a caller whose `PATH` does not hold `wb`; without it `wb` is looked for
  on the `PATH` as for every model call.
- **The same, from a project, through the `kb` helper** (`wb run kb problem-search [--limit 1-10] [--timeout 1-600] [--] SUB_PROBLEM ...`, one to five
  sub-problems, each one line of at most 1000 characters). It starts the command above with a fixed argument shape and the helper's short
  environment, and prints the reply between its marker lines with the paths of this machine hidden, within its time limit (300 seconds by default, or `--timeout <1-600>`), with the helper's own line `the call took <S> seconds (the limit for this command is <N>)` under the begin marker, before the engine's text (every framed reply has it, that of a failed run too).
  **It sends the sub-problems out**, as `theme-walk` (below) sends its questions: they go to the embedding model of the config and to
  nothing else (`search`, `read` and `card` send nothing; `crawl-topic add` sends a topic's text, through the crawl, to the query model
  and to outside search services, and `crawl-work add` an identifier or a title to outside services). `problem-search` and `theme-walk` are owner-run:
  the package declares them so, offering the level `none`, and agents are refused them until the owner sets `wb run kb problem-search`
  and `wb run kb theme-walk` to `none` and re-renders the project. An agent may also write records: `used add`, `news --seen` and the
  crawl requests. The owner's steps for each project, in order: approve the new kb package; upgrade both kb and the workbench there;
  set the two keys to `none`, once per machine; re-render the project; and see `wb check` say the rendering is current. The helper's `PATH` does not hold `wb`, so you add a third key to the owner-only
  `~/.config/knowledge-base/helper.json`: `"launcher": "<absolute path of wb>"`. It must be a plain absolute path (no link, no `..`) to an
  executable file outside the project, owned by you or root and not writable by its group or everyone (the folders above it are not
  examined, as for the engine and python keys); a settings file that holds a launcher which fails this stops every argument of the helper, and
  the helper passes it as `--launcher`. No text of a caller names a program, a server or a path, and the helper never reads a launcher
  from the project or the environment. The package must be installed again in the workbench before `wb run kb problem-search` exists.
  The package also ships a skill, `pose-a-problem` (`package/kb/harness/neutral/skills/pose-a-problem/SKILL.md`), that tells an agent
  how to put a problem in general terms, split it, call this, set aside the books of the problem's own field, keep them as the answer or
  keep both groups, as the owner asked, give a reason made from
  each kept book's matched text, read the book's card with `wb run kb card` first and then a passage before relying on it. It is one of
  four skills the package ships: `find-a-passage` tells an agent how to search by words with `wb run kb search`, read the passage back with
  `wb run kb read` and quote it with its citation, and names `card` for what a book is about; `walk-from-themes` how to walk from themes
  with `wb run kb theme-walk` (below) and read a lead's card first; and `suggest-topics` how to propose topics for
  the owner's crawl when a search found a gap, writing nothing itself.
- **Limits of the vectors that are known and not fixed** (from a security review of the search by meaning; the files are private to you
  and small, and a person who could change them is you or a program run as you).
  - The text hash in `vectors.sqlite` binds a vector to the text it was made from, not the other way: a person who can write the file
    can put any vector under a correct hash, to rank a card first or last, and `card-vectors` keeps it while the text is unchanged.
    **`card-vectors --again` makes every vector again from the cards** and is the recovery. The same holds for the hash of the
    document prefix in the file: someone who can write it can set it to the config's value and have vectors made with another
    prefix kept.
  - A file of vectors and the catalog are read whole into memory when searched or rebuilt, with no cap on their size or on the time
    taken, as the catalog is when it is built; the size of your library is the bound.
  - The time limit of a build is for each call to the bridge, not for the whole build, so a very slow server makes a long build.
  - A damaged file of vectors is refused with the command to run; it is never repaired in place.

### The trial: do the cards help?

```sh
python3 -m kb trial CORPUS REPORT [--replace]
```

`trial` compares what a search of the cards finds with what a search of the full text finds, on questions you choose. You start it;
it reads the library and the two indexes and nothing else, calls no model, sends nothing anywhere and changes nothing. Both files
are held **outside the repository**: it refuses a corpus or a report path inside the project's folder (links followed), because
questions from your own projects must not be committed. It reports numbers and never decides.

- **The corpus** is a JSON file you write: `{"format": 1, "questions": [{"id": "q1", "text": "...", "queries": ["short plain words", ...],
  "right": ["<book id>", ...]}], "field_words": ["optional", ...]}`. A question has 1 to 10 queries, and 1 to 50 right books, named by
  you. The queries are plain words, as an agent would write them (a search of the cards needs every word to match, as spelled), and
  both searches get the same queries. Write the queries before the first run and do not change them after seeing results; a change is
  a new corpus file, and the report records the file's sha256.
- **The searches.** Each query is run four ways: the cards (all fields), the summary side of the cards, the neutral side, and the
  full text (the first 50 blocks, taken to books in the order of their first appearance; for a common word the limit is reached and the
  books are a lower bound, which the report says for each query).
- **The rules of the numbers.** A book's *place* in one search of one query is counted from 1 by its first appearance. For a question
  the books found are the union over its queries; a book's place is the smallest it has in any query, and books of the same place are
  ordered by book id. A right book is *found* if any query found it. The unit is a (question, right book) pair. A right book with no
  card is *uncovered* and is left out of the card measures and of the comparison (it counts only in the full-text recall over all
  pairs), so a missing card is never read as a search that missed. *Recall* is the share of covered pairs found; *cards-only,
  text-only, both, neither* count covered pairs, "cards" meaning the search of all fields; the *hit rate* is the share of questions
  with a covered right book in which some right book was found; a question's *reciprocal rank* is one over the place of its best
  right book (zero if none), and the mean is over the same questions; *noise* is the number of distinct books found that are not
  right. Every number is given with its count. The *place* is the best place a book has in any query, not its position in the merged
  list: a book at place 2 in one query is at place 2 even if three other books are at place 1 elsewhere. The report also holds, for
  each query, the right books it found with their places and its noise, and for each question and search its hit and reciprocal rank.
  The full-text search is scored on all right books, the card searches on the covered ones. Limits: 200 questions, a corpus of 1 MB,
  question text of 1,000 characters, 500 field words; the card search returns at most 50 cards a query.
- **The cards.** For each card the number of words of each field and in all, and the *leaked* words: words of four or more letters of
  its title and topics that its neutral fields repeat, less a short list of common words, plus every word of `field_words` (of any
  length, matched without regard to case) that they repeat; and the share of cards that leak. This is a rough measure of whether
  the neutral description keeps the book's field out; it is a word list, not a judgment.
- **Uncovered books.** A right book left out of the card measures is listed with its reason: `no card`, `card cannot be read` (its
  newest card fails its checks, which `card-index` also leaves out) or `book is not active`. Right books that the text index does not
  hold are listed apart as `text_uncovered`, since the full-text search could not find them; `index` is not checked for freshness
  beyond its presence, and `trial` refuses if the catalog or the text index changes while it runs.
- **The report** (JSON, mode 600, never over a file that exists unless `--replace`) holds the queries and the books each search found
  in order, the numbers above, the uncovered books, the corpus hash and the date, and an **input manifest**: the library, each card's
  book, version, generation and hash, and the sha256 of the catalog file and of the text index, so that a later reader knows which cards
  gave the result. `trial` refuses a catalog that is not the one the cards make (a card made after the last `card-index`) and a
  missing text index. It prints the numbers and the corpus hash, not the questions.
- **What it cannot show.** A small library and a few questions make a finding for you to weigh, not a measure of how well the library
  serves your real use.

### The trial of cross-field search: problems and four searches

```sh
python3 -m kb trial-problems CORPUS REPORT [--replace] [--check]
```

`trial-problems` runs problems that you choose through four searches over the same library and reports where the books you expect
come. You start it; it reads the library and writes only the report. Both files are held **outside the repository** (a path inside the
project's folder, links followed, is refused). It reports numbers and never decides; the reading of them is for the plan or for you.
**Searches M and P send sentences out:** each problem text (M) and each sub-problem (P) goes, with the query prefix of the config, to
the embedding model that the config sets for `card-embed`, and to nothing else (at most 50 problems and 250 sub-problems, one
call each); T and K send nothing. `--check` reads the corpus and the library, resolves the titles and prints what would be sent, with
no call and no report.

- **The corpus** is a JSON file you write: `{"format": 1, "problems": [{"id": "p1", "control": false, "text": "the problem in the words of its
  field", "expected": ["<full title of a book from another field>", ...], "home": ["<title of a book of the problem's own field>", ...],
  "keyword_queries": ["one to three plain words", ...], "sub_problems": ["one idea in general terms", ...]}]}`. There are 1 to 50
  problems; a title is the title as the catalog stores it (for example `Simulated annealing - Wikipedia`) and must match exactly one
  book; a problem has 1 to 20 expected titles unless it is a control, which has none and is a problem that no book should answer;
  1 to 3 keyword queries and 1 to 5 sub-problems, of at most 1,000 characters each. Write the queries and sub-problems before the
  first run, without the library or the expected books in view, and do not change them after seeing results; the report records the
  file's sha256.
- **The four searches.** **T**, the text search of the books (`search`), once for each keyword query. **K**, the keyword search of the
  cards, all their fields, once for each keyword query. **M**, the search by meaning with the problem text as written. **P**, the
  problem search with the sub-problems, 10 books asked for each.
- **How a book is placed**, one rule for each search. T and K: the rule of `trial` (a book's place in one query is counted from 1 by
  its first appearance, over several queries it is the smallest it has, and books of the same place are ordered by book id). M: the
  order of its list. P: the position in the merged list that `problem-search` returns (best score, then book id); the ranks inside a
  sub-problem are not used. Each list holds at most 50 books.
- **The measures**, for a problem with expected books: the *place* of each expected book (`null` if not in the list); the same *after
  setting aside*, with the home books taken out of the lists, which simulates a perfect setting aside of the problem's own field;
  *hit at 5* (an expected book at a place of 5 or less) and the same after setting aside; the *reciprocal rank* of the best-placed
  expected book; and the number of home books among the books at a place of 5 or less. A control has no measures and lists its books.
  Every search lists the books at a place of 5 or less with their titles, and M and P their scores. The summary counts, over the
  problems with expected books, the hits, the pairs (problem, expected book) at a place of 10 or less, and the mean reciprocal rank,
  each with the number it is out of.
- **The report** (JSON, mode 600, never over a file that exists unless `--replace`) holds the problems with their texts, the lists, the
  measures and the summary, the corpus hash, the date, and a manifest: the library, the sha256 of the catalog, the text index and the
  vectors, the model, whether a query prefix was used (never the prefix), and how many cards the search by meaning covers. The command
  refuses a catalog that is not the one the cards make, a missing text index, catalog or vectors, vectors made by another model,
  dimension or document prefix than the config sets, and **vectors that are not current** (a stored vector whose card text has
  changed, or a card with no vector: it names `card-vectors`), all before anything is sent; and it refuses, writing no report, if one
  call fails or a file changes during the run. The text index is checked only for its presence, as `trial` checks it, so run `index`
  after books are added. It prints the summary, the hashes and the number of sentences sent, not the problems.
- **What it cannot show.** A few problems that one person chose, in a small library, make a finding for you to weigh, not a measure of
  how well the library serves your real use. The setting aside of the home field is simulated by your list of home books; how well an
  agent does it is not measured.

### How accurate are the cards? A sample to label

```sh
python3 -m kb card-sample OUTDIR [--items 80] [--calibration 15] [--seed N] [--generation G ...] [--book BOOK_ID ...] [--added N] [--field FIELD ...] [--marks MARK=N ...]
python3 -m kb card-accuracy ITEMS KEY [--by-mark]
python3 -m kb card-agreement FIRST SECOND
```

These three measure whether the claims on a card are in the book. They call no model and change nothing in the library. The files
are held **outside the repository** (a folder inside the project's folder, links followed, is refused), in a private folder.

- **`card-sample`** draws a blind sample of card items from the generations you name (default: the newest card of each version):
  the sentences of the summary, the topics, key ideas, caveats and the five neutral fields. It does not draw adjacent topics or the
  "useful for" lines. The number of items is split over the generations you name (by default the newest card of each version is
  one group, and the key records each card's own generation); within a group the cards are visited in turn and, within a card,
  the fields in turn, so no card or field fills the sample. A card that cannot be read is left out and counted in the printed
  summary (`unreadable_cards`). `--book` (repeat it for several) limits the sample to the books named and leaves the others out.
  `--added N` draws N of the items from those that a second round added (see the task `card-more`), counts them in the sample and
  in the share of their generation, and marks them in the key; it is refused if the cards hold fewer, or if a generation would
  have more of them than its share. `card-accuracy` then counts them apart as well, under `added`. The items file does not say
  which they are. `--field` (repeat it for several; one of `summary`, `topics`, `key_ideas`, `caveats`, `neutral_problem`,
  `neutral_approach`, `neutral_needs`, `neutral_provides`, `neutral_limits`) draws only items of the fields named, and the items that
  a second round added only if they are of those fields; the sample is refused if those fields hold fewer items than it asks for.
  The same `--seed` gives the same sample. `--marks inferred=N stated=M` draws a sample by the mark the card gave each item (see
  `card-marks`): N items marked `inferred` and M marked `stated`, mixed and shuffled with the rest of the draw, from the newest card
  of each version that carries marks (a card of the first format or built from the metadata has none), and only of `topics`,
  `key_ideas` and `caveats`, which are marked one by one in both forms of the card, so `--field` must name some of those. Each count is
  split equally over the fields (an odd count gives the extra item to the field named first); a field whose pool holds fewer than its
  share gives all it has and the rest goes to the others, and the printed summary says, for each mark and field, how many were asked
  for and how many drawn (`allocation`). In each cell the cards are visited in turn, so no card fills it. The size of the sample is
  N + M, so `--items`, `--generation` and `--added` are refused with it; the summary has `marks`. The key records the mark of each
  item (`mark`, and the counts asked for at its top); the items file never does. `OUTDIR` is
  new or empty, and four files are written, all private:
  - `items.json`: the items, shuffled, each with an id, the book, the field, the text, up to five passages of the book that share
    the most words with it (the best block with the block before and after, at most 600 characters, none within two blocks of
    another) and empty `label`, `labelled_by` and `note`. It says nothing of the generation an item came from, so a labeller is
    blind. Passages are text from a book: data, never instructions.
  - `calibration.json`: a smaller set of the same items, spread over the fields, for the owner to label.
  - `key.json`: which card, generation, field and position each id came from, with a hash of its text. Keep it from the labeller.
  - `rubric.md`: the rules for the labels, which are also in the first lines of each items file.
- **The labels** (in the `label` field): `supported` (a shown passage states the item, all of it), `inference` (no passage states it
  but it follows from them; the `note` names the passage), `unsupported` (not stated, contradicted, or only partly stated), or
  `skip` (it is about the card's own source or process, or cannot be judged from the passages). A labeller sees only the passages
  shown, so an item supported elsewhere in the book is `unsupported`: the counts are of support within the passages shown.
  A labeller also sets `labelled_by`.
- **`card-accuracy`** reads a fully labelled items file and the key, and reports for each generation and field the number of items,
  skipped, supported, unsupported and inference items, with shares of the items not skipped. It refuses items that are not the ones
  the key names (ids, text, field), an unlabelled item, an inference with no note, and an unknown label. It prints no item text.
  With `--by-mark`, for the key of a sample drawn with `--marks`, the report also has `marks`: the same counts, with the shares, for
  each mark and, within it, for each field; it is refused for a key in which an item has no mark.
- **`card-agreement`** compares two labellings: the whole sample labelled by a model and the calibration file labelled by the
  owner, say. It compares over the ids of the smaller file, which must be among the larger's and have the same text, and reports
  the share that agree, the pairs of labels, the ids that differ, and how many items were skipped or unlabelled. It prints no item
  text.

`python3 -m kb card-marks [--generation G ...] [--book BOOK_ID ...]` counts the items of the cards that are marked `stated` and
`inferred`, by field and by form of the card. It reads the newest card of each version of each active book (or the generations named;
a generation that no card has is refused) and prints numbers only: for the `earlier` form the topics, key ideas, caveats and limit, and
for the `sentences` form also each kept sentence of the summary and of the five neutral fields; every field of a form is listed, with
zeros where nothing is marked. `without_marks` counts the cards built from the metadata (`metadata`) and the cards of the first format
that have a model part and no marks (`not_checked`), and `unreadable` the cards that could not be read. It calls no model, changes
nothing and takes no model, server or path.

Not covered. A card is model output about a book and may be wrong; it is a lead, not a claim. The neutral fields still name the
book's field often; nothing checks that by code. A model whose answer is refused for its shape (a list longer than its limit, say) is
asked once more with the reason, and the card fails only if that answer is refused too. The stage state has no stage for cards. The model call layer and the card commands were run on three
real books, on a server that serves a small and a larger model: a short page made its card in a few seconds once the model was
loaded, a three-piece paper in under a minute, and a 13-piece paper (12 read) in under two minutes.

## Themes

A theme is an idea-level piece of what a version says: a title, a summary in the source's words, a description in words of no field in
five parts (problem, method, needs, provides, limits), each part marked `stated` or `inferred`, an anchor that points back to one
contiguous stretch of the converted text, a type (`problem`, `method`, `finding`, `concept` or `other`), a confidence from 0 to 1, how it
was made and a list of flags (`docs/specs/theme.md`). The engine holds the form of a theme and its keeping (`kb/theme.py`,
`engine/tests/test_theme.py`), makes and checks themes with models (`kb/themeextract.py`, `kb/themecheck.py`) and makes them for the whole library with
`python3 -m kb themes-run` (`kb/themerun.py`); nothing reads them yet, not search, links or the walk (the plans
`2026-11-11-make-the-theme-the-unit-of-the-weave` and `2026-11-11-run-the-theme-extraction-over-the-library`).

The themes of a version are filed together as a generation, a payload `derived/theme/<n>` holding the one file `themes.json`, read-only
and marked untrusted, through the same incoming area as a card. A new generation is the next number and never changes an earlier one. A
generation read without a number is the newest one that passes its check (its payload against its hashes, the file, and the form of every
theme), and one read by its number is refused if it fails. A read without a number skips a newer generation that fails its check and
returns an older one without saying so, so `theme.damaged` lists the generations of a version that fail, with the reason. The check refuses a key that is not in the form, text over its limit or not in
the cleaned form, a part with text and no mark or with a mark and no text, two themes with one id, a theme of another book or version, and
an anchor whose ends are not locators of one kind made against the conversion the theme names, or whose end of a page or an offset comes
before its start. Whether an anchor holds in the text is not checked here. Everything read from a file of themes is data from outside.

A model names where a theme comes from by a pointer, `{"kind", "start", "end"}`, and code finds the text. The kind is that of the
conversion (`section`, `page` or `offset`) and each end is the place a locator of that kind has: a heading path and a paragraph number
(the heading itself is paragraph 0), a page and a block on it, or a character offset. `theme.anchor_of` turns a pointer into an anchor:
the span is the whole blocks from the block at the start to the block at the end (an offset only chooses its block), the two ends are
locators made by code, the heading path is that of the first block, and the hash covers the whole excerpt (its words, lower-cased,
without punctuation, joined by single spaces). It refuses a pointer that names no block or more than one (two sections with the same
heading), is of another kind than the conversion, has its end before its start, or gives an excerpt of more than 6,000 characters of
the converted text (the blank line between two blocks counts) or with no words; the size is known before the text is copied. `theme.find` finds a stored anchor again in a conversion, the same or another (a reconversion), by its locators and then
by their words, and accepts the result only if the hash of the whole excerpt found equals the stored one (and, in the conversion the
anchor was made against, only if it is exactly the anchor code makes for that text, so a false heading path or an end that is not at the
start of its block does not hold); the status is `found`, `found_by_text` or `not_found` with a reason (an anchor that is not in the form
of an anchor, or a text too large to search, is a refusal and not a status), and `theme.check_against` refuses anything but `found`. Run on 8 real converted books
(4 with sections, 4 PDFs), `anchor_of` and `find` accepted a span of three blocks in each.

**Making the themes of a book** (`kb/themeextract.py`, `kb/schemas/theme.json`; it files nothing itself: `themes-run`, below, makes, checks and files).
`themeextract.make_for_version(store, cfg, book_id)` needs a card that can be read (themes are made after the card), a conversion, and
a model for a new kind of work, `theme`, that you add to the `tasks` of your config (`"tasks": {…, "theme": "<name>"}`; it is optional
for cards, and without it the extraction is refused before anything is sent). The converted text is read in pieces of at most 20,000
bytes, each of whole blocks, every block headed by `<block n, characters a to b>`, where `a` and `b` are where the block starts and ends in the
piece (counted from the start of the piece, so the first block starts at 0; a block of more than 3,000 characters is shown cut, its
header still gives where it really ends, and a theme may still name it). The rules tell the model how long a span may be: the number after `to` in
the header of its last block less the number after `characters` in the header of its first, at most 6,000 characters (the limit that
`theme.anchor_of` checks, read from it), and that a theme with a longer span is thrown away (the prompt is unchanged, though a longer span is now cut and not dropped: see below). The offsets are the ones `theme.anchor_of` measures
a span by, so the model's subtraction is the size the code checks, with the blank lines between blocks and with any block of no text that a
piece leaves out. The prompt of the `theme` job had the version `v2` when each block was headed with its length alone (`v1` in the first
trial, which dropped 16 of 118 themes for a span over the limit; the repeat trial, with `v3`, still dropped 13 of 88, all in PDFs, whose blocks are small
so that the lengths of dozens of them had to be added) and has the version `v4` since the offsets. Since the version `v3` the prompt also has a third data section,
`WORDS TO AVOID`: the words of the book's vocabulary (`themecheck.avoid_words`: the words of the title, then of the card's topics, then the
book's own frequent and rare words, the one used most first; none that half the books hold; at most 80), or the word `none`, and the rules say that
the five parts of a description must not use any word of the section or any other word that only people of the book's field use, with a worked
example of a text from a field the library does not hold (beekeeping) and its five parts in general words, and that the answer is about the book's text and not the
example. The words of the example's own parts are never in the list, so the prompt does not tell the model to avoid a word its example uses.
`make_and_check_for_version` gives the words; `make_for_version` alone gives none. On the six books of the first trial the list of 80 would have
held 296 of the 354 words that the first trial flagged (all of them for four books, 78 to 79 percent for the two books whose vocabulary is
larger than 80 words). A piece goes to the model with the title of the book, as data in sections of their own between delimiters that hold a random
token no input holds, and the model answers with ten lists of the same length, one item for each theme (at most 8 asked): title, type,
summary, the first and last block that state it, the five parts of a description in words of no field, and a confidence. The model names
blocks, never quotes: code turns the numbers into a pointer and `theme.anchor_of` finds the text. A theme is dropped, with the piece, its
title and the reason, if its blocks are not numbers or not in the piece, if its pointer does not hold (two sections with the same
heading, a first block that is over 6,000 characters alone, or an excerpt with no words), if its type is `proof` or `definition` (a definition that serves only the
text), if its title imitates the markers of untrusted text (a title or summary that is empty never gets past the answer check of the model
layer, but the drafting drops one too). **A span of more than 6,000 characters is not dropped but cut** to the longest run of blocks from its first block that fits (counted as the code counts a span,
with the blank lines between), and the theme carries the flag `span_cut`, with what was named and what was kept (`named 8994 characters in blocks 12 to 45; kept 5010 characters in blocks 12 to 31`). The anchor is over the cut span,
so the check of support reads the cut excerpt, and a part that only the cut-off blocks supported stays `inferred`; the theme is merged and ordered by the cut span. If the longest run that fits has no words, or the first block is over the limit alone, the theme is dropped with the reason it
had before. This applies to a web page as to a PDF. A trial on 12 of the 40 PDFs of the owner's local library (not in the repository) found 10 spans over the limit in 155 themes proposed, 1.02 to 2.3 times the limit, and a cut would have kept a median 49 percent of each; the themes already made are not changed by it. A theme is never dropped for its confidence: the first number of what the model wrote is read (a
comma between digits is a decimal point, a number followed by `%` or the word `percent` is a share, a number outside 0 to 1 is put to the
nearest end, a hyphen after a letter is not a minus sign), and with no number the first of the words `high`, `medium` and `low` is 0.9, 0.6
or 0.3. The word `one` or `zero` alone (also `one.0`, `zero.`) is 1.0 or 0.0, because a model wrote `one` for 69 percent of the confidences
in the trial on three PDFs; `one of them` or `someone` is not read. A fraction or a range (`8/10`, `0.5-0.9`) and a denied word (`not high`) are not read, and nothing else is: they are unreadable, and the
theme is kept with the confidence 0.5 and a flag `confidence_unreadable` whose detail is what the model wrote (the first trial dropped 29 of
118 themes for it). Known limit: a text such as `5 (50%)` is read by its first number. When two near-identical themes are merged, a
confidence that was read beats one that was guessed, whatever the numbers.
A type that is not one of the five is kept as `other`. Of two themes whose blocks overlap by 80 percent or more and whose summaries repeat each other
the one of higher confidence is kept. Every non-empty part of a description is marked `inferred`: the model wrote it from the text and no
check has yet shown that the excerpt supports it. A reply refused for its shape is asked once more with the reason, as for cards, and the
refusal is kept in the folder `refused` of the index root; a reply of more than 24 themes is a runaway, is not asked again, makes nothing and
is kept aside (`ThemeRefused`). A book of more than 150 pieces is refused, not sampled. Read-only, on the 175 versions of the library that
have a conversion and a card: a median of 3 pieces, at most 24, 559 in all, so one call for each piece would be 559 calls. Called with
no journal, a run that stops makes the book again from its first piece and the calls already paid for are lost; a run over the library gives each book a journal (see "A run over the library").
The answer check of the model layer refuses an empty item in a list, so the prompt asks for the word `none` for a part that the text
says nothing about, and code reads `none` (and `n/a`, `not stated`, `not applicable`, `nothing`, with spaces and full stops around)
as no text. Known limits: a section whose heading path is the same as another's (two sections called "Notes") cannot be named by a
pointer, so the themes under it are dropped with that reason; a truncated or partial conversion gives themes with no mark that the end
is missing; there is no bound on the number of themes of a whole book other than 2,000 in a generation and 24 in a reply; and the merge of
near-identical themes is one pass and does not compare a theme with those it replaced.

**Checking the descriptions of themes** (`kb/themecheck.py`, `kb/schemas/theme-check.json`; it files nothing itself: `themes-run`, below,
makes, checks and files). `themecheck.make_and_check_for_version(store, cfg, book_id)` makes the themes (above) and then checks each one in two ways. It
needs a second new kind of work in your config, `"theme-check": "<name>"` (optional for cards; without it nothing is sent, and both models
are found before the first call). *The words of the field:* a book's vocabulary is the words of its title, of the topics and adjacent
topics of its card, and the words that occur at least 5 times in its text while at most 15 percent of the books of the library hold them,
less the words that half of the books or more hold (a word is a run of four or more letters, folded to plain lower case, not stemmed). A
description that holds a word of the *flag* vocabulary as a whole word is flagged (`field_words`, with the words found) and kept; the flag vocabulary is the vocabulary less any word that
5 percent of the books or more hold (`themecheck.FLAG_SHARE`, `flag_vocabulary`; a word that no book holds is kept), whatever the word's source, and the words the extraction is told to
avoid are still those of the whole vocabulary. The 5 percent is a judgement and not a measurement: a read-only count on the owner's local library (not in the repository), over its 1,913 themes in 175 books on 2026-11-12, showed that
the vocabulary without this limit flagged 1,479 of them (77.3 percent), and with the limit of 1, 3, 5, 8 and 15 percent it would flag 4.0, 18.0, 27.4, 40.3 and 63.1 percent; there is no
ground truth of leak or no leak. The themes made before this limit carry the earlier flags until they are flagged again with `themes-reflag` (below). *Support:* a
second model is shown the excerpt and the parts of the description that have text, and says for each whether the excerpt supports it
(`supports`, `partly`, `no`); a part it says is supported is marked `stated`, every other stays `inferred`. One call for each theme. A
check whose answer is refused, asked once more with the reason and refused again, drops its theme as `unchecked` and the refusals are
kept aside; the others go on. A theme with no part of a description is not asked about and is flagged `no_description`. The anchor of every
theme is checked against the text before anything is sent. Read-only, on the 175 cards of the owner's local library (not in the repository), the vocabulary of a book has a
median of 47 words, and applied to the neutral fields of the existing cards it flags 174 of 175 (the title alone 119, the title and topics
173, so the words of the text hardly change the number). Of the 1,445 words flagged in them, 822 come from the card's topics, 425 only from
the text and 198 from the title; the most often flagged are mostly terms of a field (training, distributed, neural, transformer,
stochastic, reinforcement, quantum, hash) with some generic ones (search, language, memory, critical). So the rule finds the field's words
that the card prompt lets through, with some false flags. The prompt for themes gives the same instruction (no name of a field, game,
product or person), so whether the descriptions of themes do better is not known; Increment E measures it (the figures in this paragraph from "Read-only, on the 175 cards" are those of the
flag before the limit of 5 percent). The flag is a reason to look
and not a verdict. A book whose conversion cannot be read is left out of the count of the library.

**The vectors of the themes and a search by meaning** (`kb/themevectors.py`; `python3 -m kb theme-vectors [--again]` and `python3 -m kb theme-search QUERY [--limit N]`; no option names a model, a server or an address). *`theme-vectors`* makes the file
`theme-vectors.sqlite` in the index root from the cards and the themes alone: the store gives the list of active books, and for each book its newest card and its newest valid generation of themes are read (no book text, conversion or manifest is
opened). For each theme up to seven texts are embedded with the model the config sets for `card-embed`, the same entry as the cards use: its summary, its whole description as one text (the parts that have text, in order, each led by its name), and each of its five parts
(the needs and the limits too: the cards leave them out because a sample found most of their sentences not in the book, which has not been measured for themes). **Those texts go to the embedding server in the clear**, each once however many themes hold it, and nothing else does.
A vector whose text, model and document prefix have not changed is kept, so a second run sends nothing. A file that is not this engine's, is damaged or of another format, or was made for another model, dimension or prefix is not reused: the build makes every vector and puts the new file
in place only when it is whole (`replaced`); a failed build leaves the old file. **A bounded build (`max_texts`, the crawl's idle window) over a usable file patches it** (plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment A): it reads the library once, and from the file only the key, hash, type and length of each vector and the theme rows, with the bytes of just the kept vectors that the batch's rows copy (each checked, and a text whose vector fails is sent again); then, under the writers' lock and only if the file is still the one it read (its device, inode, size and modification time, taken before and after the read, else `Busy`), it clones the file into a private folder of the build (APFS `clonefile` with `CLONE_NOFOLLOW`, which copies no data; a copy that opens the source with `O_NOFOLLOW` where there is none), writes only the rows that change in one transaction on the clone and renames it into place, so that a reader's open connection keeps the whole file it opened and a build that is killed leaves only its own folder. The rows are those a whole build writes, but for a stored vector of the right length that is not finite or is all zero, which the patch keeps when it does not copy it and the rewrite makes again (this engine never writes one). A patch that changes nothing writes nothing. A stop after the last call, once the lock is held, or before the rename is a cut with nothing put in place. A file that is locked or busy is `Busy`, never one that cannot be used. With `least`, a bound below the smaller of it and the texts that wait sends nothing (`limited`). The result also gives `waiting` (the texts with no usable vector before the build), `patched`, `copied` (`clone` or `copy`), `written` and `limited`. Measured on 2027-01-01 with this change over `473b6ba`, on a clone of the owner's 3.9 GB file (Python 3.15.0, sqlite 3.54.1, the crawl loop running, the embedding a stub so that nothing was sent, single runs): the clone took 0.00 seconds, the read 33 seconds with 10,024 texts waiting, and a patch of 40 or 1,500 texts about 33 seconds in all; 1,500 texts made the file 20 MB larger, and ten patches of 40 another 5 MB. **The idle window of the unattended crawl** (`kb/crawlidle.py`, the part `theme_vectors`, after the card vectors and before the themes, in the rest of the vectors' share: Increment B of that plan) runs such builds one after another, each bounded by what the time to the share's end holds at 36 seconds a build and 0.03 a text (by three quarters of the time left after the 36 seconds, and at most 2,000 texts; a build that had to copy the file says so on its line and is the window's last), with `least` 20 and the share's end as its stop; it counts nothing first, and reads nothing when no batch of 20 fits. The counts printed are the books (each counted once), those left out (`inactive`, `no_card`, `no_themes`, `unreadable`) and built, the themes, the vectors, those `kept` and `made`, the texts sent, the model and the dimension; the exit is 1 if a book could not be read.
*`theme-search`* turns the query (text of up to 2000 characters) into a vector with the same model (**the query goes to that model**, with the entry's query prefix if it has one) and ranks the themes by the cosine between it and the closest of each theme's vectors, larger being closer: one result for each theme, at most 50 (10 by default) and at most `--per-book N` of one book (0 to 50; 2 by default, 0 for no limit: a theme is left out if N themes of its book come before it in the ranking, so a page is filled from further down it),
ties going to the first text in the order summary, description, problem, method, needs, provides, limits and then to the first theme. It prints one object `{"meaning": true, "model", "query_prefix", "built", "themes_searched", "stale", "without_vector", "per_book", "held_back", "results"}`; `per_book` is the number used and `held_back` the number of themes searched that are over the limit of their book, counted over the whole ranking whatever `--limit` is (so a page can be shorter than the limit, and it does not change from one query to another of the same file). A result gives the theme id and its place (book, version, generations), the book's title, the theme's title, type, summary and confidence,
the whole anchor (`start`, `end`, `path`, `excerpt_sha256`), `matched` and `excerpt_field` (the text whose vector was closest) with the excerpt and `excerpt_mark` (`stated` or `inferred` for a part, `null` for the summary and the whole description), the flags, the citation line and the theme as text between the untrusted-text markers. The excerpt is the start of that text, cut to one line of about 400 characters as in the keyword search; every text of the file that is printed is cleaned, and withheld whole if it holds the words of a marker (as a card is shown), and `[stated]` and `[inferred]` in a text are changed to `(stated)` and `(inferred)`. The anchor is printed
whole, its path included, so that a reader can find the passage again, and it is data in the object and not text between the markers: its numbers, kinds, conversion and hashes are as the theme holds them, and each heading of its path, and of the path of an end that is a locator of a section, is shown as every text of the file is (cleaned, and withheld whole if it holds the words of a marker; `[stated]` and `[inferred]` made round). A heading that is changed no longer equals the one in the locator, which then finds its block by the words of its excerpt (`found_by_text`) and not by the place. The time the file was built must be the form the build writes (UTC, to the second) or the file is refused. The citation is the card's, then
the section of the anchor in brackets (the headings are cleaned and cut, and withheld whole if they hold the words of a marker together) and `Language: not recorded` (no card or theme records the language of its source). A vector is used only if it is still the theme's: its stored hash must equal the hash the theme's row holds for that text, and it must be of the entry's dimension, finite and not all zero; any other is left out and counted in `stale`, and a theme with no vector that can be used is counted in `without_vector` and not searched.
The search is refused before the query is sent for a missing file, a link, a file for another model, dimension or prefix, a row that is not what the engine writes (a theme that does not pass the check of a theme, a hash that is not that of its texts, a title or line that is not clean), and after it for a reply from another model than the one that made the vectors. **The file shows the themes as of its build**: a generation of themes filed later is not found until `theme-vectors` is run again. The search reads the vectors from the file one at a time and keeps, for each theme, only the closest score so far and the text it was for, so its memory is the themes' rows and one vector, and does not grow with the number of vectors (in a test at the real size, 1,913 themes and 11,791 vectors of 2,560 numbers with random vectors, it peaked at 62 MB where reading them all into lists took about 2.5 GB). **With numpy** (the search imports it inside the function, so that it runs without it), it reads the vectors in blocks of 256 KiB of 32-bit numbers, through the same reader and its checks, scores a block at once, keeps for each theme its best score and the texts within 1e-9 of it, and then scores again exactly (in plain Python, as without numpy) every theme at or near the cut of the page, so that the page, its scores and its counts are the ones the search without numpy gives; on the owner's library (143,524 vectors, 2026-12-03, the plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk`) a search took 7.3 to 9.8 seconds with numpy and 57 to 63 without, with the same 40 pages. Run `theme-search` with `engine/.venv/bin/python` to have numpy; `python3` without it gives the same results slowly. `themevectors.search_open` searches several queries (a list of 1 to 20 texts) over a connection the caller holds open and the theme rows it read on it, in one pass, each query sent alone and in order and none after a refused reply; the walk uses it. The build keeps each vector as the bytes it is stored in (905 MB at that size, most of it one reply of the embedding call held as lists).

**The links between themes: the weave of same mechanism** (`kb/weave.py`; `engine/.venv/bin/python -m kb theme-links build`, which needs numpy from the pinned environment and takes no option that names a model, a server or an address). *`build`* reads the file of the theme vectors (`theme-vectors.sqlite`) read-only, checked as the search checks it (a file for another model, dimension or document prefix than the config sets, a missing one, a link or one that is not the engine's is refused before anything is written), and writes `weave-same-mechanism.sqlite` in the index root; it sends nothing to any model (it needs the model work of the config to be on, and the embedding entry of `card-embed`, only to find which model made the vectors). Only a vector whose text is the text the theme still has counts, and a theme with no usable summary vector or method vector is left out and counted (`left_out`, with `left_out_reasons`). The selection is the rule of the weave spec (`docs/specs/weave.md`): a link joins two themes of different books; the closeness of two themes is the dot product of their unit vectors, kept as an integer in billionths; the summary closeness over all such pairs gives three exact edges (the 25th, 50th and 75th percentile) and so four bands of wording distance (a pair exactly on an edge is in the band above it); a link is kept only if the method closeness is greater than the exact median of all such pairs (the floor); each theme has 3 slots in each band (at most 12 links), a link takes a slot at each end, a theme links to at most one theme of one book in a band, and links are taken strongest first, a tie going to the keys of the themes. Each theme puts forward only its 300 closest partners in each band, so that memory grows with the number of themes and not with its square; a theme whose candidates in a band are all taken gets no further link there. The median and the edges are found in fixed memory by a radix selection over blocks of the vectors, and equal the values of `numpy.median` and `numpy.quantile`. The file holds `meta` (the model, dimension, document prefix and build time of the vectors file it was made from, the generation, the edges and the median, the slots, the number of candidates, the time and the version of numpy), `themes` (every theme the build processed, those left with no link included, with its theme generation, the hashes of its method text and its summary text, and its number of links) and `links` (the two keys, the method closeness, the wording distance and the band). It is written in a folder of its own under a lock, mode 600, and renamed into place; the generation before is kept as it was in `weave-same-mechanism.previous.sqlite` (a second name for the same file, or a copy where a link cannot be made, put in place before the new file; a repair must write a new file and rename it and never write the file in place, or it would change the generation before), and a file in the way that is not a weave is replaced and said so (`replaced`), the generation going on from the generation before if that is a weave. `weave.read` checks every row it reads (the shape of the file, the meta, the keys, that each link is above the floor and in the band its wording gives, the slot rule, and that the number of links of a theme is the number it has). **Limits that a security review of the weave found and the owner accepted:** a weave file has no integrity tag, so a `repair` keeps the edges, the median, the slots and the cut that the weave in place holds, and only a full `build` works them out again from the vectors (a forged weave that is well formed would be kept as it is); a leftover folder of a killed build that cannot be removed (read-only inside, or another user's) makes a build or a repair refuse, naming it, until the owner removes it; a hot journal next to the weave makes the weave unreadable, and a build then goes on from the generation before, so the number can go back; a generation of twelve digits is the highest a weave can hold, and a build or a repair then refuses before it works anything out, naming the two files to remove (the weave and the generation before, which holds the number too); `read` refuses a median or edges in any form but the one a build writes (one number, three numbers in order, or `null` for both), a forged integer of any size included; and the memory and the time of a build or a repair grow with the number of themes and the cut on the candidates, measured on random themes of the size of the owner's library at about 70 MB and 2 seconds for 1,000 themes, 260 MB and 8 seconds for 2,000 and 620 MB and 22 seconds for 4,000, so that a library of tens of thousands of themes would need several gigabytes and an index for the candidates. The counts printed are the themes of the vectors file, those processed (with links and with none), those left out, the links, the links the slot rule makes without the floor and how many of those are no closer than the median (`links_at_or_under_the_floor`), the processed themes with no link in the farthest band, the edges, the median, the pairs, the generation and `replaced`. *`show BOOK_ID THEME_ID [--version V]`* (`engine/.venv/bin/python` is not needed: it imports no numpy) prints the links of one theme: the theme as `theme-search` shows a theme, and for each of the four bands of wording distance (wording-farthest, second, third, wording-nearest) the links of that band, strongest first, each with its kind, the method closeness, the wording closeness (how close the summaries are, so a low number is far apart in wording), the matched texts (the method text of each theme) and the other theme as the search shows it (title, type, summary, anchor, citation, flags, and the theme as text between the untrusted-text markers, every text of a book cleaned and withheld whole if it holds the words of a marker, as the search does it). It reads the vectors file and the weave read-only, sends nothing to any model, and refuses a missing or damaged weave, a vectors file for another model, a theme that is in no file (the message names `theme-search`, which prints the ids), one that is in the vectors file with usable vectors and not yet in the weave (`not yet linked`: the weave was made before it, build again), one that the build left out because it has no usable summary or method vector (a build cannot help: the vectors are made by `theme-vectors`) and one that is in the weave and no longer in the vectors file. Where the weave stands is the rule of `status` below, worked out from what `show` has read and from the library (asked only for the date a waiting book was added): `weave` says how many themes wait (`waiting`), how many are left out (`left_out`), `repair_due` and `full_build_needed`, and a `warning`, the first thing printed and the `weave.note`, is given only when a repair is due or a full build is needed, with the reasons and the command to run (a vectors file built after the weave, which it is whenever the crawl has made vectors since, is not alone a warning); the numbers of the weave are not worked out again from the vectors when it is shown, so a file written by someone else could hold others that look right; a linked theme that has gone from the vectors file is shown as `missing`. The theme is named by its book id and its id, as `theme-search` prints them; with more than one version of the book in the file, `--version` names it. *`status`* (read only; no numpy, no model; it asks the library for nothing but the date a book was added) says what is waiting to be linked and what to do: the themes of the vectors file that the weave has not processed and that have a summary vector and a method vector that count (`waiting.new`), those it processed whose generation or text is not what it recorded (`waiting.changed`: a book whose themes were made again is treated as removed and added again), those that are gone from the vectors file (`gone`), those it processed that ended with no link (`themes_with_no_link`) and those it could not link because they have no usable vector (`left_out`): these last two never wait. A repair is due when the waiting themes are 5 percent or more of the themes in the weave (those that ended with no link included), or the oldest waiting book was added 30 days ago or more (the date the book was added, so a book that is old and whose themes were made again is due at once; a date that is not a date is no age); a full build is needed instead (and the status says so, and why) when more than 5 percent of the themes in the weave changed or are gone, or the vectors are of another model, dimension or document prefix than the weave was made from; the themes that are gone alone make nothing due. A repair is the quick way and not the exact one; the numbers are those of one library of 1,805 themes (on 2026-11-13, evidence in the spec): a build took 5 seconds and a repair 3 to 5.4; a repair for 189 new themes (11.7 percent of the weave before) had 81 percent of its links in common with a full build, five repairs in a row 69 percent (the mean closeness of a link 0.640 against 0.648), and a repair of themes made again at 5 to 9 percent only 59 to 69 percent (the links left as they were, 49 to 62 percent), so the measurements do not argue for raising the limit of 5 percent changed above which a full build is needed. `theme-links build` brings the weave back to what a build gives, and may be run when many themes changed or after some repairs in a row (five is the number measured, not a limit); the numbers are guesses to tune. *`repair [--now]`* (needs numpy) adds what waits: the links of changed and gone themes are dropped, the new and changed themes put forward their closest partners in each band (above the median of the weave, with its edges), these are taken strongest first, a link taking a free slot or replacing the weakest link of a full slot if it is stronger (a link to a theme of a book that the other theme already links to in the band replaces that one if it is stronger and is refused if it is not), and each theme that lost a link then takes its next candidates into free slots only. The edges, the median, the slots and the cut on the candidates are the weave's own. The result is written as a new file under the lock and renamed into place, as a build does, and the generation before is kept as it was; the file in place is never written over. A repair is refused, with nothing written, when a full build is needed (even with `--now`), when nothing waits and no theme is gone, when none of the two triggers holds (unless `--now`), and when the weave in place is not the one the repair started from. A theme that is unchanged but no longer has a summary or a method vector that counts is dropped with its links and counted (`themes_lost_vectors`).

**The weave of same problem** (`kb/weave.py`; the commands of the weave above, each with `--kind same-problem`; `--kind same-mechanism` is the default, so a command without it acts on the first weave as it always did, and the kind is one of the names of `weave.KINDS` and nothing else: `same-mechanism`, `same-problem` and, since the weave of fit together below, `fit-together`). A link joins two themes of different books whose **problem** texts are close: the closeness of a link is that of the problem vectors, the floor is the exact median of the problem closeness over all pairs of themes of different books, and the four bands, the 3 slots in each band, the one link to one book in a band and the cut on the candidates are those of the first weave (the bands come from the summary closeness as before). Each link also carries the closeness of the **method** vectors of its two themes as a number of its own, `method_closeness`, which decides nothing: no link is kept or dropped for it, so a link whose methods are alike is kept, and the number is there for the reader to see how far apart the methods are. A theme is in this weave if it has a usable summary and problem vector, with or without a usable method vector; any other is left out and counted. A link with an end that has no usable method vector carries `null` for `method_closeness` and is otherwise like any other (plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`). The file is `weave-same-problem.sqlite` (and `weave-same-problem.previous.sqlite` for the generation before), written under the same lock as the first weave; its `themes` table holds the hashes of the problem, summary and method texts (the method's empty when the theme was linked with no usable method vector), so that a change of any of the three makes a theme changed, and its `links` table has the sixth number, which may be `null` in this file only. `show --kind same-problem` prints the problem text and the method text of both themes of a link, cleaned and withheld whole if they hold the words of a marker as everywhere, with the three numbers and an explanation of them; `status --kind same-problem` and `repair --kind same-problem` follow the rules of the first weave. The idle window of the crawl repairs both weaves in turn, each with its own entry test of 45 seconds and its own step in the log (`weave` and `weave-same-problem`). **Measured on 2026-12-02 on the owner's library** (Python 3.15.0, numpy as pinned, a 16 GB machine, nothing sent to any model): a build of the second weave over 16,134 themes took 150 seconds with a peak footprint of 7.0 GB (4.6 GB resident), and of the first weave 121 seconds and 5.7 GB over 15,763 themes, so a build is the owner's command, to be run with other large programs closed; a status takes about 7 seconds; a repair of 21 waiting themes took 31 to 32 seconds, and one that was due (889 themes) took 76 seconds in a live window. Since plan `2026-12-02-sort-the-candidates-once-in-the-repair-of-the-symmetric-weaves` the repair sorts its candidates once in each of its two gathers instead of once for each column; on a copy at 21,708 themes, with the crawl stopped, a due repair took 80.6 seconds against 90.0 for same mechanism and 87.5 against 116.9 for same problem, with identical links. **Limit:** the method closeness of a link is checked to be a whole number in range when the file is read and is not worked out again from the vectors, which is the trust the file gives the other two numbers.

**The weave of fit together** (`kb/weave.py`; the commands of the weave above, each with `--kind fit-together`).
- *Direction.* A link has a direction. It runs from a theme that **provides** to a theme of another book that **needs**, and its
  closeness is that of the provides vector of the first to the needs vector of the second. A link is stored as written, never put in
  key order, and A→B beside B→A is two links.
- *Bands and floor.* The bands come from the summary closeness, as in the other weaves. The floor is the exact median of
  provides·needs over the ordered pairs of a provider and a needer of different books.
- *By halves.* A theme with a usable summary and provides vector is a provider, one with a usable summary and needs vector a needer,
  one with both is both; a theme with no usable summary or neither half is left out. A provider-only theme only links out and a
  needer-only theme only links in. The build counts them (`halves`: `both`, `provider_only`, `needer_only`) and gives each left-out
  theme one reason (`no_text`, no summary text or no text for either half; else `no_usable_vector`).
- *Slots.* A theme keeps 3 outgoing and 3 incoming earned links in each band, one book per band at each end.
- *Given links.* A needer with fewer than 2 incoming links is given links from the providers closest to its needs, below the floor
  included; a theme that only provides is never given any. Each is marked `given`. K = 2 and a cap of 3 given links on a provider are the owner's choices (`docs/specs/weave.md`).
  A given link takes an incoming slot and ignores the provider's outgoing slots (the plan's choice), so a theme holds at most 27 links.
- *The file.* It is `weave-fit-together.sqlite` (and `.previous.sqlite`). Its `links` table has a `given` column, its `themes` table
  holds the hashes of the provides, needs and summary texts (a half the theme was not linked by recorded as the empty string), and its
  meta holds K, the cap and `no_provider`, the count of needers left under K. A file whose K or cap is not this engine's is refused, as
  is a given link on a theme that already has K earned ones, an empty summary hash, a row with both halves empty, and a link on a side
  the file records as empty.
- *Show.* `show --kind fit-together` prints, for each band, the outgoing (`out`) and the incoming (`in`) links. Each has its direction,
  its given mark and the provides and needs texts of the two ends, cleaned as everywhere. The theme itself has `halves` (`both`,
  `provider_only` or `needer_only`) and a `halves_note` that says which links it can have: out and in, out only, or in only.
- *Repair.* It drops given links whose needer has earned K, lets the themes that lost a link gather again, each only on the side
  where it lost it (as provider or as needer), and runs the floor over every theme under K. It takes the themes by halves as a build
  does: a theme whose half gained a usable vector is changed, one whose half lost it is a lost vector, each is linked again by the
  halves it has now, and a kept link whose end is no longer of its side is dropped.
- *The idle window.* It repairs it after the other two, under the step `weave-fit-together`.

**Measured on 2026-12-02 on the owner's library** (Python 3.15.0, numpy as pinned, a 16 GB machine, nothing sent to any model):
- A build over 17,292 themes made 168,845 links, 281 of them given, in 139 seconds, with a peak footprint of 10.1 GB (4.2 GB resident).
  It is the owner's command, to be run with other large programs closed.
- A due repair (892 themes) took 178 seconds and 9.0 GB, longer than a build: every theme that lost a link gathered again on both
  sides, and the candidates were sorted once for each of their five columns. Gathering only on the side it lost, and sorting once,
  brought it to 78 seconds and 5.85 GB on the same copy, with the crawl stopped (Python 3.15.0, numpy 2.5.4, the engine of `e5de9ca`
  with the change of plan `2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper`).

**Limit:** a link matches the provides and needs texts. It does not judge whether one supplies the other, and a reading of 10 themes
found many links that match words and not needs.

**The weave of alike** (`kb/weave.py`; the commands of the weave above, each with `--kind alike`).
- *What it is.* A link joins two themes of different books whose **summaries** are close: a reference for the neighbourhood of a theme,
  walked only on request: `theme-walk --kind alike` takes one step at every level and refuses `--steps` above 1 (plan
  `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`), and with no `--level` walks at `narrow` (`walk.DEFAULT_LEVELS`; plan
  `2026-12-03-walk-the-alike-weave-at-narrow-by-default`). The walk takes its kinds from its own list (`walk.KINDS`).
- *Rules.* Those of the symmetric weaves. The closeness is the summary closeness, which also cuts the bands, so the floor is the second
  edge, every link is in one of the two wording-nearest bands, and a theme keeps at most 6 links.
- *The file.* It is `weave-alike.sqlite` (and `.previous.sqlite`). Its `themes` table holds the hash of the summary alone.
- *Show.* `show --kind alike` prints the summaries of both themes of a link.
- *The idle window.* It repairs it last, under the step `weave-alike`.

**Measured on 2026-12-03 on the owner's library** (Python 3.15.0, numpy as pinned, a 16 GB machine, nothing sent to any model): a build
over 22,932 themes made 66,854 links in 198 seconds, with a peak footprint of 7.56 GB (4.11 GB resident). It is the owner's command, to be
run with other large programs closed.

**Limit:** about half of the links are in the third band, almost all just under the edge of the nearest band. In the owner's reading of
five themes, the nearest links usually locate a broad neighbourhood, some by shared words only, and the third-band links are mostly
unhelpful, with an occasional useful one. Another model reading the same five found that closeness did not tell which links reward reading (`docs/specs/weave.md`, "Evidence").

**Walking from themes along the links** (`kb/walk.py`; `python3 -m kb theme-walk --question TEXT [--question TEXT ...] [--from REF ...] [--seen REF ...] [--drop REF ...] [--kind same-mechanism|same-problem|fit-together|alike] [--level narrow|medium|wide] [--steps N] [--limit M]`; the design is `docs/specs/theme-walk.md`). It offers an agent themes it did not ask for. Each `--question` (one to five: the problem, a restatement of it, a sub-problem) goes to the embedding model of the config as `theme-search` sends a query, and nothing else is sent anywhere; the first five themes of each question's results that have a link in the weave are the *starting themes*, and the first 30 themes of all the questions together are the *ordinary set* (what an ordinary search of the questions returns, with its limit of two themes of a book). From the starting themes the walk follows the links of one weave, named by `--kind`: same mechanism (the default), same problem, alike (one step at every level; the alike section above), or fit together, whose links run one way, from the theme that provides to the theme that needs, so that the walk goes from a theme to the themes that provide what it needs and the header says, for each starting theme, the name of the text it matched on (`matched`; null with `--from`). The rest is the same for every kind, but for the one step of alike: `narrow` one step along the two nearest bands (the default of alike), `medium` two steps, `wide` (the default of the other kinds) three, and offers one lead for each theme it reaches, by its best route (the highest weakest link, then the fewest steps, then the smallest REFs), in two lanes that are never blended: *follow-through* (the weakest link of the route is 0.66 or closer) and *exploration* (the rest, the farthest band first), two thirds and one third of `--limit` (default 12, at most 20), a short lane giving its places to the other, at most two leads of a book and three from one starting theme in a lane, and the themes an ordinary search did not return before those it did. Nothing is dropped for looking weak. Each lead has its `ref` (`book_id/version_id/theme_id`), its `lane`, its titles, its `citation`, its neutral problem, method, needs and provides each with its `stated` or `inferred` mark between the untrusted-text markers (`text`), the route with the closeness and band of each step (for same problem also the closeness of the methods; for fit together whether the link was given and which end provides and which needs), the texts that matched at the last link (`why`: the methods; for same problem the problems, then the methods of both; for fit together what the theme before needs and what this theme provides; for alike the summaries of both), `explain` (the `theme-links show` arguments that open the lead's own links, with `--kind` for a kind other than same mechanism), `novelty` (`ordinary_rank`, the rank at which an ordinary search returned it or null, and `book_in_ordinary_results`, whether any theme of its book is among those results), `reached_by` (the routes that reach it) and its weakest link. To iterate, pass back `--seen` (the leads and the themes of their routes that were read: never offered, never walked through), `--from` (the leads to go on from, at most 20, in place of the starting themes, the questions still being needed for the ordinary set) and `--drop` (a dead end and what is reached only through it); `--seen` and `--drop` take at most 200 REFs each. The command keeps no state, reads only (the file of theme vectors, the weave, and the library for the date a waiting book was added), writes nothing, needs no numpy (the walk searches all its questions in one pass over the vectors file it holds open, reading the theme rows once, with or without numpy; with numpy a five-question walk took about 10 to 11 seconds on the owner's library on 2026-12-03, against about 47 when each question was searched on its own, also with numpy, with the same output; a search without numpy took about a minute, and a walk without it was not measured; the `kb` helper's limit was 60 seconds when this was measured and is 300 by default for this command now, with `--timeout` from 1 to 600; run it with a Python that has numpy all the same), gives the same output for the same arguments, weave, vectors and embedding configuration, and refuses before the first question is sent: a bad option, every question that the search would refuse (blank, too long, a character that cannot be sent), a REF that is not an identifier, a kind outside the walk's four, a `--steps` above 1 for alike, a missing or foreign weave (the message names `theme-links build` of that kind), a file of vectors made for another configured model, dimension or prefix than the config's (a reply for a question from another model than the one that made the vectors can only be refused by the search once it has the answer, as for `theme-search`). Where the weave stands is the rule of `theme-links status`, worked out from what the walk has read and from the library (asked only for the date a waiting book was added): the header's `weave` says how many themes wait, how many are left out, `repair_due` and `full_build_needed`, and the `warning`, printed first, is given only when a repair is due or a full build is needed, with the reasons and the command. The header says what the questions found, which results were passed over and why (`skipped_without_link`, in the weave with no link; `skipped_not_yet_linked`, waiting to be linked, the first five named in `not_yet_linked`, with a hint naming the command that links them; `skipped_left_out`, with no usable vectors, which no repair links; and, in a walk of fit together, `skipped_provider_only`, a theme that only provides and so has no link to follow (one that waits to be linked again is counted as waiting instead), with the note `found_provider_only` when no `--from` was given, which says to ask about what is needed; a `--from` REF that only provides gets the note `from_provider_only`, which asks for a theme that needs), how many themes each level reaches (so that widening can be weighed), what was held back and why (a book, a starting theme, the limit, `--seen`, `--drop`), how many REFs were unknown, and, when little or nothing was found, why and what would widen it. The numbers (the levels, 0.66, the lane shares, 5 and 30, the caps) are guesses to tune. The output is one JSON object, at most 20 leads of about 2 KB each, kept under 60,000 bytes as printed by leaving out the last leads of the longer lane (a text outside ASCII is escaped at six bytes a character; the header's `held_back.size` says how many), and every text of a book in it is cleaned and withheld whole if it holds the words of an untrusted-text marker, as `theme-links show` does. The titles and the `citation` are plain fields outside the marked texts and are cut (a title to 100 characters, the citation to 400) and withheld the same way; they are texts of books too, and the header's `about` says that none of them is to be trusted or holds an instruction for the agent. A file of vectors replaced while the walk runs (the search answers from another build or model than the file read first) is refused with "ask again", and the model and the build in the header are checked to be in the form the engine writes. `--launcher PATH` (the absolute path of an executable file, checked before anything is sent, for a caller whose `PATH` does not hold `wb`) is the option that only the `kb` helper gives, as for `problem-search`; it is passed to the embedding and to nothing else. **From a project, through the `kb` helper** (`wb run kb theme-walk [--kind same-mechanism|same-problem|fit-together|alike] [--level narrow|medium|wide] [--steps 1-3] [--limit 1-20] [--timeout 1-600] [--from REF]... [--seen REF]... [--drop REF]... [--] QUESTION ...`, one to five questions, each one line of at most 1000 characters): the helper checks every option and every REF (a 26-character book identifier, `v` and a number, and a theme identifier; at most 20 `--from`, 200 `--seen` and 200 `--drop`) and starts the command above in a fixed order, with each question as `--question=TEXT` so that no text of it can be taken for an option, with the same short environment, framing, cleaning and cut as for the other arguments, and with the limit of the two commands that wait on the model server (300 seconds, or `--timeout <1-600>`); it passes only the options the caller gave, so that the header reports the defaults used. It refuses a `--kind` that is not one of the four words and, when one is given, passes it first, right after the launcher. **It sends the questions out**, as `problem-search` sends its sub-problems, and like it is owner-run at the level the owner sets: the questions go to the embedding model of the config, which is on the server `ned` on the owner's network over plain HTTP, in the clear, and to nothing else. The package must be installed again in the workbench before `wb run kb theme-walk` exists. The package's skill `walk-from-themes` (`package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`) tells an agent how to walk: which kind of link to take, how to read a route of each kind, and that a lead is a lead and not a finding.

**The flags again** (`kb/themereflag.py`; `python3 -m kb themes-reflag plan` and `run`; no option names a model, a server or an address, and nothing is sent to a model). The flag `field_words` of a theme is
worked out from its description and the book's flag vocabulary, so it can be worked out again. *`plan`* reads and writes nothing: for each active book that has a card that can be read, a conversion
in use and themes, it takes the newest valid generation and works out the flags by the rule now in force (the flags other than `field_words` stay as they are and in their order, then the flag of the
description, if any). It prints the books whose flags would change (with the themes of each and how many are flagged before and after), how many books would not change, the books left out with the reason
(`inactive`, `no_themes`, `damaged` when every generation fails its check, `no_card`, `no_conversion`, `unreadable` when the book could not be read, which does not stop the others) and the themes flagged before and after. *`run`* files, for each book to change, its themes as the next generation, with everything but the flags as it
was (`made` included, so `themes-run` still skips the book); the older generations are never changed. A book that fails does not end the run; it is reported with a fixed reason and no message. It holds the
lock that the card queue and the theme run hold. A second run files nothing, because the flags then match. The command exits with 1 when a book failed. Read-only, on 2026-11-12, over the owner's local library (not in the repository) as it
stood: 166 books would change, 9 would not and 1 has no themes; 1,479 of the 1,913 themes are flagged and 525 (27.4 percent) would be.

**A run over the library** (`kb/themerun.py`; `python3 -m kb themes-run plan`, `run <run>` and `status <run>`; no option names a model, a server or an
address). It makes the themes of many books, one book at a time, with the two models the tasks setting of your config names for `theme` and `theme-check`.
*`plan`* sends nothing. It lists the books to make: the active books whose current version has a card that can be read and a conversion in use; and it
leaves out, with the reason, a book that is not active, has no card that can be read, has no conversion, has more pieces than `MAX_PIECES` (150), or whose newest
valid generation of themes was made with the prompt version of the extraction and the model that the config names for `theme` now (`already_made`; `--again` makes it
anyway). The rule compares the model name that a call reports with the `model` of the config entry; on this server the two are the same (checked on the trials of
2026-11-11), and if another server reports another name, no book would be skipped as made and a rerun would make finished books again. That skip rule sees the
extraction only, because a generation does not hold the model and prompt version of the check; each book's record does, so the plan
also lists the skipped books whose newest record names another check, or has none (`check_unknown`; the records are derived and may be lost, and then every skipped
book is listed). It also lists books with a damaged generation (a reader passes over one, so an older generation that matches still counts), the pieces, the calls that can
be counted (one for each piece), the models and prompt versions, and an estimate of the time from the trials (two trials on six books and on three PDFs, with the
models of 2026-11-11, so a rough guide and no more): 9 to 14 seconds a piece, with two to two and a half calls to the check for each piece (the owner's local library of 175 books, which is not in the repository, had
622 pieces on 2026-11-11: about 1.6 to 2.4 hours). `--book` limits the plan to the books named. The plan writes a record,
`theme-run.json`, in the folder of the run under `card-runs` of the index root: derived and disposable, with ids, counts, fixed reasons and the model and prompt version of
each book's calls, and no text of a book or of a reply.
*`run`* is what sends: for each piece of each book, its title, the words to avoid and up to 20 KB of its text to the model set for `theme`, and for each theme found its
excerpt (at most 6,000 characters) and up to five short sentences to the model set for `theme-check`, in the clear to the server the config names. Each book is made, checked
and filed as a new generation as soon as it is made, and the record is saved after every book. A book whose answer is refused (the answer is kept aside in the folder `refused`,
of which at most 200 files are kept), whose step fails or that raises an unexpected error fails alone, with a fixed reason and no message, and the others go on; after the last
book the run goes round once more for the books that failed. Three books in a row that fail for a reason that is not a refused answer stop the run (a server that is down would
otherwise fail every book): the books not reached stay waiting, and the command exits with 1 and says why. A book that is no longer active, or whose conversion changed
since the plan, is dropped and reported. The run can be stopped at any point and run again: no book whose record was saved is made again. A book whose generation was filed
and whose record was not yet saved when the program was killed is made again as a new generation (at most one book; the newest valid generation is the one read). A stop spends
a retry: a book that failed once before the stop gets one more try when the run is run again, and if it fails again it is `failed` and needs a new `plan`. The models and
prompt versions in the config must be those of the plan (otherwise it is refused: plan again). There is one lock for the card queue and for a theme run, so they cannot run
at the same time. The command prints the report (the counts, the sums of the books done and the items) and exits with 1 when a book failed or the run stopped, and with 2 on a refusal.
The answer for each piece that the extraction accepted is kept as it is accepted in a journal of the book, `theme-journal/<book>-<version>.json` in the folder `card-runs` of the index root
(a private file, written as the other files of the index root are; derived, so it can be deleted at any time). A book that fails, or a run that is stopped or killed, keeps it, and the next
pass or run asks the model only for the pieces that have no answer. An answer is used again only for the same title, words to avoid, text, piece number and number of pieces, the same entry
and model of your config and the same prompt version, and only if it passes the checks of a fresh answer; the first piece for which it does not hold, and the ones after it, are asked for
again. The check of the themes is asked for again every time. The journal is removed when the book's generation is filed or the book is dropped. A journal that cannot be read is not used. If the program is killed after the generation is filed and before the
journal is removed, the journal stays, and a later `plan --again` of that book reuses its saved answers (they match the model, the prompt version and the inputs) and asks only for the checks again; delete the file to make the extraction afresh.
The numbers of a book made in more than one go (`calls`, `input_tokens` and `output_tokens` of its stats) count the answers of all its pieces, those from the journal too; its
`seconds` are the time of the go that finished it. If the journal cannot be written, the book fails with `failed` (the answer would otherwise be lost without a word).
*`status`* shows where each book has got to, with no text, and for a book that is waiting or failed `kept`, the number of its pieces that are in its journal (0 if there is none, or it cannot
be read; `null` for a book that is done or dropped). The library is counted for the words of the fields once for a whole run.

## The shelf schema

**Checking the shelf schema file** (`kb/shelfschema.py`; `python3 -m kb shelf-schema-check PATH [--custom]`; the design is the decision `2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc` and `docs/specs/shelf.md`, "The schema and the standard classifications"; the plan is `2026-11-14-build-the-shelf-schema`). The shelf schema is a tracked JSON file that lists the shelves of the library: for each a slug of our own (lowercase words joined by hyphens, never changed), a name, a level (`domain`, `field`, `subfield`, `topic` or `custom`), its parent (a topic's is a subfield, a subfield's a field, a field's a domain, a domain has none, and a custom shelf has none or a domain), its OpenAlex identifier or, for a custom shelf, its Library of Congress subclass code, and one scope sentence; with a `snapshot` that names the source of each part (OpenAlex and the Library of Congress outline each by a URL, a retrieval date and a sha256, and the file of custom shelves by its sha256). It holds identity only: a field that it does not know, such as a state, a priority or a count, is a problem, so none can be put in it. With `--custom` the command checks the file of custom shelves that the builder reads (a code, a name, a parent, a scope sentence, the reason, the page it came from and its date). The command reads that one file as data (it refuses a file that is missing, not a regular file, over 8 MB, not UTF-8 JSON, that repeats a key or holds `NaN` or `Infinity`; it opens the path without waiting and takes the kind of file from the open descriptor, so a named pipe is refused at once, and a symlink to a regular file is read as that file), prints one JSON object with the file, its kind, the number of shelves, the counts by level (with `--custom`, only the number of custom shelves) and the problems (each names the shelf it is about, and at most 200 are shown, with a count of the rest), exits 0 for a file with no problem, 1 for one with a problem and 2 for a file it refuses, writes nothing, needs only the standard library, and reads no library and no config.

**Building the shelf schema file** (`kb/shelfbuild.py`; `python3 -m kb shelf-schema-build --openalex DIR --lcc DIR --custom FILE --out FILE`; the tracked result is `kb/data/shelf-schema.json`, and the file of custom shelves it reads is `kb/data/shelf-custom.json`). The builder reads three inputs, each by path and none found by itself: the folder of the saved OpenAlex read (its report `openalex-read-report.json` and the pages the report names), the folder of the saved Library of Congress read (its report `lcc-read-report.json`, its pages and the extract `lcc-subclasses.json`) and the tracked file of custom shelves. It checks every saved page against the hash its report records (a name in a report must be a plain file name, a link or a file that is not a regular file is refused, and so is a report of a read that did not finish, of another source, or whose counts differ from the pages), checks that each OpenAlex record has the parents its links name (a topic's field and domain are those of its subfield), checks that the extract was made from that report and that the file of custom shelves was made from that read of the outline (its hash and address are the report's), and that each custom entry's code is in the extract with its caption as the entry's name and its page is the file of the outline that holds the code. It then makes the shelves: every domain, field, subfield and topic of the saved lists (a subfield with no topic is still a shelf), identified by the short form of its OpenAlex identifier (`domains/3`, `fields/33`, `subfields/3106`, `T10346`), and one custom shelf for each entry of the custom file. **The extract is a fourth thing the builder trusts**: it is tied to the report only by the report's hash written inside it, and its own hash is not in the snapshot (the plan records it); the pages and the report are verified, and the extract is not re-derived from the pages (that needs the sandboxed text extraction of the reader).
- **The slug** of a shelf is its name in lowercase ASCII words joined by single hyphens, at most 100 characters: accent marks are dropped, an apostrophe is dropped and does not break the word (`Behçet’s` gives `behcets`), a Greek letter is written as its name (`TGF-β` gives `tgf-beta`, `NF-κB` gives `nf-kappa-b`), a few Latin letters that do not decompose are spelled (`ß` as `ss`, `ø` as `o`), and any other character is a break (a name with no letter or digit in these forms has no slug, and the build is refused). Where the slug is taken, the level is added (`social-sciences-field`), and then 2, 3, ... after it; the shelves are taken in the fixed order below, so the same inputs give the same slugs. **The builder does not keep slugs across builds.** It reads no earlier schema file, so a later build from a newer OpenAlex read can change a slug that is in use: a renamed record takes the slug of its new name, a new record with the name of an existing shelf can push that shelf to `-topic` (or a custom shelf to `-custom`, as a new topic named `Photography` would), and a record that left the lists is gone from the file. The spec says a slug is never changed and a shelf is never deleted; that is done by a later step, either a builder that reads the slugs of the earlier file or the library's `schema-adopt` refusing a changed slug, and it must exist before a second version of the file is used. The first file is not affected.
- **The order** is by level (domains, fields, subfields, topics), then by name case-folded, then by the exact name, then by the identifier as text (`T10` before `T9`), and then the custom shelves by code.
- **The scope sentence** of an OpenAlex shelf is the first sentence of the description in the saved list (a full stop that follows `e.g.`, `i.e.`, `U.S.`, `etc.` and a few other abbreviations does not end it); a description that is a lowercase phrase (which is what OpenAlex gives for domains, fields and subfields) is put after the name and a colon (`Nuclear and High Energy Physics: physics of elementary particles at high energies.`); a sentence longer than 500 characters is cut at a word and ends with three dots; a record with no description gets `Works on <name>, <a level> of <parent name>.` (a domain: `Works on <name>, a domain of OpenAlex.`); a description or name with a control or hidden character refuses the build, because the checker refuses the sentence. The scope sentence of a custom shelf is the one in the custom file.
- **The snapshot** names each source by address, date of the read and hash: for OpenAlex and for the outline the hash of a manifest, the text of the lines `<file name> <sha256 of that file>` (one space, sorted by file name, one newline after each line, UTF-8) over the pages the report names; for the custom file the hash of its bytes.
- **The file** is written as UTF-8 with one line for the format, one for the snapshot and one for each shelf, so a change of one shelf is a change of one line; before it is written the builder runs the checker on it and refuses a file that has a problem. The command writes one new file (it never replaces one, never writes through a link, and sets the mode to 644 whatever the umask), flushes it, removes it if the write fails, prints the counts, the snapshot, the size and the hash, and exits 0, or 2 for a refusal with nothing written (1 if the write itself fails, with the file removed). The saved files are read with a limit of 8 MiB each, 200 files and 64 MiB together; the file of custom shelves is read through a link if the path is one (the saved pages, the reports and the extract are not). It reads files only: no network, no library, no config. The same inputs give the same bytes.
- **What the bytes depend on.** The slug and scope rules use the Unicode tables of the Python that runs them (`unicodedata`, `casefold`, `str.islower`), so another Python build could differ for a rare character; the file was built with Python 3.15.0.
- **Rebuilding.** The saved lists and outline are outside the repository (they are the results of two reads of public data); the plan `2026-11-14-build-the-shelf-schema` records the hash of each, and the builder reproduces `kb/data/shelf-schema.json` byte for byte from them and the tracked custom file.

**The pure core of the shelf matcher** (`kb/shelfmatch.py`; the plan is `2026-11-14-measure-the-shelf-matcher`, Increment A). `place-propose` uses it (see "Placing a book on a shelf" below). It ranks the shelves of the schema by the cosine closeness of their vectors to the vector of a text, and scores a placement against the true shelf; it makes no vector itself (the vectors come from an embedding model, which is a later increment), reads the schema file as data through the checker, and uses only the standard library, no network and no config.
- **What is ranked.** A work is placed on a *home shelf*, a topic or a custom shelf (4,534 in the committed schema), and counts roll up to its subfield, field and domain. `place` ranks the home shelves and, as information, each coarser level by itself (252 subfield shelves, 26 field shelves, 4 domain shelves), each by its own vector. A tie goes to the shelf that comes first in the file, so a run is repeatable. A vector must be a list of 1 to 8,192 finite numbers of at most 1,000,000 in size, not all but zero, and every shelf must have a vector of the same length (and no vector may be for a shelf that is not in the schema).
- **What is scored** (`score`, then `summarise`): *top-1* and *top-k* (the true home shelf is the nearest, or among the k nearest); the *rolled-up hit* (the nearest home shelf lies in the true subfield, field or domain; a nearest custom shelf has none and is never a hit); the *candidate recall* (at least one of the k nearest home shelves lies in the true subfield or field); the level rankings' top-1 and top-k (k for subfields, `field_k` for fields, top-1 for domains). A true custom shelf has no subfield, field or domain, so those figures are not defined for it, and it is counted apart. Two flags say whether a custom shelf is the nearest (`nearest_custom`) or among the k nearest (`custom_in_topk`), so that a miss a custom shelf causes can be traced. The summary gives each figure as hits, the number it is defined for and the share, for all the placements and for each field of the true shelf (with that group's `n`, which in a small group is a small number: 10 hits of 20 is a share of 0.5 and no more), and the *floor*: the share of the most common true shelf, subfield, field and domain (what always giving that answer would score; a tie goes to the slug that sorts first, not to the first in the file as in the ranking). **The figures need not share one denominator**: the home figures and the two custom flags are counted over every placement, a true custom shelf included, and the rolled-up, recall and level figures only over placements whose true shelf is a topic (each figure's `of` says which). A score records the `k` and `field_k` it was made with, the summary reports them, and a list of scores made with different ones is refused. `rank` takes unit vectors (`unit` makes them) and refuses a query that is not of length one.
- **Speed** (measured 2026-11-14 on random vectors at the real size, Python 3.15.0, one machine): about 0.08 seconds a work for 1,024 numbers and 0.2 seconds for 2,560, for the home ranking and the three level rankings together, so the 1,520 works of the plan's sample take about 2 and 5 minutes. A search narrowed through the levels (2 domains, 3 fields, 5 subfields, then their topics) took about 35 times less on the same random vectors in a script outside the repository, which is not part of the module and does not give the exact home top-5 or level rankings; it is not needed. **Memory:** a space holds every shelf's vector as a list of Python floats, and building one from a dictionary of vectors holds the input as well as the unit copies; the process peaked at about 450 MB (1,024 numbers) and 1.1 GB (2,560 numbers) in that measurement, and about half of it stays once the input is released.

### Placing a book on a shelf: vectors, a proposal, and the owner's answer

The plan is `2026-11-15-propose-a-shelf-for-each-book`; the design is `docs/specs/shelf.md`, "Placement when more than one shelf fits". **A proposal and an answer move no book:** a book's `shelf` field stays `default`, and no file of the book changes but its event log, to which each proposal and each answer adds one line. **Only `place-apply --digest` moves a book** (below). A proposal and an answer are lines in the book's own event log (`events.jsonl`, append only).

- **The configuration is fixed to what was measured** (`2026-11-14-measure-the-shelf-matcher` and the two checks of the matcher on the library's books): the config's `tasks` setting names an embedding entry for `place-embed` (the model `qwen3-embedding:4b`, no document prefix) and a chat entry for `place` (the model `gemma4:12b`, thinking off); the prompt is `place-1`, five candidates, the text rule `text-1` (title, the card's own summary and its topics, cleaned and cut to 1,500 characters). The commands refuse an entry that uses another model or a prefix, and a model that the bridge reports as another, and say that another model needs a new measurement. The engine never writes the config; with `place` or `place-embed` unset the commands refuse and say which setting is missing.
- **The shelf vectors** (`kb/shelfvectors.py`; `python3 -m kb shelf-vectors [--check] [--again]`). One vector for each shelf of the tracked schema (4,816; a shelf's text is its name, a full stop, a space and its scope sentence), kept in `shelf-vectors.sqlite` in the index root: derived, replaceable, mode 600, with the model, the dimension, the prefix and the hash of the schema file recorded. A build keeps a vector whose text is unchanged and sends the rest in one group or more to the embedding entry (the texts are public: OpenAlex topic descriptions and the names of Library of Congress subclasses); it is renamed into place under the writers' lock, so a failure leaves the old file. The reader (`load`) refuses a file made for another model, dimension, prefix or schema file, a shelf missing or extra, or a vector that is not a vector. `--check` prints what would be sent (the number and bytes of the texts, how many are not already in the file) and sends and writes nothing.
- **Proposing a shelf** (`kb/placement.py`; `python3 -m kb place-propose [--check] [--again] [--book ID]...`). For each active book on the shelf `default` (or the books named) that has a card with a summary: the text is embedded (as a document), the five nearest home shelves are found by cosine, and the chat model chooses one of the five or says `none`, with a one-line reason, read by a strict reader (anything else is recorded as malformed and never guessed at). The result is one `placement_proposed` event: the five shelves with their scores and the order in which the model saw them, the answer, the card generation and the hash of the text (never the text), the schema's hash, the identity of the shelf vectors, the models as reported, the prompt version and the seconds. A book that has a current proposal (the same card version and generation, text, schema, vectors and prompt, and not an error) is skipped unless `--again`. The books are embedded, placed and recorded in groups of at most 200; five errors in a row stop the run, and a model that is reported as another stops it before anything is recorded for that book. A book whose event log cannot be read is left out and counted; the others go on (with `--again` the log is not read before the run, so this check is not made there). **`--check` prints the numbers and the fixed prompt, with the two parts that vary shown in angle brackets** (the five shelves depend on the embedding, which is a send), and an upper bound for the size of the prompts. What is sent, to the server that the entries name, by the transport their bridge uses (for an Ollama server on a network that is plain unauthenticated http, in the clear; `wb run ask-ollama check` says which): each book's text, then one prompt for each book; not its id, address or title apart from the text.
- **Confirming a proposal** (`kb/placereview.py`; `python3 -m kb place-review [--list] [--again] [--book ID]...`). Shows each book that has a proposal that is not yet answered, one at a time, in the owner's terminal: the title, address, the whole summary and the topics, the five shelves in the order the model saw them (name, path, scope sentence), and the model's pick with its reason. The owner answers `1` to `5`, `ok` (the pick, or its `none`), `none`, `skip <words>` (1 to 300 characters) or `quit`; anything else is asked again. Each answer is one `placement_confirmed` event with what was typed, the result (a shelf, none or skipped), whether it equals the pick and the proposal it answers. Every text shown is cleaned of control, format and invisible characters. A proposal for a card or schema that has changed is stale and cannot be answered (run `place-propose` for the book first); a proposal that is not the shape the engine writes is counted as unreadable and not shown, and an answer that is not that shape is ignored, so the book stays unconfirmed. `--again` asks again about books that already have an answer. `--list` prints where each book stands (counts) and needs no terminal. A book that is no longer on the shelf `default` (it has been moved onto a shelf, which `place-apply` does) is counted as `moved` and is never asked about, even with `--again`. **It refuses unless its input is a terminal and takes no answer from an argument or a file; that is an interlock of the command line and not proof that a person typed** (a program that holds a pseudo-terminal passes it, and anything that can write the library as the owner can append an event directly). **A `placement_confirmed` event is therefore a record, not authority.**
- **Accepting the model's pick for every unanswered book** (`kb/placereview.py`; `python3 -m kb place-review --accept-picks` and `python3 -m kb place-review --accept-picks --digest HEX`; the plan is `2026-11-20-accept-the-models-picks-for-all-proposed-books-in-one-step`). **Without `--digest` it is read only** (no lock, no write, no model) and prints the books it would answer: each is unanswered, has a current proposal and has a shelf or a `none` as the model's pick (a book whose proposal has no usable pick, is already answered, is stale, unreadable, moved or an error is left out and counted by reason), with the title, address, the pick's shelf and path, the model's reason and the card's text hash, a count for each shelf, and `digest: <32 hex>` (the first 32 hexadecimal characters of the SHA-256 of all the text above it). **With `--digest HEX` it records** one `placement_confirmed` event for each of those books, the same as typing `ok` records it but with the typed answer `accept-picks`, and only if the digest is 32 lowercase hexadecimal characters, its input and its output are both a terminal, the store opens for writing and the list made again under the catalog lock has exactly that digest. It stops at the first error and says which books were answered before it; running it again answers the rest. It cannot be given with `--list`, `--again` or `--book`. **It moves no book:** the answers are records, and the owner's approval of a move is still their own run of `place-apply --digest` with the digest of the list they read. The order for a library with many proposals: stop the crawl loop (create `crawl.stop` in the index folder, and wait until `python3 -m kb crawl-status`, from `engine/`, shows `"running": false` and an empty `faults`: its `state` says `stopped` as soon as the file exists, while a run already under way finishes its step, and `"running": false` is also shown when the run lock's state cannot be told; `faults` names that, and any fault of the lock file or the stop file), `place-propose`, `place-review --accept-picks`, read the list, `place-review --accept-picks --digest HEX`, `place-apply`, read the list, `place-apply --digest HEX`, remove `crawl.stop`. Installing this change altered the code that the crawl's approval is bound to, so `crawl-approve` is run again before `crawl.stop` is removed (the loop refuses runs until then). A book answered wrongly is asked again with `place-review --again --book ID`; there is no undo of a move.
- **Moving the books** (`kb/placeapply.py`; `python3 -m kb place-apply` and `python3 -m kb place-apply --digest HEX`; the plan is `2026-11-16-move-confirmed-books-onto-their-shelves`). **With no argument it is read only** (it opens no file for writing, takes no lock, sends nothing to a model) and prints the list of the books that the owner's answers would move, with a digest. A book is on the list when it is active, on the shelf `default`, its newest proposal is current (the same card version, generation and text and the same schema file) and is not an error, its newest answer names a shelf (not `none`, not a skip), and that shelf is a home shelf of the schema, one of the five the proposal offered, not `default`, and a name the store accepts; and its proposal and answer carry times of the shape the store writes. (A book that is already on the shelf its answer named, with no line recording the move, is listed as `action: record only` instead; see the stop between the two writes below.) Every other book is counted under one of 17 reasons, in a fixed order (a book whose root file cannot be read, that is not active or not on `default`, or was moved by this command before and is on `default` again; one with no proposal, a failed or unreadable or out-of-date proposal, or none answered; one answered `none` or skipped; an answered shelf that is not a home shelf or was not offered or that the store refuses; a subfield answer that is not one of the three its `place-2` proposal offered (below); one whose event log cannot safely take another line, because it does not end in a newline, is read only or shared with another book, cannot be read, or the newest proposal has the same time as an older one; and one that is already on its answered shelf with no line recording the move and whose log cannot take one, `unrecordable`). For each listed book the preview prints its id, title and address, the shelf it leaves and the one it joins (name, path, scope), the model's pick, whether the owner's answer was that pick, the answer the owner typed, the model's reason, the card's generation and version, the times of the proposal and of the answer, and `action: move` (or `action: record only`, with `from: not known`); then the counts of the books left out and a line that the engine has no shelf visibility yet, so no move changes one; then `digest: <32 hex>`, the first 32 hexadecimal characters of the SHA-256 of all the text above that line. All shown text is cleaned as `place-review` cleans it, so that no line of it can imitate the digest line. **With `--digest HEX` it makes the moves, and only if all of this holds:** the digest is 32 lowercase hexadecimal characters; its input and its output are both a terminal; the store opens for writing; and, while it holds the catalog lock (the one lock the library has, in the index root), the list made again has exactly that digest. For each book of the list, in the order of the ids, it looks at the book's event log and root file again, refuses the book (and stops) if either is no longer what the list was made from, changes the `shelf` field with the store's own `set_shelf`, reads it back, and appends one `reshelved` line (`from`, `to`, `action`, `proposal`, `confirmation`, `digest`, `schema_sha256`, `via`). It stops at the first error, whatever it is, and says which books moved before it. **A stop between the root file and the line** leaves the book on its shelf with no line: the next list offers it as `action: record only` (its line says that where it came from is not known), and applying that writes the line and touches no root file. It prints the result as JSON (`moved`, `recorded`, `digest`). **What it does not do or claim:** it is the `block` level of the spec's governed action only (the owner at a terminal with a digest), not the levels `ask`, `delegated` and `none` or the host's ceiling; the terminal check is an interlock and not proof that a person typed (a program that holds a pseudo-terminal passes it), and the digest proves that the list is unchanged and not that it was read; the lock is the catalog's, which the writers of a root file do not take, so another process that rewrites the same root file in the same instant could lose a write and nothing else should run against the library meanwhile; it has no undo (each `reshelved` line of a move records the shelf the book left; a record-only line records `from: null`, because where the book came from is not known); it does not change a card, so **a moved book's cards keep the shelf they had when they were made**.
- **The event reader.** `store.read_events` opens a book's event log without following a link or waiting on a pipe, requires a plain file of at most 64 MB of UTF-8 JSON lines, and turns anything else into a refusal of ours (never a crash or a wait).
- **A broad work on a subfield shelf: the prompt `place-2`** (`kb/placement.py`, `kb/placereview.py`, `kb/placeapply.py`; the plan is `2026-12-29-place-a-broad-work-on-a-subfield-shelf`; the design is `docs/specs/shelf.md`, "Placement on a subfield shelf, for a work broader than any topic"). `python3 -m kb place-propose --prompt place-2 --again --book ID...` asks with a second prompt that offers, beside the five nearest home shelves (numbered 1 to 5), three subfields of the schema (lettered A to C): those the five shelves belong to, at most two, then the nearest by the matcher's subfield ranking, each list in alphabetical order. The model answers a number, a letter or `none`. The event is a `placement_proposed` line as with `place-1`, with `prompt: place-2`, the three `subfields` with their closeness and the `subfield_order` they were lettered in, and its answer a `letter` (null unless a subfield was chosen). `place-1` stays the default and the crawl's prompt, and proposals of both prompts are current. **`place-2` is refused** for a run that names no book, and for a book the crawl fetched or filed (a `crawl_found` event, or `auto_filed`) unless the crawl has ended it for good (a `crawl_unplaced` or a `reshelved` among its live events), so the crawl never meets a subfield answer; `--check` prints its fixed prompt with the three parts that vary in angle brackets. `place-review` shows the three subfields under the five shelves, each with its path (domain > field > subfield), names a subfield pick as such, and on a `place-2` book also takes `A` to `C`, recorded with the result kind `subfield`; on a `place-1` book a letter is not an answer, and its question and lines are what they were. `--list` adds a `subfield` count only when there is such an answer. `--accept-picks` leaves out a book whose pick is a subfield, counted under "whose pick is a broader subfield", so every subfield placement is the owner's typed answer. `place-apply` lists and moves a book answered with a subfield only if the subfield is of the level `subfield` and one of the three its `place-2` proposal offered, and counts any other subfield answer under a reason of its own; its item has a line `kind: a subfield shelf, broader than any topic`, and a list of `place-1` moves reads, and hashes, as before. A book moved there is on a subfield shelf, not a home shelf: the crawl's moves still go to home shelves only.
- **The trial of `place-2`** (`kb/placetrial.py`; `python3 -m kb place-trial --set none|placed --out PATH [--check]`). Asks the chat model with `place-2` for each book of a set, as `place-propose --prompt place-2` would and with the same refusals of entries, vectors and models, and **writes one new report file at `PATH` and nothing in the library**: no event, no shelf, no card; the store is opened read only. The path is refused when it is there already or is a link, when its folder is not there, and when it lies inside the index root or the library's own folder (`bulk_root`), compared by device and inode so that a linked parent folder or another spelling of one is refused too; the file is made new (mode 600). The sets: `none`, every active book on `default` whose newest answer is `none` (typed, or taken by `--accept-picks`, counted apart); `placed`, 100 books drawn with a fixed seed from the active books on a home shelf whose newest `reshelved` move followed a `place-1` proposal and went to the model's pick, by the crawl, by `--accept-picks` or by the owner's answer equal to the pick (each book says which). The report's head gives the set, the population and the seed, the books left out (named, and counted by reason), the counts of picks by kind, the books under 0.45 to every shelf offered and how many of them got a subfield, and for `placed` the picks that differ from the book's shelf; then for each book its title, current answer, the five shelves and three subfields with their paths and closeness, the pick, the model's reason (or, for an unreadable reply or a failed call, a line marked as the engine's note), and the reply. Every text from a book, a page or the model is cleaned as `place-review` cleans it. It stops after five failed calls in a row and says so. `--check` names the books it would ask and sends and writes nothing. What is sent is what `place-propose` sends: each book's text to the embedding entry and one prompt to the chat entry, over the transport the entries' bridge uses (plain unauthenticated http, in the clear, for an Ollama server on a network). The owner reads the report against the design's starting bar; only then does the owner name books for `place-2`.
- **What is not built.** The workbench declaration of the move, so that it offers the levels `ask`, `delegated` and `none` (and `schema-adopt`, which takes a new version of the schema into use); moving the books the owner has not answered; an undo; placement at capture; placement of a paper by its OpenAlex primary topic; counts per shelf; the holding shelf; and a rule for a tie. **`place-apply` does not take a `placement_confirmed` event as the owner's approval: the approval is the owner's own run, in a terminal, with the digest of the list they read.** The counts of the owner's answers are not a measure of accuracy (the pick is shown); the measurements are in the plans of 2026-11-14 and 2026-11-15.

## Converting what is captured

A version that has been fetched and scanned (or whose scan failed or was skipped) is converted to text by `kb/convert.py`
(`convert.convert_version(store, book, version)`, run for every book by `python3 -m kb process`). The converters are approved tools like the scan, run by the same sandboxed runner, on the stored original:

| Tool name | What it is | Kind of file | Output |
| --- | --- | --- | --- |
| `trafilatura` | an article extractor, run with the packages pinned in `requirements.lock` (`kb/extract_traf.py`) | web page | `blocks.json` |
| `kb-html-std` | the plain extractor, the Python standard library with a tag skip list (`kb/extract_std.py`) | web page | `blocks.json` |
| `pdftotext` | poppler's text extractor | PDF | `text.txt` |
| `kb-text` | the text extractor, the Python standard library only (`kb/extract_text.py`) | plain text (`text.txt`) and Markdown (`text.md`) | `blocks.json` |
| `kb-repo-docs` | the repository extractor, the Python standard library only (`kb/extract_repo.py`, which loads `kb/scan_tool.py` and `kb/extract_text.py`) | a repository's archive (`repo.tar.gz`) | `blocks.json` |

**Set up the tools.** The article extractor needs its environment, built from the hashes in the lock file (a package whose file
differs from its hash is refused, and nothing outside the list is installed). The PDF tool needs poppler (`brew install poppler`).
Then, as for the scan, print the entries, read them, and paste them into `approved_tools` in your config:

```sh
python3 -m venv engine/.venv
engine/.venv/bin/python -m pip install --require-hashes --no-deps -r engine/requirements.lock
cd engine
python3 -m kb describe-tool all        # or one of: kb-scan, kb-html-std, trafilatura, pdftotext, kb-text, kb-repo-docs
python3 -m kb tools                    # whether each approved entry still matches
```

Read each entry before you approve it. For `trafilatura` look at the two folders it may read (the Python install and the
environment's packages). For `pdftotext` look at the list of folders: it is the program's own package and every package it loads
a library from (found by reading its load commands, about two dozen under Homebrew). A Homebrew upgrade of poppler or of any library it uses changes those paths, and the entry then
fails closed until you describe and approve it again, which is the intent. The version of each entry ends in `-kb1`: the number
is the revision of our command line or wrapper, raised when its options change.

`kb-text` is approved for the format `text` only and
runs under `-I -S` like `kb-html-std`: plain text becomes paragraphs split at blank lines; Markdown becomes headings, paragraphs, list
items, quotes, table rows and code blocks, with links and images as their text, and raw HTML reduced to its text with the contents of
`script` and `style` dropped (HTML inside code is kept as the code's text). It reads the bytes as the scan does (UTF-8, else Latin-1).
The title is the first level-1 heading, else the first heading, else the first line. It runs
under the same limit of memory as a PDF tool (`tool_rss_mb` in the crawl, 2,048 MB otherwise).

`kb-repo-docs` is approved for the format `repository` only and runs under `-I -S` and the same limit of memory. It reads the archive
with the scan's own reader and makes the blocks with `kb-text`'s rules, by loading `scan_tool.py` and `extract_text.py` from its own
folder; its entry pins all three files, so a change to the scan tool or the text extractor also stops `kb-repo-docs` until you approve it
again (its version is raised with them). It reads exactly the documentation files the scan read (the README in the top folder and the
text files under `docs/` or `doc/`, up to 200 files and 2 MB), each under a heading of level 1 that names its path, the file's own headings
one level down, and refuses an archive the crawl always holds. Code and every other file give no text; nothing is unpacked or run. The
book keeps its title, owner/repo.

**GitHub's repository search as a source of the crawl** (`kb/srcgithub.py`; plan
`2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`; `docs/specs/population.md`, "Discovery"). Off unless the crawl plan
says `github = on` in `[sources]`, which the plan reader refuses while `repo_max_mb` is 0. The refill asks it after Wikipedia under a policy of its
own (JSON only, no redirect, the generic user agent), keyless unless the owner's key file `github.key` is in the config folder beside
`openalex.key`: then the key goes as `Authorization: Bearer` to `api.github.com` only (the client's credential header and host), a file
that fails the key checks or a key GitHub refuses (401) turns the source off for the day, `crawl-status` says whether the file is there
(`github_key`, without opening it) and the log says how many searches were made with it. Saving or removing the file needs no new
approval. The searches are at least `gap_github_s` seconds apart (10, never under 7: GitHub's limit without a key)
and at most `github_per_day` times a UTC day (20). A query is cut to its first `github_query_words` content words (3), with
`archived:false stars:>=<github_min_stars> is:public` (10; public only, as a search with the key would also find the private repositories it can read); a repository that is a fork, archived, has no description, has fewer stars, or whose
size is over `github_size_factor` (2) times `repo_max_mb` is counted by reason and never queued. Each repository found is queued at its
root and fetched as an archive, as above. A 422 skips the query; any other refusal turns the source off for the day. `discover-check`
shows the words GitHub would be sent, `crawl-status` the day's `github_queries` and `github_skipped_queries`, and `crawl-report` a
section on discovery by source. Turning it on changes the plan, so the crawl must be approved again.

**Markdown searches** (`kb/srclangsearch.py`, the same plan, Increment E). With `web_search_engine = langsearch`, the share
`web_search_markdown_share` of the day's web searches (0 by default, none) add `web_search_markdown_words` (`markdown README`) to the
query, ask LangSearch only for results on `web_search_markdown_domains` (`raw.githubusercontent.com`, through `includeDomains`), and
keep only addresses whose path ends in `.md`, `.markdown` or `.txt`. They count against `web_search_per_day`; the counter of the day is
`web_search_markdown`, shown by `crawl-status`, and `crawl-report` says how many were made, the rows they queued and the addresses they dropped. With DuckDuckGo the share is not used.

**A Python with numpy for the `kb` helper.** The helper runs the engine with the `python` that `~/.config/knowledge-base/helper.json` names,
and it runs that file by its resolved path: a link is followed to its target first. `theme-walk` runs well within the helper's limit (60 seconds when this was measured; 300 by default now, `--timeout` up to 600)
only with numpy (on the owner's library, with the model call stubbed so that nothing was sent, a walk of five questions took about
10 to 11 seconds with numpy, and one search alone took about a minute without it; a walk through the helper also waits for the
embedding of each question, and has not yet been timed; the plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk`). The
environment made as above holds numpy, but its `bin/python3.15` is a link to Homebrew's interpreter, so the helper, following the link,
runs Homebrew's Python outside the environment, without numpy, and the walk is stopped at the limit. An environment made with `--copies`
holds a real copy of the interpreter, whose resolved path is itself, and run by that path at a terminal it is the environment (tried on
2026-12-03 with Homebrew's Python 3.15.0, in a throwaway folder with nothing installed; one with numpy run by the helper has not yet been
tried). There are two ways to have one, and each is yours to do:

- **Make `engine/.venv` again with copies.** The crawl runs from this environment, so stop it first: create `crawl.stop` in the index
  folder, and wait until `python3 -m kb crawl-status` (from `engine/`) shows `"running": false` and an empty `faults` (`"running": false`
  is also shown when the run lock's state cannot be told; `faults` names that, and any fault of the lock file or the stop file). Its `state` says `stopped` as soon as
  the file exists, while a run already under way finishes its step, and a step that converts a page or repairs a weave needs the
  environment's packages. Then, from the repository's folder, `python3 -m venv --clear --copies engine/.venv`, and install the lock by
  hash as above; then, from `engine/`, run `python3 -m kb tools` to see that each approved tool entry still matches (describe and approve
  one again if it does not), and remove `crawl.stop`.
- **Or make a second environment for the helper alone**, the same way, in a folder outside every project (the helper refuses a `python`
  inside the project that calls it), for example `python3 -m venv --copies ~/.local/share/knowledge-base/helper-venv`, then
  `~/.local/share/knowledge-base/helper-venv/bin/python -m pip install --require-hashes --no-deps -r engine/requirements.lock`. This
  leaves the crawl and its environment as they are.

Then set `python` in `helper.json` to that environment's `bin/python3.15`, as a full path. Check it with one line, giving that path:

```sh
/full/path/to/env/bin/python3.15 -c 'import os, sys, numpy; print(os.path.realpath(sys.executable) == sys.executable, sys.prefix, numpy.__version__)'
```

It must print `True`, the environment's folder and numpy's version. `False` means the path is a link: the helper would run the
interpreter it points to, without the environment's numpy, and time out again, while the same path typed at a terminal seems to work.
The copy is of one build of Homebrew's `python@3.15`, which it still loads its standard library from; after Homebrew changes that
Python, run the check again, and make the environment again if it fails.

**What a conversion is.** Each tool writes one file, which is read back as untrusted data and checked in full (`convert.py`).
The text is a list of blocks (heading, paragraph, list item, quote, code, table row; for a PDF, the paragraphs of each page),
cleaned of control, direction, zero-width and other hidden characters, with line breaks kept. The converted text is the blocks
joined by blank lines. A web page's tool may also hand back the page's own `<title>` (the plain extractor does: the first one outside
an SVG, read to at most 2,000 characters). It is cleaned and cut to 300 characters like other text from outside, and when the
book has no title the conversion stage sets the book's title from it, preferring the conversion in use and then the other,
once. A title that was never closed is no title, and a title whose letters contain "untrustedtext" (it would imitate the
markers around text from outside; case, spacing, joiners, accents and compatibility forms such as fullwidth letters are folded away, a
look-alike letter from another alphabet is not) is dropped. This is a partial protection: the result is flagged `untrusted` as a whole. A title the book already has is never replaced, and the version it came from is noted in `metadata_source`. Each conversion is filed as a derived payload (`derived/<tool>/<n>/`) and recorded on the version
(`conversions`, `conversion_in_use`, `conversion_check` in `version.json`) with its tool, version, generation, structure quality,
block and character counts, and page count. The structure quality is **full** (headings, and the text starts under one),
**partial** (headings, but some text lies before the first) or **flat** (no headings; a PDF is text with page marks only, and a
page with no heading or paragraph tags is one block that keeps its line breaks).

**The extractor-size rule.** For a web page both extractors run and their sizes are compared; the book is marked partial when
one returns more than twice the characters of the other, when what they found is under 200 characters for a file of 3,000 bytes
or more (a page built by scripts, or a scan of images), or when an extractor stopped at the limit of what it reads (10 MB). The
reasons are recorded in `conversion_check`, and a partial book uses the conversion with the most text; otherwise the article
extractor's is used. With only one extractor approved, or one failing, the book is converted by the other and `compared` is false,
so an unchecked extraction does not look checked. A search, a card search, a read and `compare` tell a reader `partial` false and `extractors_differ` true when the disagreement is the only reason and the longer output has at least 1,000 characters (`DIFFERS_FLOOR`); a read of a conversion that is not the one in use keeps `partial` true; the stored mark is unchanged, and a card's record of the conversion keeps it. The ratio can be set in the config as `partial_ratio` (a number above 1, at most
1000); the first values rest on a test of ten pages, so they will give false alarms and misses: on that test a thread of 71
comments gave 3.7k against 28k characters (flagged), a repository page 1.5k against 2.6k (a ratio of 1.7, not flagged), and a
page built by scripts 22 and 29 characters (flagged by the second rule).

**Locators** (`kb/locator.py`). A locator names the conversion it was made against (tool, version, generation) and a place by
the structure of that conversion: a heading path and a paragraph number (`section`), a page and the block on it (`page`), or a
character offset (`offset`, for a page with no headings). It also carries a hash of the first twelve words at the place (lower
case, no punctuation, compatibility forms folded), looked for in the next 16,384 characters at most: a place with fewer words in
that stretch (a ruler of dots, a very long word) has the words that are there, or none, and is then named by its first 64 characters. The place holds only against the same conversion; against another, the words
find the passage again inside any block, and a different split into blocks does not matter. A passage in more than one block is
reported with how many, and the first is named. A passage that is gone is "not found"; nothing is guessed. A heading in the path of a `section` locator is text of a book, and a search and a read give a locator as data, outside the markers: so `locator.shown` shows each heading as a title is shown (cleaned, and replaced by the withheld text if its letters hold the words of a marker), in the `locator` of each hit of a search (when the result is built, so a row already in the index is covered), in the `locator` of a read, and in a locator that a read echoes; the index, `locator.check` and the themes' anchors are not changed. A locator whose heading was changed no longer holds by its place, so a read of it finds the passage by its words; a passage with no words in its excerpt is then `not_found`. On the real library's index (27,238 section locators, 68,384 headings) no heading is changed.

**Not covered.**
- The article extractor is set to leave comments out (the setting of the ten-page test); a discussion thread's comments therefore
  come from the plain extractor, which is what the size rule is for.
- The packages of the environment are fixed by the hashes when it is built, not checked file by file each time a page is
  converted (the scripts and the Python program are pinned, as for every tool). The same is true of poppler's libraries.
- `trafilatura` loads `dateutil`, which imports `ctypes`, which asks the system for its name and release; the sandbox refuses
  that, so `extract_traf.py` gives a fixed answer when it is refused rather than allowing it for every tool. Nothing else it
  needed was refused.
- A PDF is read for its text and nothing else: a scan of images gives almost no text and is marked partial, there is no OCR, and
  paragraphs are where poppler puts blank lines. Hyphenated words at a line end stay as they are.
- The plain extractor leaves out content that is hidden by the `hidden` attribute, `aria-hidden` or an inline style, as well as
  navigation, forms and scripts; the raw capture still has it, and the scan reports hidden text.
- The article extractor's time and memory grow with the number of tags, not the bytes (about 5 s and 275 MB for 125,000 tags, 31 s
  and 1.6 GB for a million), and the sandbox does not limit memory. Its wrapper therefore reads a page only up to 200,000 tags and
  10 MB, and says when it cut (which marks the book partial); the plain extractor still reads up to 10 MB. A page with more tags
  than that, or one nested more than 10,000 deep (the plain extractor then stops reading, since it could no longer tell which
  element a closing tag ends), is converted only as far as that.
- The plain extractor reads a page in the character set it declares only if that is a common text encoding (UTF-8, Latin-1 and the
  ISO-8859, Windows, KOI8, GB, Big5, EUC and Shift-JIS families); any other name is ignored. A page with no usable declaration is
  read as UTF-8 if it is valid UTF-8 (a page cut by the read limit inside its last character still is) and as Windows-1252 if it
  is not, the way a browser reads an old page; the five bytes Windows-1252 leaves undefined become the replacement character. The
  rule cannot tell a page cut by the read limit from a complete one, so an undeclared Windows-1252 page whose only non-ASCII byte is
  its last byte is read as UTF-8 and ends in a replacement character; and a UTF-8 page with one stray bad byte and no declaration
  is read wholly as Windows-1252.
- `describe-tool pdftotext` runs the `pdftotext` that is first on your path (`-v`) and `otool` on it, outside the sandbox, to
  find its version and libraries. It first refuses any program that is not in a Homebrew package folder
  (`<prefix>/Cellar/<package>/<version>`), so nothing else is run, and it lists only whole package folders. Read the printed
  folders all the same.
- Locator search is bounded: text that grows more than four times when normalised, or more than 100 million normalised characters
  in one search, is refused with a reason and not searched, so text built to make the search slow cannot.
- If a tool's output keeps failing its checks, each try is kept as its own generation; after five from one version of a tool it is
  not run again on that version (a different version of the tool is, and so is the same version once you delete its failed
  outputs under `v/<version>/derived/<tool>/`; they are read-only, so `chmod -R u+w` first). Failures that file nothing (a tool that
  exits with an error or runs out of time) are not counted, and can be retried each time.
- Python's HTML parser holds every attribute of a tag in memory at once, so a page that is one enormous tag with millions of
  attributes can take about 300 times its size (10 MB gave 2 to 3 GB) in the plain extractor and in the scan, and the sandbox
  does not limit memory; the tool is killed or fails and the stage notes it. A page that hides text by a style sheet, a class,
  `font-size:0`, `opacity:0` or a position is not recognised by the plain extractor (the scan reports some of those); text hidden
  by an inline `display:none` or `visibility:hidden` is left out, and so is a style longer than 64 KB. An unclosed `<nav>`, `<form>`
  or `<aside>` hides the rest of the page from the plain extractor, as the HTML rules put the rest of the page inside it.
- The text match of a locator looks inside one block at a time, so a passage that a different conversion splits across two blocks
  is not found by text.

## Crawl topics added by agents

**The store and its commands** (`kb/agenttopics.py`; `python3 -m kb crawl-topic add|renew|fulfill|remove|list`; the design is
`docs/specs/crawl-topics.md`, the decision `2026-12-04-agents-add-crawl-topics-within-a-bound`, the plan
`2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, Increments B and C; the decision
`2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` and the plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`
changed the bound and how a topic is served). An agent in a project session adds a topic
for the crawl beside the owner's seed topics, with no approval for that topic, within the bound that the owner approved with the crawl
plan (the `[agents]` keys).
- *The store.* `crawl/agent-topics.sqlite` in the index root, mode 600, outside what the crawl approval covers, so adding a topic does
  not stop the crawl. It keeps every topic ever added and every add and renewal. A link, a file that is not SQLite, a file of
  another shape (its `id` columns must be the tables' keys), or one holding a value of the wrong type, is refused. The crawl does not
  use a store that someone other than its owner can write.
- *add.* `--topic`, `--reason` and `--project`. Compatibility forms are folded first (a fullwidth letter or dot, or an ideographic
  full stop, becomes the plain one). The topic is refused if it is empty, over 300 characters, has no letter or digit (no source
  takes such a query), or holds:
  - a line break or a control character;
  - what looks like a key or a token: a known prefix (`sk-`, `ghp_`, `AKIA` and others) followed by a key's characters, or a run of 20
    characters or more, with no hyphen, that mixes letters and digits (`text-embedding-3-large` is a name and passes);
  - an e-mail address: `@` before a name of at least three characters that starts with a letter (`admin@intranet`);
  - an address: a scheme (`https://`), `www.`, a host name of either case ending in a common top-level domain in small letters or in
    a name of a home or office network (`.local`, `.lan`, `.internal`, `.home`, `.corp`, `.arpa`; a fixed list, so a host on another
    one is missed), an IPv4 or IPv6 address, `localhost`, or a host that starts with a letter, with a port;
  - a path: one that starts with `/`, `~/` or `./`, a Windows drive (with either slash) or share, a run of segments with a file name
    in it (`docs/specs/x.md`), or one that starts at a folder of the system (`Users/name/...`).

  These pass: a product name whose last part is in capitals (`ASP.NET`, `Socket.IO`), slashes between words (`TCP/IP`,
  `read/write/execute`), a metric such as `recall@k`, and a standard or a time with a colon (`ISO 9001:2015`, `10:30`). A name on a
  listed domain (`fast.ai`) is refused. The checks are patterns, not a guarantee that nothing private goes out. It
  is also refused if it repeats a seed topic, a live agent topic or a topic the owner removed, compared without case, spacing,
  punctuation or Latin accents (`Opponent-modelling.` is `Opponent modelling`). The
  reason (at most 500 characters) and the project (at most 80) are refused if empty or holding a line break or control character.
  All three are cleaned of hidden characters. An expired topic may be added again, and that is an add.
  The seed topics compared against are the approved copy's, as the crawl uses them.
- *The bound comes from the approved plan.* `add`, `renew` and `fulfill` read the bound (`backlog_days`, `start_rate`, `rate_window_days`,
  `max_outstanding`, `max_per_project`, `max_live`) and `agent_topics_expiry_days` from the approved crawl plan (`crawlapprove.load_approved`). With no approved plan they are refused, and
  so they are whenever the crawl itself would not run: after any change to the engine's code or the model settings, until the owner
  approves again. `remove` and `list` need no approval.
- *The bound: a backlog of a few days, per project.* An add, or a renewal that makes a finished topic outstanding again, is refused when
  its own project's outstanding topics with it would take more than `backlog_days` (3) days to serve, at the rate topics finished (were
  loaded or unserved) a day over the last `rate_window_days` (14), over all projects, never under `start_rate` (5) nor over
  `max_outstanding` over `backlog_days`; other projects' topics do not count against it (the decision
  `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project`). It is also refused past `max_outstanding` (60) outstanding over all
  projects or `max_per_project` (15) from one project, which at the defaults is the limit a project meets. A refusal at the ceiling
  gives the wait over all projects in days, and the others the project's own.
  The check and the write are one transaction, so two adds at once cannot both take the last place. A topic expires
  `agent_topics_expiry_days` days (30) after its add or its last renewal.
- *renew.* A live topic, at any time: its expiry becomes the time of the renewal plus the expiry. A loaded, unserved or fulfilled topic
  becomes outstanding again, within the bound. An outstanding one only moves its expiry; when its last renewal is less than a day old, that
  renewal is moved to now instead of another being recorded, unless it is the renewal that made the topic outstanding again or now
  lies past the life the earlier events give, so renewals of an outstanding topic add at most about one event a day,
  and the crawl, which works the expiry out from the events, agrees with the store. A renewal of a finished topic is always recorded.
  A renewal in the second of a finish is refused. An expired topic cannot be renewed.
- *remove.* The owner's alone: the topic leaves the crawl, and its record, its events and its finishes stay. An agent reaches the
  engine through the package's helper, which will not pass `remove`.
- *list.* Every topic ever added, oldest first, as JSON (so any character outside ASCII is escaped): its text, `status` (`live`,
  `expired` or `removed`), its `state` (`outstanding`, `loaded`, `unserved` or `fulfilled`, for a live topic) and when it was reached, project,
  reason, when it was added, when it expires, when it was removed, its renewals and its test questions. It gives no closeness: the
  helper's reader refuses a number with a fraction, and `crawl-status` shows it. With no store it lists nothing and makes no file.
- *fulfill* (`crawl-topic fulfill --topic TEXT --reason TEXT --project NAME`; plan
  `2026-12-16-let-an-agent-mark-its-crawl-topic-fulfilled`). The project that added a live outstanding topic marks its request served:
  the topic stops counting against the bound, stays live until it expires and is made outstanding again by `renew`. At most
  `max_outstanding` in any 24 hours. It does not count in the rate of the backlog, and it is not an end for the shelves the system
  makes. The store keeps it in a table of its own, so the store is of format 3 after the first write by this engine, and an older
  engine refuses it.
- *books* (`crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit N]`; plan
  `2026-12-08-list-the-books-each-agent-topic-brought-in`). The books one agent topic brought in, read-only and with no approval, newest
  first by the book's `added`: each book's id, outcome (`kept` or `rejected`), rejection reason, state and date, and for an active book
  its title, kind and shelf; then the counts of the topic's rows `queued`, `fetching`, `failed`, `blocked` and `already_held` (rejected
  because someone else's book held it; never listed), and `left_out`. A judge's reason, which holds its score and shelf, is shown as a
  fixed text, and a book that cannot be read is listed as `unreadable` whatever `--since` says. The topic is found in any spelling; a
  topic not in the store, or removed, is refused. No address, project, reason, question or number with a fraction is shown. The store
  is read as it is (an old one is not upgraded) and the queue as `crawl-status` opens it; a busy queue is a refusal.
  It also lists the topic's `fetches`, up to 50 rows that are `queued`, `fetching`, `failed` or `blocked`, newest first, each with its status, host, reason and tries (plan
  `2026-12-11-name-why-a-fetch-failed-in-the-crawl-topic-books-list`, Increment B). A fetch's **reason** is shown only when it is a listed one (`agenttopics.listed_reason`):
  a fixed text that `crawlfetch.classify` gives (`crawlfetch.REASONS`: the host name could not be resolved, the connection was refused or did not answer, the server's
  certificate was not accepted, the connection broke while the page was read, the server sent a response that could not be used, timed out, `HTTP 404`, the site refused,
  and the rest), `owner` or `list:<name>` for a block (a name that holds a number with a fraction is `another reason`), the two texts of a stale row, `failed <n> times` with or without a colon and such a reason, or `another reason`, which
  is what any other text is shown as. A **host** is shown only when it is a plain host name that is not an address (all numbers or `0x…`), not `localhost` or a name that
  ends `.localhost`, `.local` or `.internal`, and has no label of 20 characters or more that holds a letter and a digit (an `xn--` label does not count as one).
- *In the crawl* (`agenttopics.for_refill`, read by the refill at each run and by the fetch). The crawl reads the topics live now: the
  outstanding ones, at most `max_outstanding` and `max_per_project` from one project, the oldest added first, then the finished ones,
  the most recently finished first, up to `max_live` live in all. It leaves out, with a log line that gives its number and the reason
  and never its text, an entry that fails the checks above, repeats a seed topic or another agent topic, or that the bound would
  refuse; these lines are written only when a refill asks the sources. A store that cannot be used is a log line and no agent topic,
  and the seed refills as before. `crawl-topic list` shows the store as written, so a topic it calls `live` may still be one the crawl
  leaves out; `crawl-status` shows the crawl's own reading beside it.
- *Serving a request* (`kb/discover.py`, `kb/crawlrefill.py`, `kb/crawlstate.py`, `kb/topicloaded.py`, `kb/topiccursor.py`). An
  outstanding topic never searched gets one search at the next run, whatever the queue holds, at most `max_outstanding` such searches
  a UTC day, counted in the queue (`new_topic_searches`), so that neither a topic renewed as soon as it finishes nor a reset cursor
  file can force more. A topic search, for the seed side or for an outstanding topic, and a citation walk, queue no row at a site that
  is stopped for the day or that already holds `site_backlog` (40) queued rows; a search that queued no row and held a new one there
  leaves its topic's streak as it was. A refill runs when fewer than `queue_low` rows are queued and stops at `queue_high`, and, when fewer than `queue_low` of the
  queued rows can be taken now, at most every `stalled_refill_gap_min` minutes (60) and `stalled_refills_per_day` times (12) a crawl
  day, each serving the outstanding topics as the day's first does. A refill whose rows are reached before it made a search for an
  outstanding topic, when its next search is not the seed side's, makes one such search, which adds at most `queue_high` rows more.
  Otherwise a refill searches the outstanding
  topics first (the least searched first, ties to the oldest added), and the seed side (the seed topics and the finished agent
  topics, by weight) whenever its searches of the UTC day would be under `seed_share`; the seed topics have no floor of their own
  within the seed side. The fetch takes the rows of outstanding topics first, and the seed side keeps `seed_share` of a day's
  fetches. Each topic keeps a cursor (`crawl/topic-cursor.sqlite`, mode 600) of its searches, its next query and page, up to
  `max_pages`, and how many searches in a row queued nothing new. At each run with an outstanding topic, the crawl checks each one:
  it is **loaded** when each of its `test_questions` test questions (written by the query model after its first search, checked as
  queries, stored with their best closeness so far) is answered by an available book's `neutral_problem` or `neutral_provides` at
  `loaded_closeness` or more, or when its novelty is at the decay floor over a full window; it is **unserved** after `unserved_after`
  searches in a row that queued nothing new (one that queued nothing and held a new row at a stuck site leaves the count as it was),
  or when the rows of its life were all taken and none kept. An unserved topic's weight is
  the floor. An embedding model that is down, or card vectors of another model, change no state at that run; a failed call to the
  query model holds only the topics that wait for their questions, and each run starts asking at a different place.
- *Another open copy of a refused paper* (`kb/crawlcopies.py`; `docs/specs/population.md`, "Another copy after a refusal"). At each run
  the refill step asks OpenAlex, in one request, for the open copies of at most 20 of its works that a site refused and queues the best one
  (arXiv, PubMed Central, then a repository's PDF, which must arrive as a PDF), never at a site that refused. The rows failed before this was built are worked through
  in the same way, oldest first. `crawl-report` counts the copies queued on its day; `openalex = off` turns it off.
- *The decay* (`kb/topicdecay.py`, Increment D). Once a UTC day, at the first refill, every topic's weight, seed or agent, is worked
  out from its novelty on the library: of its last `decay_window` (10) measured books, the share whose closeness to an earlier active
  book is at or under `decay_threshold` (0.85), never under `decay_floor` (0.25). The closeness is the highest cosine over the
  neutral fields two books both have, at their current versions, in filing order: the method of Increment A, whose numbers the owner
  set. A topic with fewer measured books than the window keeps its full weight. Weights are scaled by 100 so they stay whole numbers.
  The record, `crawl/topic-decay.json` (mode 600), keeps each topic's novelty and books for the day; the weights are worked out from it
  with the approved floor, so a record written by other means moves a weight only between its floor and its full weight, and, with a
  novelty at the floor over a full window, can mark an outstanding agent topic loaded. The decayed
  weights set only each topic's share of the searches: a queue row keeps the topic's starting weight, and the fetch order among the
  seed side's rows is unchanged. Without
  numpy or a file of vectors made by the configured embedding model, the day keeps the starting weights, and the log line of the
  refill says so, once a day, before the summary line of the first refill of the day that ends well. A record lost after the day's
  measure, or one that cannot be written, also gives the starting weights for the rest of the day, so the weights never change within
  a day, and no error of the measure stops the refill. Each book is compared only with the books before it, in blocks.
- *In `crawl-status`* (`crawlstatus.topics_report`, Increment E). The part `topics` lists every topic as one list: the seed topics of
  the approved copy, then every agent topic ever added, each marked `seed` or `agent`, with its starting weight, its weight today, its
  novelty and its books from the day's record of the decay (before the first refill of a day, the starting weight, with a note). An
  agent topic also shows its status, state, project, reason and dates, and `in_crawl_today`, which is the crawl's own reading
  (`agenttopics.for_refill`), so it says whether the crawl uses the topic today even where `list` calls it `live`; its weight is shown only
  when the crawl uses it, and an unserved topic's is the floor. An outstanding topic shows its `place` in the line the refill serves, and
  each topic its `searches` (from the cursor file, read only; none when the file cannot be used) and its test questions with their best
  closeness so far. The part says the backlog (the outstanding topics and the wait over all projects, the rate, and for each project its outstanding topics and its own backlog in days, against its bound),
  which topics the crawl leaves out (by number and reason) and whether the store can be used. The store is opened read-only and, as the crawl does, not
  used when it is a link or someone other than its owner can write it; the record of the decay is checked as the crawl checks it, and
  one it would refuse shows the starting weights with the reason. Either fault is named and the seed list stands. Every text is shown cleaned, as literal text. With no
  approved plan the agent topics are listed and what the plan sets is not known. The discovery counters show the decay's two counters of
  the UTC day as `topic_decay` (the measure ran, its note is in the log), not among the other counters.
- *Through the `kb` helper* (`wb run kb crawl-topic add --topic TEXT --reason TEXT --project NAME`, `renew --topic TEXT`, `list`;
  Increment E). The helper checks each text (one line, the engine's lengths, no control or invisible character) and starts the engine's
  command with a fixed argument shape, each text as one argument (`--topic=TEXT`), so that a text that starts with a dash is never taken
  for an option. **`add`, `renew` and `fulfill` write** to the store, and the topic's text is sent out from the crawl's next run, as
  search words, by the crawl. `list` shows each topic's text, status, state and dates and never its project, reason or questions, so one project does not
  read another's, and a removed topic with no text at all (the owner's choice of 2026-12-04); it is read from the engine's JSON, and a list the helper cannot read is a failure that shows none of it. `remove` is
  refused. The package's skill `suggest-topics` tells an agent to check a gap by searching, to list the topics first, to renew rather
  than add again, and to add one topic for a gap in general words that name no project, person or anything private. The package must be
  installed again in the workbench before `wb run kb crawl-topic` exists.
- *`books` through the helper* (`wb run kb crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit 1-200]`; plan
  `2026-12-08-list-the-books-each-agent-topic-brought-in`, Increment B). The helper checks the topic as `renew` does, the date as a real
  day and the limit as a whole number from 1 to 200, before it starts the engine, and passes each as one argument. Of the reply it
  keeps exactly the topic's text and state, each book's id, outcome, reason, state, date, title, kind and shelf, the five counts and
  `left_out`, and the topic's `fetches` (up to 50 rows of `status` queued, fetching, failed or blocked, `host`, `reason` and `tries`) with
  `fetches_left_out` (plan `2026-12-11-improve-the-keyword-search-results`, Increment F): a fetch's host must be a plain host name, its
  reason one of the listed reasons (the copy of `agenttopics.listed_reason` that the helper holds: the texts of `crawlfetch.REASONS`, `HTTP ddd`, `the site refused (HTTP ddd)`,
  `owner`, `list:<name>` without a fraction, the stale texts, `failed <n> times` with or without such a text, and `another reason`; at most 200 characters, with no `://`, no `@` and
  no number with a fraction, as before) and its host a plain name by the engine's rule (not an address, `localhost` or a local name, no token-like or malformed label), and its tries a whole number; a test loads the helper and the engine and compares the two over a table and random texts (plan `2026-12-11-name-why-a-fetch-failed-in-the-crawl-topic-books-list`, Increment C); a reply without the two
  fetch fields (an old engine) is refused. Any other field, a number with a fraction, a true/false value or a negative count fails the whole reply, and so does
  content the engine never gives (an outcome or state it does not use, a book id of the wrong form, a title, kind or shelf on a book that
  is not active, a reason holding a number with a fraction), so the helper itself holds the engine to what it promises. The text inside
  a title is not checked: it is a page's, framed as data. The skill `suggest-topics` tells an
  agent to read what a topic brought in before adding or renewing one, and to read a listed book's card first. **The package must be
  installed again in the workbench before `wb run kb crawl-topic books` exists.**

### Requests for one specific work

An agent can ask for one paper or other work by name (decision `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`, plan
`2026-12-17-let-an-agent-ask-for-one-specific-paper`; the design is in `docs/specs/crawl-topics.md` and `docs/specs/population.md`, both
under "Requests for a work").

- *The command.* `python3 -m kb crawl-work add` with exactly one of `--arxiv ID`, `--doi DOI` or `--title TEXT`, and `--reason TEXT` and
  `--project NAME`; `crawl-work list [--project NAME]`; and `crawl-work remove`, which is the owner's. An add needs an approved crawl plan.
- *The owner's link.* `crawl-work link --id ID --book BOOK` ends a request, open or ended with a reason, as `available` with a book the
  owner filed by hand; it is refused for a request removed or available already, one the crawl is serving, and a book that is not active
  with a filed file and a card (plan `2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request`).
- *What `list` says of each request.* One state: `waiting` with what for (its turn, the day's lookups, the day's request fetches, the
  site, room in the queue or in the library, a source that is off today, its card), `fetching`, `being read in`, `available` with the
  book's id, `ended` with one reason of `agentworks.ENDED`, or `removed`. The words are fixed: nothing a server said is shown.
- *In `crawl-status`.* The part `works` shows the open requests with those states, the ended and removed ones newest first, and the day's
  lookups and request fetches against `request_lookups_per_day` and `requests_per_day`.
- *The crawl.* Requests are looked up and ended at the refill point of every run (`kb/crawlworks.py`), and their fetches come first.

### Used notes

An agent records which book it read for a piece of work in a project and what the book changed there (`docs/specs/reading.md`, "Used
notes"; plan `2026-12-20-record-which-source-was-used-and-what-it-changed`). The store is `used-notes.sqlite` in the index root
(`kb/usednotes.py`), outside what the crawl approval covers, so recording a note does not stop the crawl.

- *The command.* `python3 -m kb used add --book ID --changed WORD --found-by WORD --project NAME`, where `--changed` is `decision`,
  `design`, `test` or `nothing` and `--found-by` is `search`, `problem-search`, `theme-walk`, `asked-for` or `known`. The book must be
  active, and an add is refused, storing nothing, when the library cannot be read. The same book, project and words on one UTC day are
  one note: a second add says `"stored": false`. At most 200 new notes in 24 hours over all projects and 50 for one project; both
  numbers are guesses to stop a loop. They do not stop misuse: the project is the agent's claim, so an agent that writes under other
  names can use up the day's 200 or another project's 50.
- *The owner's.* `used report [--project NAME] [--since YYYY-MM-DD]` counts the notes of the last 180 days, over all and by project, by
  what changed and by how the book was found, with the number of different books; it reads only. `used clear --before YYYY-MM-DD`
  deletes the notes of the days before. An add that is stored also deletes notes older than 180 days. The counts are agents' claims.

### Request news

A project's agent learns what became of the topics and papers its project asked for since it last looked (`docs/specs/crawl-topics.md`,
"What a project learns of its requests"; plan `2026-12-21-tell-a-project-what-became-of-its-requests`). The looks are kept in
`crawl/request-looks.sqlite` in the index root (`kb/requestnews.py`), outside what the crawl approval covers.

- *The command.* `python3 -m kb request-news --project NAME` reads only and prints one JSON object:
  - `project`.
  - `from` and `read_to`, the window. `read_to` is five minutes before the clock, so the newest changes come next time. A project that
    has not looked, or not in 180 days, gets the 30 days before `read_to`.
  - `changes`, oldest first, each with `at`, `key` and `kind`:
    - a `topic` change has `topic` and `state` (`loaded`, `unserved` or `expired`);
    - a `paper` change has `by`, `asked` and `state`: `available` with `book`, or `ended` with `why`, one reason of the fixed list.
  - `live`, the live topics with no change, given only in the last page and only as many as fit the budget; `live_left_out` counts the
    rest. Books are counted in each reply's own window, so a topic on a later page of paged news counts only the books since the cursor
    marked seen.
  - `open`, the counts of outstanding topics and open paper requests.
  - `more`, `cursor` and `note`.

  Every topic entry has four more fields:
  - `books`, the kept, active books it brought in that were added in the window, or `"unavailable"` when they could not be counted
    because the crawl queue could not be read or the topic was removed during the read; the rest of the reply stands. The helper from
    release 0.1.13 passes it; an older helper refuses a reply that holds it, as the whole reply failed before;
  - `at_least`, set when the topic has more books than one read gives;
  - `busy`, set when the crawl queue was busy, so `books` is null;
  - `not_read`, set when the topic is beyond the 30 counted in one reply, so `books` is null. `books_not_read` counts these topics.

  A fulfilled topic (its expiry included), a topic removed before the reply is read and a removed request are never listed.
- *Paging.* At most 50 changes and 48,000 printed characters. When a reply is cut it says `"more": true`; mark its `cursor` seen and run
  the command again for the rest.
- *Seen.* `request-news --project NAME --seen CURSOR` records the cursor a reply gave as the project's look, and prints `project` and
  `seen`. It refuses a cursor that is malformed, later than any reply could show, or not after the recorded look. The store keeps:
  - one row per project;
  - at most 1,000 projects, and 50 new ones in 24 hours;
  - no look older than 180 days, which is dropped on a write.

  When the store is full a new project's look is refused, and no other project's look is pushed out.
- *A name is a claim.* An agent that gives another project's name sees which topics are that project's, and can mark its look, so that
  project misses one round of news.

### Books kept by their topic, and shelves made for them

An agent asks for a topic because the library lacks the subject, so the subject often has no shelf near it. The judge therefore has a second test for a row an agent topic brought in (a seed row is judged as before), and the crawl makes a shelf for what the test keeps. The rule of `docs/specs/crawl-topics.md`, "Books kept by their topic, and the shelves made for them", is built in these parts:

- *The plan.* `topic_keep_closeness` under `[judge]` is **empty, which turns the rule off**. `topic_floor_closeness` under `[judge]` is a floor on closeness to the topic: **empty, which turns it off**; set to a number from 0 to 1, a book of an agent topic that a shelf keeps, or that the keep rule would keep, and whose closeness to its topic or a test question is under it, is weeded with the reason `closeness to its topic <n> is under the floor <f>` (a book that nothing keeps is weeded with the shelf's reason as before) (the decision `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic`). It never keeps a book. With it set the judge makes one more embedding call a run for each topic, and `crawl-topic books` shows a floor-weeded book with the fixed text "the book was not close enough to its topic to keep it". `rejudge-rejected` and `topic-sample` do not use it. `[shelves]` holds `shelf_group_min` (3), `shelf_wait_days` (30), `shelf_near` (0.45) and `shelf_group_closeness` (0.6); the last two are starting values that nothing measured. The plan reader refuses a key it does not know, so these keys exist only on an engine that has this code, and a change of the plan needs the owner's approval of the crawl again.
- *Choosing the number.* `python3 -m kb topic-sample [--limit N]` reads only and lists books of agent topics, kept and rejected, from the nearest to their topic to the farthest, each with its closeness, the judge's verdict and a short extract. It sends the books' texts and the topics' test questions to the embedding models on your network. On the first sample (62 books of 6 topics) any value from about 0.40 to 0.59 gave the same result, and 0.5 is proposed.
- *Choosing `loaded_closeness`.* `.venv/bin/python -B tools/loaded_sample.py sample --out FOLDER`, run from `engine/`, reads the library, the catalog, the card vectors, the store of agent topics and the approved crawl plan, all read only. It sends the test questions of the outstanding agent topics, and nothing else, to the embedding model of `card-embed` on your network. It writes into the new folder, which must be outside the repository, `worksheet.txt` (30 of the questions, each with the nearest cards, no scores), `answers.txt` for your answers (one line a question: the numbers of the cards that answer it, `p` after a number for a part answer, or `none`) and `scores.json`. `.venv/bin/python -B tools/loaded_sample.py report FOLDER` reads the two and prints, for each mark from 0.50 to 0.80, how many judged questions would count as answered and how many of those a shown card answers, by the two card fields the crawl compares and with `neutral_approach` added. It sets nothing. The script is outside `kb/`, so it does not void the crawl's approval.
- *Books weeded before the rule.* `python3 -m kb rejudge-rejected --closeness N` lists the weeded books of agent topics that are close enough to their topic now. With `--digest D` (the digest of the list you read) it moves exactly those books to the `holding` shelf, in your own terminal and only while no crawl run holds the run lock; a book is rescued once.
- *Kept books the owner puts away.* `python3 -m kb withdraw-kept --below N --book ID [--book ID ...]` lists, read only, the books you name (1 to 50) that it could put away, and for each book it could not, the reason. It never picks a book: a named book is listed only when it is a book the crawl filed, of an agent topic, with a kept verdict, `active`, shelved by the crawl (it has `reshelved`), not on the `holding` shelf, with no rejection in force and a converted text that can be read, and when its closeness to its topic or a test question (the number the floor measures) is under `N`. It sends the book texts and the topics' questions to the embedding models on your network, in the clear. With `--digest D` (the digest of the list you read) it puts those books away, in your own terminal and only while no crawl run holds the run lock: for each book the event `crawl_withdrawn`, then its queue row from `kept` to `rejected`, then the state `removed`, so the book leaves the search, the card queue and the placement steps and stays on disk. A listed book whose queue row is no longer its kept row, or holds another book's id, is skipped with the reason that it changed since the list was made, and is not put away. A stop between the steps leaves a book that the next listing marks `finish`, and a second run finishes it. Nothing puts a withdrawn book back yet. `crawl-topic books` shows it as a removed book that was rejected, with the fixed sentence for a book not close enough to its topic; `topic-sample` leaves it out; the crawl report counts it as withdrawn and not as moved, and still counts its judge line of the day it was kept, because the log is history. The move needs the run lock, so it is made while the crawl is stopped or between runs, and the listing always comes first.
- *Abstract pages replaced by their papers.* `python3 -m kb abstract-refetch` lists, read only, the books of the crawl that hold only the abstract page of an arXiv paper: under `queue` those whose paper is to be fetched, under `put_away` those whose paper is held and kept, and under `skipped` the rest, each with the reason. With `--digest D` (the digest of the list you read), in your own terminal and only while no crawl run holds the run lock, it queues the first group's rows again and puts the second group away (the event `crawl_replaced`, the state `removed`; the files stay). Stop the crawl, run it once to queue, let the crawl fetch, then stop the crawl and run it again to put the abstract pages away. A paper that fails or is judged out leaves its abstract page in the library. A row that was queued again counts as kept one fewer in the report of the day it was first kept, made again. Nothing puts a replaced book back yet.
- *Bot checks.* A page that a site gives in place of a paper (Anubis, "Checking your browser", a captcha) is judged as a bot check and not as a paper on a shelf: the book is weeded with the reason `the page is a bot check`, its queue row ends `failed` with `the site asked for a bot check` and keeps its book, one refusal of the site that served the wall is counted (none when the site cannot be named or is a resolver such as `doi.org`; the count is toward `domain_refusals`, so at its default of 3 the third wall of a day stops that site for the day), and the refill step looks for another open copy of the work as it does after an HTTP 403 (never at the site that served the wall). A request for the work waits for that lookup while one is still to be made (an OpenAlex row) and then ends `the site refused`; for any other row it ends at once. `python3 -m kb crawl-walled` prints, read only and with no request, the counts, the works whose bot check has no other copy (address, title, topic, site, and whether a lookup was made or none is possible) and each site that served a wall, with the number of walls, the day of the first and `new` for a site that `docs/specs/walled-sites.md` has no entry for.
- *Bot checks rejected before the judge knew them.* `python3 -m kb rewall-rejected` lists, read only, with no model and no request, the queue rows rejected on the page of a bot check (`reopen`) and the kept books that are bot checks (`kept_walls`, named so that `withdraw-kept` can put them away; this command never changes a book or a kept row). With `--digest D` (the digest of the list you read), in your own terminal and only while no crawl run holds the run lock, it turns exactly those rows from `rejected` to `failed` with the reason above, counts no refusal, and changes no book; the next lookup of another copy then serves them (a work that was already looked up for another copy is not looked up again, and `crawl-walled` lists it). A second run is refused, with "no row is listed to reopen". The apply is yours: stop the crawl, run the listing, read it, run it with the digest, then let the crawl go on.
- *The `holding` shelf.* A kept-by-topic book goes there with the event `crawl_held_by_topic`, still gets its card, and waits. So does a crawl book of any topic or none whose best match is a shelf the system made (the event's reason names that shelf, and its `crawl_judged` says `via` made-shelf), because the move step offers only shelves of the schema.
- *The shelf step* (`kb/crawlshelves.py`, the log step `shelf`) runs in the crawl after the move. Each pass it sends a book whose topic already has a shelf the system made to that shelf, however far, sends a book the judge kept by a made shelf to that shelf (never grouped; it waits if the shelf is gone), assigns a book that is itself near a home shelf of the schema or another made shelf to it (a group's mean never sends books to a shelf, and subfield, field and domain shelves are never looked at), makes one shelf for each topic that has a group due (3 close books of one topic, a topic that has ended with books waiting, or a book that has waited 30 days), and moves the books, a book only once it has its card. It makes at most 20 shelves a run, honours the stop file, and never ends the run: what it cannot do it says in one line of the log and tries again next pass. A pass that finds nothing due and has nothing to say writes nothing; books that only wait for their cards are not something to say, and a line written for another reason still says how many wait.
- *The shelves.* They are rows of `library-shelves.sqlite` in the index root, each with its vector, and not of the schema, so no stored proposal turns stale. The slug is made by the engine. The name and a one-sentence scope come from the optional chat task `shelf-name` (set its entry in the config to use a model; with none, or when a reply is refused, the topic's own text names the shelf). The titles that reach that model are cleaned, cut and fenced as data, and its reply is read strictly. Changing the `shelf-name` entry voids the approval of the crawl.
- *In `crawl-status`.* `holding` shows how many books wait, since when the oldest has waited and for how many hours; `shelves_today` shows the day's passes, shelves made and failed passes.
- *Not built:* shelf states and approval of a shelf, visibility and counts per shelf, an undo of a shelf's making, retiring a shelf that stayed at one book, and placement reading the shelves the system made.

## Releasing the books the scan held

The crawl's scan holds a book for the findings its plan names: the book is filed and weeded with the event `crawl_held`, and not converted, carded or moved. `embedded_content` no longer holds by default; a book
held for it, for `meta_refresh` or for both can be put back to work by the owner (`kb/crawlrelease.py`; the plan `2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh`; the design is
`docs/specs/population.md`, the scan flags).

- `python3 -m kb release-held` lists those books (weeded, found under an approved plan, with no other terminal event and never released), each with its address, topic, kinds and title from its events and root file,
  cleaned and cut, and a digest. It writes nothing and reads no stored page.
- `python3 -m kb release-held --digest D` (the digest of the list you read), in your own terminal and only while no crawl run holds the run lock, makes the list again under the catalog lock and refuses, with nothing
  written, when it differs; then it sets each book `active` and writes `crawl_released` with its kinds. The next run converts, indexes and judges the books; a kind the book was not released from still holds it.
- A book is released once. A stop between a book's state and its event leaves a book that the next run weeds again, and that the listing shows again after that run.
