"""The vectors of the themes: one SQLite file in the index root that holds, for every theme of the library, what a search result shows and
a vector for each of up to seven of its texts (`docs/specs/theme.md`, "Search and reading"; the plan `2026-11-12-search-the-themes-by-meaning`).

    theme-vectors.sqlite
      meta      the format, the model as the bridge named it, the name the config gave the model, the dimension, the hash of the document
                prefix the vectors were made with, the date of the build
      themes    one row per theme: its book, version and id, the generation of its card and of its themes, the title of the book (from the
                card), the citation line, the whole theme as JSON (its anchor with its start, end, path and excerpt hash, its parts with
                their marks, its confidence and flags) and the hash of each embedded text
      vectors   one row per (theme, text): the hash of the text the vector was made from, and the vector as little-endian 32-bit floats

The texts embedded for a theme are its summary (in the book's own words), its whole description of five parts as one text (the parts that
have text, in their order, each led by its name), and each of the five parts as a text of its own (problem, method, needs, provides and
limits): up to seven. A part with no text has none, and a theme with no part has no whole description. The needs and the limits are
embedded because the spec agrees that an embedding is dropped only if a test shows that doing so loses nothing.

The file is built from the cards and the themes alone: the store gives the list of active books, their current version and their state,
and for each book `card.read` gives its newest card (a book whose newest card is damaged has no card that can be read, as in the catalog)
and `theme.read` its newest valid generation of themes. No book text, conversion or manifest is opened. A book that is not active, has no
card that can be read, has no themes, or whose themes cannot be read is left out and counted. It is derived and can be thrown away. `build` keeps the vector of a text whose hash, model and document prefix have not
changed, sends every other text (once, however many themes hold it) to the embedding model that the config names for `card-embed`, and
writes a new file in a folder of its own which it renames into place under a lock; a bounded build over a usable file patches a clone of it
there instead, writing only the rows that change (`_patch`). A build does not reuse a file that this engine did not
make, that is damaged or of another format, or that was made for another model, dimension or document prefix: it makes every vector and
replaces the file when it is whole, and says so (`replaced`). A search refuses such a file.

Vectors are model output, so they are checked when they are made (`models.embed`) and again when they are read: the right length, finite
numbers and not all zeros. A theme read from the file is checked as a theme is (`theme.check_theme`), anchor included.

The citation line is the card's (`catalog.citation_of`) with the section of the theme's anchor and the language, which no card or theme
records, so it says `Language: not recorded`."""
import copy
import ctypes
import errno
import fcntl
import json
import math
import os
import re
import shutil
import sqlite3
import stat
import struct
import tempfile
import time
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

from . import KbError, card, catalog, ids, models, textutil, theme, themeextract, vectors
from . import read as reading
from . import search as fulltext  # the limits of a result and the marker of untrusted text: the same as the search of the text

INDEX_FILE = "theme-vectors.sqlite"
LOCK_FILE = "theme-vectors.lock"
BUILD_PREFIX = ".theme-vectors-build-"   # the folders in which a build is made; a killed build leaves one, and the next removes it
FORMAT = 2   # 1 stored citation lines that kept the query and the fragment of an address (they are the card's, `catalog.citation_of`)
COMMAND = "python3 -m kb theme-vectors"
FIELDS = ("summary", "description", "problem", "method", "needs", "provides", "limits")
DEFAULT_PER_BOOK = 2   # the most themes of one book that a page of a search holds, unless the caller says another number (0: no limit)
LANGUAGE = "Language: not recorded"
MAX_SECTIONS, MAX_SECTION_CHARS, MAX_CITATION = 8, 100, 4000
_META_KEYS = ("format", "model", "configured", "dimension", "built", "document_prefix_sha256")
_THEME_COLUMNS = ["book_id", "version_id", "theme_id", "card_generation", "theme_generation", "book_title", "citation", "theme", "hashes"]
_VECTOR_COLUMNS = ["book_id", "version_id", "theme_id", "field", "text_sha256", "vector"]
_SCHEMA = (
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE themes (book_id TEXT NOT NULL, version_id TEXT NOT NULL, theme_id TEXT NOT NULL, card_generation INTEGER NOT NULL, "
    "theme_generation INTEGER NOT NULL, book_title TEXT NOT NULL, citation TEXT NOT NULL, theme TEXT NOT NULL, hashes TEXT NOT NULL, "
    "PRIMARY KEY (book_id, version_id, theme_id))",
    "CREATE TABLE vectors (book_id TEXT NOT NULL, version_id TEXT NOT NULL, theme_id TEXT NOT NULL, field TEXT NOT NULL, "
    "text_sha256 TEXT NOT NULL, vector BLOB NOT NULL, PRIMARY KEY (book_id, version_id, theme_id, field))",
)
_HEX = set("0123456789abcdef")
_DIMENSION = re.compile(r"[0-9]{1,4}")
_BUILT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+00:00")   # the time as the build writes it (UTC, to the second)
_VERSION = re.compile(r"v[1-9][0-9]{0,5}")
_THEME_ID = theme._ID   # the ids a theme may have, as the form of a theme says (the engine makes t1, t2 and so on)
_SECTION_DROP = str.maketrans("", "", '"[]>\\')   # the characters with which a heading could close the brackets or the quotation marks of a line
_AGAIN = f"run `{COMMAND}` to build it again"


def path_of(index_root):
    return os.path.join(index_root, INDEX_FILE)


def sha256(text):
    return vectors.sha256(text)


class Busy(KbError):
    """Another writer holds the lock of the file of theme vectors, and still did after the wait; or, for a patch, the file is locked or busy,
    or was written by another process since it was read."""


@contextmanager
def lock(index_root, wait=None):
    """Hold the writers' lock on the file of theme vectors. Waits up to `wait` seconds for another writer (the catalog's wait, two minutes, when none is given; none at all
    for 0), then refuses (`Busy`). A caller that has a time to keep gives a short one: no stop is looked at while the lock is waited for."""
    path = os.path.join(index_root, LOCK_FILE)
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        raise KbError(f"the lock of the theme vectors cannot be opened ({e.strerror})") from None
    try:
        deadline = time.monotonic() + (catalog.LOCK_WAIT if wait is None else wait)
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise Busy("the theme vectors are being written by another process; try again when it has finished") from None
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)  # closing it lets go of the lock


def unpack(blob, dimension):
    """The numbers of a stored vector, or a refusal if it is not a vector of `dimension` finite numbers that are not all zero."""
    if not isinstance(blob, bytes) or len(blob) != 4 * dimension:
        raise KbError(f"the file of theme vectors holds a vector that is not of the dimension {dimension}: {_AGAIN}")
    numbers = list(struct.unpack(f"<{dimension}f", blob))
    if not all(x == x and abs(x) != float("inf") for x in numbers) or not any(numbers):
        raise KbError(f"the file of theme vectors holds a vector that is not finite or is all zeros: {_AGAIN}")
    return numbers


def connect(path, create=False, readonly=False):
    """The file at `path`, checked: a database of this engine's shape that holds nothing else, and not a link. A file that is not, or is
    missing, is a refusal that says what to do. `readonly` opens it so that nothing can be written or replayed."""
    if not create and (not os.path.lexists(path) or os.path.islink(path) or not os.path.isfile(path)):
        raise KbError(f"there is no file of theme vectors yet: run `{COMMAND}` to build one")
    try:
        target = Path(path).as_uri() + "?mode=ro" if readonly else path
    except (ValueError, UnicodeError):
        raise KbError("the path of the file of theme vectors cannot be opened as a file") from None
    try:
        conn = sqlite3.connect(target, timeout=5 if readonly else 30, uri=readonly)
        try:
            if create:
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
                conn.commit()
            else:
                _check_shape(conn)
        except BaseException:
            conn.close()
            raise
        return conn
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be opened ({e}): {_AGAIN}") from None


def _check_shape(conn):
    if conn.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
        raise KbError(f"the file of theme vectors is not in the shape this version of the engine writes: {_AGAIN}")
    objects = conn.execute("SELECT type, name FROM sqlite_master").fetchall()
    if any(kind in ("trigger", "view") for kind, _ in objects):
        raise KbError(f"the file of theme vectors holds a trigger or a view this engine did not put there: {_AGAIN}")
    if {name for kind, name in objects if kind == "table"} != {"meta", "themes", "vectors"}:
        raise KbError(f"the tables of the file of theme vectors are not the ones this version of the engine writes: {_AGAIN}")
    for table, columns in (("themes", _THEME_COLUMNS), ("vectors", _VECTOR_COLUMNS), ("meta", ["key", "value"])):
        if [r[1] for r in conn.execute(f"PRAGMA table_info({table})")] != columns:
            raise KbError(f"the tables of the file of theme vectors are not the ones this version of the engine writes: {_AGAIN}")


def _meta(conn):
    try:
        rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be read ({e}): {_AGAIN}") from None
    if (set(rows) != set(_META_KEYS) or not all(isinstance(v, str) for v in rows.values()) or rows["format"] != str(FORMAT)
            or not _DIMENSION.fullmatch(rows["dimension"]) or not 1 <= int(rows["dimension"]) <= models.MAX_DIMENSION
            or not models._valid_model(rows["model"]) or not models._valid_model(rows["configured"]) or not _BUILT.fullmatch(rows["built"])
            or len(rows["document_prefix_sha256"]) != 64 or set(rows["document_prefix_sha256"]) - _HEX):
        raise KbError(f"the file of theme vectors does not say which model made it: {_AGAIN}")
    return rows


def check_entry(conn, entry):
    """Refuse a file made for another model or dimension, or with another document prefix, than the embedding entry that is set (`entry`
    as `models.registry` gives it). Returns the meta of the file."""
    rows = _meta(conn)
    if (rows["configured"] != entry["model"] or int(rows["dimension"]) != entry["dimension"]
            or rows["document_prefix_sha256"] != vectors.prefix_hash(entry)):
        raise KbError(f"the file of theme vectors was made for another model, dimension or document prefix than the ones set in the config: "
                      f"{_AGAIN}")
    return rows


def read_themes(conn):
    """The themes of the file, each checked: `[{book_id, version_id, theme_id, card_generation, theme_generation, book_title, citation, theme,
    hashes}]`, `theme` as the theme was filed (checked as a theme is, its anchor included) and `hashes` the sha256 of each embedded text by field.
    A row that is not what this engine writes is a refusal."""
    out = []
    try:
        rows = conn.execute("SELECT book_id, version_id, theme_id, card_generation, theme_generation, book_title, citation, theme, hashes "
                            "FROM themes ORDER BY book_id, version_id, theme_id").fetchall()
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be read ({e}): {_AGAIN}") from None
    bad = KbError(f"the file of theme vectors holds a row that is not what this engine writes: {_AGAIN}")
    for book_id, version_id, theme_id, cg, tg, title, citation, blob, hashes in rows:
        try:
            ids.check_id(book_id)
        except KbError:
            raise bad from None
        if (not isinstance(version_id, str) or not _VERSION.fullmatch(version_id) or not isinstance(theme_id, str) or not _THEME_ID.fullmatch(theme_id)
                or type(cg) is not int or cg < 1 or type(tg) is not int or tg < 1 or not isinstance(title, str) or not title or len(title) > 400
                or not isinstance(citation, str) or not citation or len(citation) > MAX_CITATION or not isinstance(blob, str)
                or not isinstance(hashes, str)
                or textutil.title(title, len(title)) != title or textutil.clean(citation, len(citation)) != citation):
            raise bad   # a title that is not clean or holds the words of a marker, or a line that is not clean, is not what the engine wrote
        try:
            made = json.loads(blob)
            by_field = json.loads(hashes)
            theme.check_theme(made, book_id, version_id)
        except (ValueError, RecursionError, KbError):
            raise bad from None
        if (made["id"] != theme_id or not isinstance(by_field, dict) or not by_field or set(by_field) - set(FIELDS)
                or not all(isinstance(h, str) and len(h) == 64 and not set(h) - _HEX for h in by_field.values())
                or by_field != {field: sha256(text) for field, text in texts_of(made).items()}):
            raise bad   # the hashes of the row are those of the texts of the theme it holds
        out.append({"book_id": book_id, "version_id": version_id, "theme_id": theme_id, "card_generation": cg, "theme_generation": tg,
                    "book_title": title, "citation": citation, "theme": made, "hashes": by_field})
    return out


def _check_vector_key(book_id, version_id, theme_id, field, sha):
    """Refuse a row of vectors whose key or hash is not what this engine writes."""
    if (not isinstance(book_id, str) or not ids._ID.fullmatch(book_id) or not isinstance(version_id, str) or not _VERSION.fullmatch(version_id)
            or not isinstance(theme_id, str) or not _THEME_ID.fullmatch(theme_id) or field not in FIELDS
            or not isinstance(sha, str) or len(sha) != 64 or set(sha) - _HEX):
        raise KbError(f"the file of theme vectors holds a row that is not what this engine writes: {_AGAIN}")


def check_vector_rows(conn):
    """Refuse the file if a row of its vectors is not what this engine writes, reading no vector (only the key and the hash of each row)."""
    try:
        for book_id, version_id, theme_id, field, sha in conn.execute("SELECT book_id, version_id, theme_id, field, text_sha256 FROM vectors"):
            _check_vector_key(book_id, version_id, theme_id, field, sha)
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be read ({e}): {_AGAIN}") from None


def iter_vectors(conn, dimension, lenient=False, ordered=True, raw=False):
    """The vectors of the file one at a time, each checked: `{book_id, version_id, theme_id, field, text_sha256, vector}`, vector as a list of
    floats that lives only until the next row is asked for. A row that is not what this engine writes is a refusal. So is a vector that is not
    of `dimension` finite numbers that are not all zero, unless `lenient`: then its `vector` is `None`, and the caller leaves the row out and
    counts it. The rows come by key, unless `ordered` is false (then in the order the file holds them). The connection stays in use until the
    last row is taken. With `raw` the vector is given as its stored bytes, checked only for being bytes of the right length: the caller checks
    the numbers (that they are finite and not all zero), as the search with numpy does a block at a time; it needs `lenient`."""
    if raw and not lenient:
        raise ValueError("the vectors are given as bytes only to a caller that checks and counts them (lenient)")
    order = " ORDER BY book_id, version_id, theme_id, field" if ordered else ""
    try:
        for book_id, version_id, theme_id, field, sha, blob in conn.execute(
                f"SELECT book_id, version_id, theme_id, field, text_sha256, vector FROM vectors{order}"):
            _check_vector_key(book_id, version_id, theme_id, field, sha)
            if raw:
                vector = blob if isinstance(blob, bytes) and len(blob) == 4 * dimension else None
                yield {"book_id": book_id, "version_id": version_id, "theme_id": theme_id, "field": field, "text_sha256": sha, "vector": vector}
                continue
            try:
                vector = unpack(blob, dimension)
            except KbError:
                if not lenient:
                    raise
                vector = None
            yield {"book_id": book_id, "version_id": version_id, "theme_id": theme_id, "field": field, "text_sha256": sha, "vector": vector}
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be read ({e}): {_AGAIN}") from None


def read_vectors(conn, dimension, lenient=False):
    """Every vector of the file as a list (`iter_vectors` taken whole): it holds all of them in memory, which the search does not."""
    return list(iter_vectors(conn, dimension, lenient=lenient))


def citation_line(base, path):
    """The citation line of a theme: the card's line (`base`), the section of the theme's anchor, and the language. A heading is untrusted
    text: it is cleaned, cut, and has the characters that could close the brackets or the quotation marks taken out, so that it cannot
    imitate the rest of the line or a level of its own (`>` joins the headings); at most MAX_SECTIONS headings are named. What is left of a
    heading is text between brackets, and a reader of the line must take it as such."""
    names = []
    for part in list(path)[:MAX_SECTIONS]:
        name = textutil.clean(textutil.title(part, MAX_SECTION_CHARS).translate(_SECTION_DROP), MAX_SECTION_CHARS) if isinstance(part, str) else ""
        if name:
            names.append(name)
    joined = " > ".join(names)
    if joined and not textutil.title(joined, len(joined)):   # headings that are clean on their own can hold the words of a marker together
        joined = card.WITHHELD
    section = f" Section [{joined}]." if names else ""
    return textutil.clean(f"{base}.{section} {LANGUAGE}", MAX_CITATION)   # the line is clean as a whole, as `read_themes` requires of it


def texts_of(made):
    """`{field: text}` for the texts of a theme that are embedded: the summary, the whole description (the parts that have text, in their
    order, each led by its name) and each part that has text."""
    out = {}
    if made["summary"].strip():
        out["summary"] = made["summary"]
    parts = {name: made["neutral"][name]["text"] for name in theme.PARTS if made["neutral"][name]["text"].strip()}
    if parts:
        out["description"] = "\n".join(f"{name}: {parts[name]}" for name in theme.PARTS if name in parts)
    out.update(parts)
    return out


def _library(store):
    """`(books, counts)`: for each active book that has a card and themes that can be read, the card's title and generation, its citation line
    base, and the newest valid generation of themes; and the counts of what was left out. Only the list of books, their state and current
    version, the newest card and the newest generation of themes are read."""
    counts = {"books": 0, "inactive": 0, "no_card": 0, "no_themes": 0, "unreadable": 0}
    books = []
    for book_id in store.list_books():
        counts["books"] += 1
        try:
            book = store.read_book(book_id)
        except KbError:
            counts["unreadable"] += 1
            continue
        if book.get("state") != "active":
            counts["inactive"] += 1
            continue
        version_id = book.get("current_version")
        if not isinstance(version_id, str):
            counts["no_card"] += 1   # a book with no version has no card
            continue
        try:
            card_generation, made_card = card.read(store, book_id, version_id)
        except KbError:
            counts["no_card"] += 1
            continue
        made_card = card.with_book_title(store, made_card, book)   # a card made with no title gives its book's title now, as the catalog stores it
        try:
            if not theme.generations(store, book_id, version_id):
                counts["no_themes"] += 1
                continue
            theme_generation, generation = theme.read(store, book_id, version_id)
        except KbError:
            counts["unreadable"] += 1
            continue
        title = textutil.title(made_card["title"], 200) or "untitled"
        base = catalog.citation_of(made_card)
        kept = [(made, texts_of(made)) for made in generation["themes"]]   # a text is clean (no lone surrogate): theme.read refused a theme that is not
        books.append({"book_id": book_id, "version_id": version_id, "card_generation": card_generation, "theme_generation": theme_generation,
                      "title": title, "citation_base": base, "themes": kept})
    return books, counts


def _old_vectors(path, entry):
    """`(vectors, model, reason)`: the vectors of the existing file that may be kept, as `{sha256 of the text: the bytes of the vector as stored}` (checked, and not held as numbers), the model the file says
    made them, and why there are none (`None` when there is no file, or the file is good). A file that is not this engine's, is damaged, or is
    for another model, dimension or prefix gives no vectors and a reason: the build replaces it."""
    if not os.path.lexists(path):
        return {}, None, None
    try:
        with closing(connect(path, readonly=True)) as conn:
            meta = check_entry(conn, entry)
            kept = {}
            for sha, blob in conn.execute("SELECT text_sha256, vector FROM vectors"):
                try:
                    unpack(blob, entry["dimension"])   # checked, and its numbers let go: what is kept is the bytes it is stored in
                except KbError:
                    continue  # a damaged vector is not kept; it is made again
                kept[sha] = blob
            return kept, meta["model"], None
    except (KbError, sqlite3.Error) as e:
        return {}, None, textutil.clean(str(e), 160) or "the file cannot be used"


def _clean_leftovers(index_root):
    """Remove what an earlier build that was killed left, under the lock: a folder, a file or a link whose name begins with BUILD_PREFIX.
    A link is removed as a link, and its target is never entered or removed; nothing else in the index root is touched."""
    try:
        names = os.listdir(index_root)
    except OSError as e:
        raise KbError(f"the index folder cannot be read ({e.strerror})") from None
    for name in names:
        if not name.startswith(BUILD_PREFIX):
            continue
        path = os.path.join(index_root, name)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as e:
            raise KbError(f"a leftover of an earlier build is in the way and cannot be removed ({e.strerror}): {path}") from None


def _plan_build(store, cfg, again):
    """What a build would do, with nothing sent and nothing written: the name and entry of the embedding model, the index root, the books of the library with their themes and the
    counts of what was left out, the vectors of the old file that may be kept (`old`, as `_old_vectors` gives them, with the model and the reason it gives), the texts that have no
    vector (`todo`, sha256 to text, in the order the texts first come, each once) and whether any vector of the old file is kept."""
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    store._guard()  # the library's marker and device: an unmounted drive must not give an empty file
    index_root = store.cfg["index_root"]
    final = path_of(index_root)
    books, counts = _library(store)
    old, old_model, reason = _old_vectors(final, entry)
    if again:
        old = {}  # every vector is made again
    todo, keeps = {}, False   # sha256 -> text, in the order the texts first come; whether any vector of the old file is kept
    for book in books:
        for made, texts in book["themes"]:
            for text in texts.values():
                sha = sha256(text)
                if sha in old:
                    keeps = True
                elif sha not in todo:
                    todo[sha] = text
    return {"name": name, "entry": entry, "index_root": index_root, "final": final, "books": books, "counts": counts, "old": old, "old_model": old_model, "reason": reason,
            "todo": todo, "keeps": keeps}


def _stored_hashes(path, entry):
    """The hashes of the texts that have a stored vector of the right type and length in the file at `path`, read from the hashes and the
    type and length of each vector and never from its bytes (the plan
    `2026-12-31-count-the-theme-texts-that-wait-from-their-hashes-so-the-weave-gets-its-turn`, Increment A). The file is checked as
    `_old_vectors` checks it; a file that is missing, refused or of another model, dimension or prefix, and a database error, give none. A
    vector of the right length whose numbers are not finite or are all zero is among them: the rewrite finds it and makes it again, and a patch
    keeps it unless it copies it."""
    if not os.path.lexists(path):
        return set()
    try:
        with closing(connect(path, readonly=True)) as conn:
            check_entry(conn, entry)
            size = 4 * entry["dimension"]
            return {sha for (sha,) in conn.execute(
                "SELECT text_sha256 FROM vectors WHERE typeof(vector) = 'blob' AND length(vector) = ?", (size,))}
    except (KbError, sqlite3.Error):
        return set()


def waiting_texts(store, cfg, again=False):
    """How many texts have no usable vector in the file (each text once): the work a build would do. Reads the library and the hashes of
    the file, not its vectors (`_stored_hashes`), and sends nothing."""
    if type(again) is not bool:
        raise KbError("again is true or false")
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    store._guard()  # the library's marker and device: an unmounted drive must not give an empty count
    books, _ = _library(store)
    stored = set() if again else _stored_hashes(path_of(store.cfg["index_root"]), entry)
    waiting = set()
    for book in books:
        for _, texts in book["themes"]:
            for text in texts.values():
                sha = sha256(text)
                if sha not in stored:
                    waiting.add(sha)
    return len(waiting)


def _batch(books, old, max_texts):
    """`(books, todo)` narrowed to whole themes that fit `max_texts` texts to send: the themes in the order of the library, a theme taken when the texts it still needs (those that are not
    in `old` and not already taken for an earlier theme of the batch) fit what is left, and left out, whole, when they do not, so that the next themes still go on. A theme that needs no new
    text is always taken. A book with no theme taken is left out. `todo` is the texts taken, each once."""
    taken, narrowed = {}, []
    for book in books:
        kept = []
        for made, texts in book["themes"]:
            need = {}
            for text in texts.values():
                sha = sha256(text)
                if sha not in old and sha not in taken:
                    need[sha] = text
            if len(taken) + len(need) <= max_texts:
                taken.update(need)
                kept.append((made, texts))
        if kept:
            narrowed.append({**book, "themes": kept})
    return narrowed, taken


CLONE_NOFOLLOW = 0x0001   # clonefile(2): a link at the source is cloned as a link, never followed (the patch then refuses it as a file that is not this engine's)
COPY_CHUNK = 1 << 20      # the bytes read at a time when the clone falls back to a copy
_SYSTEM_LIBRARY = "/usr/lib/libSystem.B.dylib"
_NOT_CLONABLE = {errno.ENOTSUP, errno.EXDEV, errno.ENOSYS, getattr(errno, "EOPNOTSUPP", errno.ENOTSUP)}


def _system_clonefile():
    """The system's `clonefile`, or None where there is none (not macOS, or a library without it). Tests replace it."""
    try:
        function = ctypes.CDLL(_SYSTEM_LIBRARY, use_errno=True).clonefile
    except (OSError, AttributeError):
        return None
    function.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32)
    function.restype = ctypes.c_int
    return function


def _clone(src, dst):
    """Make `dst`, a new name in the build's own folder, a copy of the file at `src`: an APFS clone, which copies no data, where the system
    has `clonefile` and the volume takes it, and otherwise a copy of the bytes. A link at `src` is never followed (`CLONE_NOFOLLOW`, and
    `O_NOFOLLOW` for the copy). `dst` is left at mode 600. Returns `"clone"` or `"copy"`; an error is an `OSError`."""
    clonefile = _system_clonefile()
    if clonefile is not None:
        if clonefile(os.fsencode(src), os.fsencode(dst), CLONE_NOFOLLOW) == 0:
            os.chmod(dst, 0o600, follow_symlinks=False)
            return "clone"
        code = ctypes.get_errno()
        if code not in _NOT_CLONABLE:
            raise OSError(code, os.strerror(code))
    source = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        target = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            while True:
                chunk = os.read(source, COPY_CHUNK)
                if not chunk:
                    break
                view = memoryview(chunk)
                while view:
                    view = view[os.write(target, view):]
            os.fsync(target)
        finally:
            os.close(target)
    finally:
        os.close(source)
    return "copy"


def _file_identity(path):
    """`(device, inode, size, modification time)` of the file at `path`, not following a link, or None when there is none. Every writer of the
    file takes the writers' lock and puts a new file in place, so a file whose identity is the same under the lock as at the build's read has had
    no writer since."""
    try:
        info = os.lstat(path)
    except OSError:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _built_of(path):
    """The `built` of the meta of the file at `path`, or None when it cannot be read."""
    try:
        with closing(connect(path, readonly=True)) as conn:
            return dict(conn.execute("SELECT key, value FROM meta").fetchall()).get("built")
    except (KbError, sqlite3.Error):
        return None


def _is_busy(error):
    """True when an error of the database says it is locked or busy, which is another process at work and not a file that cannot be used."""
    text = str(error).casefold()
    return "database is locked" in text or "database table is locked" in text or "database is busy" in text


def _theme_rows(book, made_theme, texts):
    """The row of the themes table and the hashes by field that a build writes for one theme of a book of the library."""
    hashes = {field: sha256(text) for field, text in texts.items()}
    return ((book["book_id"], book["version_id"], made_theme["id"], book["card_generation"], book["theme_generation"], book["title"],
             citation_line(book["citation_base"], made_theme["anchor"]["path"]), json.dumps(made_theme, sort_keys=True),
             json.dumps(hashes, sort_keys=True)), hashes)


def _read_for_patch(store, final, entry, max_texts):
    """What a patch needs, read before any call and without the lock, with the file open for the whole read: its meta, the key, hash, type and
    length of each stored vector (never its bytes, but those of the kept vectors the batch will copy), its theme rows, the library, and the
    batch for `max_texts`. None when the file cannot be patched (missing, a link, not this engine's, damaged, for another model, dimension or
    prefix, or holding a row this engine does not write): the rewrite then replaces it. A file that is locked or busy, or whose identity is
    not the same after the read as before it, is `Busy`, never None, so that no rewrite holding one batch takes its place."""
    before = _file_identity(final)
    if before is None:
        return None
    try:
        if not stat.S_ISREG(os.lstat(final).st_mode):
            return None
    except OSError:
        return None
    size = 4 * entry["dimension"]
    try:
        with closing(connect(final, readonly=True)) as conn:
            meta = check_entry(conn, entry)
            stored_vectors, usable = {}, {}     # (book, version, theme) -> {field: (rowid, sha, usable)}; sha -> rowid of a usable row
            for rowid, book_id, version_id, theme_id, field, sha, kind, length in conn.execute(
                    "SELECT rowid, book_id, version_id, theme_id, field, text_sha256, typeof(vector), length(vector) FROM vectors"):
                _check_vector_key(book_id, version_id, theme_id, field, sha)
                good = kind == "blob" and length == size
                stored_vectors.setdefault((book_id, version_id, theme_id), {})[field] = (rowid, sha, good)
                if good:
                    usable.setdefault(sha, rowid)
            stored_themes = {(r[0], r[1], r[2]): tuple(r) for r in conn.execute(
                "SELECT book_id, version_id, theme_id, card_generation, theme_generation, book_title, citation, theme, hashes FROM themes")}
            books, counts = _library(store)
            wanted = []                          # (key, row, hashes, texts), in the order of the library
            for book in books:
                for made_theme, texts in book["themes"]:
                    theme_row, hashes = _theme_rows(book, made_theme, texts)
                    wanted.append(((book["book_id"], book["version_id"], made_theme["id"]), theme_row, hashes, texts))
            present, candidates = set(), []
            for key, theme_row, hashes, texts in wanted:
                fields = stored_vectors.get(key, {})
                if (stored_themes.get(key) == theme_row and set(fields) == set(hashes)
                        and all(fields[f][1] == hashes[f] and fields[f][2] for f in hashes)):
                    present.add(key)             # in the file as a whole build would write it: left as it is
                else:
                    candidates.append((key, theme_row, hashes, texts))
            waiting = len({sha for _, _, hashes, _ in wanted for sha in hashes.values() if sha not in usable})
            taken, todo, kept_bytes = _batch_for_patch(conn, candidates, usable, entry["dimension"], max_texts)
    except Busy:
        raise
    except (KbError, sqlite3.Error) as e:
        if _is_busy(e):
            raise Busy("the file of theme vectors is busy; try again when the other process has finished") from None
        return None
    if _file_identity(final) != before or _built_of(final) != meta["built"]:
        raise Busy("the file of theme vectors changed while it was read; try again")
    return {"before": before, "meta": meta, "counts": counts, "stored_vectors": stored_vectors, "stored_themes": stored_themes,
            "present": present, "waiting": waiting, "taken": taken, "todo": todo, "kept_bytes": kept_bytes}


def _batch_for_patch(conn, candidates, usable, dimension, max_texts):
    """`(taken, todo, kept_bytes)`: the candidate themes that fit `max_texts` texts to send, in order and whole (a theme that needs no new text
    is always taken), the texts to send, and the bytes of the kept vectors the taken themes need, read by rowid and checked. A text whose
    stored vector fails the check is sent instead, and the batch is made again with it."""
    bad, kept_bytes = set(), {}
    while True:
        taken, todo = [], {}
        for key, theme_row, hashes, texts in candidates:
            need = {}
            for field, text in texts.items():
                sha = hashes[field]
                if (sha not in usable or sha in bad) and sha not in todo:
                    need[sha] = text
            if len(todo) + len(need) <= max_texts:
                todo.update(need)
                taken.append((key, theme_row, hashes))
        wanted = sorted({sha for _, _, hashes in taken for sha in hashes.values() if sha in usable and sha not in bad and sha not in kept_bytes})
        fresh_bad = False
        for start in range(0, len(wanted), 500):
            part = wanted[start:start + 500]
            rowids = [usable[sha] for sha in part]
            blobs = dict(conn.execute(f"SELECT rowid, vector FROM vectors WHERE rowid IN ({','.join('?' * len(rowids))})", rowids).fetchall())
            for sha, rowid in zip(part, rowids):
                blob = blobs.get(rowid)
                try:
                    unpack(blob, dimension)
                    kept_bytes[sha] = blob
                except KbError:
                    bad.add(sha)
                    fresh_bad = True
        if not fresh_bad:
            return taken, todo, kept_bytes


def _patch(store, cfg, name, entry, index_root, final, max_texts, least, stop, launcher, root, group, lock_wait):
    """A bounded build over a usable file (plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment A): the batch's
    texts are embedded, then, under the lock, a private clone of the file is patched in one transaction and renamed into place, so that a
    reader's open connection keeps the whole file it opened and a build that is killed leaves only its own folder. Returns the result, or None
    when the file cannot be patched, and the caller rewrites it."""
    try:                                                              # what a killed build left is removed first, when no other writer holds the lock
        with lock(index_root, wait=0):
            _clean_leftovers(index_root)
    except Busy:
        pass
    read = _read_for_patch(store, final, entry, max_texts)
    if read is None:
        return None
    meta, present, taken, todo = read["meta"], read["present"], read["taken"], read["todo"]
    taken_keys = {key for key, _, _ in taken}
    final_keys = present | taken_keys
    doomed_themes = [key for key in read["stored_themes"] if key not in final_keys or key in taken_keys]
    doomed_vectors = [(rowid,) for key, fields in read["stored_vectors"].items() if key not in final_keys or key in taken_keys
                      for rowid, _, _ in fields.values()]
    kept_present = sum(len(read["stored_vectors"].get(key, {})) for key in present)
    base = {**read["counts"], "waiting": read["waiting"], "patched": True, "replaced": False, "dimension": entry["dimension"], "model": meta["model"],
            "copied": None, "written": False, "limited": False}
    if least is not None and max_texts < min(least, read["waiting"]):
        return {**base, "themes": len(present), "built": len({key[0] for key in present}), "vectors": kept_present, "kept": kept_present,
                "made": 0, "texts_sent": 0, "limited": True}
    made_vectors, made_model = {}, None
    copying = {sha for _, _, hashes in taken for sha in hashes.values() if sha not in todo}
    keeps = bool(kept_present or copying)                              # as in the rewrite: a model other than the one of the kept vectors is refused
    items = list(todo.items())
    per = max(1, models.MAX_EMBED_NUMBERS // entry["dimension"])
    if group is not None:
        per = min(per, group)
    for start in range(0, len(items), per):
        if stop is not None and stop():
            raise themeextract.Cut()
        group_items = items[start:start + per]
        got = models.embed(cfg, name, [t for _, t in group_items], launcher=launcher, root=root, kind="document")
        if keeps and got["model"] != meta["model"]:
            raise KbError(f"the model the bridge reports ({textutil.clean(got['model'], 60)}) is not the one that made the vectors that "
                          f"are kept ({textutil.clean(meta['model'], 60)}); run `{COMMAND} --again` to make every vector again")
        if made_model is not None and got["model"] != made_model:
            raise KbError("the model that the bridge reported changed between the chunks of one build")
        made_model = got["model"]
        made_vectors.update({sha: vectors.pack(vec) for (sha, _), vec in zip(group_items, got["vectors"])})
    theme_rows, vector_rows, made = [], [], 0
    for key, theme_row, hashes in taken:
        theme_rows.append(theme_row)
        for field, sha in hashes.items():
            if sha in made_vectors:
                blob, made = made_vectors[sha], made + 1
            else:
                blob = read["kept_bytes"][sha]
            vector_rows.append((key[0], key[1], key[2], field, sha, blob))
    total = kept_present + len(vector_rows)
    done = {**base, "themes": len(final_keys), "built": len({key[0] for key in final_keys}), "vectors": total, "kept": total - made, "made": made,
            "texts_sent": len(todo)}
    if not doomed_themes and not doomed_vectors and not theme_rows:
        return done                                                   # nothing changes: nothing is written, and `built` stays as it was
    if stop is not None and stop():                                   # after the last call, and for a patch that sends nothing
        raise themeextract.Cut()
    model = made_model or (meta["model"] if keeps else entry["model"])
    done["model"] = model
    new_meta = {"format": str(FORMAT), "model": model, "configured": entry["model"], "dimension": str(entry["dimension"]),
                "document_prefix_sha256": vectors.prefix_hash(entry), "built": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    how = None
    with lock(index_root, wait=lock_wait):
        folder = None
        try:
            if stop is not None and stop():                           # the wait for the lock may have passed the caller's time
                raise themeextract.Cut()
            if _file_identity(final) != read["before"] or _built_of(final) != meta["built"]:
                raise Busy("the file of theme vectors was written by another process since it was read; try again")
            _clean_leftovers(index_root)
            # as in the rewrite: a folder private to the owner, with a name no one can know before it is made
            folder = tempfile.mkdtemp(prefix=BUILD_PREFIX, dir=index_root)
            identity = vectors._identity(folder)
            fresh = os.path.join(folder, INDEX_FILE)
            how = _clone(final, fresh)
            with closing(connect(fresh)) as conn:
                conn.executemany("DELETE FROM themes WHERE book_id = ? AND version_id = ? AND theme_id = ?", doomed_themes)
                conn.executemany("DELETE FROM vectors WHERE rowid = ?", doomed_vectors)
                conn.executemany("INSERT INTO themes (book_id, version_id, theme_id, card_generation, theme_generation, book_title, citation, theme, hashes) "
                                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", theme_rows)
                conn.executemany("INSERT INTO vectors (book_id, version_id, theme_id, field, text_sha256, vector) VALUES (?, ?, ?, ?, ?, ?)", vector_rows)
                conn.execute("DELETE FROM meta")
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", sorted(new_meta.items()))
                conn.commit()                                         # one transaction: the module's connection begins it at the first write
            store._guard()
            if vectors._identity(folder) != identity:
                raise KbError("the folder in which the file of theme vectors was patched is not the one that was made; nothing was put in place")
            if stop is not None and stop():                           # the last look before the file is put in place
                raise themeextract.Cut()
            for stale in (final + "-journal", final + "-wal", final + "-shm"):
                vectors._remove(stale, "a file of the old theme vectors")
            os.replace(fresh, final)
        except sqlite3.Error as e:
            raise KbError(f"the file of theme vectors could not be written ({e})") from None
        except OSError as e:
            raise KbError(f"the file of theme vectors could not be written ({e.strerror or 'error'})") from None
        finally:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
    return {**done, "copied": how, "written": True}


def build(store, cfg, again=False, launcher=None, root=None, stop=None, max_texts=None, group=None, lock_wait=None, least=None):
    """Build the file of theme vectors again from the cards and the themes and put it in place of the old one. Returns the counts: the books
    listed (`books`), those left out (`inactive`, `no_card`, `no_themes`, `unreadable`) and built (`built`, so that `books` is their sum), the themes built (`themes`),
    the vectors in the file, the vectors `kept` from the old file and `made` now, the texts sent (`texts_sent`, each once), the model the
    bridge reported, the dimension and whether the old file was not usable (another format, model, dimension or document prefix, or damaged)
    and so `replaced`. With `again`, every vector is made again. Refused: model work off, no `card-embed` set in the config, a model that the
    bridge reports as another than the one that made the vectors that are kept, a library that is not there. A failure leaves the old file
    as it was. Only the text of the embedded fields is sent. The cards and themes and the old file are read before the models are called,
    and the lock is taken only to write.

    Three arguments bound the work, for a caller that has a time to keep (the idle window of the crawl); with none of them the build is as it was. `max_texts` sends at most that many
    texts, of whole themes only (`_batch`), and writes a file that holds every theme already embedded and the themes of the batch, so that a backlog is worked off over several
    builds and a theme is never written in part (the counts of the books are then of those in the file). `group` sends at most that many texts in one call, so that a stop is looked at
    about as often as a call takes. `stop` is a function that says true when the caller wants no more calls: it is looked at before each call, and a stop raises
    `themeextract.Cut` with the call not made and nothing written, so that the old file is as it was. `lock_wait` is the seconds to wait for the lock at the write (the catalog's two
    minutes when none is given): a caller that has a time to keep gives a few, and a refusal is `Busy`, with nothing written. `again` and `max_texts` do not go together: every
    vector made again from a batch would drop the themes embedded before.

    **A bounded build over a usable file patches it** (`_patch`; plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment A): it reads the library once
    and, from the file, no vector but those the batch copies, then clones the file into a private folder under the lock, writes only the rows that change and renames the clone
    into place. It looks at `stop` after the last call, once the lock is held and before the rename as well. `least` (with `max_texts` only) sends nothing and writes nothing
    when the bound is below the smaller of it and the texts that wait (`limited`). The result also says `waiting`, `patched`, `copied`, `written` and `limited`."""
    if type(again) is not bool:
        raise KbError("again is true or false")
    if max_texts is not None and (type(max_texts) is not int or max_texts < 0):
        raise KbError("max_texts is a whole number of texts, or none")
    if group is not None and (type(group) is not int or group < 1):
        raise KbError("group is a whole number of texts above zero, or none")
    if lock_wait is not None and (type(lock_wait) not in (int, float) or not 0 <= lock_wait < 3600):
        raise KbError("lock_wait is a number of seconds from 0 to 3600, or none")
    if again and max_texts is not None:
        raise KbError("again makes every vector again and cannot be bounded by max_texts: the file would lose the themes embedded before")
    if stop is not None and not callable(stop):
        raise KbError("stop is a function, or none")
    if least is not None and (type(least) is not int or least < 0 or max_texts is None):
        raise KbError("least is a whole number of texts, given only with max_texts, or none")
    if max_texts is not None:                                       # a bounded build over a usable file patches a clone of it
        name, _ = models.choose(cfg, "card-embed")
        entry = models.registry(cfg)[name]
        store._guard()
        index_root = store.cfg["index_root"]
        patched = _patch(store, cfg, name, entry, index_root, path_of(index_root), max_texts, least, stop, launcher, root, group, lock_wait)
        if patched is not None:
            return patched
    plan = _plan_build(store, cfg, again)
    name, entry, index_root, final = plan["name"], plan["entry"], plan["index_root"], plan["final"]
    books, counts, old, old_model, reason, todo, keeps = plan["books"], plan["counts"], plan["old"], plan["old_model"], plan["reason"], plan["todo"], plan["keeps"]
    waiting = len(todo)
    if max_texts is not None:
        if least is not None and max_texts < min(least, waiting):
            return {**counts, "themes": 0, "built": 0, "vectors": 0, "kept": 0, "made": 0, "texts_sent": 0, "model": old_model or entry["model"],
                    "dimension": entry["dimension"], "replaced": False, "waiting": waiting, "patched": False, "copied": None,
                    "written": False, "limited": True}
        books, todo = _batch(books, old, max_texts)
    made_vectors, made_model = {}, None
    items = list(todo.items())
    per = max(1, models.MAX_EMBED_NUMBERS // entry["dimension"])  # as many texts at a time as their vectors can be held in memory
    if group is not None:
        per = min(per, group)
    for start in range(0, len(items), per):
        if stop is not None and stop():
            raise themeextract.Cut()
        group_items = items[start:start + per]
        got = models.embed(cfg, name, [t for _, t in group_items], launcher=launcher, root=root, kind="document")
        if keeps and got["model"] != old_model:
            raise KbError(f"the model the bridge reports ({textutil.clean(got['model'], 60)}) is not the one that made the vectors that "
                          f"are kept ({textutil.clean(old_model, 60)}); run `{COMMAND} --again` to make every vector again")
        if made_model is not None and got["model"] != made_model:
            raise KbError("the model that the bridge reported changed between the chunks of one build")
        made_model = got["model"]
        made_vectors.update({sha: vectors.pack(vec) for (sha, _), vec in zip(group_items, got["vectors"])})   # at once: no list of the numbers is kept
    theme_rows, vector_rows, kept, made = [], [], 0, 0
    for book in books:
        for made_theme, texts in book["themes"]:
            hashes = {field: sha256(text) for field, text in texts.items()}
            theme_rows.append((book["book_id"], book["version_id"], made_theme["id"], book["card_generation"], book["theme_generation"], book["title"],
                               citation_line(book["citation_base"], made_theme["anchor"]["path"]), json.dumps(made_theme, sort_keys=True),
                               json.dumps(hashes, sort_keys=True)))
            for field, sha in hashes.items():
                if sha in old:
                    blob, kept = old[sha], kept + 1
                else:
                    blob, made = made_vectors[sha], made + 1
                vector_rows.append((book["book_id"], book["version_id"], made_theme["id"], field, sha, blob))
    counts["themes"], counts["built"] = len(theme_rows), len(books)
    model = made_model or (old_model if keeps else None) or entry["model"]
    meta = {"format": str(FORMAT), "model": model, "configured": entry["model"], "dimension": str(entry["dimension"]),
            "document_prefix_sha256": vectors.prefix_hash(entry), "built": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with lock(index_root, wait=lock_wait):
        folder = None
        try:
            _clean_leftovers(index_root)
            # the file is built in a folder of its own, private to the owner and with a name no one can know before it is made, so that
            # nothing at a name that could be guessed is opened or made private; it is then renamed into place
            folder = tempfile.mkdtemp(prefix=BUILD_PREFIX, dir=index_root)
            identity = vectors._identity(folder)
            fresh = os.path.join(folder, INDEX_FILE)
            connect(fresh, create=True).close()
            os.chmod(fresh, 0o600)  # the themes are about the owner's books, and so are the vectors made from them
            with closing(connect(fresh)) as conn:
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", sorted(meta.items()))
                conn.executemany("INSERT INTO themes (book_id, version_id, theme_id, card_generation, theme_generation, book_title, citation, theme, hashes) "
                                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", theme_rows)
                conn.executemany("INSERT INTO vectors (book_id, version_id, theme_id, field, text_sha256, vector) VALUES (?, ?, ?, ?, ?, ?)", vector_rows)
                conn.commit()
            store._guard()  # and the library is still there: if it went away part way, most of it was counted as unreadable
            if vectors._identity(folder) != identity:
                raise KbError("the folder in which the file of theme vectors was built is not the one that was made; nothing was put in place")
            for stale in (final + "-journal", final + "-wal", final + "-shm"):
                vectors._remove(stale, "a file of the old theme vectors")
            os.replace(fresh, final)
        except sqlite3.Error as e:
            raise KbError(f"the file of theme vectors could not be written ({e})") from None
        except OSError as e:
            raise KbError(f"the file of theme vectors could not be written ({e.strerror or 'error'})") from None
        finally:
            if folder is not None:  # whatever went wrong, the old file is as it was and no folder of the build is left
                shutil.rmtree(folder, ignore_errors=True)
    return {**counts, "vectors": len(vector_rows), "kept": kept, "made": made, "texts_sent": len(todo), "model": model,
            "dimension": entry["dimension"], "replaced": reason is not None, "waiting": waiting, "patched": False, "copied": None,
            "written": True, "limited": False}


def _shown(value):
    """A text of the file as it is shown: cleaned, and withheld if its letters hold the words of an untrusted-text marker (as a card is shown)."""
    return card._shown(value)


def anchor_shown(anchor):
    """The anchor of a theme as a result shows it: a copy in which each heading of the path, and of the path of an end that is a locator
    of a section, is shown as every text of the file is (`_shown`: cleaned, and withheld whole if it holds the words of a marker). A heading
    is text of a book. Everything else (the kinds, the numbers, the conversion, the hashes) is as the theme holds it, and the anchor given
    (the row's) is not changed."""
    shown = copy.deepcopy(anchor)
    shown["path"] = [_shown(part) for part in shown["path"]]
    for end in ("start", "end"):
        if shown[end]["kind"] == "section":
            shown[end]["at"]["path"] = [_shown(part) for part in shown[end]["at"]["path"]]
    return shown


def render(row):
    """The theme of a row as text for a reader, without a marker: its title and type, its summary, and each part that has text with its
    mark. Everything in it is model output or text of a book, so it is shown only between the untrusted-text markers."""
    made = row["theme"]
    lines = [f"{_shown(made['title'])} ({made['type']})", f"Summary: {_shown(made['summary'])}"]
    for name in theme.PARTS:
        part = made["neutral"][name]
        if part["text"]:
            lines.append(f"{name} [{part['mark']}]: {_shown(part['text'])}")
    return "\n".join(lines)


def result_of(row, score, field):
    """One result from a theme read from the file (`read_themes`): the theme's id and place, its whole anchor, its summary, the text that
    matched (`field`) as the excerpt with the mark of that part (`stated` or `inferred`, or `None` for the summary and the whole
    description), the citation, the flags and the generations. The mark is one of two fixed words, never text of the theme."""
    made = row["theme"]
    text = texts_of(made)[field]
    mark = made["neutral"][field]["mark"] if field in theme.PARTS else None
    return {"book_id": row["book_id"], "version_id": row["version_id"], "theme_id": row["theme_id"], "theme_generation": row["theme_generation"],
            "card_generation": row["card_generation"], "book_title": _shown(row["book_title"]), "theme_title": _shown(made["title"]), "type": made["type"],
            "summary": _shown(made["summary"]), "confidence": made["confidence"], "anchor": anchor_shown(made["anchor"]), "score": score, "matched": [field],
            "excerpt_field": field, "excerpt_mark": mark, "flags": [{"kind": _shown(f["kind"]), "detail": _shown(f["detail"])} for f in made["flags"]],
            "citation": row["citation"], "untrusted": True, "excerpt": f"{fulltext.MARKER}\n{_shown(fulltext.excerpt_of(text, []))}",
            "text": f"{fulltext.MARKER}\n{render(row)}\n{reading.END_MARKER}"}


def search(index_root, cfg, query, limit=fulltext.DEFAULT_LIMIT, launcher=None, root=None, per_book=DEFAULT_PER_BOOK):
    """Search by meaning. The query is turned into a vector by the embedding model that the config sets for `card-embed` (with the entry's
    query prefix, if it has one), and each theme is ranked by the cosine between it and the closest of the theme's vectors, larger being
    closer. Returns `{"meaning", "model", "query_prefix", "built", "themes_searched", "stale", "without_vector", "per_book", "held_back",
    "results"}`: one result for each theme, at most `limit`, and at most `per_book` of one book (0: no limit): the ranked themes are walked in
    order and a theme is left out if `per_book` themes of its book come before it, so a page is filled from further down the ranking.
    `held_back` is the number of themes left out so, over the whole ranking and whatever `limit` is (0 when `per_book` is 0), so that a page
    shorter than `limit` is explained. A vector is used only if it is a vector of the entry's dimension that is finite and not all zeros, its theme
    is in the file, and its text still hashes to the hash the theme row holds for that text: any other is left out and counted in `stale`,
    and a theme with no vector that can be used is counted in `without_vector`. Refused before the query is sent: a query that is not text,
    a limit out of range, no file or a file that is not the engine's, a file for another model, dimension or document prefix, a row that is
    not what the engine writes. Refused after it: a reply for the query from another model than the one that made the vectors, or a vector
    for the query with no length. Reads the file read-only and writes nothing; only the query goes to the model. The file shows the themes
    as of its build."""
    _check_limits(limit, per_book)
    query = vectors._query(query)
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]   # the config is read before the file is opened, as before
    with closing(connect(path_of(index_root), readonly=True)) as conn:   # one connection to the end, so that the themes and the vectors are of one file
        check_entry(conn, entry)   # a file for another model is refused before its themes are read, as before
        rows = read_themes(conn)
        return search_open(conn, cfg, rows, [query], limit=limit, launcher=launcher, root=root, per_book=per_book)[0]


def _check_limits(limit, per_book):
    if type(limit) is not int or not 1 <= limit <= fulltext.MAX_LIMIT:
        raise KbError(f"the limit must be a whole number from 1 to {fulltext.MAX_LIMIT}")
    if type(per_book) is not int or not 0 <= per_book <= fulltext.MAX_LIMIT:
        raise KbError(f"the limit for each book (per-book) must be a whole number from 0 (no limit) to {fulltext.MAX_LIMIT}")


MAX_QUERIES = 20   # the most queries of one pass: the walk asks at most five; the state of each query grows with the themes


def search_open(conn, cfg, rows, queries, limit=fulltext.DEFAULT_LIMIT, launcher=None, root=None, per_book=DEFAULT_PER_BOOK, units_out=None):
    """The search of `search` for each of `queries`, over a connection the caller holds open (`connect(..., readonly=True)`) and the theme
    rows it read on that same connection (`read_themes(conn)`), so that the rows and the vectors are of one file and the rows are read once.
    Returns one reply for each query, in order, each the one `search` gives for that query alone. Everything is checked before the first query is
    sent: the limits, every query, the file's entry and its rows of vectors. Each query is then sent alone and in order, and a refused reply
    (another model, a vector with no length) is refused before the next query is sent. All the queries are then scored in one pass over the file."""
    _check_limits(limit, per_book)
    if isinstance(queries, (str, bytes)):
        raise KbError("the queries are a list of texts, not one text")
    queries = list(queries)
    if not 1 <= len(queries) <= MAX_QUERIES:
        raise KbError(f"there must be from 1 to {MAX_QUERIES} queries")
    queries = [vectors._query(q) for q in queries]
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    meta = check_entry(conn, entry)
    check_vector_rows(conn)   # a row that is not the engine's is refused here, before a query is sent
    units = []
    for query in queries:
        got = models.embed(cfg, name, [query], launcher=launcher, root=root, kind="query")
        if got["model"] != meta["model"]:
            raise KbError(f"the model that answered for the query ({textutil.clean(got['model'], 60)}) is not the one that made the vectors; "
                          f"run `{COMMAND}` to build them again")
        q = vectors._unit(got["vectors"][0])
        if q is None:
            raise KbError("the vector for the query has no length")
        units.append(q)
    if units_out is not None:   # the unit vectors of the queries, for a caller that scores more themes against them (the walk)
        units_out.extend(units)
    by_theme = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in rows}
    stale, searched, pages = _pages(conn, entry["dimension"], by_theme, units, limit, per_book)
    without = sum(1 for key in by_theme if key not in searched)
    return [{"meaning": True, "model": meta["model"], "query_prefix": "query_prefix" in entry, "built": meta["built"], "themes_searched": len(searched),
             "stale": stale, "without_vector": without, "per_book": per_book, "held_back": held_back,
             "results": [result_of(by_theme[key], score, field) for score, key, field in page]} for page, held_back in pages]


def closeness_of(conn, dimension, by_theme, units, keys):
    """For each theme of `keys` that has a usable vector, the largest cosine between any of `units` (unit vectors of questions) and any of
    the theme's vectors that the search would score, rounded to 12 places as the search's score is. A theme with no usable vector is not
    in the answer. Only the rows of `keys` are read."""
    out = {}
    for key in keys:
        row = by_theme.get(key)
        if row is None:
            continue
        best = None
        try:
            found = conn.execute("SELECT field, text_sha256, vector FROM vectors WHERE book_id = ? AND version_id = ? AND theme_id = ?", key).fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of theme vectors cannot be read ({e}): {_AGAIN}") from None
        for field, sha, blob in found:
            if row["hashes"].get(field) != sha:
                continue
            try:
                unit = vectors._unit(unpack(blob, dimension))
            except KbError:
                continue
            if unit is None:
                continue
            for q in units:
                cosine = _cosine(q, unit)
                if best is None or cosine > best:
                    best = cosine
        if best is not None:
            out[key] = round(best, 12)
    return out


BLOCK_BYTES = 256 * 1024   # the 32-bit numbers of the vectors that the search scores at once with numpy: small, so that its memory stays as it was
NEAR = 1e-9                # how far numpy's score may be from the exact one and still be rescored: far above numpy's error, far below a real difference


def _numpy():
    """numpy, or `None` in a Python that has none: the search then runs on the standard library alone (the decision on numpy)."""
    try:
        import numpy
    except ImportError:
        return None
    return numpy


def _pages(conn, dimension, by_theme, queries, limit, per_book):
    """For each query (a unit vector), its page: the `limit` best themes by the cosine of the closest of their vectors, at most `per_book` of
    one book, each `(score rounded to 12 places, key, field)`, and the number of themes held back by the limit of their book over the whole
    ranking. Returns `(stale, the keys of the themes searched, [(page, held_back) for each query])`. With numpy the vectors are scored a block
    at a time and only the themes near and above each page's cut are scored again exactly; without it, every vector is scored exactly, as
    before. Both give the same pages (the plan `2026-12-03-make-the-theme-search-fast-enough-for-the-walk`)."""
    np = _numpy()
    if np is None:
        stale, bests = _exact_pass(conn, dimension, by_theme, queries)
        searched = set(bests[0]) if bests else set()
        return stale, searched, [_walk(_ranked(best), limit, per_book, _held_back(best, per_book)) for best in bests]
    stale, states = _numpy_pass(np, conn, dimension, by_theme, queries)
    searched = set(states[0]) if states else set()
    return stale, searched, [_numpy_page(conn, dimension, queries[i], state, limit, per_book) for i, state in enumerate(states)]


def _better(cosine, field, held):
    """Whether `(cosine, field)` takes the place of `held`: a closer one, or an equal one whose text comes first in the order of FIELDS,
    whatever the order in which the rows come."""
    return held is None or cosine > held[0] or (cosine == held[0] and FIELDS.index(field) < FIELDS.index(held[1]))


def _cosine(q, unit):
    return max(-1.0, min(1.0, math.fsum(a * b for a, b in zip(q, unit))))


def _exact_pass(conn, dimension, by_theme, queries):
    """The plain loop: every vector, one at a time, scored exactly against each query. Returns `(stale, [{key: (cosine, field)} for each query])`."""
    bests, stale = [{} for _ in queries], 0   # for each query and theme: the closest of its vectors so far, and the text it is the vector of
    for v in iter_vectors(conn, dimension, lenient=True, ordered=False):   # one vector at a time: none is kept
        key = (v["book_id"], v["version_id"], v["theme_id"])
        row = by_theme.get(key)
        unit = None
        if row is not None and v["vector"] is not None and row["hashes"].get(v["field"]) == v["text_sha256"]:
            unit = vectors._unit(v["vector"])
        if unit is None:
            stale += 1
            continue
        for q, best in zip(queries, bests):
            cosine = _cosine(q, unit)
            if _better(cosine, v["field"], best.get(key)):
                best[key] = (cosine, v["field"])
    return stale, bests


def _ranked(best):
    return sorted(((round(cosine, 12), key, field) for key, (cosine, field) in best.items()), key=lambda r: (-r[0], r[1]))


def _held_back(best, per_book):
    """The themes left out by the limit of their book over the whole ranking: it does not depend on the order, only on how many each book has."""
    if not per_book:
        return 0
    books = {}
    for key in best:
        books[key[0]] = books.get(key[0], 0) + 1
    return sum(max(0, n - per_book) for n in books.values())


def _walk(ranked, limit, per_book, held_back):
    """The page of a ranking: walked in order, a theme is left out if `per_book` themes of its book come before it."""
    shown, kept = [], {}
    for score, key, field in ranked:
        if per_book and kept.get(key[0], 0) >= per_book:
            continue
        kept[key[0]] = kept.get(key[0], 0) + 1
        shown.append((score, key, field))
        if len(shown) == limit:
            break
    return shown, held_back


def _block_scores(np, block, queries):
    """The cosines of the rows of `block` (64-bit, each finite and not all zero) with each query (unit vectors, one a row): rows by queries."""
    lengths = np.sqrt(np.einsum("ij,ij->i", block, block))
    return (block @ queries.T) / lengths[:, None]


def _numpy_pass(np, conn, dimension, by_theme, queries):
    """The vectors a block at a time, through `iter_vectors`, each row checked on its own numbers (finite and not all zero, as `unpack`
    checks), and scored with numpy against every query. For each query and theme it keeps numpy's best score and the texts whose score is
    within NEAR of it (more may be kept, never fewer). Returns `(stale, [{key: [best, {field: score}]} for each query])`."""
    qs = np.array(queries, dtype=np.float64)
    per_block = max(1, BLOCK_BYTES // (4 * dimension))
    numbers = np.empty((per_block, dimension), dtype="<f4")
    states, stale = [{} for _ in queries], 0
    keys, fields = [], []

    def score():
        nonlocal stale
        n = len(keys)
        block = numbers[:n].astype(np.float64)
        usable = np.isfinite(block).all(axis=1) & (block != 0).any(axis=1)
        if not usable.all():
            stale += int(n - usable.sum())
            block = block[usable]
        rows = np.flatnonzero(usable).tolist()
        if rows:
            scores = _block_scores(np, block, qs).tolist()
            for j, i in enumerate(rows):
                key, field = keys[i], fields[i]
                for state, s in zip(states, scores[j]):
                    held = state.get(key)
                    if held is None:
                        state[key] = [s, {field: s}]
                    elif s > held[0]:
                        held[0] = s
                        held[1] = {f: t for f, t in held[1].items() if t >= s - NEAR}
                        held[1][field] = s
                    elif s >= held[0] - NEAR:
                        held[1][field] = s
        keys.clear()
        fields.clear()

    for v in iter_vectors(conn, dimension, lenient=True, ordered=False, raw=True):
        key = (v["book_id"], v["version_id"], v["theme_id"])
        row = by_theme.get(key)
        if row is None or v["vector"] is None or row["hashes"].get(v["field"]) != v["text_sha256"]:
            stale += 1
            continue
        numbers[len(keys)] = np.frombuffer(v["vector"], dtype="<f4")
        keys.append(key)
        fields.append(v["field"])
        if len(keys) == per_block:
            score()
    if keys:
        score()
    return stale, states


def _numpy_page(conn, dimension, q, state, limit, per_book):
    """One query's page from numpy's scores: numpy's own page and its cut, then every theme at or above the cut less 2·NEAR scored again
    exactly (its texts within NEAR of its best, read again by key on the same connection), and the page walked over those exact scores. A
    theme below that line cannot reach the page, the limit of its book included: the themes whose exact score is above the cut less numpy's
    error are a prefix of the exact ranking, lie inside the rescored set and hold numpy's page, so the exact page fills from them alone, and
    whether a theme is kept depends only on the themes above it."""
    held_back = _held_back(state, per_book)
    if not state:
        return [], held_back
    order = sorted(state, key=lambda key: (-state[key][0], key))
    shown, kept = 0, {}
    cut = None
    for key in order:
        if per_book and kept.get(key[0], 0) >= per_book:
            continue
        kept[key[0]] = kept.get(key[0], 0) + 1
        cut = state[key][0]
        shown += 1
        if shown == limit:
            break
    exact = {}
    for key, (best, near) in state.items():
        if best < cut - 2 * NEAR:
            continue
        held = None
        for field, blob in conn.execute("SELECT field, vector FROM vectors WHERE book_id = ? AND version_id = ? AND theme_id = ?", key):
            if field in near:
                cosine = _cosine(q, vectors._unit(unpack(blob, dimension)))
                if _better(cosine, field, held):
                    held = (cosine, field)
        exact[key] = held
    return _walk(_ranked(exact), limit, per_book, held_back)
