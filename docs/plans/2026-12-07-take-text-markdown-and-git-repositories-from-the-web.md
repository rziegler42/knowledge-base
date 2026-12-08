# Take plain text, Markdown and git repositories from the web

Status: Completed
Created: 2026-12-07
Candidate: library-growth#more-source-kinds
Specs: docs/specs/population.md, docs/specs/book.md

## Goal

The unattended crawl takes three kinds of source it now turns away or files as an ordinary page:
- a **plain text** file;
- a **Markdown** file;
- a **git repository** on GitHub, taken at an exact commit, whose README and documentation become the book's text.

Each one is scanned and converted in the sandbox, then judged, carded, given themes and shelved like any other crawl book. Nothing
a repository holds is built or run.

When the plan is done, a candidate whose address serves text or Markdown, or names a GitHub repository, ends as a book of its kind.
That book is held by the scan, rejected by the judge or kept, as any book is.

**The yield will be small at first.** Of the 4,695 candidates in the queue on 2026-12-07, 4 addresses end in `.md`, none in `.txt`
and 3 are GitHub repository pages; the crawl kept all 7 as web pages. Discovery is unchanged by this plan, so these kinds arrive
only as often as the topics' searches turn them up. The plan makes the crawl able to take them, and safe while doing it. Making
the searches look for them is later work (Deferred work).

This plan covers half of the candidate. Loading these kinds from the owner's disk, and office files, are not in it, so the
candidate is not finished by it.

## Scope

- **Text and Markdown over HTTP:**
  - The crawl's fetch takes the content types `text/plain`, `text/markdown` and `text/x-markdown`.
  - A sniff check decides what a response is, never the server's type alone.
  - The file is stored as `text.txt` or `text.md`, in a book of the kind `text`.
- **A scan for text and Markdown.** Plain text and Markdown are scanned. The whole of a Markdown file, code included, is searched
  for the HTML kinds by fixed patterns that keep no parser state: a script, a frame or embedded object, a meta refresh, an event
  handler and a `javascript:` address. So a Markdown file that embeds one is flagged as an HTML page would be. Code is not skipped
  and the HTML parser is not used: the reviews of Increment A showed that a rule short of a full CommonMark parser can be led to
  read live HTML as code, and that plain Markdown text can leave the parser inside a comment that never ends. Without a scan,
  every new book would be held as `scan_unavailable`, since a skipped scan holds the book (fail closed).
- **A converter for text and Markdown** (`kb-text`): plain text to paragraphs, Markdown to headings, paragraphs, lists and code
  blocks. Raw HTML is reduced to its text, with the contents of `script` and `style` dropped, and never rendered. The parser is the
  engine's own, in the standard library only, so nothing is installed. It runs in the converter's sandbox like the others.
- **A GitHub repository at a commit:**
  - A candidate whose address is exactly a GitHub repository's root (`https://github.com/<owner>/<repo>`) is captured as that
    repository's archive. An address with anything after the root, such as `/tree/<ref>`, is fetched as a web page, as now.
  - The crawl asks for `https://github.com/<owner>/<repo>/archive/HEAD.tar.gz` through its guarded client, with the archive's
    types allowed for that one request only.
  - GitHub answers with a redirect to `https://codeload.github.com/<owner>/<repo>/tar.gz/<commit>`. That final address must have
    exactly this host and shape, a 40-character commit, and the owner and repository asked for (compared without case). Anything
    else is refused, a renamed repository included. That commit is the pin.
  - The book records the repository address and the commit, and is filed as `repo.tar.gz`, in a book of the kind `repository`.
- **A scan of the archive** in the scanner's sandbox. The scan reads the archive as a stream and never unpacks it to disk. It
  **always** holds the book, whatever the plan's `hold_kinds` say, for:
  - an absolute path, or a `..` path;
  - a member outside the one top folder of a GitHub archive;
  - a device, a FIFO or another special member;
  - more members, more unpacked bytes, a higher decompression ratio, or larger headers than its caps;
  - a gzip stream that is cut short, has bytes after its end, or holds more than one member. Python's readers join several gzip
    members without saying so, so the scan reads the gzip layer with its own `zlib` reader, which sees the end of each member.

  A pax global header, which every GitHub archive has, is not a member: Python 3.15.0's `tarfile` takes it in itself (checked on
  2026-12-07 with an archive made in the test's way).

  Links are skipped and counted, never followed or written, since many real repositories hold them; `book.md`'s `[proposed]`
  archive rule, which says "no links", is amended to allow this (Increment D). Archives inside the archive are not read. The documentation files then go through the text and HTML scans.
- **A converter for a repository's documentation** (`kb-repo-docs`), in the converter's sandbox:
  - It reads the archive with the same refusals as the scan, so a plan that drops a hold still never feeds it a hostile archive.
  - It takes the README directly in the top folder, and the text files under `docs/` or `doc/` there (`.md`, `.markdown`,
    `.txt`, `.rst`), to a cap.
  - Each file becomes blocks under a heading that names its path, made with `kb-text`'s rules.
  - Code is never converted.
- **The tools' approvals:**
  - The approval formats gain `text` and `repository`.
  - The owner can print an entry for `kb-text` and `kb-repo-docs`, as they can for the other tools.
  - The scanner's version is raised in each increment that changes it.
- **New plan keys:**
  - `text_max_kb`, the largest text file taken;
  - `repo_max_mb`, the largest archive taken, at most 200 since the client holds the whole body in memory. Repositories are off
    while it is 0, the default.

  The crawl approval summary lists both.
- **Docs:**
  - `population.md`: what the crawl fetches, the scan rules and the plan keys;
  - `book.md`: the profiles of the two kinds, the `[agreed]` pointer line as the owner amended it, the repository as a
    collection with a primary, and the open question on a repository's snapshot, answered for GitHub;
  - `engine/README.md`.

## Non-goals

- Loading text, Markdown or repositories from the owner's disk.
- Office files (DOCX, PPTX), EPUB and notebooks.
- Repository hosts other than GitHub, such as GitLab, Codeberg and Gitea.
- A repository at a branch, tag or commit named in its address. The plan takes the default branch's commit.
- Running `git`, or any program a repository holds. Nothing is cloned, built, installed or run.
- Cards or themes made from code, and cards for parts of a repository. The book keeps one card, as `book.md` says.
- New discovery: searches that look for repositories or Markdown files.
- Taking again the books already filed as web pages from a repository or Markdown address.
- New versions of a repository: a repository book is pinned at the commit it was taken at.

## Assumptions and constraints

- **All network traffic goes through the crawl's guarded client** (`webclient`, through `crawlfetch`). That client applies:
  - the address hooks and the Public Suffix List;
  - ports 80 and 443 only;
  - the redirect cap;
  - the size and time bounds;
  - the per-site units of the day.

  No other program makes a request. That is why a repository comes as an archive over HTTPS and is never cloned with `git`, which
  would resolve and connect outside those guards and bring submodules, LFS and its own protocols.
- **What GitHub does (evidence).** On 2026-12-07, at commit `2b798c3`, two header-only requests were made with curl 8.7.1 from the
  owner's machine:
  - `https://github.com/<owner>/<repo>/archive/HEAD.tar.gz` answered 302, with a `Location` on `codeload.github.com` naming the
    commit;
  - that address answered 200 with `application/x-gzip` and no content length.

  If GitHub changes this behaviour, the capture refuses the candidate with a fixed reason; it never guesses a commit.
- **The redirect stays on one site.** `github.com` and `codeload.github.com` are the same site, the registrable domain
  `github.com` (`webaddr.site_of` with the Public Suffix List). So a repository takes one unit of `github.com`'s day, as a page
  there does; the crawl charges a redirect only when it reaches another site.
- **The client refuses gzip today.** `webclient._sniff` refuses any body that starts like gzip, unless its type is a PDF. The
  plan allows gzip only for the archive types (`application/x-gzip`, `application/gzip`, `application/octet-stream`), and only on
  the repository's own request. The shared policy of the crawl keeps the page and PDF types, so no other candidate can be answered
  with an archive.
- **What a repository's documentation is** (my call, for the owner to overturn at review):
  - the README directly in the archive's top folder;
  - the text files under `docs/` or `doc/` there;
  - at most 200 files and 2 MB of text.

  The scan and the converter use one rule for this. `scan_tool` cannot import the engine, so a test holds the two copies equal, as
  `scan.MAX_COUNT` is held.
- **The caps** (my calls):
  - `text_max_kb` defaults to 2,048;
  - `repo_max_mb` defaults to 0, so repositories are off until the owner sets it in the crawl plan, and is at most 200;
  - an archive may have at most 20,000 members, 500 MB of bytes actually unpacked (counted as they are read, not as declared),
    64 KB in any header, and a decompression ratio of at most 100 to 1 over the whole stream, checked as it is read. `book.md`
    asks for a size, a nesting depth and a ratio limit; the depth is one, since an archive inside the archive is never read;
  - the archive tools run under the same memory limit as the PDF tools.
- **One book per repository** (my call). Part-level cards stay the open question `book.md` names.
- **A repository is captured as its archive.** The owner decided this on 2026-12-07, choosing it over a pointer with a snapshot of
  the documentation. The `[agreed]` line of `book.md` that keeps pointer-only books for "repositories, datasets and large media" is
  amended to except a repository the crawl takes under its cap. The `[proposed]` line that a repository has many parts and no
  primary is amended: the archive is its primary.
- **The server's content type is not trusted.** A response is kept as text only when:
  - its body decodes as UTF-8, or as the declared charset where that is one of a short list;
  - it holds no NUL byte;
  - its control characters are few.

  Anything else is rejected as `not text`. A `.md` address served as `text/plain` is taken as Markdown.
- **Refusals are classified.** `crawlfetch.classify` maps each new fixed reason, so none falls through to a retried failure
  counted by the breaker:
  - `not text`;
  - the archive's type refused;
  - no commit in the final address;
  - an archive over the cap.

  Each is rejected, with no retry.
- **Which holds are kept by the plan.**
  - The archive's structural kinds are held always, like `scan_unavailable`, since an owner's plan that lists its own `hold_kinds`
    would not name the new kinds.
  - The text and Markdown findings follow the HTML kinds and the plan's `hold_kinds`.
  - A Markdown file is scanned whole, code included (the owner's decision of 2026-12-07, after the reviews of Increment A). So a
    tutorial that quotes a meta refresh, even in a code block, is held for it. The converter may find code as it likes, since
    everything in the file was scanned. It reads a file's bytes as the scanner does (UTF-8, else Latin-1), and a test holds the
    two equal, so the converter never sees characters the scanner did not.
- **The scanner's approval.** Any change to `scan_tool.py` raises `approvals.SCAN_VERSION`, with a line in the history that
  `ToolVersionTest` checks. The scan looks up exactly that version.
  - Until the owner approves the new scanner, every crawl book's scan is `failed`, and the book is held as `scan_unavailable`,
    terminally. This applies to pages and PDFs as well as the new kinds.
  - So the crawl stays stopped (the stop file) from the moment the work reaches `main` until the owner has approved the scanner,
    the two converters and the crawl, in that order.
- **The crawl approval.** Each commit under `engine/kb` on `main` voids it. The work is therefore built in a worktree, on a branch
  cut from `main` after this plan is committed there, one commit per increment, the plan's Result and Review record included.
  `main` is moved to that branch once, after the last increment, on the owner's word, **by a fast-forward only**. If `main` has
  moved meanwhile, the move stops and is reported; nothing is merged or reset.
- **The memory limit of a tool.** The archive tools run with a memory limit, as the PDF tools do. Where the memory of a tool
  cannot be read, PDFs are off for the run (`crawlfetch.pdf_limit`), and so are repositories: an archive that could not be scanned
  under a limit would only be held as `scan_failed`.
- The decision `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` and `knowledge-base.md`'s rule that nothing the
  library holds is run apply as they stand.

## Completion criteria

1. **Text and Markdown are taken.** A candidate whose response is plain text or Markdown, and passes the sniff check, is filed as
   `text.txt` or `text.md`. A response that fails the check is rejected `not text`. A file over `text_max_kb` is rejected over the
   size limit. Neither rejection is retried. (Tests.)
2. **Markdown's HTML is flagged wherever it is in the file.**
   - An embedded script, frame, meta refresh, event handler or `javascript:` address is flagged with the HTML kind, inside code
     too, and also when it is written with character references or split by white space where a browser would still read it.
   - The tests assert, for each kind, whether the default plan holds the book.
   - The inputs that the reviews of Increment A found to hide HTML from a scan that skipped code are flagged.
   (Tests.)
3. **Text and Markdown are converted.** `kb-text` makes headings, paragraphs, lists and code blocks in the sandbox, drops the
   contents of `script` and `style`, and runs only when approved for the format `text`. A test holds its way of reading a file's
   bytes equal to the scanner's. (Tests.)
4. **A GitHub repository is taken at a commit.**
   - With `repo_max_mb` above 0, a candidate that is exactly a GitHub repository's root is filed as `repo.tar.gz`, with the
     repository address (lower-cased) and the 40-character commit.
   - It is refused, with no retry, when:
     - the final address is not `codeload.github.com/<owner>/<repo>/tar.gz/<commit>` with the owner and repository asked for;
     - the archive is over the cap;
     - the type is not an archive type.
   - The redirect takes no unit of another site.
   - With `repo_max_mb` at 0, with anything after the root, or in a run where the memory of a tool cannot be read, the address is
     fetched as a web page, as now.
   - No other candidate's response may be an archive.
   (Tests, with a fake server.)
5. **A hostile archive is held always, and never unpacked to disk.**
   - The scan holds a repository for each of: an absolute or `..` path, a member outside the top folder, a device member, too
     many members, too many unpacked bytes, a decompression ratio over its cap, a header over its cap, and a gzip stream that is
     cut, trailed or of two members. `kb-repo-docs` refuses the same archives.
   - An archive shaped like a real GitHub archive, with a pax global header, passes.
   - It holds the repository even when the plan's `hold_kinds` leave the kind out.
   - A link member is counted, never followed.
   (Tests.)
6. **Only a repository's documentation becomes text.**
   - `kb-repo-docs` makes blocks from the README in the top folder and the documentation files only, each under its path, within
     the caps.
   - Code files and other paths give no text.
   - It refuses a hostile archive itself.
   - A test holds its documentation rule equal to the scan's.
   (Tests.)
7. **Each kind goes through a whole run.** A fixture text page, a fixture Markdown page and a fixture repository, the last shaped
   like a real GitHub archive (one top folder, a pax global header, a link), each go through fetch, scan, convert, index, judge,
   card, proposal and move in one run, with fakes. (A chain test for each.)
8. **The tools can be approved.**
   - The approval formats take `text` and `repository`.
   - The owner can print the entries of `kb-text` and `kb-repo-docs`.
   - The scanner's version is raised with its history line.
   (Tests.)
9. **The crawl approval lists the new keys.** `crawl-approve` shows `text_max_kb` and `repo_max_mb`, and that repositories are off
   when the latter is 0. (Tests.)
10. **The docs say what is built:** `population.md`, `book.md` (the profiles, the amended lines and the snapshot question) and
    `engine/README.md`.

## Increments

### Increment A — Fetch, file and scan plain text and Markdown

**Outcome:** criteria 1, 2, 9 for `text_max_kb`, and the scanner's part of 8.
**Dependencies:** none.
**Affected areas:**
- Code:
  - `engine/kb/capture_url.py` (the text types, the sniff check, `text.txt` and `text.md`, the book kind `text`);
  - `engine/kb/webclient.py` (`_sniff` for the text types);
  - `engine/kb/crawlfetch.py` (the policy's types, `text_max_kb`, `classify`);
  - `engine/kb/crawlplan.py` and `engine/kb/crawlapprove.py` (`text_max_kb`);
  - `engine/kb/scan.py` and `engine/kb/scan_tool.py` (the text format; the HTML kinds found by pattern in the whole of a Markdown file);
  - `engine/kb/approvals.py` (the format `text`, the scanner's version).
- Tests: `test_capture_url`, `test_webclient`, `test_crawlfetch`, `test_crawlplan`, `test_crawlapprove`, `test_scan`, and
  `test_convert` (the scanner's version history).
- Docs: `population.md`.
**Steps:**
1. Test first, and see each fail: criteria 1, 2 and 9 for `text_max_kb`, and the scanner's version.
2. The sniff check, `text.txt` and `text.md`, and the types and the cap in the crawl's policy; `classify` for the new reasons.
3. The scan of text and Markdown, with the HTML kinds found by pattern in the whole of a Markdown file.
4. The format `text` in the approvals, and the scanner's version with its history line.
5. The plan key and its summary line; the docs.
**Verification:** test_capture_url, test_webclient, test_crawlfetch, test_crawlplan, test_crawlapprove, test_scan, test_convert.
The `reviewer` agent reads the change. The `security-reviewer` agent reviews the sniff check and the scan of Markdown's HTML.
**Evidence:** one commit on the worktree's branch, with the trailer
`Plan: 2026-12-07-take-text-markdown-and-git-repositories-from-the-web#A`.

### Increment B — Convert text and Markdown, and take them through a run

**Outcome:** criterion 3, `kb-text`'s part of 8, and the text and Markdown parts of 7 and 10.
**Dependencies:** Increment A.
**Affected areas:**
- Code:
  - a new sandboxed script `engine/kb/extract_text.py`, run under `-I -S` as `extract_std.py` is;
  - a new `engine/kb/convert_text.py` (its entry, `kb-text`);
  - `engine/kb/convert.py` (`INPUTS` and `TOOLS`);
  - `engine/kb/__main__.py` (`DESCRIBABLE`);
  - `engine/kb/cardmake.py` (the source word for the kind `text`).
- Tests: `test_convert`, `test_convert_run`, `test_crawlsteps`, `test_crawlchain` (a text page and a Markdown page).
- Docs: `population.md`, `book.md` (the text profile), `engine/README.md`.
**Steps:**
1. Test first, and see each fail: criterion 3, the entry of `kb-text`, and a chain test for each kind.
2. `extract_text.py`: plain text to paragraphs; Markdown to blocks, with raw HTML reduced to its text and `script` and `style`
   dropped.
3. Its entry, `INPUTS`, `TOOLS` and `DESCRIBABLE`; the source word.
4. The docs.
**Verification:** test_convert, test_convert_run, test_crawlsteps, test_crawlchain. test_crawlchain is named because it is the
test of the assembled run: it shows that a page and a PDF still go the way they did beside the new kinds. The `reviewer` agent
reads the change. The `security-reviewer` agent reviews `extract_text.py` in the sandbox.
**Evidence:** one commit on the worktree's branch, with the trailer
`Plan: 2026-12-07-take-text-markdown-and-git-repositories-from-the-web#B`.

### Increment C — Fetch and file a GitHub repository at a commit

**Outcome:** criterion 4, and 9 for `repo_max_mb`.
**Dependencies:** Increment B.
**Affected areas:**
- Code:
  - a new `engine/kb/capture_repo.py` (the address check, the archive request with its own types, the pin from the final address,
    the identity keys, filing `repo.tar.gz` with the kind `repository`);
  - `engine/kb/webclient.py` (`_sniff` for the archive types);
  - `engine/kb/crawlfetch.py` (routing a repository root when `repo_max_mb` is above 0; `classify`);
  - `engine/kb/crawlplan.py` and `engine/kb/crawlapprove.py` (`repo_max_mb`, at most 200);
  - `engine/kb/crawlfetch.py` (repositories off for a run where the memory of a tool cannot be read, as PDFs are).
- Tests: a new `test_capture_repo`, `test_webclient`, `test_crawlfetch`, `test_crawlplan`, `test_crawlapprove`.
- Docs: `population.md`; `book.md` (the repository profile, the `[agreed]` pointer line as the owner amended it, and the
  `[proposed]` line on a repository's primary), so that the commit that first files a repository's archive agrees with the spec.
**Steps:**
1. Test first, and see each fail: criterion 4, and 9 for `repo_max_mb`.
2. The address check: GitHub only, the owner and repository names in GitHub's character set, nothing after the root.
3. A duplicate check on the repository address (lower-cased) before any download.
4. The archive request through the crawl's policy with the archive types for that request only; the final address checked for
   host, shape and commit.
5. Filing, and `classify` for the new reasons.
6. The plan key, its summary line and the docs.
**Verification:** test_capture_repo, test_webclient, test_crawlfetch, test_crawlplan, test_crawlapprove. The `reviewer` agent
reads the change. The `security-reviewer` agent reviews the address check, the types allowed, the redirect and the pin.
**Evidence:** one commit on the worktree's branch, with the trailer
`Plan: 2026-12-07-take-text-markdown-and-git-repositories-from-the-web#C`.

### Increment D — Scan a repository's archive

**Outcome:** criterion 5, and the scanner's part of 8 for the format `repository`.
**Dependencies:** Increment C.
**Affected areas:**
- Code:
  - `engine/kb/scan_tool.py` and `engine/kb/scan.py` (the archive format, streamed, with its caps; the memory limit as for PDFs;
    the documentation files through the text scan);
  - `engine/kb/crawlsteps.py` (the kinds that always hold);
  - `engine/kb/approvals.py` (the format `repository`, the scanner's version).
- Tests: `test_scan`, `test_crawlsteps`, `test_convert` (the scanner's version history).
- Docs: `population.md`; `book.md`, the `[proposed]` archive rule (no links): amended so that a reader that unpacks nothing may
  skip a link member, never following it or writing it, and that an archive inside the archive is not read (a nesting depth of
  one).
**Steps:**
1. Test first, and see each fail: criterion 5, with hostile archives made in the tests, and a fixture shaped like a real GitHub
   archive that passes.
2. The streamed read with its caps, and each structural check as a kind.
3. The kinds that always hold, beside `scan_unavailable`.
4. The format `repository`, the scanner's version and its history line; the docs.
**Verification:** test_scan, test_crawlsteps, test_convert. The `reviewer` agent reads the change. The `security-reviewer`
agent reviews the archive scan against hostile archives.
**Evidence:** one commit on the worktree's branch, with the trailer
`Plan: 2026-12-07-take-text-markdown-and-git-repositories-from-the-web#D`.

### Increment E — Convert a repository's documentation, and take it through a run

**Outcome:** criterion 6, `kb-repo-docs`'s part of 8, the repository part of 7, and 10.
**Dependencies:** Increment D.
**Affected areas:**
- Code:
  - a new sandboxed script `engine/kb/extract_repo.py`, run under `-I -S`;
  - a new `engine/kb/convert_repo.py` (its entry, `kb-repo-docs`);
  - `engine/kb/convert.py` (`INPUTS` and `TOOLS`, and the memory limit passed for the repository format as for PDFs);
  - `engine/kb/__main__.py` (`DESCRIBABLE`);
  - `engine/kb/cardmake.py` (the source word for the kind `repository`).
- Tests: `test_convert`, `test_convert_run`, `test_crawlsteps`, `test_crawlchain` (a repository).
- Docs: `population.md`, `book.md` (the open question on a repository's snapshot, answered for GitHub), `engine/README.md`.
**Steps:**
1. Test first, and see each fail: criterion 6 and the chain test of a repository.
2. `extract_repo.py`: the same refusals as the scan; the documentation rule; blocks under each path with `kb-text`'s rules.
3. Its entry, `INPUTS`, `TOOLS` and `DESCRIBABLE`; the source word; the test holding its documentation rule equal to the scan's.
4. The docs.
**Verification:** test_convert, test_convert_run, test_crawlsteps, test_crawlchain. The `reviewer` agent reads the change. The
`security-reviewer` agent reviews `extract_repo.py` in the sandbox.
**Evidence:** one commit on the worktree's branch, with the trailer
`Plan: 2026-12-07-take-text-markdown-and-git-repositories-from-the-web#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs:
- C changes `webclient`, `crawlfetch`, `crawlplan` and `crawlapprove`, and reruns their tests as named.
- D changes the scanner and reruns `test_scan` and `test_convert`.
- E changes `convert.py` and reruns `test_convert`.

**Bringing the work to `main`:**
1. On the owner's word, the crawl is stopped with the stop file.
2. `main` is fast-forwarded to the worktree's branch. If it cannot be, the move stops and is reported.
3. Nothing is rerun: a fast-forward leaves on `main` exactly the tree whose tests ran in Increment E.

The soak test is not run. The change adds kinds of input to steps it already covers, and the chain tests take each kind through a
run.

After the owner's approvals, the next days' log and `crawl-status` show whether any book of the new kinds came in. That is an
observation, not a test.

## Risks and sensitive actions

- **Untrusted parsing.** Four new readers read what a server chose:
  - the text and Markdown scan;
  - `extract_text.py`;
  - the archive scan;
  - `extract_repo.py`.

  All run in the sandbox with no network, as the PDF and HTML tools do, and each is reviewed by the `security-reviewer` agent.
- **The network boundary.** Increment C lets one request take an archive. The archive types are allowed for that request only,
  and its final address is checked. No request leaves the guarded client.
- **Decompression and archive bombs.** The archive readers stream, count the bytes actually unpacked, cap members and headers, run
  under a memory limit, and hold or refuse on any excess. Nothing is unpacked to disk.
- **A gap in which every book would be held.** A new scanner version holds every crawl book until it is approved. The crawl stays
  stopped until the owner has approved the scanner.
- **Storage.** A repository archive can be up to `repo_max_mb`, which is 0, off, until the owner sets it.
- **Owner actions after the work is on `main`, in this order, each in the owner's terminal:**
  1. approve the scanner's new version;
  2. approve `kb-text` and `kb-repo-docs`;
  3. set `repo_max_mb` in the crawl plan, if repositories are wanted;
  4. approve the crawl;
  5. remove the stop file.
- **Externally visible:** once repositories are on, the crawl sends requests to `github.com` and `codeload.github.com`, within
  `github.com`'s daily units.
- **A change to an `[agreed]` spec line**, made on the owner's word of 2026-12-07 (Assumptions).

## Review record

**Round 1: the `reviewer` agent.** Six blocking findings and nine not blocking. All were applied:
1. **Tool approvals.** The approval formats, the scanner's entry, `DESCRIBABLE` and the sandboxed scripts were missing from the
   affected areas. They are now named.
2. **The client refuses gzip.** `webclient._sniff` is changed, and the archive types are allowed for the repository's request
   only.
3. **The redirect stays on one site.** `codeload.github.com` is the same site as `github.com`, so no other site's unit is taken.
   The criterion now says so, and the test is in `test_crawlfetch`.
4. **A new scanner version holds every book.** The crawl stays stopped until the owner approves the scanner, and the order of the
   owner's actions is given. `test_convert` (the version history) is in each increment that changes the scanner.
5. **The archive holds depended on the plan's `hold_kinds` (security).** The structural kinds now always hold, and the converter
   refuses a hostile archive itself.
6. **The `[agreed]` pointer line.** The owner chose on 2026-12-07 to capture a repository as its archive. The amendment is
   recorded, with the `[proposed]` line on a repository's primary.

The others, also applied:
- `classify` maps each new reason, with no retry.
- `/tree/<ref>` is not taken as a repository.
- The final address is checked for host and shape, and the repository address is lower-cased for the duplicate check.
- The archive rules are set against a real GitHub archive: links are skipped, nested archives are not read, and one
  documentation rule is shared by the scan and the converter, with a test holding them equal.
- Resource limits: a streamed read, unpacked bytes counted as read, a header cap, the memory limit, `repo_max_mb` at most 200, and
  the gzip faults named.
- HTML in Markdown code is not scanned, the tests assert flagged and held separately, `script` and `style` are dropped, and the
  parser is the engine's own.
- The two large increments are split into five.
- The curl provenance gains the tool version and the commit.
- The source word of the new kinds is set.

**Round 2: the `reviewer` agent.** All fifteen findings of round 1 resolved, and no blocking finding. Five new ones, not blocking,
all applied:
- **N1:** `main` moves by a fast-forward only, and stops if it cannot. The branch is cut after this plan is committed. Nothing is
  rerun after the move, since the tree is the one already tested.
- **N2:** the memory limit is passed for the repository format in the converter too, and repositories are off for a run where the
  memory of a tool cannot be read, as PDFs are.
- **N3:** the final address must name the owner and repository asked for; a renamed repository is refused.
- **N4:** a test holds the scanner's and the converter's rules for finding Markdown code equal.
- **N5:** the gzip layer is read with the scan's own `zlib` reader, to see a second member. A pax global header is not a member;
  this was checked with Python 3.15.0.

**Codex, through the review engine (3 rounds of 3).**
- **Round 1 (gpt-5.6-terra), two major findings, both applied:**
  - R1-F1: `book.md` asks an archive reader for a decompression-ratio limit. A ratio of at most 100 to 1 over the stream is now a
    cap of the scan and the converter.
  - R1-F2: Increment C would file an archive while `book.md` still said a repository is pointer-only. The repository profile and
    both amended lines move into Increment C.
- **Round 2 (gpt-5.6-terra), one major finding, applied:** R2-F1: `book.md`'s `[proposed]` archive rule says "no links", and the
  plan skips links. Increment D amends that rule.
- **Round 3 (gpt-6.1-sol):** no meaningful findings; the review converged.

### Increment A

Reviewers: the `reviewer` agent and the `security-reviewer` agent (both on the session's model). 3 review rounds of 3; the last
round found nothing blocking. The `security-reviewer` could run nothing in either of its rounds (its writes to the scratch
directory and its probes were refused by its hooks), so its findings were read only; each one acted on was reproduced by a
failing test first.

- **Round 1, `reviewer`:** blocking F1: the Markdown scan skipped code by its own rule, and four inputs (a backtick in an
  attribute, an escaped backtick, a span across a heading, a fence in a list item) hid live HTML. **Round 1, `security-reviewer`:**
  the same class (M1 to M4), and M5: plain Markdown text could leave the HTML parser inside a comment that never ends.
  - Applied by the owner's decision of 2026-12-07 (scan the whole file): the plan was amended and newly approved (3b82b31); the
    scan finds the HTML kinds by stateless patterns over the whole file, code included. Every input of both reviews was seen to
    hide HTML from the old scan in a test, and is flagged now.
  - Applied: a test that a text body the client refuses ends `rejected: not text` (F3); the capture's reason asserted exactly
    (F4); the fetch module's docstring (F7).
  - Deferred to the owner's todo list: a retried capture keeps the book kind `web page` (F5, needs a store change; PDFs have it
    too); a text over `text_max_kb` is downloaded before it is refused, as a page is (F8).
  - Rejected: F6 (the UTF-16 byte-order-mark refusal also reaches lists downloaded as `text/plain`): the safe direction, and no
    list is UTF-16. F2 (indented code is scanned) is moot after the amendment. Low items L1 (a declared Latin-1 lets almost any
    body without NUL pass as text: it is still only stored as a text and scanned), L2 (the scan result's kind is not checked
    against the file's format: the tool picks its input by exact name) and L4 (BOM and lone CR depend on the renderer: moot
    after the amendment) are left as they are.
- **Round 2, `reviewer`:** no blocking finding. Applied: F1, the `meta_refresh` pattern backtracked in square time on white
  space after `=` (3.1 s for 30,000 spaces, in a test), now one run; F2, a Markdown backslash in a scheme
  (`javascript\:`) hid a link, now allowed in the gap; F3, the hold test covers `event_handlers`; F4, the docs and the summary
  say the patterns match bare text. **Round 2, `security-reviewer`:** no Critical, High or Medium finding. Applied: Low 2, a
  decimal character reference of thousands of digits crashed the scan (Python's limit on digits), now capped as a browser reads
  it; Low 5, a declared charset off the list (ISO-2022-JP) was accepted when the bytes were UTF-8, now refused. Not applied:
  Low 3, no memory limit on a text scan: measured at 544 MB peak for 16 MiB of `&a` (about 70 MB at the default 2 MiB); a limit
  would fail every text scan where a tool's memory cannot be read. Low 1 and Low 4 were round 2's F1 and F2.
- **Round 3, `reviewer`, on the fixes of round 2 only:** no blocking finding; the patterns and the reference caps were found
  linear and not to hide a finding. Applied: F1, the spec and the summary state the charset rule. Not applied: F2, a charset in
  single quotes is refused (not valid HTTP quoting; fails safe).

Left for the owner: the `security-reviewer`'s tools are refused in its scratch directory, so it cannot probe; worth mending
before Increment D, whose archive scan most needs probing.

### Increment B

Reviewers: the `reviewer` agent (rounds 1 to 3) and the `security-reviewer` agent (round 1), all on the session's model. 3 review
rounds of 3; the last found nothing blocking. The `security-reviewer` again could run nothing (its scratch writes and probes were
refused), so its review was read only; each finding acted on was reproduced first, by a scratch run or a failing test.

- **Round 1, `reviewer`:** no blocking finding. **Round 1, `security-reviewer`:** one High, the rest Low.
  - Applied, High (and the reviewer's F1): a numeric character reference could make the extractor's private marks after its
    guard, so a file could crash it, have one code span put back thousands of times (tens of GB, with no memory limit on the text
    tool), or bring back `<script>` from a private-plane reference the scan read as something else. Seen in a test: an
    IndexError, three copies of a span, and `<script>` in the output.
  - Applied, the reviewer's F2 and the security reviewer's Medium: the emphasis pattern and the table separator pattern backtracked
    in square time (3 s for 20,000 underscores between letters, 191 s for a 16 MiB table line of spaces in the test). The
    emphasis pattern now takes each run once and whole, and the separator is read by hand.
  - Applied: a decimal reference of more than 4,300 digits crashed the extractor; the extractor and the scan picked their input
    in opposite orders (now the scan's, and a folder holding both is refused); a text is converted under the memory limit of a
    PDF, `tool_rss_mb` or 2,048 MB, which also bounds the index of backtick runs (Low); `book.md` marked the title rule, quotes
    and table rows `[agreed]` though the owner did not say them (now `[proposed]`); the README paragraph split the `pdftotext`
    text; small docstrings and a test name.
  - Not applied: Markdown removal can still join pieces into text that looks like a tag (`&lt;scr<b></b>ipt>` gives
    `<script>`). The output is plain text that nothing renders as HTML, as the HTML extractors already give `&lt;script&gt;` as
    `<script>`; the docstring that said otherwise is corrected. Not applied: a run of the scan's patterns over the output
    (the same reason). Informational, left as they are: JSON escapes of control bytes could pass the output limit (unreachable,
    the capture refuses more than one control byte in a hundred); text in a hiding style in Markdown is not flagged.
  - The reviewer's F6 note that `TextChain` runs no PDF: the PDF chain tests cover it, unchanged.
- **Round 2, `reviewer`, on the fixes:** no blocking finding. Applied: F1 and F2, the reference handlers written for round 1
  changed ordinary text (`I&#39d like` lost its block, `&lang=fr` became `⟨=fr`, `R&D;` lost its `;`; seen in a failing test).
  The parser decodes references itself again, as the scanner does, and only a numeric reference to a reserved character, or of
  more than 8 significant digits, is rewritten to U+FFFD before parsing (leading zeros of a decimal dropped).
- **Round 3, `reviewer`, on that rewrite only:** no blocking finding; no reference can decode to a mark, the rewrite makes no
  new reference, `html.unescape` cannot raise, and the pattern is linear. Applied after the last round, with the verification run
  again: F3, the guard stopped at U+FFFFF where the marks stop at U+FFFFD (U+FFFFE and U+FFFFF decode to nothing, as in the
  scanner); F1 and F2, the module docstring said more than the code (a reference in code or in an element the parser keeps raw
  stays as written; a raw HTML block keeps a private-use character as text).

Left for the owner: the `security-reviewer` still cannot probe in its scratch directory (on the todo list).

### Increment C

Reviewers: the `reviewer` agent (rounds 1 and 2) and the `security-reviewer` agent (round 1), on the session's model. 2 review
rounds of 3; the second found nothing blocking. The `security-reviewer` again could run nothing (its scratch writes and probes
were refused), so its review was read only; each finding acted on was reproduced first by a failing test. Before writing, the
design was checked with the advisor, whose points (check the shapes at every hop before the crawl's hook can charge a site,
fixed reasons matched exactly in `classify`, never open the archive, look the key up in lower case) were built in.

- **Round 1, `reviewer`:** no blocking finding. **Round 1, `security-reviewer`:** no Critical, High or Medium finding; it found
  the address, redirect and pin checks sound on reading (the check and the request use one canonical address per hop; a hop off
  the shapes is refused before any lookup, connection, pacer turn or charge).
  - Applied, Low 1: the URLhaus list (exact addresses) never saw the repository's root, so a listed root's archive would be
    taken; the crawl's check is now asked about the root before the first hop. Seen in a failing test.
  - Applied, Low 2: a repository duplicate, found with no request, was given to the breaker as a success; no longer.
  - Applied, Low 4 and the reviewer's F4: a response with no Content-Type got the reason `not a web page`; now
    `not a repository archive`.
  - Applied, the reviewer's F1 and F2: `book.md`'s repository bullets split the text profile from its continuation, and were
    marked `[agreed]` beyond the owner's decision; moved, and only the capture as an archive is `[agreed]`.
  - Applied in part, the reviewer's F3 and Low 3: a page filed under another mix of capitals is not found, so a repository book
    is made beside it. The spec's claim is narrowed to what the code finds; the case is deferred to the owner's todo list (the
    identity index matches exact text).
  - Applied, F6: `crawlfetch`'s docstring said `webclient.py` was not changed.
  - Checked, the gap the security reviewer could not: no other policy names `application/octet-stream` (a search of
    `engine/kb`), so the archive branch of the sniff loosens no other request.
  - Deferred to the owner's todo list: `RESERVED` misses some of GitHub's own first path parts (`advisories`, `copilot`), which
    become failed repository books after an HTTP 404; and comparing the pinned commit with the archive's pax comment, for
    Increment D.
- **Round 2, `reviewer`, on the fixes:** no blocking finding; asking the crawl's hook about the root changes no site's charge,
  no refusal's class and no stop or deferral. Applied: F1, the spec named the day's units among the checks asked about the root
  (the unit was taken when the row was reserved).

Left for the owner: the `security-reviewer` still cannot probe; Increment D's archive scan most needs it.
**Added after the commit:** once the owner had mended the workbench's gate, the `security-reviewer` probed Increment C on a copy
(round 1 of a tested review): no Critical, High or Medium finding; the Lows (names GitHub may not allow, `root` on raw input, a
duplicate across case and a trailing slash, peak memory of twice `repo_max_mb`) are on the owner's todo list.

### Increment D

Reviewers: the `reviewer` agent (rounds 1 and 2) and the `security-reviewer` agent (rounds 1 to 3), on the session's model. 3 review
rounds of 3. The `security-reviewer` could now probe (in the scratch directory the workbench's gate fixes), so its findings were
tested against Python 3.15.0's `tarfile` as a second reader; GNU tar and bsdtar were not run. Each finding applied was first
reproduced by a failing test. Before writing, the advisor's points (read to the end of the gzip stream, cap a header before it is
read, measure the ratio on a real shape, bound memory per read) were built in.

- **Round 1, `reviewer`:** no blocking finding.
  - Applied, F1 and F2 (the same as the security reviewer's H3 and H1): a prefix under a magic other than ustar's, and two
    extended headers that set one key for one member, are read differently by `tarfile`; both are now `archive_bad_tar`.
  - Applied, F8: `scan.py`'s docstring on the memory limit named PDFs only.
  - Recorded in the Result, F4 and F5: the scan has its own tar reader, not `tarfile` (Scope's line on the pax global header assumed
    it), and the ratio cap applies past a 10 MB floor.
  - Recorded for Increment E, F3: the converter must read the archive with the same reader, order, caps and choice of Markdown as
    the scan, never `tarfile`, and must not take a link or a member the scan skipped.
  - Not acted on, F7: comparing the pinned commit with the archive's pax comment is not one of D's steps; it stays on the owner's
    todo list.
- **Round 1, `security-reviewer`:** three High and two Medium differentials, each tested against `tarfile`, all applied:
  - H1, stacked extended headers resolved the other way from `tarfile`: a second value for one key is `archive_bad_tar`, and so is
    any pax `size` (which GitHub never writes; a Low of the same review).
  - H2, an untyped member with a trailing slash and a size hid members from the scan: a name ending in a slash on anything but a
    directory is `archive_bad_tar`.
  - H3, a prefix under v7 or GNU magic: see F1 above.
  - M1, documentation with a name that is not UTF-8 was never scanned: names are decoded with `surrogateescape`, as `tarfile` does.
  - M2, a NUL before a number's digits (GNU tar skips it, read only): a number field is spaces, octal digits, then NULs or spaces.
  - Applied, a Low: `_read_result` now requires the output's kind to equal the file's format.
  - Not acted on, the other Lows: a lone zero block at the end (every reader sees the same members), and documentation past the
    caps left unscanned (safe while Increment E uses the same rule; recorded for E).
- **Round 2, `security-reviewer`, on the fixes:** every round-1 differential closed under test; one bypass of them. Applied, F1:
  the padding after an extended header was skipped unread, and `tarfile` reads it, so a path or size record hidden there counted
  for `tarfile` alone; the padding must now be zeros.
- **Round 2, `reviewer`:** one blocking finding. F1, an untyped member whose own name field ends in a slash, renamed by a long name:
  not a bypass in Python 3.15.0, whose `tarfile` reads it as a directory only where no long name precedes it (`dircheck=False`
  after one; read in its source, and tested by the security reviewer), but older versions do. Applied anyway, since git never
  writes an untyped member: such a field is `archive_bad_tar` whatever replaces it. Applied, F2: the comment that misstated
  `tarfile`'s rule. F3 (the padding check, its spec line and the hash) was already done when it read the files.
- **Round 3, `security-reviewer`, on the last two fixes:** no Critical, High or Medium finding. Both fixes held against every attempt to get around them, and archives `tarfile` writes in PAX, GNU (a type `0` header whose own name field ends in a slash, under a long name, included) and USTAR form still pass. A mutation fuzz of about 1.44 million archives (one to three bytes changed, checksums made right again) found no member that the default `tarfile` lists and the scan did not see. One Low, deferred at the round cap to the owner's todo list and to Increment E: the scan does not check the mode, uid, gid, mtime and device fields, which `tarfile` parses, so a header with junk there passes the scan; the default `tarfile` then stops listing (safe), but one opened with `ignore_zeros=True` reads on and can find a member hidden in another's data. Closed by checking those six fields with `_octal`, or by E never reading with `ignore_zeros` (E must use this reader in any case).

Left for the owner: Increment E must read the archive with this reader (a copy held equal by a test), never with `tarfile`.

### Increment E

Reviewers: the `reviewer` agent (round 1) and the `security-reviewer` agent (rounds 1 and 2), on the session's model. 2 review rounds
of 3. Before writing, the advisor checked the design (the runner rechecks every pinned file before each run; compile the loaded
files from source; one version for the three files; one block cap for the whole repository) and said to put the choice to the owner.

**The owner's decision of 2026-12-07, during this increment:** asked whether `kb-repo-docs` should carry copies of the archive reader
and of `kb-text`'s rules held equal by tests (as the Assumptions and D's record say) or load the pinned `scan_tool.py` and
`extract_text.py` themselves, the owner chose loading. That widened E beyond its affected areas: `scan_tool.py` (a hook that hands
each documentation file to its caller, and the six number fields deferred from D's round 3), `approvals.py` (`SCAN_VERSION` 0.0.12)
and `test_scan` in the verification.

- **Round 1, `reviewer`:** one blocking finding, F1: the plan's text still says copies held equal by tests, and E's affected areas
  and verification do not name `scan_tool.py`, `approvals.py` or `test_scan`; it asked for the plan to be amended and approved
  again, as Increment A's change was. Not applied by me: changing the plan beyond its record and result is the owner's act; put to
  the owner with the report.
  - Applied, F3 (a by-name test of `describe-tool kb-repo-docs`), F4 (the spec said a refused archive's book is rejected at once;
    a failed conversion is retried, and in the crawl the scan holds such a book first) and F5 (the version test's docstring).
  - Deferred to the owner's todo list, F2: documentation skipped by the caps does not set `truncated`, so the extractor-size rule
    does not mark such a book partial; the fix is a count from the scan, so a new scanner version.
- **Round 1, `security-reviewer`:** no Critical, High or Medium finding. Tested: about 330,000 mutated archives, none giving text
  that the scan did not hand over and none passing with a kind the crawl always holds; the loaded files are the only files opened,
  are compiled from source and are not in `sys.modules`; a pinned file replaced by a link fails; the number-field check passes
  archives that `tarfile` writes in PAX, GNU and USTAR form and git's. Applied, Low 1: 200 path headings of 64 KB pax paths made a
  `blocks.json` past the 60 MB cap (it failed closed); a heading now drops control characters and is cut to 1,000 characters.
  Deferred, Low 2 (the same as F2).
- **Round 2, `security-reviewer`, on the heading cap:** no material finding; headings now add at most about 0.8 MB, and the largest
  output built was 18.2 MB of 60 MB. Noted, not acted on: a cut, or dropped control characters, can make two files' headings read
  the same, which a repository author could already do with duplicate names; each file's text stays under its own heading.
- In both rounds the `security-reviewer` once started `git status` on the worktree, which its rules do not allow; it reads the tree
  and may refresh the index's stat cache, and its hashes showed every working file unchanged.

Left for the owner: whether the plan is amended for the owner's decision and approved again (the reviewer's F1).

## Deferred work

- Loading text, Markdown and repositories from the owner's disk: the rest of `library-growth#more-source-kinds`.
- Office files, EPUB and notebooks.
- Repository hosts other than GitHub.
- A repository at a named branch, tag or commit.
- Discovery that looks for repositories and Markdown files.
- Part-level cards for a repository, and cards or themes from code.
- Taking again the repository and Markdown pages already filed as web pages.
- New versions of a repository, by re-pinning.

## Result

### Increment A — done, committed as 180a787

**What was built:**
- The crawl takes `text/plain`, `text/markdown` and `text/x-markdown` up to `text_max_kb` (a new key in `[text]`, default 2,048,
  0 to 16,384, so never above the page cap of a request). A text is kept only with no NUL byte, at most one control byte in a
  hundred (counted on the raw bytes, one rule in the capture and in the scanner, held equal by a test), decoding as UTF-8, or as
  Latin-1 or Windows-1252 when declared; a declared charset off that list is refused. Anything else is `rejected: not text`, a
  larger file `rejected: over the size limit`, neither retried. The client refuses a text type whose body starts like a PDF,
  gzip, zip or a UTF-16 byte order mark. A text is filed as `text.md` (Markdown's type, or an address ending `.md` or
  `.markdown`) or `text.txt`, in a book of the kind `text`; with no text limit, a text response is refused, never a page.
- The scanner (`kb-scan` 0.0.10, approved for `pdf`, `html` and `text`; history line in `ToolVersionTest`) marks a text
  `malformed` for a NUL byte or too many control bytes, and in Markdown finds a script, a frame or embedded object, a meta
  refresh, an event handler and a `javascript:`, `vbscript:` or `data:text/html` address by stateless patterns over the whole
  file, code included, after decoding character references. The scan reads a file as UTF-8, else Latin-1: **Increment B's
  converter must read bytes the same way** (criterion 3, as amended).
- The crawl approval summary states the text limit and the scan; `population.md` says what is built.
- My call, within the plan: the upper bound of `text_max_kb` is 16,384, to stay under the page cap.

**Verification as run** (`engine/.venv/bin/python -m unittest`, Python 3.15.0, at 3b82b31 plus the uncommitted change):
- Each new test was seen failing first: 45 at the start, 13 for the whole-file scan, 3 for the round-2 fixes, 2 for the
  reference cap and the charset rule.
- The plan's verification, test_capture_url, test_webclient, test_crawlfetch, test_crawlplan, test_crawlapprove, test_scan and
  test_convert: "Ran 953 tests ... OK". After the last wording change, test_crawlapprove and test_crawlplan: 156 OK.
- Measured with a scratch script on 16 MiB inputs: the text scan takes at most 2.6 s and 544 MB (a run of `&a`); a hex
  reference of 16 MiB 0.1 s.
- Not run: the rest of the engine's tests (the plan names none wider); nothing on the owner's library or the network.

**Not done:** a retried capture keeps the kind `web page`, and an oversized text is downloaded before it is refused (both on
the owner's todo list). The tests ran with the worktree's `engine/.venv` linked to the main checkout's environment; the link
is untracked and not committed.

### Increment B — done, committed as cb83f82

**What was built:**
- `kb-text` (`kb/extract_text.py`, label 0.0.1, history line in `ToolVersionTest`; entry `convert_text.entry`), run in the sandbox
  under `-I -S`, approved for the format `text` only, and under the memory limit of a PDF. It reads `text.txt` or `text.md` with
  `O_NOFOLLOW`, decodes as the scanner does (UTF-8, else Latin-1; a test holds the two functions equal), and writes `blocks.json`.
  Plain text gives paragraphs at blank lines. Markdown gives headings (`#` and underlined), paragraphs, list items, quotes, table
  rows and code (fenced or indented, kept as written); links and images become their text, emphasis and escapes are taken off,
  raw HTML is reduced to its text with the contents of `script` and `style` (and `template`, `noscript`, `svg` and a few others)
  dropped. The title is the first level-1 heading, else the first heading, else the first line.
- `convert.INPUTS` takes `text.txt` and `text.md` as `text`, `TOOLS["text"]` is `kb-text`; `describe-tool` lists five tools; the
  card prompt calls a book of the kind `text` a text.
- Docs: `population.md`, `book.md` (the text profile), `engine/README.md`.
- My calls, within the plan: quotes and table rows as blocks; the title rule; the memory limit for a text (after the review).

**Verification as run** (`engine/.venv/bin/python -m unittest`, Python 3.15.0, at 180a787 plus the uncommitted change):
- The new tests were seen failing first: the converter, chain and convert-step tests (an ImportError before `convert_text`
  existed), 8 for round 1's fixes, 1 for round 2's.
- The plan's verification, test_convert, test_convert_run, test_crawlsteps and test_crawlchain, after the last change: "Ran 451
  tests ... FAILED (failures=1)". The one failure is `test_crawlchain.TheOtherMachinesReaders.test_the_files_a_whole_run_leaves_are_in_the_forms_the_readers_expect`
  (it finds the counters of the daily topic-decay measure); it fails the same way on `main` at 3b82b31, which has none of this
  plan's code, and is on the owner's todo list. `ToolVersionTest`: 4 tests OK (not skipped).
- The 16 MiB hostile-input test covers fourteen kinds of run and each finishes within its 30 s bound; the whole text class runs
  in about 50 s.
- Not run: the rest of the engine's tests (the plan names none wider); nothing on the owner's library or the network.

**Not done:** nothing of the increment's steps. The `security-reviewer` could not probe.

### Increment C — done, committed as 1890ae2

**What was built:**
- `capture_repo` takes a candidate whose address is exactly a GitHub repository's root (https, `github.com`, GitHub's characters
  for the names, at most a trailing slash, none of GitHub's own first path parts) as the archive of its default branch: one
  request of `github.com/<owner>/<repo>/archive/HEAD.tar.gz`, with the archive types for that request only. Its hook asks the
  crawl's checks about the root first, then allows the request as the first hop and only
  `codeload.github.com/<owner>/<repo>/tar.gz/<40 hex>` of the same repository after it, each refused before it is requested and
  before the crawl's hook can charge a site. The final address is checked again; its commit is the pin.
- The archive is filed unopened as `repo.tar.gz`, in a book of the kind `repository`, keyed by the root in lower case, with
  `repo_commit`; a failed fetch makes a `repository` book that a later try fills. The client takes an archive type only from a
  policy that names it, and only with a body that starts like gzip.
- The fetch routes a root to it when `repo_max_mb` (new, `[repository]`, 0 to 200, default 0) is above 0 and the memory of a tool
  can be read (read once for PDFs and repositories; otherwise one log line, and the address is a page's). A book that `adopt`
  would refuse at the key gets no request. `classify` gives `no commit in the final address` and `not a repository archive`,
  rejected with no retry; an archive over the cap is `over the size limit`.
- The approval summary has a line for repositories; `population.md` and `book.md` say what is built.
- My calls, within the plan: the reserved first path parts; a trailing slash taken; a page of the crawl's at the address is a
  duplicate that is not taken again; asking the crawl's checks about the root (after the review).

**Verification as run** (`engine/.venv/bin/python -m unittest`, Python 3.15.0, at cb83f82 plus the uncommitted change):
- The new tests were seen failing first: 40 errors and 6 failures before the code existed, 5 for the round-1 fixes.
- The plan's verification, test_capture_repo, test_webclient, test_crawlfetch, test_crawlplan and test_crawlapprove, after the
  last code change: "Ran 490 tests ... OK". The last change after it was a sentence of `population.md`.
- Not run: the rest of the engine's tests (the plan names none wider); nothing on the owner's library or the network; GitHub's
  real redirect was not asked again (the plan's evidence of 2026-12-07 stands).

**Not done:** nothing of the increment's steps. Until Increment D a repository book's scan is skipped and the book is held as
`scan_unavailable`, which is why `repo_max_mb` stays 0 until the plan is done.

### Increment D — done, committed as 6b1717d

**What was built:**
- `scan_tool.scan_archive` reads `repo.tar.gz` as a stream and never unpacks it, through its own gzip reader (`zlib`, one member and
  nothing after it) and its own tar reader. The tar reader takes ustar with its prefix, pax extended and global headers and GNU long
  names, and refuses whatever another reader could read otherwise. Each structural finding is an `archive_` kind: an unsafe path,
  a member outside the top folder, a special member, too many members, too many bytes, the ratio, a header over its cap, a bad
  gzip, a bad tar, and the time running out. Links are counted (`archive_links`) and never followed. The README in the top folder
  and the text files under `docs/` or `doc/` (`doc_file`, `take_doc`) go through the text scan.
- `crawlsteps.ALWAYS_HOLD` holds those ten structural kinds whatever the plan's `hold_kinds` or a release say; links alone do not.
- `scan.py`: `repo.tar.gz` is the format `repository`, scanned under the memory limit of a PDF; a scan output must be of the kind of
  the file's format. `approvals`: the format `repository`, `SCAN_VERSION` 0.0.11, with its history line.
- Docs: `population.md` (the archive's scan), `book.md` (the archive rule: a reader that unpacks nothing may skip a link, and reads
  no archive inside the archive), `engine/README.md` (the scan paragraph, and the scanner's version, which still said 0.0.9; the
  README is not among D's affected areas, so this is a small widening of the docs).
- My calls, within the plan:
  - **Its own tar reader, not `tarfile`.** The Scope's line that `tarfile` takes in the pax global header assumed `tarfile` would
    read the tar layer. Its own reader can refuse a header over 64 KB before reading it, and refuse the headers on which readers
    differ, which the reviews then showed matter.
  - **The ratio applies past 10 MB.** The plan says "at most 100 to 1 over the whole stream, checked as it is read". Measured on
    2026-12-07 (Python 3.15.0, `gzip` level 9): this engine's source tree 4.5 to 1, the docs 3.3, 5,000 empty files 108, a 50-byte
    file alone 65. So the cap applies once 10 MB are unpacked, bounded by the 500 MB cap.
  - **The documentation rule:** README in any case, with no extension or a text one; `docs/` and `doc/` in any case, at any depth;
    the archive's order; a file that does not fit the caps is skipped whole and a later one that fits is read.
  - **Strictness that real archives never meet:** a pax `size`, an untyped member, a prefix under another magic, anything but zeros
    after the end or in a header's padding.
  - **0.0.11's history line was rewritten in place** as the script changed under review, since 0.0.11 was never committed or
    approved.

**Verification as run** (`engine/.venv/bin/python -m unittest`, Python 3.15.0, at 1890ae2 plus the uncommitted change):
- The new tests were seen failing first: 58 errors and 5 failures before the code; 11 for round 1's fixes; 4 for round 2's padding
  check and 2 for the untyped member.
- The plan's verification, test_scan, test_crawlsteps and test_convert, after the last code change: "Ran 593 tests ... OK", none skipped (so `ToolVersionTest` ran, with the hash of the final script).
- A real archive: `git archive --format=tar.gz` (git 2.54.0) of a throwaway repository with a link, a path over 100 characters
  and a deep `docs/` folder, scanned after each change: only `archive_links: 1`.
- Not run: the rest of the engine's tests; GNU tar and bsdtar as second readers; a real GitHub archive (no request was made).

**Not done:** nothing of the increment's steps. Repository books are still not converted (Increment E), so `repo_max_mb` stays 0
until the plan is done.

### Increment E — done, not yet committed

**What was built:**
- `kb-repo-docs` (`extract_repo.py`, entry in `convert_repo.py`), approved for the format `repository`, run in the sandbox under
  `-I -S` and the memory limit of a PDF. It loads `scan_tool.py` and `extract_text.py` from its own folder by their pinned paths,
  compiled from their source, and reads the archive with `scan_tool.scan_archive`, so it takes exactly the documentation files the
  scan read, in its order and caps. It refuses, with no output, an archive with any kind in `REFUSE` (equal to
  `crawlsteps.ALWAYS_HOLD`, by a test). Each documentation file becomes a heading of level 1 naming its path (control characters
  dropped, at most 1,000 characters), then its blocks by `kb-text`'s rules, its headings one level down; at most 150,000 blocks in
  all. The book keeps its title, owner/repo; the card calls it a repository.
- The scanner (0.0.12): the hook `on_doc`, and the mode, uid, gid, mtime and device fields of every header checked as octal.
- `convert.py` (`INPUTS`, `TOOLS`, `LIMITED`), `__main__.py` (`describe-tool kb-repo-docs`), `cardmake.py` (the word `repository`).
- `ToolVersionTest` records a script that loads others by the hash of all its files together, so a change to `scan_tool.py` or
  `extract_text.py` raises `kb-repo-docs`'s version too.
- Docs: `population.md` (the converter), `book.md` (the open question on what the search sees of a repository, answered for
  GitHub), `engine/README.md` (the tool table, `kb-repo-docs`, `describe-tool`, the scanner's version).
- My calls, within the owner's decision: a file's headings one level below its path's; the book's title kept; one block cap for the
  repository; `kb-repo-docs` 0.0.1's hash rewritten in place as the review changed it, since it was never committed.

**Verification as run** (`engine/.venv/bin/python -m unittest`, Python 3.15.0, at 6b1717d plus the uncommitted change):
- The new tests were seen failing first: 17 errors and 6 failures before the code; 1 for the heading cap.
- The plan's verification, test_convert, test_convert_run, test_crawlsteps and test_crawlchain, with test_scan (the scanner changed,
  by the owner's decision), after the last code change: "Ran 743 tests", one failure, `TheOtherMachinesReaders` (below), none skipped (so `ToolVersionTest` and the sandbox tests ran).
- `TheOtherMachinesReaders` fails on `main` too, before this plan (on the owner's todo list since Increment B).
- A real archive: `git archive --format=tar.gz` (git 2.54.0) of a throwaway repository with a link, a path over 100 characters and
  a deep `docs/` folder scans as `archive_links: 1` and converts to its README and its deep page under their paths.
- The chain test takes an archive shaped like GitHub's through fetch (a fake server at `github.com`), the real `kb-scan`, the real
  `kb-repo-docs`, index, judge, card, proposal and move beside a page, and holds a hostile one at the real scan.
- Not run: the rest of the engine's tests; a real GitHub archive (no request was made).

**Not done:** nothing of the increment's steps. The plan's last steps are the owner's: bringing the branch to `main` by a
fast-forward with the crawl stopped, then the approvals in the order of "Risks and sensitive actions".
