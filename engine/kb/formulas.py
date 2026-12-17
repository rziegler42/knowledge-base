"""Which formulas of a web page did not survive its conversion, and where (plan 2026-12-17-say-where-a-web-pages-formulas-were-lost).

    check(store, book_id, version_id, version, ref, conversion) -> None, NOT_CHECKED or a Checked

`None` is a conversion that is not of a web page. Nothing is stored: the stored page is read, and compared with the conversion's text by
`formulas_child.py` in a process of its own, because the page is hostile input and its markup is otherwise parsed only inside the conversion
sandbox. Every way this can fail is `NOT_CHECKED`, so that a caller shows the text as it would without it."""
import json
import os
import re
import stat
import subprocess
import sys
import threading
import time
from dataclasses import dataclass

from . import convert, convert_html, extract_std, locator
from .store import Store
from .formulas_child import MAX_DEPTH, MAX_FORMULAS  # noqa: F401  (the two limits the child applies, named here with the others)

TOOLS = (convert_html.TRAF_NAME, convert_html.STD_NAME)
MAX_PAGE_BYTES = 8 * 1024 * 1024
MAX_TEXT_BYTES = 4 * 1024 * 1024
MAX_ANSWER_BYTES = 512 * 1024
SECONDS = 2.0
MAX_MARKS = 100
SEARCH_SECONDS = 1.0
SEARCH_PAGE_SECONDS = 0.25   # the most one page gets of a search's second, so that one slow page does not leave the others unchecked
SEARCH_MAX_CHARS = 1_000_000  # a conversion longer than this is not loaded by a search (the time to load it is outside every limit here); a read checks it
SEARCH_GRACE = 0.5           # past the second, how long the command waits for work already begun before it prints without it
MAX_CHILD_MB = 300
RSS_POLL = 0.05
MARKS = {"missing": "[formula missing]", "flattened": "[formula flattened]"}
CHILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "formulas_child.py")
_MATH = re.compile("math", re.IGNORECASE)


@dataclass(frozen=True)
class Checked:
    marks: tuple      # (kind, start, end) in the conversion's text, in order
    not_placed: int


class _NotChecked:
    def __repr__(self):
        return "NOT_CHECKED"


NOT_CHECKED = _NotChecked()


def _page(path):
    """The bytes of the stored page, or None: a plain file within the size bound, not reached through a link."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            return None
        data = f.read(MAX_PAGE_BYTES + 1)
    return None if len(data) > MAX_PAGE_BYTES else data


def _valid(answer, length):
    if not isinstance(answer, dict) or set(answer) != {"marks", "not_placed"}:
        return None
    listed, not_placed = answer["marks"], answer["not_placed"]
    if type(not_placed) is not int or not 0 <= not_placed <= MAX_FORMULAS or not isinstance(listed, list) or len(listed) + not_placed > MAX_FORMULAS:
        return None
    out, last = [], 0
    for mark in listed:
        if not isinstance(mark, list) or len(mark) != 3:
            return None
        kind, start, end = mark
        if type(kind) is not str or kind not in MARKS or type(start) is not int or type(end) is not int or not last <= start <= end <= length:
            return None
        if (start == end) != (kind == "missing"):
            return None
        out.append((kind, start, end))
        last = end
    return Checked(tuple(out), not_placed)


def _rss_kb(pid):
    """The resident memory of a process in kilobytes, or None when it cannot be had. macOS enforces no address-space limit, so the child is watched, as the converters are."""
    try:
        done = subprocess.run(["/bin/ps", "-o", "rss=", "-p", str(pid)], capture_output=True, timeout=1, env={}, check=True)
        return int(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


_live = []   # the children that are running, so that `annotate` can end one that its worker thread left behind


def _ask(given, seconds, until=None):
    """What the child printed for `given`, or None: it failed, took longer than `seconds` (or past the absolute time `until`, on the monotonic clock), or grew past MAX_CHILD_MB and was killed."""
    until = min(time.monotonic() + seconds, until if until is not None else float("inf"))
    with subprocess.Popen([sys.executable, "-I", "-S", CHILD], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={}, cwd=os.sep) as child:
        _live.append(child)
        try:
            while True:
                left = until - time.monotonic()
                if left <= 0:
                    return None
                try:
                    out, _ = child.communicate(given, timeout=min(RSS_POLL, left))
                    return out if child.returncode == 0 else None
                except subprocess.TimeoutExpired:
                    given = None  # it is already on its way
                    used = _rss_kb(child.pid)
                    if child.poll() is None and (used is None or used > MAX_CHILD_MB * 1024):
                        return None
        finally:
            if child.poll() is None:
                child.kill()
            if child in _live:
                _live.remove(child)


def compare(page, text, seconds=SECONDS, until=None):
    """A `Checked` for the bytes of a page and a conversion's text, or NOT_CHECKED."""
    try:
        html = extract_std.decode(page)
        if _MATH.search(html) is None:   # no formula markup. Looked for after decoding: a charset the page chooses can spell the tag in other bytes
            return Checked((), 0)
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            return NOT_CHECKED
        out = _ask(json.dumps({"html": html, "text": text}).encode("ascii"), seconds, until)
        if out is None or len(out) > MAX_ANSWER_BYTES:
            return NOT_CHECKED
        return _valid(json.loads(out), len(text)) or NOT_CHECKED
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        return NOT_CHECKED


def _stored_page(store, book_id, version_id):
    folder = store.payload_dir(book_id, version_id, "original")   # None for a folder that is a link
    if folder is None:
        return None
    bulk = os.path.realpath(store.bulk)
    if not os.path.realpath(folder).startswith(bulk + os.sep):    # a link higher up that leads out of the library
        return None
    return _page(os.path.join(folder, "page.html"))


def check(store, book_id, version_id, version, ref, conversion, seconds=SECONDS, until=None):
    if ref.get("tool") not in TOOLS or version.get("primary") != "page.html":
        return None
    try:
        page = _stored_page(store, book_id, version_id)
    except Exception:
        return NOT_CHECKED
    if page is None:
        return NOT_CHECKED
    return compare(page, conversion.text, seconds, until)


def _of_result(store, result, checked, until):
    book, version_id, ref = result["book_id"], result["version_id"], result["conversion"]
    version = store.read_version(book, version_id)
    if version.get("primary") != "page.html":
        return None
    record = next(r for r in version.get("conversions", []) if {k: r.get(k) for k in ("tool", "version", "generation")} == ref)
    key = (book, version_id, record["payload"])
    if key not in checked:
        page = _stored_page(store, book, version_id)
        if page is None:
            return "not checked"
        if _MATH.search(extract_std.decode(page)) is None:
            return "none"
        chars = record.get("chars")
        if type(chars) is not int or chars > min(MAX_TEXT_BYTES, SEARCH_MAX_CHARS):
            return "not checked"
        conversion = convert.load_conversion(store, book, version_id, record)
        remaining = until - time.monotonic()
        found = check(store, book, version_id, version, ref, conversion, seconds=min(SEARCH_PAGE_SECONDS, remaining), until=until) if remaining > 0 else NOT_CHECKED
        checked[key] = (conversion, found)
    conversion, found = checked[key]
    if found is NOT_CHECKED:
        return "not checked"
    if not found.marks:
        return "none"
    place = locator.resolve(result["locator"], ref, conversion)
    if place["status"] == "not_found":
        return "not checked"
    block = conversion.blocks[place["block"]]
    end = block.start + len(block.text)
    before = len(conversion.text[:block.start].rstrip())
    lost = any(before <= to <= end for _kind, _from, to in found.marks)
    return "lost" if lost else "none"


def annotate(results, seconds=SEARCH_SECONDS):
    """Give each search result from a conversion of a web page the field `formulas`: `lost`, `none` or `not checked`. Search itself reads the index only and this comes after it. The work
    is on a thread of its own, waited for `seconds` and a grace and no longer: a bulk root that is away or does not answer, a page that takes too long and any failure leave `not checked`,
    and the results are printed."""
    web = []
    for result in results:
        try:
            if result["conversion"]["tool"] in TOOLS:
                web.append(result)
        except (KeyError, TypeError):
            continue
    if not web:
        return
    until = time.monotonic() + seconds
    said = {}

    def work():
        store, checked = None, {}
        for n, result in enumerate(web):
            try:
                if time.monotonic() >= until:
                    return
                store = store or Store.open(write=False)
                said[n] = _of_result(store, result, checked, until)
            except Exception:
                said[n] = "not checked"

    worker = threading.Thread(target=work, name="kb-formulas", daemon=True)
    worker.start()
    worker.join(seconds + SEARCH_GRACE)
    for child in list(_live):    # a child that the worker left behind is not left running unwatched
        if child.poll() is None:
            child.kill()
    answered = dict(said)
    for n, result in enumerate(web):
        field = answered.get(n, "not checked")
        if field is not None:
            result["formulas"] = field
