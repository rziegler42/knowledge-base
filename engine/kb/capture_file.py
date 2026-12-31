"""The capture of a PDF file from the owner's disk (`docs/plans/2026-11-19-load-pdf-files-from-a-folder-into-the-library.md`, Increment A).

`capture(store, ident, path)` reads one file as bytes, checks that it begins `%PDF-`, and files it as a book of the owner's: the kind `paper`, the shelf `default`, not `auto_filed`, the file as `paper.pdf`, its content hash as
the identity key `sha256`, a `filed` event and the stage `fetched` done. **The file is never parsed**: the scan and the converter read it later, in their sandbox. It returns a dict whose `status` is `filed`, `duplicate` (the library
holds the bytes already: the book is named) or `refused` (a fixed reason; nothing is filed). Every dict carries `file_name`, the one cleaned form of the base name that is also the title and the `file_name` of the version's source:
the folder of the file and the raw name are stored and returned nowhere.

**A duplicate is told by an atomic claim of the hash in the identity index** (`Identity.register` keeps the first holder). The order for one file: look up the hash (a holder that exists and is `active` and finished is a
duplicate, with nothing written; one of the owner's that is not finished is finished with this file, unless it is a book of this command's whose filed payload holds other bytes or fails its check: that one is set
aside, its state read back, and the file is filed as a new book (Increment E of the plan below); anything else, an entry for a book that does not exist or is not active, is stale); make the book (so that it is live when it can
be found); claim the hash for it; read the holder again (a claim made in between by another wins, and this book is weeded with a `capture_failed` event); file the payload. An error of any kind, a stop included, after the book is
made weeds it before it leaves. `lock(index_root)` keeps two runs of the command apart (an exclusive, non-blocking `flock`); `locks(index_root)`, which the command holds, takes it and then the crawl's run lock, so
that no capture of the crawl runs during a load, and refuses while a crawl run holds the run lock. A load first sets aside an empty book of its own that a hard kill left before the hash was claimed (`_take_up_empty`; the plan
`2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment D). An owner's address command takes no lock; it meets the claim in the index.

The module makes no request."""
import contextlib
import errno
import fcntl
import hashlib
import os
import sqlite3
import stat

from . import KbError, __version__, crawlguard, ids, stages, textutil
from .store import now

TOOL = f"capture-file {__version__}"
MAX_BYTES = 100_000_000                 # the largest file taken, in bytes
NAME_CHARS = 200                        # the cleaned base name is cut to this
LOCK = "capture-file.lock"
HEADER = b"%PDF-"
RUN_LOCK_HELD = "a crawl run holds the run lock: write the stop file, wait for the run to end, then run capture-file again"
EMPTY_NOT_SET_ASIDE = "an empty book that an earlier run left cannot be set aside, so nothing was loaded"
EMPTY_REASON = "an earlier run stopped before the book was filed"
INDEX_NOT_READ = "the identity index cannot be read, so nothing was loaded"
WRONG_REASON = "an earlier filing of the book does not validate"
WRONG_NOT_SET_ASIDE = "an earlier filing of the book does not validate, and the book cannot be set aside"
WRONG = "wrong"                                       # `_file`: the earlier payload holds other bytes or fails its check


@contextlib.contextmanager
def lock(index_root):
    """Hold the lock of the command: one run at a time. A second holder, in this or another process, is refused. The lock is released when the holder ends or is killed."""
    path = os.path.join(os.fspath(index_root), LOCK)
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError:
        raise KbError("the lock of capture-file cannot be opened (the index folder is missing or not writable, or the lock is a link)") from None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            if e.errno in (errno.EWOULDBLOCK, errno.EAGAIN):
                raise KbError("another run of capture-file holds the lock") from None
            raise KbError("the lock of capture-file cannot be taken") from None
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


@contextlib.contextmanager
def locks(index_root):
    """Hold both locks of a load: the command's own (`lock`), then the crawl's run lock (`crawlguard.acquire_run_lock`), so that no capture
    of the crawl runs while files are loaded (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment D). A
    run lock that a crawl run holds is refused with `RUN_LOCK_HELD`, before any file is read. Both are released when the block ends,
    however it ends; a `load` generator that is broken out of early and kept does not hold them."""
    with lock(index_root):
        run = crawlguard.acquire_run_lock(index_root)
        if run is None:
            raise KbError(RUN_LOCK_HELD)
        with run:
            yield


def _empty_of_ours(root):
    """The hash of an empty book of this command's: active, not `auto_filed`, a `paper` with no version, whose only identity key is one
    `sha256` value. None for any other book."""
    keys = root.get("identity_keys") or {}
    if not isinstance(keys, dict):
        return None                                   # a damaged root is not this shape
    hashes = keys.get("sha256")
    if (root.get("state") != "active" or root.get("auto_filed") is True or root.get("kind") != "paper" or root.get("current_version")
            or set(keys) != {"sha256"} or not isinstance(hashes, list) or len(hashes) != 1 or not isinstance(hashes[0], str)):
        return None
    return hashes[0]


def _take_up_empty(store, ident):
    """Set aside each empty book of this command's that a kill left and that the index does not name for its hash. One the index names
    (a kill after the claim) is left: the load of its file finishes it. Its hash is never claimed for an empty book, which would make the
    crawl answer `held` for that file. A book that is not read back `weeded` refuses the load with `EMPTY_NOT_SET_ASIDE`; a root that
    cannot be read is passed over."""
    for book_id in store.list_books():
        try:
            root = store.read_book(book_id)
        except KbError:
            continue
        digest = _empty_of_ours(root)
        if digest is None:
            continue
        try:
            holder = ident.lookup("sha256", digest)
        except sqlite3.Error:
            raise KbError(INDEX_NOT_READ) from None
        if holder == book_id:
            continue
        if store.version_ids(book_id):
            continue                                  # a version was made, though the root names none: not this shape
        _set_aside(store, book_id, EMPTY_REASON, EMPTY_NOT_SET_ASIDE)


def _set_aside(store, book_id, reason, refusal):
    """Weed a book with a `capture_failed` event, and read its state back; `KbError(refusal)` when it does not read `weeded`. Unlike `_weed`,
    a failed write is not passed over: the caller makes a new book only once this one is set aside."""
    try:
        if not any(e.get("event") == "capture_failed" for e in store.read_events(book_id)):
            store.append_event(book_id, "capture_failed", reason=reason)
    except (KbError, OSError):
        pass                                          # an event log that cannot be read or written does not stop the weeding
    try:
        store.set_state(book_id, "weeded")
        if store.read_book(book_id).get("state") == "weeded":
            return
    except (KbError, OSError):
        pass
    raise KbError(refusal)


def clean_name(path):
    """The cleaned base name of a path without a final `.pdf`, at most `NAME_CHARS` characters: control, bidirectional and zero-width characters removed, white space collapsed."""
    base = os.path.basename(os.fsdecode(path))
    if base.lower().endswith(".pdf"):
        base = base[:-4]
    return textutil.clean(base, NAME_CHARS) or "untitled"


def _result(status, name, book_id=None, version_id=None, reason=None):
    out = {"status": status, "file_name": name, "book_id": book_id, "version_id": version_id}
    if reason is not None:
        out["reason"] = reason
    return out


def _read(path, max_bytes):
    """The bytes of a regular file of at most `max_bytes`, or a fixed reason. The file is opened without following a link and without blocking (a pipe returns at once and is not a regular file), and at most one
    byte more than the limit is read, so that a file that grows while it is read cannot fill the memory."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_NOCTTY", 0))
    except (OSError, ValueError):                 # (a path with a NUL byte is a ValueError)
        return None, "the file cannot be opened (it is missing, unreadable, or a link)"
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None, "it is not a regular file"
        if info.st_size > max_bytes:
            return None, "the file is larger than the limit"
        chunks, total = [], 0
        while total <= max_bytes:
            chunk = os.read(fd, min(1 << 20, max_bytes + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > max_bytes:
            return None, "the file is larger than the limit"
        return b"".join(chunks), None
    except OSError:
        return None, "the file cannot be read"
    finally:
        os.close(fd)


def _state(store, book_id):
    """`stale` (no book, one that cannot be read, or one that is not active: the index entry is not a holder), `unfinished` (an active book of the owner's whose fetch is not done), or `finished`."""
    if not book_id:
        return "stale"
    try:
        root = store.read_book(book_id)
    except KbError:
        return "stale"
    if root.get("state") != "active":
        return "stale"
    version = root.get("current_version")
    done = bool(version) and stages.read(store, book_id, version)["stages"]["fetched"]["status"] in ("done", "skipped")
    keys = root.get("identity_keys") or {}
    if done or root.get("auto_filed") is True or root.get("kind") != "paper" or "url" in keys or "arxiv" in keys:
        return "finished"                     # a book of the crawl's, or one that another capture made (a page, an arXiv paper), is never written into
    return "unfinished"


def _weed(store, book_id, reason):
    """Set a book this command made aside: the event first, as the crawl's `drop` does."""
    try:
        store.append_event(book_id, "capture_failed", reason=reason)
    except (KbError, OSError):
        pass                                  # the state is set even when the event cannot be written: a book that is not active is not a holder
    try:
        store.set_state(book_id, "weeded")
    except (KbError, OSError):
        pass


def _holds(store, book_id, version, digest, size):
    """`same` if the filed `paper.pdf` of the version is a regular file of `size` bytes with the hash `digest`, `other` if it is a regular file
    with other bytes, and `unreadable` for anything else (it cannot be opened or read, or is not a regular file). It is opened without
    following a link and without blocking, and read to `size` bytes at most."""
    try:
        fd = os.open(os.path.join(store.payload_path(book_id, version, "original"), "paper.pdf"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_NOCTTY", 0))
    except OSError:
        return "unreadable"
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return "unreadable"
        if info.st_size != size:
            return "other"
        h, total = hashlib.sha256(), 0
        while total <= size:
            chunk = os.read(fd, min(1 << 20, size + 1 - total))
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
        return "same" if total == size and h.hexdigest() == digest else "other"
    except OSError:
        return "unreadable"
    finally:
        os.close(fd)


def _of_ours(store, book_id):
    """True for a book this command made: one version, whose source has a `file_name` and no `address_asked`. False for any other,
    and for one that cannot be read."""
    try:
        versions = store.version_ids(book_id)
        if len(versions) != 1:
            return False
        source = store.read_version(book_id, versions[0]).get("source")
    except (KbError, OSError):
        return False
    return isinstance(source, dict) and "file_name" in source and "address_asked" not in source


def _note_filed(store, book_id, digest, name, retrieved):
    """The `filed` event of the hash, once."""
    if not any(e.get("event") == "filed" and e.get("sha256") == digest for e in store.read_events(book_id)):
        store.append_event(book_id, "filed", file_name=name, sha256=digest, retrieved=retrieved)


def _file(store, book_id, data, digest, name):
    """File the payload of a book that holds the hash and has none done: adopt a payload that an earlier try filed (it must be these very bytes, and is looked at before anything is written: `reconcile` marks the stage done when it
    adopts), or file this one; then the event and the stage. Returns the version, `WRONG` when an earlier payload holds other bytes or fails `reconcile`'s check, or None (it cannot be read, or the filing does not validate).

    For an earlier payload the order is `_holds`, the `filed` event, `reconcile`, the source write, the mark (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment E): the event comes before
    `reconcile` marks the stage, so that a stop between the two cannot leave a finished book with no event, and the source is written only once the payload is adopted, so that a payload that fails its check leaves the
    version's source as it was and a book of another capture is never taken for one of this command's at a later load."""
    root = store.read_book(book_id)
    source = {"file_name": name, "sha256": digest, "bytes": len(data), "retrieved": now()}
    version = root.get("current_version")
    fresh = not version
    if fresh:
        version = store.add_version(book_id, source=source)
    earlier = store.payload_dir(book_id, version, "original") is not None
    if earlier:
        held = _holds(store, book_id, version, digest, len(data))
        if held != "same":
            return WRONG if held == "other" else None
        _note_filed(store, book_id, digest, name, source["retrieved"])
    elif not fresh:
        store.set_version_source(book_id, version, source)
    outcome = stages.reconcile(store, book_id, version, "fetched", "original")
    if outcome == "invalid":
        return WRONG if earlier else None
    if outcome == "adopted" and not fresh:
        store.set_version_source(book_id, version, source)     # only once the payload is taken, never when `reconcile` is blocked
    if outcome == "run":
        store.file_payload(book_id, version, "original", {"paper.pdf": data}, primary="paper.pdf", tool=TOOL)
    elif outcome == "blocked":
        raise KbError("an earlier filing of this book cannot be finished")
    _note_filed(store, book_id, digest, name, source["retrieved"])
    stages.mark(store, book_id, version, "fetched", "done", tool=TOOL)
    return version


def capture(store, ident, path, max_bytes=MAX_BYTES, step_hook=None):
    """File one PDF file as a book of the owner's (see the module). `step_hook` is called with `made` and `claimed` (tests pause the capture there)."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise KbError("the size limit must be a whole number from 1")
    hook = step_hook or (lambda step: None)
    path = os.fsdecode(path)                  # a text or bytes path, or a path object
    name = clean_name(path)
    data, why = _read(path, max_bytes)
    if why:
        return _result("refused", name, reason=why)
    if not data.startswith(HEADER):
        return _result("refused", name, reason="it does not begin like a PDF")
    digest = hashlib.sha256(data).hexdigest()

    holder = ident.lookup("sha256", digest)
    try:
        state = _state(store, holder)
    except KbError:
        return _result("refused", name, holder, reason="the library cannot say whether it holds this file (the stages of a book cannot be read)")
    if state == "finished":
        return _result("duplicate", name, holder, store.read_book(holder).get("current_version"))
    if state == "unfinished":
        ours = _of_ours(store, holder)                                     # read before `_file` writes a source
        version = _file(store, holder, data, digest, name)
        if version == WRONG and ours:
            try:
                _set_aside(store, holder, WRONG_REASON, WRONG_NOT_SET_ASIDE)
            except KbError as e:
                return _result("refused", name, holder, reason=str(e))
            # set aside: the file is filed as a new book below, as for a stale holder
        elif version is None or version == WRONG:
            return _result("refused", name, holder, reason=WRONG_REASON)
        else:
            return _result("filed", name, holder, version)

    book_id = ids.new_book_id()
    store.create_book(title=name, kind="paper", identity_keys={"sha256": [digest]}, book_id=book_id)
    try:
        hook("made")
        if holder is None:
            ident.register("sha256", digest, book_id)
        else:
            ident.reassign("sha256", digest, book_id)                      # the entry named a book that is not a holder
        winner = ident.lookup("sha256", digest)
        if winner != book_id:
            if _state(store, winner) != "stale":
                _weed(store, book_id, "another capture claimed the hash first")
                return _result("duplicate", name, winner, store.read_book(winner).get("current_version"))
            ident.reassign("sha256", digest, book_id)
        hook("claimed")
        version = _file(store, book_id, data, digest, name)
        if version is None or version == WRONG:
            _weed(store, book_id, "the filing does not validate")
            return _result("refused", name, reason="the filing does not validate")
        return _result("filed", name, book_id, version)
    except BaseException:
        _weed(store, book_id, "the capture did not finish")
        raise


def expand(paths):
    """The work of one call: a list of `("file", path)`, `("skipped", cleaned name, reason)` and `("refused", cleaned name, reason)` (a folder that cannot be read). A path that is a folder (a link to a folder is followed: the owner named it) gives the entries directly inside it, in name order: those whose name ends in `.pdf` in any
    case and that are not folders are files (a link with that name is a file too: `capture` refuses it, so that the owner sees it), every other entry is skipped with its reason, and no folder is entered. Any other
    path is a file, whatever its name (`capture` says what it is)."""
    work = []
    for path in paths:
        path = os.fsdecode(path)
        if not os.path.isdir(path):
            work.append(("file", path))
            continue
        try:
            with os.scandir(path) as scan:
                entries = sorted(scan, key=lambda e: e.name)
        except OSError:
            work.append(("refused", clean_name(path), "the folder cannot be read"))      # only its cleaned base name is shown, never its path
            continue
        for entry in entries:
            name = textutil.clean(entry.name, NAME_CHARS) or "untitled"
            try:
                is_folder = entry.is_dir(follow_symlinks=False)
            except OSError:
                work.append(("skipped", name, "it cannot be examined"))
                continue
            if is_folder:
                work.append(("skipped", name, "it is a folder"))
            elif entry.name.lower().endswith(".pdf"):
                work.append(("file", entry.path))
            else:
                work.append(("skipped", name, "it is not a PDF file"))
    return work


def load(store, ident, paths, max_bytes=MAX_BYTES):
    """Capture every file of `expand(paths)` in turn and yield one dict for each: the result of `capture` (`filed`, `duplicate` or `refused`), or `skipped` with a reason. An error of any kind for one file (the store, the file system, the index database) is a refusal of that file,
    with a cleaned reason, and the next file is taken. The caller holds `locks`. First, an empty book a kill left is taken up
    (`_take_up_empty`)."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise KbError("the size limit must be a whole number from 1")
    _take_up_empty(store, ident)
    for item in expand(paths):
        if item[0] in ("skipped", "refused"):
            yield _result(item[0], item[1], reason=item[2])
            continue
        try:
            yield capture(store, ident, item[1], max_bytes=max_bytes)
        except Exception as e:                                # a stop by the owner (KeyboardInterrupt) is not caught: it ends the run
            yield _result("refused", clean_name(item[1]), reason=textutil.clean(str(e) or getattr(e, "strerror", None) or type(e).__name__, 200))
