"""The shelves the system makes for itself (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date, Increment B).

One SQLite file in the index root, `library-shelves.sqlite`, in the owner's library and not in the tracked schema:

    meta      the format, the model as the bridge named it, the name the config gave it, the dimension and the hash of the document prefix, as `shelfvectors` keeps them
    shelves   one row per shelf: its slug, name, scope sentence, the key of the topic it was made for, the ids of the books it was made for (as a JSON list), the date, and its
              vector as little-endian 32-bit floats

A shelf and its vector are **one row**, so no half-made shelf can exist. The file is only ever written whole, in a folder of its own, and renamed into place under the writers' lock of the catalog
(`add`), as `shelfvectors.build` does. **The vectors file of the schema and its identity are not touched**, so no stored proposal goes stale (`placement.is_current`): placement and the
proposals never read this file. Only the judge and the near-shelf check do, through `vectors_or_none`, which never raises: a file that is damaged, hand-edited, linked, writable by others or
made for another model or dimension than the entry set for `place-embed` gives no shelves and a fixed sentence that says why, and the judge then uses the schema alone.

The **slug is made by the engine** (`slug_for`) from the name and never taken from a model: lowercase words joined by single hyphens, at most 64 characters (the store's limit). A slug that
is taken, by the schema or by the file, gets `-2`, `-3` and so on to `-99`; past that, a hash of the topic's key and a counter, so a free slug always exists and the same topic, name and
taken set always give the same slug. A name, a scope, a topic key and a book id are checked when they are written and again when they are read; a field the checker does not know is a problem.
This module opens no model and no network; the caller gives it the vector."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import KbError, catalog, shelfmatch, shelfvectors, textutil
from .vectors import _identity, _remove, pack, unpack

FILE = "library-shelves.sqlite"
BUILD_PREFIX = ".library-shelves-build-"
FORMAT = 1
MAX_SLUG = 64                                    # the store's limit (`[a-z0-9][a-z0-9_-]{0,63}`)
NAME_MAX, SCOPE_MAX, TOPIC_MAX, BOOKS_MAX, BOOK_ID_MAX = 80, 300, 200, 500, 80
SUFFIX_BOUND = 99
FALLBACK_SLUG = "shelf"
RESERVED = frozenset({"default", "holding"})     # shelves of the system that are not in the schema: never the slug of a made shelf
_META_KEYS = ("format", "model", "configured", "dimension", "document_prefix_sha256")
_COLUMNS = ["slug", "name", "scope", "topic", "books", "made", "vector"]
_SCHEMA = (
    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE shelves (slug TEXT PRIMARY KEY, name TEXT NOT NULL, scope TEXT NOT NULL, topic TEXT NOT NULL, books TEXT NOT NULL, made TEXT NOT NULL, vector BLOB NOT NULL)",
)
_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_DIMENSION = re.compile(r"[0-9]{1,4}")
_HEX = set("0123456789abcdef")
NOT_USABLE = "the file of shelves the system made cannot be used, so the schema alone is used"
NO_TOPIC = "(no topic)"                     # the topic of a row made for books with no topic; it matches no book
FOREIGN = "the file of shelves the system made was made for another model or dimension, so the schema alone is used"


def path_of(index_root):
    return os.path.join(index_root, FILE)


def _plain(value, limit):
    return isinstance(value, str) and 1 <= len(value) <= limit and textutil.clean(value, limit) == value


def check_name(name):
    """The name as it may be stored: plain text of 1 to 80 characters, at most 6 words. Refused (`KbError`) otherwise."""
    if not _plain(name, NAME_MAX) or len(name.split()) > 6:
        raise KbError("the name of a shelf is plain text of at most 6 words and 80 characters")
    return name


def check_scope(scope):
    if not _plain(scope, SCOPE_MAX):
        raise KbError("the scope of a shelf is plain text of at most 300 characters")
    return scope


def check_topic(topic):
    if not _plain(topic, TOPIC_MAX):
        raise KbError("the key of a shelf's topic is plain text of at most 200 characters")
    return topic


def check_books(books):
    if type(books) is not list or not 1 <= len(books) <= BOOKS_MAX or not all(
            isinstance(b, str) and 1 <= len(b) <= BOOK_ID_MAX and textutil.clean(b, BOOK_ID_MAX) == b and " " not in b for b in books) or len(set(books)) != len(books):
        raise KbError("the books a shelf was made for are a list of 1 to 500 different ids")
    return books


def slug_for(name, topic, taken):
    """The slug of a shelf named `name` for the topic key `topic`, free of `taken` (a set of slugs): the words of the name, then a numeric suffix, then a hash of the topic. Pure."""
    words = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") if isinstance(name, str) else ""
    base = words[:MAX_SLUG - 3].strip("-") or FALLBACK_SLUG        # room for `-99`
    if base not in taken:
        return base
    for n in range(2, SUFFIX_BOUND + 1):
        if f"{base}-{n}" not in taken:
            return f"{base}-{n}"
    n = 0
    while True:
        tail = hashlib.sha256(f"{topic}|{n}".encode("utf-8")).hexdigest()[:8]
        slug = f"{base[:MAX_SLUG - 9].strip('-') or FALLBACK_SLUG}-{tail}"
        if slug not in taken:
            return slug
        n += 1


def connect(path, create=False, readonly=False):
    """The file at `path`, checked: a database of this engine's shape that holds nothing else, not a link and not writable by group or others."""
    if not create:
        if not os.path.lexists(path) or os.path.islink(path) or not os.path.isfile(path):
            raise KbError("there is no file of shelves the system made")
        st = os.stat(path)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise KbError("the file of shelves the system made can be written by others")
    try:
        target = Path(path).as_uri() + "?mode=ro" if readonly else path
    except (ValueError, UnicodeError):
        raise KbError("the path of the file of shelves the system made cannot be opened as a file") from None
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
        raise KbError(f"the file of shelves the system made cannot be opened ({e})") from None


def _check_shape(conn):
    if conn.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
        raise KbError("the file of shelves the system made is not in the shape this version of the engine writes")
    objects = conn.execute("SELECT type, name FROM sqlite_master").fetchall()
    if any(kind in ("trigger", "view") for kind, _ in objects) or {n for k, n in objects if k == "table"} != {"meta", "shelves"}:
        raise KbError("the tables of the file of shelves the system made are not the ones this version of the engine writes")
    if [r[1] for r in conn.execute("PRAGMA table_info(shelves)")] != _COLUMNS or [r[1] for r in conn.execute("PRAGMA table_info(meta)")] != ["key", "value"]:
        raise KbError("the tables of the file of shelves the system made are not the ones this version of the engine writes")


def _meta(conn, entry):
    rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    if (set(rows) != set(_META_KEYS) or not all(isinstance(v, str) for v in rows.values()) or rows["format"] != str(FORMAT)
            or not _DIMENSION.fullmatch(rows["dimension"]) or len(rows["document_prefix_sha256"]) != 64 or set(rows["document_prefix_sha256"]) - _HEX):
        raise KbError("the file of shelves the system made does not say which model made it")
    if rows["configured"] != entry["model"] or int(rows["dimension"]) != entry["dimension"] or rows["document_prefix_sha256"] != shelfvectors.prefix_hash(entry):
        raise KbError(FOREIGN)
    if rows["model"] != shelfvectors.MEASURED_MODEL:
        raise KbError(FOREIGN)
    return rows


def _read(path, entry, schema):
    """The rows of the file, each checked, as a list of dictionaries in slug order; `KbError` for anything that is not what this engine writes."""
    with closing(connect(path, readonly=True)) as conn:
        try:
            _meta(conn, entry)
            raw = conn.execute("SELECT slug, name, scope, topic, books, made, vector FROM shelves ORDER BY slug").fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of shelves the system made cannot be read ({e})") from None
    out = []
    for slug, name, scope, topic, books, made, blob in raw:
        if not isinstance(slug, str) or len(slug) > MAX_SLUG or not _SLUG.fullmatch(slug) or slug in schema.by_slug or slug in RESERVED:
            raise KbError("the file of shelves the system made holds a slug that is not one it makes, or one of the schema")
        try:
            listed = json.loads(books) if isinstance(books, str) else None
            check_name(name), check_scope(scope), check_topic(topic), check_books(listed)
        except (KbError, ValueError, TypeError, RecursionError):
            raise KbError("the file of shelves the system made holds a row that is not what this engine writes") from None
        if not isinstance(made, str) or len(made) > 40:
            raise KbError("the file of shelves the system made holds a row that is not what this engine writes")
        vector = unpack(blob, entry["dimension"])          # a refusal if it is not a vector of finite numbers that are not all zero
        out.append({"slug": slug, "name": name, "scope": scope, "topic": topic, "books": listed, "made": made, "vector": vector})
    return out


def load(index_root, cfg, schema):
    """The rows of the file for the entry set for `place-embed`: `[{"slug", "name", "scope", "topic", "books", "made", "vector"}]`, `[]` when there is no file. A file that is not usable is a
    refusal (`KbError`); the judge asks `vectors_or_none` instead."""
    _, entry = shelfvectors.entry_for(cfg)
    path = path_of(index_root)
    if not os.path.lexists(path):
        return []
    return _read(path, entry, schema)


def topic_field(key):
    """What a row keeps as its topic for the key of a topic's text (`agenttopics.key_of`): the key cut to `TOPIC_MAX`, or `NO_TOPIC` for no key or one that is not plain. The shelf step compares a book's topic
    with a row's through this, so a long topic matches its own row."""
    if isinstance(key, str) and key:
        try:
            return check_topic(key[:TOPIC_MAX])
        except KbError:
            pass
    return NO_TOPIC


def shelves_or_none(index_root, entry, schema):
    """`({slug: {"vector", "topic"}}, why)` for the shelf step: as `vectors_or_none`, with each row's topic. It never raises and never says what is in a damaged file."""
    path = path_of(index_root)
    if not os.path.lexists(path):
        return {}, None
    try:
        rows = _read(path, entry, schema)
    except KbError as e:
        return {}, (FOREIGN if str(e) == FOREIGN else NOT_USABLE)
    except Exception:                                      # whatever a damaged file does, it never stops the judge
        return {}, NOT_USABLE
    return {row["slug"]: {"vector": row["vector"], "topic": row["topic"]} for row in rows}, None


def vectors_or_none(index_root, entry, schema):
    """`({slug: vector}, why)` for the judge: the vectors of the shelves the system made, `{}` and `None` when there is no file, and `{}` and a fixed sentence when the file
    cannot be used. It never raises and never says what is in a damaged file."""
    got, why = shelves_or_none(index_root, entry, schema)
    return {slug: v["vector"] for slug, v in got.items()}, why


def add(store, cfg, schema, name, scope, topic, books, vector, now=None):
    """Make one shelf: the row, with its vector, goes into the file in one rename, under the catalog lock. Returns the row, whose slug the engine made. Refused (`KbError`) when the name, scope,
    topic or books are not plain, the vector is not of the entry's dimension or has no direction, or the file in place is not usable (it is never replaced, so a damaged file is the owner's to look at)."""
    _, entry = shelfvectors.entry_for(cfg)
    check_name(name), check_scope(scope), check_topic(topic), check_books(books)
    packed = pack(shelfmatch.unit(vector))
    unpack(packed, entry["dimension"])
    store._guard()
    index_root = store.cfg["index_root"]
    final = path_of(index_root)
    stamp = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    with catalog.lock(index_root):
        _clean_leftovers(index_root)
        rows = _read(final, entry, schema) if os.path.lexists(final) else []
        slug = slug_for(name, topic, set(schema.by_slug) | RESERVED | {r["slug"] for r in rows})
        row = {"slug": slug, "name": name, "scope": scope, "topic": topic, "books": list(books), "made": stamp, "vector": unpack(packed, entry["dimension"])}
        rows.append(row)
        folder = None
        try:
            folder = tempfile.mkdtemp(prefix=BUILD_PREFIX, dir=index_root)
            identity = _identity(folder)
            fresh = os.path.join(folder, FILE)
            connect(fresh, create=True).close()
            os.chmod(fresh, 0o600)
            meta = {"format": str(FORMAT), "model": shelfvectors.MEASURED_MODEL, "configured": entry["model"], "dimension": str(entry["dimension"]),
                    "document_prefix_sha256": shelfvectors.prefix_hash(entry)}
            with closing(connect(fresh)) as conn:
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", sorted(meta.items()))
                conn.executemany("INSERT INTO shelves (slug, name, scope, topic, books, made, vector) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 [(r["slug"], r["name"], r["scope"], r["topic"], json.dumps(r["books"]), r["made"], pack(r["vector"])) for r in rows])
                conn.commit()
            store._guard()
            if _identity(folder) != identity:
                raise KbError("the folder in which the file of shelves was built is not the one that was made; nothing was put in place")
            for stale in (final + "-journal", final + "-wal", final + "-shm"):
                _remove(stale, "a file of the old shelves the system made")
            os.replace(fresh, final)
        except sqlite3.Error as e:
            raise KbError(f"the file of shelves the system made could not be written ({e})") from None
        finally:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
    return row


def _clean_leftovers(index_root):
    """Remove what an earlier write that was killed left, under the lock: a name that begins with BUILD_PREFIX. A link is removed as a link and its target is never entered."""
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
            raise KbError(f"a leftover of an earlier write is in the way and cannot be removed ({e.strerror})") from None
