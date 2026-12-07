"""The text extractor: a plain text or Markdown file as blocks, with the Python standard library only.

    python -I -S extract_text.py INPUT_DIR OUTPUT_DIR

It reads INPUT_DIR/text.md or INPUT_DIR/text.txt and writes OUTPUT_DIR/blocks.json, the form the HTML extractors write. It runs inside
the sandbox of the tool runner, so it is a program of its own: it imports nothing from the engine, and nothing it reads can make it do
more than write that file.

  plain text  paragraphs, split at blank lines; the first line that is not blank is the title
  Markdown    headings (`#` and underlined), paragraphs, list items, quotes, table rows, and code (fenced or indented) kept as it is
              written; links and images become their text, emphasis and escapes are taken off. Raw HTML is reduced to its text, with
              the contents of `script` and `style` dropped; it is never rendered, and HTML inside code is the code's text. The first
              heading of level 1 (or else the first heading, or else the first line) is the title.

The bytes are read as the scanner reads them (`decode_text`, the same as `scan_tool.decode_text`: a test holds the two equal): UTF-8,
or Latin-1 when that fails. A character reference is decoded at most once, by `html.unescape` as the scanner decodes it; one in code,
after a Markdown escape or inside an element the parser keeps raw stays as written, so the scanner has read the more decoded form. The
marks this module keeps its own work under (characters of private-use ranges) are taken out of a Markdown block's text before any mark
is made and are never made by a reference, so a file cannot forge one; a raw HTML block, where no mark is used, keeps them as text. Taking off Markdown can still join pieces into text that looks like a tag (`&lt;scr<b></b>ipt>` gives `<script>`): the
output is plain text, which nothing renders as HTML, as the HTML extractors already give `&lt;script&gt;` as `<script>`.
Every loop is over lines or over runs found by patterns that do not backtrack over a run, so a hostile file costs time in proportion
to its size."""
import bisect
import json
import os
import re
import sys
from html.parser import HTMLParser

MAX_TEXT = 20_000_000  # the most bytes read (the crawl takes at most 16 MiB); a longer file is cut and the output says so
MAX_BLOCK = 1_000_000  # a longer block is cut into pieces (the engine refuses one longer than 2,000,000)
MAX_BLOCKS = 150_000
MAX_TITLE = 300
INPUTS = ("text.txt", "text.md")  # the names and the order of `scan.TEXT_NAMES` (a test holds them equal); a folder that holds both is refused


def decode_text(data):
    """A text file's characters: UTF-8, or Latin-1 when it is not UTF-8 (every byte is a character in Latin-1, so nothing is lost or hidden)."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _surrogate_free(text):
    return text.encode("utf-8", "replace").decode("utf-8")


def _split_long(text):
    pieces = []
    while len(text) > MAX_BLOCK:
        cut = max(text.rfind("\n", 0, MAX_BLOCK), text.rfind(" ", 0, MAX_BLOCK))
        cut = cut if cut > MAX_BLOCK // 2 else MAX_BLOCK
        pieces.append(text[:cut])
        text = text[cut:]
    pieces.append(text)
    return pieces


class Blocks:
    def __init__(self):
        self.blocks, self.truncated = [], False
        self.title = self.first_heading = self.first_line = None

    def add(self, kind, level, text, keep_lines=False):
        if keep_lines:
            text = "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")
        else:
            text = "\n".join(" ".join(line.split()) for line in text.split("\n"))
            text = "\n".join(line for line in text.split("\n") if line)
        if not text.strip():
            return
        text = _surrogate_free(text)
        if kind == "heading":
            if level == 1 and self.title is None:
                self.title = text
            if self.first_heading is None:
                self.first_heading = text
        if self.first_line is None:
            self.first_line = text.split("\n")[0]
        for piece in _split_long(text):
            if len(self.blocks) >= MAX_BLOCKS:
                self.truncated = True
                return
            self.blocks.append({"kind": kind, "level": level, "text": piece})

    def page_title(self):
        title = self.title or self.first_heading or self.first_line
        return " ".join(title.split())[:MAX_TITLE].strip() or None if title else None


def _lines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


# ---- plain text

def extract_plain(text):
    out, para = Blocks(), []
    for line in _lines(text):
        if line.strip():
            para.append(line)
        elif para:
            out.add("paragraph", None, "\n".join(para))
            para = []
    if para:
        out.add("paragraph", None, "\n".join(para))
    return out


# ---- raw HTML, reduced to its text

_DROP = {"script", "style", "template", "noscript", "textarea", "title", "head", "svg", "math"}
_BREAK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "blockquote", "pre", "table", "ul", "ol", "hr", "dt", "dd"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class _Reducer(HTMLParser):
    """The text of a piece of HTML: the data outside the dropped elements, a line break at a block element. Comments and tags give nothing."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pieces, self.dropping = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in _BREAK:
            self.pieces.append("\n")
        if tag in _DROP:
            self.dropping += 1

    def handle_startendtag(self, tag, attrs):
        if tag in _BREAK:
            self.pieces.append("\n")

    def handle_endtag(self, tag):
        if tag in _DROP and self.dropping:
            self.dropping -= 1
        if tag in _BREAK:
            self.pieces.append("\n")

    def handle_data(self, data):
        if not self.dropping:
            self.pieces.append(data)


_NUMERIC = re.compile(r"&#(?:[xX]([0-9a-fA-F]+)|([0-9]+))(;?)")


def _guard_reference(m):
    """A numeric reference as it is, unless it would decode to a character this module marks with (it becomes U+FFFD), or its decimal digits would reach the limit of `int` in
    `html.unescape` (the leading zeros are dropped, and a number of more than 8 digits, which is no character, becomes U+FFFD as `html.unescape` would make it)."""
    hexa, decimal, end = m.groups()
    digits = (hexa or decimal).lstrip("0") or "0"
    if len(digits) > 8:
        return "\ufffd"
    value = int(digits, 16 if hexa else 10)
    if 0xE000 <= value <= 0xE01F or 0xF0000 <= value <= 0xFFFFD:   # the ranges of `_RESERVED` (U+FFFFE and U+FFFFF decode to nothing, as in the scanner)
        return "\ufffd"
    return m.group(0) if decimal is None or digits == decimal else f"&#{digits}{end}"


def reduce_html(text):
    """The text of `text` read as HTML, its references decoded by the parser as `html.unescape` decodes them (after `_guard_reference`). A fresh parser for each call, so that a comment or a tag that never ends costs at most the text of its own block."""
    parser = _Reducer()
    parser.feed(_NUMERIC.sub(_guard_reference, text) if "&#" in text else text)
    parser.close()
    return "".join(parser.pieces)


# ---- Markdown inline: code spans, escapes, links, emphasis

_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_HIDE = 0xF0000  # an escaped character is kept as a character of a private plane while links and emphasis are read, then put back
_UNHIDE = re.compile("[\U000F0021-\U000F007E]")
_RESERVED = re.compile("[\uE000-\uE01F\U000F0000-\U000FFFFD]")   # the characters this module marks with: taken out of the file's text first, so a file cannot forge a mark
_MARK = re.compile("\uE000([\uE010-\uE019]{1,9})\uE001")         # where a code span was put aside, by its number
_IMAGE_OR_LINK = re.compile(r"!?\[([^\[\]\n]{0,1000})\](?:\([^()\n]{0,2000}\)|\[[^\[\]\n]{0,1000}\])")
_AUTOLINK = re.compile(r"<((?:https?|ftp|mailto):[^\s<>]{1,2000})>", re.I)
# the marks of emphasis at the edge of a word are taken off, unpaired: pairing them costs time in proportion to the square of a hostile run.
# A mark inside a word (snake_case, 2*3) or standing alone (a * b) is kept
_EMPHASIS = re.compile(r"(?<![\w*])[*_]++(?=\S)|(?<![*_])(?<=\S)[*_]++(?!\w)")   # a run is tried from its first mark only, and taken whole: linear


def _code_spans(text):
    """`[(is_code, piece)]`: the code spans of a paragraph (a run of backticks closed by the next run of the same length) and the text between. Linear in the number of runs."""
    runs = [(m.start(), m.end()) for m in re.finditer(r"`+", text)]
    by_length = {}
    for i, (start, end) in enumerate(runs):
        by_length.setdefault(end - start, []).append(i)
    out, at, i = [], 0, 0
    while i < len(runs):
        start, end = runs[i]
        same = by_length[end - start]
        k = bisect.bisect_right(same, i)
        if k < len(same):
            j = same[k]
            out.append((False, text[at:start]))
            code = text[end:runs[j][0]]
            out.append((True, code[1:-1] if len(code) > 2 and code[0] == " " and code[-1] == " " else code))
            at, i = runs[j][1], j + 1
        else:
            i += 1
    out.append((False, text[at:]))
    return out


def _mark(number):
    return "\uE000" + "".join(chr(0xE010 + int(d)) for d in str(number)) + "\uE001"


def inline(text):
    """A Markdown block's text as plain text: code spans as they are written, the rest with its escapes, links, emphasis and HTML taken off. The code spans are put aside under marks while the rest is read,
    and the HTML of the block is reduced in one pass."""
    text = _RESERVED.sub("\ufffd", text)
    codes, parts = [], []
    for is_code, piece in _code_spans(text):
        if is_code:
            parts.append(_mark(len(codes)))
            codes.append(piece)
        else:
            parts.append(piece)
    text = _ESCAPE.sub(lambda m: chr(_HIDE + ord(m.group(1))), "".join(parts))
    text = _AUTOLINK.sub(r"\1", text)
    text = _IMAGE_OR_LINK.sub(r"\1", text)
    text = _IMAGE_OR_LINK.sub(r"\1", text)                       # a link around an image
    text = _EMPHASIS.sub("", text)
    if "<" in text or "&" in text:
        text = reduce_html(text)
    text = _UNHIDE.sub(lambda m: chr(ord(m.group(0)) - _HIDE), text)
    used = set()

    def put_back(m):
        number = int("".join(str(ord(c) - 0xE010) for c in m.group(1)))
        if number >= len(codes) or number in used:                  # cannot happen (the file's own marks are taken out, and a reference cannot make one): a mark is never put back twice
            return "\ufffd"
        used.add(number)
        return codes[number]

    return _MARK.sub(put_back, text)


def _heading_text(rest):
    """The text of an ATX heading line after its marks: the closing run of `#` (after a space) taken off, by hand, since a pattern for it backtracks on a long run of spaces."""
    text = rest.rstrip(" \t")
    bare = text.rstrip("#")
    if len(bare) < len(text) and (not bare or bare[-1] in " \t"):
        text = bare.rstrip(" \t")
    return text


# ---- Markdown blocks

_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
_FENCE_END = re.compile(r" {0,3}(`{3,}|~{3,})[ \t]*")
_ATX = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*))?")
_SETEXT = re.compile(r" {0,3}(=+|-+)[ \t]*")
_BREAK_LINE = re.compile(r" {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*")
_QUOTE = re.compile(r" {0,3}>[ ]?(.*)")
_ITEM = re.compile(r" {0,3}(?:[-*+]|[0-9]{1,9}[.)])(?:[ \t]+(.*))?")
_REFERENCE = re.compile(r" {0,3}\[[^\]\n]{1,1000}\]:[ \t]*\S.*")
_HTML_START = re.compile(r" {0,3}<(?:[A-Za-z][A-Za-z0-9-]*|/[A-Za-z]|!--|![A-Za-z]|\?)")
_HTML_RAW = re.compile(r" {0,3}<(script|style|pre|textarea)(?:[\s>]|$)", re.I)


def _table_separator(line):
    """Whether a table line is its separator (`|---|:--:|`): only bars, dashes, colons and blanks, with a dash. Read by hand, since a pattern for it backtracks on a long run of blanks."""
    bare = line.strip(" \t")
    return "-" in bare and not bare.strip("|:- \t")


def extract_markdown(text):
    out = Blocks()
    kind, lines = None, []                                     # the open block: paragraph, list_item or quote, and its lines
    fence, code = None, []
    html_end, html = False, []                                 # False: no HTML block; None: one that ends at a blank line; else the pattern that ends it

    def flush():
        nonlocal kind, lines
        if kind is not None and lines:
            out.add(kind, None, inline("\n".join(lines)))
        kind, lines = None, []

    def flush_html():
        nonlocal html
        for paragraph in re.split(r"\n[ \t]*\n", reduce_html("\n".join(html))):
            out.add("paragraph", None, paragraph)
        html = []

    def flush_code():
        nonlocal code
        out.add("code", None, "\n".join(code), keep_lines=True)
        code = []

    indented = False
    for line in _lines(text):
        if fence is not None:
            m = _FENCE_END.fullmatch(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
                flush_code()
            else:
                code.append(line)
            continue
        if html_end is not False:
            html.append(line)
            if (html_end is None and not line.strip()) or (html_end is not None and html_end.search(line)):
                html_end = False
                flush_html()
            continue
        if indented:
            if line.startswith(("    ", "\t")):
                code.append(line[4:] if line.startswith("    ") else line[1:])
                continue
            indented = False
            flush_code()
        if not line.strip():
            flush()
            continue
        if kind is None and line.startswith(("    ", "\t")):
            indented = True
            code.append(line[4:] if line.startswith("    ") else line[1:])
            continue
        m = _FENCE.fullmatch(line)
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            flush()
            fence = m.group(1)
            continue
        m = _ATX.fullmatch(line)
        if m:
            flush()
            out.add("heading", len(m.group(1)), inline(_heading_text(m.group(2) or "")))
            continue
        m = _SETEXT.fullmatch(line)
        if m and kind == "paragraph" and lines:
            out.add("heading", 1 if m.group(1)[0] == "=" else 2, inline("\n".join(lines)).replace("\n", " "))
            kind, lines = None, []
            continue
        if _BREAK_LINE.fullmatch(line):
            flush()
            continue
        if _REFERENCE.fullmatch(line) and kind is None:
            continue
        raw = _HTML_RAW.match(line)
        if raw or (_HTML_START.match(line) and kind is None):
            flush()
            html = [line]
            end = re.compile(rf"</{raw.group(1)}\s*>", re.I) if raw else None
            if end is not None and end.search(line, raw.end()):
                flush_html()
            else:
                html_end = end
            continue
        m = _QUOTE.fullmatch(line)
        if m:
            if kind != "quote":
                flush()
                kind = "quote"
            lines.append(m.group(1))
            continue
        m = _ITEM.fullmatch(line)
        if m:
            flush()
            kind, lines = "list_item", [m.group(1) or ""]
            continue
        if line.lstrip(" ").startswith("|"):
            flush()
            if not _table_separator(line):
                cells = [inline(c).strip() for c in line.strip().strip("|").split("|")]
                out.add("table_row", None, " | ".join(c for c in cells if c))
            continue
        if kind is None:
            kind = "paragraph"
        lines.append(line.strip() if kind == "list_item" else line)
    if fence is not None or indented:
        flush_code()
    if html_end is not False:
        flush_html()
    flush()
    return out


def extract(data, markdown):
    """The blocks.json object for the bytes of a file (no more than MAX_TEXT of them are read by `main`)."""
    text = decode_text(data)
    out = extract_markdown(text) if markdown else extract_plain(text)
    result = {"format": 1, "truncated": out.truncated, "blocks": out.blocks}
    title = out.page_title()
    if title:
        result["title"] = title
    return result


def main(argv):
    inp, out = argv[1], argv[2]
    names = os.listdir(inp)
    found = [n for n in INPUTS if n in names]
    if len(found) != 1:
        sys.stderr.write("the input must hold one of text.md and text.txt\n")
        return 2
    name = found[0]
    fd = os.open(os.path.join(inp, name), os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        data = f.read(MAX_TEXT + 1)
    result = extract(data[:MAX_TEXT], name == "text.md")
    result["truncated"] = result["truncated"] or len(data) > MAX_TEXT
    with open(os.path.join(out, "blocks.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
