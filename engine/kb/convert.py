"""Converted text: what a conversion tool hands back, checked, and the structure the rest of the engine reads it by.

A conversion is a list of **blocks** (a heading, a paragraph, a list item, a quote, a piece of code, a table row), each with
its text, and for a PDF the page it is on. The converted text is the blocks joined by blank lines. Everything a tool writes
is untrusted data: it is read with fixed limits, its form is checked in full, and its text is cleaned (`textutil.block_text`)
before any of it is used. A conversion that does not pass is refused whole.

Two kinds of tool output are read:

    blocks.json   written by the HTML tools and by kb-text (plain text and Markdown): {"format": 1, "truncated": false, "blocks": [{"kind", "level", "text"}, ...]}
    text.txt      written by pdftotext: the text of the PDF, a form feed at the end of each page

The structure quality of a conversion is **full** (headings, and the text starts under one), **partial** (headings, but some
text lies before the first) or **flat** (no headings: a PDF is text with page marks only, and a page with no heading tags is
one block). The extractor-size rule (`check_partial`) is separate: it marks a book whose extraction may have missed text."""
import json
import os
import re
import sqlite3
import unicodedata
from collections import namedtuple

from . import KbError, approvals, config, convert_html, convert_pdf, convert_repo, convert_run, convert_text, incoming, stages, textutil

FORMAT = 1
KINDS = ("heading", "paragraph", "list_item", "quote", "code", "table_row")
MAX_BLOCKS = 200_000
MAX_PAGES = 100_000
MAX_BLOCK_CHARS = 2_000_000
MAX_TOTAL_CHARS = 50_000_000
TITLE_CHARS = 300  # a page title is kept to this length
MAX_TITLE_RAW = 2000  # the longest title a tool may hand back; the plain extractor stops reading one at this length
PATH_PART_CHARS = 80

# The first values of the extractor-size rule. They rest on a test of ten web pages, not on a larger study: a thread of 71
# comments gave 3.7k and 28k characters, a repository page 1.5k and 2.6k (a ratio of 1.7, which this value does not catch),
# and a page built by scripts 22 and 29 characters. Change them in the config (`partial_ratio`) or here, not in the data.
PARTIAL_RATIO = 2.0
THIN_CHARS = 200
THIN_RAW_BYTES = 3000
DIFFERS = "one extractor returned much less text than the other"   # the words that start the reason of a disagreement; the index holds them as written
DIFFERS_FLOOR = 1000     # a disagreement lifts the mark only when the longer output has at least this many characters: under it the page may hold none of the work

SENT_VALUE = "the converted text holds a value the fetcher sent, so it is not kept"
SENT_UNREAD = "the values the fetcher sends cannot be read now, so the conversion waits for a later run"


def _sent_values(version):
    """`(sends, values)` for the fetcher named in the version's source, the registry's own entry of that name: whether it sends values at all
    (it declares `log_secrets`), and the values it gives now (`()` when it cannot read them). `(False, ())` for a name the registry does not hold
    or a version with no fetcher."""
    from . import fetchers
    name = (version.get("source") or {}).get("fetcher")
    if not isinstance(name, str):
        return False, ()
    try:
        fetcher = fetchers.by_name(name)
    except KbError:
        return False, ()
    if fetcher.log_secrets is fetchers._no_secrets:
        return False, ()
    return True, tuple(v for v in (fetcher.log_secrets() or ()) if isinstance(v, str) and v.strip())


def _folded(text):
    """A text as the check of sent values reads it: each distinct character judged once, the compatibility forms that hold an ASCII character
    folded (fullwidth letters; a form with none, such as U+FDFA's eighteen letters, is not made), hidden characters dropped as `textutil.clean`
    drops them, `_` (also one a fold made) and every run of white space one space, and case folded."""
    table = {}
    for c in set(text):
        if c == "_":
            table[ord(c)] = " "
        elif not c.isspace() and textutil._hidden(c):
            table[ord(c)] = None
        elif not c.isascii():
            folded = unicodedata.normalize("NFKC", c)
            if folded != c and any(x.isascii() and not x.isspace() for x in folded):
                table[ord(c)] = "".join(x for x in folded if x.isspace() or not textutil._hidden(x)).replace("_", " ")
    return " ".join((text.translate(table) if table else text).split()).casefold()


INDEX_TOKENIZE = "unicode61 remove_diacritics 2"      # the index's `tokenize` setting (`index._SCHEMA`), which a test holds equal


def holds_words(texts, values):
    """Whether any of `texts` holds the words of any of `values`, in order and side by side, as the index's own tokenizer reads them: the texts
    are put in an FTS5 table in memory with the index's `tokenize` setting, and each value is asked for as a phrase, which the same tokenizer
    splits, so what the index would find as a phrase is found here, with no copy of its rules. The table is dropped with its connection. A value
    with no word at all is left to the check of its spelling."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(f"CREATE VIRTUAL TABLE w USING fts5(x, tokenize = '{INDEX_TOKENIZE}')")
        conn.executemany("INSERT INTO w(x) VALUES (?)", ((t.replace("\x00", " "),) for t in texts))
        for value in values:
            phrase = '"' + value.replace('"', '""') + '"'          # a phrase: everything in it is a word or a break, never a query operator
            try:
                if conn.execute("SELECT 1 FROM w WHERE w MATCH ? LIMIT 1", (phrase,)).fetchone():
                    return True
            except sqlite3.OperationalError:
                continue
        return False
    finally:
        conn.close()


def _holds_sent(made, values):
    """Whether the title or the text of any output, its blocks joined by a space, holds one of the values: as a spelling (`_folded`), or as
    words in order as the index's own tokenizer reads them (`holds_words`), so a space, a dot, a table cell, a mark, a sign or an accent
    between or in them hides none."""
    wanted = [_folded(v) for v in values]
    joined = [" ".join([conversion.title or ""] + [b.text for b in conversion.blocks]) for _record, conversion in made]
    for text in joined:
        folded = _folded(text)
        if any(w and w in folded for w in wanted):
            return True
    return holds_words(joined + [_folded(t) for t in joined], values)          # as made, and with compatibility letters folded


Block = namedtuple("Block", "index kind level text page path paragraph start end on_page")  # on_page: its number among the blocks of its page, 0 if none
Parsed = namedtuple("Parsed", "items truncated pages title", defaults=(None,))  # title: the page's own, cleaned, or None


class Conversion:
    """The blocks of one conversion, with the converted text, its structure quality and, for a PDF, its page count."""

    def __init__(self, blocks, quality, pages, title=None):
        self.blocks, self.quality, self.pages, self.title = blocks, quality, pages, title
        self.has_headings = any(b.kind == "heading" for b in blocks)  # once here, not for every locator made
        self.text = "\n\n".join(b.text for b in blocks)
        self.chars = len(self.text)


def parse_blocks_json(raw):
    """The blocks in the output of an HTML tool, checked. Refuses anything that is not exactly the expected form."""
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError, MemoryError):  # not JSON, not UTF-8, nested far too deep, or too big to hold
        raise KbError("the tool's blocks are not readable JSON") from None
    if (not isinstance(obj, dict) or set(obj) - {"title"} != {"format", "blocks", "truncated"} or type(obj["format"]) is not int
            or obj["format"] != FORMAT):
        raise KbError("the tool's blocks are not in the expected form")
    title = None
    if "title" in obj:  # optional: the page's own title, as text
        if not isinstance(obj["title"], str) or len(obj["title"]) > MAX_TITLE_RAW:
            raise KbError("the tool's title is not in the expected form")
        title = textutil.title(obj["title"], TITLE_CHARS) or None  # empty if it would imitate the markers around text from outside
    if not isinstance(obj["truncated"], bool) or not isinstance(obj["blocks"], list):
        raise KbError("the tool's blocks are not in the expected form")
    if len(obj["blocks"]) > MAX_BLOCKS:
        raise KbError(f"the tool made more than {MAX_BLOCKS} blocks")
    items, total = [], 0
    for b in obj["blocks"]:
        if not isinstance(b, dict) or set(b) != {"kind", "level", "text"}:
            raise KbError("a block is not in the expected form")
        kind, level, text = b["kind"], b["level"], b["text"]
        if not isinstance(kind, str) or kind not in KINDS or not isinstance(text, str):
            raise KbError("a block has a kind or a text that is not allowed")
        if kind == "heading":
            if isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= 6:
                raise KbError("a heading has no level from 1 to 6")
        elif level is not None:
            raise KbError("only a heading has a level")
        if len(text) > MAX_BLOCK_CHARS:
            raise KbError(f"a block has more than {MAX_BLOCK_CHARS} characters")
        text = textutil.block_text(text)
        if not text:
            continue
        total += len(text)
        if total > MAX_TOTAL_CHARS:
            raise KbError(f"the converted text is longer than {MAX_TOTAL_CHARS} characters")
        items.append({"kind": kind, "level": level, "text": text})
    return Parsed(items, obj["truncated"], None, title)


def parse_paged_text(raw):
    """The pages and paragraphs in the text of a PDF: pages end at a form feed, paragraphs at a blank line."""
    text = raw.decode("utf-8", "replace")
    if len(text) > MAX_TOTAL_CHARS:
        raise KbError(f"the converted text is longer than {MAX_TOTAL_CHARS} characters")
    pages = text.split("\f")
    if not pages[-1].strip():  # the form feed that ends the last page is not the start of another
        pages.pop()
    if len(pages) > MAX_PAGES:
        raise KbError(f"the document has more than {MAX_PAGES} pages")
    items = []  # cleaning only shortens text, so the size checked above holds for what is kept
    for number, page in enumerate(pages, start=1):
        for paragraph in re.split(r"\n\s*\n", page):
            cleaned = textutil.block_text(paragraph)
            if not cleaned:
                continue
            if len(items) >= MAX_BLOCKS:
                raise KbError(f"the tool made more than {MAX_BLOCKS} blocks")
            items.append({"kind": "paragraph", "level": None, "text": cleaned, "page": number})
    return Parsed(items, False, len(pages))


def build(items, pages=None, title=None):
    """The conversion for checked items: each block gets its section path, its paragraph number within the section and its
    place in the converted text. Deterministic, so a locator made against it is found again by the same input."""
    blocks, stack, paragraph, position, on_page = [], [], 0, 0, {}
    for index, item in enumerate(items):
        text = item["text"]
        if item["kind"] == "heading":
            while stack and stack[-1][0] >= item["level"]:
                stack.pop()
            stack.append((item["level"], " ".join(text.split())[:PATH_PART_CHARS].rstrip()))  # a cut at a space leaves none
            paragraph = 0
        else:
            paragraph += 1
        page = item.get("page")
        if page is not None:
            on_page[page] = on_page.get(page, 0) + 1  # counted as the blocks are made, not by each locator looking back
        blocks.append(Block(index, item["kind"], item["level"], text, page, tuple(t for _, t in stack),
                            paragraph, position, position + len(text), on_page.get(page, 0) if page is not None else 0))
        position += len(text) + 2  # the blank line between blocks
    headings = [b for b in blocks if b.kind == "heading"]
    quality = "flat" if not headings else ("full" if blocks[0].kind == "heading" else "partial")
    return Conversion(blocks, quality, pages, title)


def check_partial(sizes, raw_bytes, truncated, ratio):
    """The extractor-size rule. `sizes` maps each extractor that ran to the characters it returned. A book is marked
    partial when two extractors differ by more than `ratio`, when what they found is very little for the size of the file,
    or when an extractor stopped before the end of the page. One extractor alone cannot be compared, and that is said."""
    reasons = []
    if truncated:
        reasons.append("the file is larger than an extractor reads, so the end of it is missing")
    values = list(sizes.values())
    compared = len(values) >= 2
    if compared and max(values) > 0 and max(values) > ratio * min(values):
        reasons.append(f"{DIFFERS} ({min(values)} characters against {max(values)})")
    if values and max(values) < THIN_CHARS and raw_bytes >= THIN_RAW_BYTES:
        reasons.append(f"little text for the size of the file ({max(values)} characters from {raw_bytes} bytes): "
                       "it may be a page built by scripts or a scan of images")
    return {"rule": "extractor-size", "compared": compared, "partial": bool(reasons), "reasons": reasons,
            "ratio": ratio, "chars": dict(sizes)}


def shown_partial(partial, reasons):
    """(whether a reader is told the text is partial, whether the extractors disagreed) for a stored mark and its reasons. The converter keeps the longer output of two that
    disagree, so a mark made by nothing but a disagreement, with a longer output of at least `DIFFERS_FLOOR` characters, does not show that text is missing."""
    listed = reasons if isinstance(reasons, list) else []
    differ = any(isinstance(r, str) and r.startswith(DIFFERS) for r in listed)
    lifted = bool(listed) and all(isinstance(r, str) and (found := _DIFFERED.fullmatch(r)) and int(found[1]) >= DIFFERS_FLOOR for r in listed)
    return bool(partial) and not lifted, differ


_DIFFERED = re.compile(re.escape(DIFFERS) + r" \([0-9]{1,12} characters against ([0-9]{1,12})\)")


# --- the stage ---------------------------------------------------------------------------------------------------------

# What is converted, and by which tools in which order: the file a capture names as its primary, the kind of file that is,
# and for each kind the tools to try (name, the one file it writes, how that file is read). The first tool is the one used
# when nothing speaks against it.
INPUTS = {"page.html": "html", "paper.pdf": "pdf", "text.txt": "text", "text.md": "text", "repo.tar.gz": "repository"}
TOOLS = {"html": [(convert_html.TRAF_NAME, "blocks.json", "blocks-json"), (convert_html.STD_NAME, "blocks.json", "blocks-json")],
         "pdf": [(convert_pdf.NAME, "text.txt", "paged-text")],
         "text": [(convert_text.NAME, "blocks.json", "blocks-json")],
         "repository": [(convert_repo.NAME, "blocks.json", "blocks-json")]}
LIMITED = ("pdf", "text", "repository")  # the kinds converted under a limit of memory
MAX_RAW = 100_000_000
MAX_FAILED_GENERATIONS = 5  # outputs of one version of a tool that failed their checks, kept beside each other, before it is not run again
_ATTRS = ("tool", "version", "generation")


def _generations(store, book_id, version_id, tool):
    """The numbers of the outputs of one tool already filed for a version, lowest first."""
    folder = os.path.join(store.version_dir(book_id, version_id), "derived", tool)
    return sorted(int(n) for n in os.listdir(folder) if re.fullmatch(r"[0-9]{1,6}", n)) if os.path.isdir(folder) else []


def _made_by(store, book_id, version_id, tool, generation):
    """The tool (name and version) a filed output says it was made by, or None."""
    try:
        path = store.payload_path(book_id, version_id, f"derived/{tool}/{generation}")
        with open(os.path.join(path, incoming.MANIFEST)) as f:
            return json.load(f).get("tool")
    except (OSError, ValueError, AttributeError, KbError):
        return None


def _read_payload(store, book_id, version_id, name, filename, parse, manifest):
    """The conversion in a filed payload that has passed its hash check: exactly the one file the tool writes."""
    if set(manifest["files"]) != {filename}:
        raise KbError(f"the tool's output must be the one file {filename} and nothing else")
    if manifest["files"][filename]["size"] > MAX_RAW:
        raise KbError("the tool's output is too large to read")
    with open(os.path.join(store.payload_path(book_id, version_id, name), filename), "rb") as f:
        raw = f.read(MAX_RAW + 1)
    parsed = parse_blocks_json(raw) if parse == "blocks-json" else parse_paged_text(raw)
    return build(parsed.items, pages=parsed.pages, title=parsed.title), parsed.truncated


def load_conversion(store, book_id, version_id, record):
    """A recorded conversion read back from its payload, which is checked against its hashes first. Raises KbError if
    the payload has changed or no longer reads."""
    filename = "blocks.json" if record["parse"] == "blocks-json" else "text.txt"
    if record["payload"] != f"derived/{record['tool']}/{record['generation']}":
        raise KbError("the recorded conversion is not filed under its own tool and generation")
    manifest = store.verify_payload(book_id, version_id, record["payload"])
    if manifest.get("tool") != f"{record['tool']} {record['version']}":
        raise KbError("the recorded conversion was made by another tool or version than the record says")
    conversion, _ = _read_payload(store, book_id, version_id, record["payload"], filename, record["parse"], manifest)
    return conversion


def load_in_use(store, book_id, version_id):
    """(reference, conversion, record) for the conversion to use for a version, or None if it has none."""
    version = store.read_version(book_id, version_id)
    ref = version.get("conversion_in_use")
    if not ref:
        return None
    for record in version.get("conversions", []):
        if {k: record[k] for k in _ATTRS} == ref:
            return ref, load_conversion(store, book_id, version_id, record), record
    raise KbError("the conversion in use is not among the recorded conversions")


def _filed(store, book_id, version_id, entry, generation, filename, parse):
    """Take the output of a tool filed as `generation`: hash check, then the checks of its form. Returns the record and
    the conversion. Refuses an output made by another version of the tool than the one approved now."""
    name = f"derived/{entry['name']}/{generation}"
    manifest = store.adopt_payload(book_id, version_id, name)
    if manifest.get("tool") != f"{entry['name']} {entry['version']}":
        raise KbError(f"the output filed as {name} was made by {manifest.get('tool')}, not by the version approved now")
    conversion, truncated = _read_payload(store, book_id, version_id, name, filename, parse, manifest)
    record = {"tool": entry["name"], "version": entry["version"], "generation": generation, "payload": name,
              "parse": parse, "quality": conversion.quality, "blocks": len(conversion.blocks), "chars": conversion.chars,
              "pages": conversion.pages, "truncated": truncated}
    return record, conversion


def _convert_with(store, book_id, version_id, entry, filename, parse, rss_limit_mb=None):
    """One tool on a version: a usable output filed before a stop is adopted; otherwise the tool is run, as the next
    generation beside any output that did not pass its checks."""
    existing = _generations(store, book_id, version_id, entry["name"])
    if existing:
        try:
            return _filed(store, book_id, version_id, entry, existing[-1], filename, parse)
        except (KbError, OSError, ValueError):
            pass  # that output is unusable; it stays where it is and the tool is run again, a few times at most
        label = f"{entry['name']} {entry['version']}"
        failed = sum(1 for g in existing if _made_by(store, book_id, version_id, entry["name"], g) == label)
        if failed >= MAX_FAILED_GENERATIONS:
            raise KbError(f"{label} has failed on this version {failed} times; its outputs are kept and it is not run again")
    generation = (existing[-1] if existing else 0) + 1
    limit = {} if rss_limit_mb is None else {"rss_limit_mb": rss_limit_mb}
    convert_run.run_to_payload(store, book_id, version_id, entry, f"derived/{entry['name']}/{generation}", **limit)
    return _filed(store, book_id, version_id, entry, generation, filename, parse)


def _ratio(cfg):
    if "partial_ratio" not in cfg:
        return PARTIAL_RATIO
    value = cfg["partial_ratio"]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 < value <= 1000:
        raise KbError("partial_ratio in the config must be a number greater than 1 and at most 1000")
    return value


def _summary(version, status):
    return {"status": status, "conversions": version["conversions"], "in_use": version["conversion_in_use"],
            "check": version["conversion_check"]}


def _take_title(store, book_id, version_id, made, in_use):
    """A book with no title gets the title its page gives itself: that of the conversion in use, or else of the first other one
    that has one. A title the book already has is never replaced."""
    if (store.read_book(book_id).get("title") or "").strip():
        return
    ordered = sorted(made, key=lambda pair: {k: pair[0][k] for k in _ATTRS} != in_use)  # the one in use first, the order kept
    title = next((conversion.title for _, conversion in ordered if conversion.title), None)
    if title:
        store.set_metadata(book_id, title=title, metadata_source=version_id)


def convert_version(store, book_id, version_id, rss_limit_mb=None):
    """Convert a version that has been fetched and whose scan has finished (done, failed or skipped: a failed scan does
    not block conversion). Returns {"status": "done", ...}, {"status": "failed", "reason": ...} or {"status": "skipped",
    "reason": ...}. Raises KbError only if the version is not ready or the config setting is wrong.

    Each tool for the kind of file runs on the capture; one that is not approved or fails is noted and the others go on.
    The stage is done if at least one made a usable conversion. For a web page the two extractors are compared (the
    extractor-size rule); the conversion to use is the first tool's unless the rule marks the book partial, in which case it
    is the one with the most text. The capture and the earlier stages are never changed.

    `rss_limit_mb`, a limit of resident memory for each tool (see `convert_run.run`), is used for a PDF, a text (plain text or Markdown) and a repository's archive and for no other kind of file; **any of them given none is converted under
    `convert_run.DEFAULT_PDF_RSS_MB`**, so none is converted without a limit (where the memory cannot be read their conversion fails, as the sandbox says)."""
    cfg = config.load()
    ratio = _ratio(cfg)
    version = store.read_version(book_id, version_id)
    state = stages.read(store, book_id, version_id)["stages"]
    if state["converted"]["status"] == "done":
        return _summary(version, "done")
    if state["converted"]["status"] == "skipped":
        return {"status": "skipped", "reason": state["converted"]["reason"]}
    if state["fetched"]["status"] != "done":
        raise KbError("the version has not been fetched yet, so there is nothing to convert")
    if state["scanned"]["status"] not in ("done", "failed", "skipped"):
        raise KbError("the version has not been scanned yet; the scan comes before the conversion")
    kind = INPUTS.get(version.get("primary"))
    if kind is None:
        reason = "there is no converter for this kind of file"
        stages.mark(store, book_id, version_id, "converted", "skipped", reason=reason)
        return {"status": "skipped", "reason": reason}
    made, notes = [], {}
    for name, filename, parse in TOOLS[kind]:
        try:
            entry = approvals.find_for(name, kind, cfg)
        except KbError as e:
            notes[name] = textutil.clean(str(e), 400)
            continue
        label = f"{entry['name']} {entry['version']}"
        try:
            made.append(_convert_with(store, book_id, version_id, entry, filename, parse, (convert_run.DEFAULT_PDF_RSS_MB if rss_limit_mb is None else rss_limit_mb) if kind in LIMITED else None))
        except (KbError, OSError, ValueError, MemoryError) as e:  # any failure of one tool is recorded, not raised
            notes[label] = textutil.clean(str(e), 400)
    if not made:
        reason = textutil.clean("; ".join(f"{k}: {v}" for k, v in notes.items()), 480)
        stages.mark(store, book_id, version_id, "converted", "failed", reason=reason)
        return {"status": "failed", "reason": reason}
    sends, sent = _sent_values(version)
    if sends and not sent:                        # values it sends that cannot be read now (git slow or missing): fail closed, and a later run tries again
        stages.mark(store, book_id, version_id, "converted", "failed", reason=SENT_UNREAD)
        return {"status": "failed", "reason": SENT_UNREAD}
    if sent and _holds_sent(made, sent):          # a value the fetcher sent, joined again by a converter: no output is recorded, so none is indexed or shown
        stages.mark(store, book_id, version_id, "converted", "failed", reason=SENT_VALUE)
        return {"status": "failed", "reason": SENT_VALUE}
    sizes = {f"{r['tool']} {r['version']}": r["chars"] for r, _ in made}
    cut = [f"{r['tool']} {r['version']}" for r, _ in made if r["truncated"]]
    check = check_partial(sizes, version["payloads"]["original"]["bytes"], cut, ratio)
    check["notes"] = notes
    records = [r for r, _ in made]
    chosen = max(records, key=lambda r: r["chars"]) if check["partial"] else records[0]
    in_use = {k: chosen[k] for k in _ATTRS}
    store.set_version_conversions(book_id, version_id, records, in_use, check)
    _take_title(store, book_id, version_id, made, in_use)  # before the stage is marked, so a stop here is repaired by the next run
    stages.mark(store, book_id, version_id, "converted", "done", tool=" + ".join(sizes))
    return _summary(store.read_version(book_id, version_id), "done")
