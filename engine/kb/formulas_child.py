"""Where the formulas of a stored web page stand in a conversion of it, and which of them were lost. Run as a child process by `kb.formulas`.

It reads one JSON object from standard input, `{"html": <the page>, "text": <the conversion's text>}`, and prints one JSON object,
`{"marks": [[kind, start, end], ...], "not_placed": n}`: offsets into `text`, kind `missing` (start == end, where the formula stood) or
`flattened` (the formula's characters as they stand in the text). It opens no file and imports nothing but the standard library, because the
page is hostile input. A page it will not work on ends it with a status other than 0, which the parent reads as "not checked".

Both texts are compared with their spacing taken out. A formula is placed by the page's text on either side of it: each side's words must
occur once in the conversion, and what stands between them must read in exactly one way as the formulas of that place, each missing, as its
own characters, or as its TeX, with the short text between two of them as it is."""
import json
import re
import signal
import sys
from array import array
from html.parser import HTMLParser

MAX_FORMULAS = 2000
MAX_DEPTH = 200
MIN_ANCHOR = 16      # characters, without spacing: less text than this on a side places nothing
ANCHOR = 40
MAX_SKIP = 24        # characters after a formula that a conversion may have left out, such as an equation number
MAX_RUN = 40         # formulas with too little text between them to stand alone are read together, this many at most
SLACK = 64
ALARM_SECONDS = 5    # the parent ends this process well before; this is for a parent that died

SILENT = {"script", "style", "head", "noscript", "template", "title"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
STRUCTURED = {"msub", "msup", "msubsup", "mfrac", "mroot", "msqrt", "mover", "munder", "munderover", "mmultiscripts", "mtable"}
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)
INVISIBLE = {"­", "​", "‌", "‍", "⁠", "⁡", "⁢", "⁣", "⁤", "﻿"}


class Refused(Exception):
    pass


def compact(text):
    return "".join(c for c in text if not c.isspace() and c not in INVISIBLE)


def compact_with_offsets(text):
    kept, offsets = [], array("l")
    for i, c in enumerate(text):
        if not c.isspace() and c not in INVISIBLE:
            kept.append(c)
            offsets.append(i)
    return "".join(kept), offsets


def hides(attrs):
    for key, value in attrs:
        value = value or ""
        if key == "hidden" or (key == "aria-hidden" and value.strip().lower() == "true") or (key == "style" and _HIDDEN_STYLE.search(value[:1000])):
            return True
    return False


def local(tag):
    return tag.rsplit(":", 1)[-1]


class Page(HTMLParser):
    """The page as text segments with a formula between each two: `texts` has one more member than `formulas`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.open = {}
        self.silent = 0
        self.hidden = []         # the depth of each open element that hides what is in it
        self.texts = [[]]
        self.formulas = []
        self.copies = []         # for each formula inside a hidden element its characters, which may also stand beside it as visible text
        self.formula = None      # the formula being read, and the depth its element stands at
        self.annotation = None

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        if len(self.stack) >= MAX_DEPTH:
            raise Refused("nested too deeply")
        if tag == "body":
            while self.open.get("head") or self.open.get("title"):
                self.pop()
        name = local(tag)
        if self.formula is None and name == "math" and not self.silent:
            alt = next((v for k, v in attrs if k == "alttext" and v), None)
            self.formula = {"depth": len(self.stack), "chars": [], "tex": [alt] if alt else [], "structured": False, "hidden": bool(self.hidden)}
        elif self.formula is not None:
            if name in STRUCTURED:
                self.formula["structured"] = True
            if name in ("annotation", "annotation-xml") and self.annotation is None:
                encoding = next((v for k, v in attrs if k == "encoding" and v), "")
                self.annotation = {"depth": len(self.stack), "tex": "tex" in encoding.lower(), "text": []}
        if self.formula is None and hides(attrs):
            self.hidden.append(len(self.stack))
        self.stack.append(tag)
        self.open[tag] = self.open.get(tag, 0) + 1
        self.silent += tag in SILENT

    def handle_startendtag(self, tag, attrs):
        pass

    def pop(self):
        tag = self.stack.pop()
        self.open[tag] -= 1
        self.silent -= tag in SILENT
        if self.hidden and len(self.stack) <= self.hidden[-1]:
            self.hidden.pop()
        if self.annotation is not None and len(self.stack) <= self.annotation["depth"]:
            if self.annotation["tex"]:
                self.formula["tex"].append("".join(self.annotation["text"]))
            self.annotation = None
        if self.formula is not None and len(self.stack) <= self.formula["depth"]:
            chars = compact("".join(self.formula["chars"]))
            tex = [t for t in map(compact, self.formula["tex"]) if t]
            if chars or tex:
                if len(self.formulas) >= MAX_FORMULAS:
                    raise Refused("too many formulas")
                self.formulas.append((chars, tex, self.formula["structured"]))
                self.copies.append(chars if self.formula["hidden"] else "")
                self.texts.append([])
            self.formula = None

    def handle_endtag(self, tag):
        if tag in VOID or not self.open.get(tag):
            return
        while self.stack[-1] != tag:
            self.pop()
        self.pop()

    def handle_data(self, data):
        if self.annotation is not None:
            self.annotation["text"].append(data)
        elif self.formula is not None:
            self.formula["chars"].append(data)
        elif not self.silent and not self.hidden:
            self.texts[-1].append(data)


def once(haystack, needle):
    """Where `needle` stands in `haystack`, if it stands there exactly once, or None."""
    first = haystack.find(needle)
    return first if first >= 0 and haystack.find(needle, first + 1) < 0 else None


def before_anchor(text, conversion):
    for size in (ANCHOR, MIN_ANCHOR):
        needle = text[-size:]
        at = once(conversion, needle)
        if at is not None:
            return at + len(needle)
    return None


def after_anchor(text, conversion):
    """`(where the text after the formulas begins in the conversion, the characters of the page that were stepped over)`, or None."""
    for skip in range(0, min(MAX_SKIP, len(text) - MIN_ANCHOR) + 1):
        for size in (ANCHOR, MIN_ANCHOR):
            at = once(conversion, text[skip:skip + size])
            if at is not None:
                return at, text[:skip]
    return None


def readings(gap, formulas, between):
    """The ways `gap` reads as `formulas` with `between` between them: at most two are looked for. A reading is a tuple of the form each
    formula took, `("missing" | "flattened" | "kept", start, end)` in `gap`."""
    found, dead = [], set()

    def walk(k, at, sofar):
        if len(found) > 1 or (k, at) in dead:
            return
        before = len(found)
        chars, tex, structured = formulas[k]
        forms = [("missing", "")]
        if chars:
            forms.append(("flattened" if structured else "kept", chars))
        for t in tex:
            forms.extend(("kept", f) for f in ("\\(" + t + "\\)", "\\[" + t + "\\]", t) if f != chars)
        for kind, form in dict.fromkeys(forms):
            if not gap.startswith(form, at):
                continue
            end = at + len(form)
            reading = sofar + ((kind, at, end),)
            if k == len(formulas) - 1:
                if end == len(gap):
                    found.append(reading)
            elif gap.startswith(between[k], end):
                walk(k + 1, end + len(between[k]), reading)
            if len(found) > 1:
                return
        if len(found) == before:
            dead.add((k, at))

    walk(0, 0, ())
    return found


def runs(texts):
    """The formulas in runs: `(first, last)` indexes, split wherever the text between two formulas is long enough to place them apart."""
    first = 0
    count = len(texts) - 1
    for i in range(count):
        if i == count - 1 or len(texts[i + 1]) >= MIN_ANCHOR:
            yield first, i
            first = i + 1


def marks(html, text, causes=None):
    """The answer for a page and a text. `causes`, a dict, gets the count of formulas not placed for each reason, for a measurement."""
    page = Page()
    page.feed(html)
    page.close()
    if page.formula is not None:
        raise Refused("a formula that does not end")
    if page.open.get("head") or page.silent:
        raise Refused("the head, or another element whose text is not read, does not end")

    def why(reason, count):
        if causes is not None:
            causes[reason] = causes.get(reason, 0) + count
    texts = [compact("".join(t)) for t in page.texts]
    conversion, offsets = compact_with_offsets(text)
    out, not_placed = [], 0
    for first, last in runs(texts):
        formulas = page.formulas[first:last + 1]
        left, right = texts[first], texts[last + 1]
        start = before_anchor(left, conversion) if len(left) >= MIN_ANCHOR and len(formulas) <= MAX_RUN else None
        after = after_anchor(right, conversion) if start is not None and len(right) >= MIN_ANCHOR else None
        if after is None:
            why("too many formulas together" if len(formulas) > MAX_RUN else "too little text beside" if len(left) < MIN_ANCHOR or len(right) < MIN_ANCHOR
                else "words before not found once" if start is None else "words after not found once", len(formulas))
            not_placed += len(formulas)
            continue
        end, stepped = after
        longest = sum(max([len(c)] + [len(t) + 4 for t in tex]) for c, tex, _ in formulas) + sum(map(len, texts[first + 1:last + 1])) + SLACK
        if not start <= end <= start + longest:
            why("words on the two sides too far apart", len(formulas))
            not_placed += len(formulas)
            continue
        gap = conversion[start:end]
        found = readings(gap, formulas, texts[first + 1:last + 1])
        if not found and stepped and gap.endswith(stepped):
            found = readings(gap[:-len(stepped)], formulas, texts[first + 1:last + 1])
        if len(found) != 1:
            why("reads in two ways" if found else "something else between the words", len(formulas))
            not_placed += len(formulas)
            continue
        copies = page.copies[first:last + 1]
        if any(c and kind == "missing" and (left.endswith(c) or right.startswith(c)) for c, (kind, _a, _b) in zip(copies, found[0])):
            why("a hidden formula with a visible copy", len(formulas))
            not_placed += len(formulas)
            continue
        for kind, a, b in found[0]:
            if kind == "missing":
                where = offsets[start + a - 1] + 1
                out.append([kind, where, where])
            elif kind == "flattened":
                out.append([kind, offsets[start + a], offsets[start + b - 1] + 1])
    out.sort(key=lambda m: (m[1], m[2]))
    return {"marks": out, "not_placed": not_placed}


def main():
    signal.signal(signal.SIGALRM, signal.SIG_DFL)   # a launcher may have left it ignored
    signal.alarm(ALARM_SECONDS)
    given = json.load(sys.stdin)
    json.dump(marks(given["html"], given["text"]), sys.stdout)


if __name__ == "__main__":
    main()
