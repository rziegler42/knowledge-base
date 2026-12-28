"""The reader of the crawl's key files (`docs/specs/population.md`, "A key is a credential"; plan
`2026-12-28-give-the-key-reader-its-own-module-and-let-a-walk-refusal-end-only-the-walk`, Increment A, which moved it here from `kb/urlhaus.py`
without a change to any check or message).

Every key file of the crawl (`urlhaus.key`, `openalex.key`, `langsearch.key`, `github.key`) is read by `read_key`, which gives the key or raises
`KeyFileError`. The file must be a regular file that is not a link, has one name only (no second hard link), mode 600 exactly, owned by the current
user, in a folder owned by the current user, and hold one printable line with no space, of `MIN_KEY_LENGTH` to `MAX_KEY_BYTES` characters. A message
never holds any of the file's text. `_plain_key` is the rule of a key's text, which URLhaus also checks a key by before a request."""
import os
import stat

from . import KbError

MIN_KEY_LENGTH = 16
MAX_KEY_BYTES = 200


class KeyFileError(KbError):
    """A key file that is refused. The message is safe to log and never holds the key."""


def read_key(path):
    """The key in a key file, or `KeyFileError`: a regular file that is not a link, has one name only (no second hard link), mode 600 exactly, owned by the current
    user, in a folder owned by the current user, one printable line with no space, at most 200 characters. The message
    never holds any of the file's text."""
    if not isinstance(path, (str, os.PathLike)):
        raise KeyFileError("the key file path must be a path")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, ValueError) as e:
        raise KeyFileError(f"the key file cannot be opened ({getattr(e, 'strerror', None) or 'bad path'})") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise KeyFileError("the key file is not a regular file")
        if info.st_uid != os.getuid():
            raise KeyFileError("the key file is not owned by the current user")
        if stat.S_IMODE(info.st_mode) != 0o600:
            raise KeyFileError("the key file must have mode 600")
        if info.st_nlink != 1:   # a second name elsewhere would let whoever can write there swap or read the key the crawl trusts
            raise KeyFileError("the key file has more than one link")
        if os.stat(os.path.dirname(os.path.abspath(os.fspath(path)))).st_uid != os.getuid():
            raise KeyFileError("the key file's folder is not owned by the current user")
        data = os.read(fd, MAX_KEY_BYTES + 4)
    except OSError as e:
        raise KeyFileError(f"the key file cannot be read ({e.strerror})") from None
    finally:
        os.close(fd)
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise KeyFileError("the key file is not plain ASCII text") from None
    if text.endswith("\r\n"):
        text = text[:-2]
    elif text.endswith("\n"):
        text = text[:-1]
    if not text:
        raise KeyFileError("the key file is empty")
    if len(text) < MIN_KEY_LENGTH:
        raise KeyFileError("the key file holds a line that is too short to be a key")
    if len(text) > MAX_KEY_BYTES:
        raise KeyFileError("the key file holds more than one short line")
    if not _plain_key(text):
        raise KeyFileError("the key file must hold one line of printable characters with no space")
    return text


def _plain_key(text):
    return isinstance(text, str) and MIN_KEY_LENGTH <= len(text) <= MAX_KEY_BYTES and all(33 <= ord(c) < 127 for c in text)
