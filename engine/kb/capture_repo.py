"""Capture a GitHub repository at a commit: the archive of its default branch, stored unchanged and never opened here.

A candidate whose address is exactly a repository's root (`https://github.com/<owner>/<repo>`) is taken by asking for
`https://github.com/<owner>/<repo>/archive/HEAD.tar.gz` through the crawl's guarded client. GitHub answers with a redirect to
`https://codeload.github.com/<owner>/<repo>/tar.gz/<commit>`: **every hop is checked against those two shapes before it is
requested** (the owner and the repository compared without case, the commit 40 hex digits), so a redirect anywhere else, a renamed
repository included, is refused before a byte is asked of it and before a unit of another site is taken. The final address is
checked again, and its commit is the pin. Only this request takes the archive types (`webclient.ARCHIVE_TYPES`), and the client
refuses a body of those types that does not start like gzip.

The archive is filed as `repo.tar.gz`, the primary file of a book of the kind `repository`, whose identity key is the root address
in lower case (`url`) and which records the commit (`repo_commit`, and in the version's source). **Nothing here unpacks, reads or
decompresses the archive**: that is the sandboxed scan's work. A refusal raises `webclient.Refused` with a fixed text and records
nothing; a failed fetch (a status, a timeout, a body over the cap) is recorded in a book of the kind `repository`, which a later
try fills, as `capture_url` does for a page (the plan `2026-12-07-take-text-markdown-and-git-repositories-from-the-web`, Increment C)."""
import copy
import hashlib
import re
from urllib.parse import urlsplit

from . import KbError, __version__, capture_url, ids, stages, textutil, webaddr, webclient
from .capture_url import FetchError
from .store import now

TOOL = f"capture-repo {__version__}"
HOST, CODELOAD = "github.com", "codeload.github.com"
ACCEPT = "application/x-gzip, application/gzip;q=0.9, application/octet-stream;q=0.5"
NOT_PINNED = "the archive is not at a commit of the repository asked for"      # a hop or the final address off the two shapes
NOT_ARCHIVE = "the repository's answer is not an archive"                       # a type that is not an archive's, or a body that does not start like gzip
FILE = "repo.tar.gz"

_OWNER = r"[A-Za-z0-9][A-Za-z0-9-]{0,38}"   # GitHub's names: letters, digits and hyphens, never a hyphen first, at most 39 (older names end in one or hold two in a row)
_REPO = r"[A-Za-z0-9._-]{1,100}"
_ROOT = re.compile(rf"/({_OWNER})/({_REPO})/?")
_ARCHIVE_PATH = re.compile(rf"/({_OWNER})/({_REPO})/archive/HEAD\.tar\.gz")
_CODELOAD_PATH = re.compile(rf"/({_OWNER})/({_REPO})/tar\.gz/([0-9A-Fa-f]{{40}})")
# first parts of a path on github.com that are GitHub's own pages and never an owner (GitHub reserves them as names)
RESERVED = frozenset({"about", "apps", "collections", "contact", "customer-stories", "enterprise", "events", "explore", "features", "issues", "login", "marketplace", "new", "notifications",
                      "orgs", "organizations", "pricing", "pulls", "readme", "search", "security", "settings", "site", "solutions", "sponsors", "team", "topics", "trending", "users", "codespaces",
                      "resources", "join", "edu", "mobile", "premium-support", "why-github", "account", "dashboard", "watching", "stars",
                      "advisories", "copilot", "models"})


def _canonical(address):
    """Whether `address` is already in its canonical form: `webaddr.canon_address` leaves it unchanged (no white space or control character, no empty
    query or fragment, the scheme and host in lower case). `urlsplit` alone drops a tab or a line break without a word, so every check here asks this first."""
    try:
        return webaddr.canon_address(address) == address
    except KbError:
        return False


def root(address):
    """`(owner, repo)` when `address` is exactly the root of a GitHub repository (https, the host `github.com`, no port, query or fragment, at most a trailing slash), else None. Makes no request.

    The address must already be in its canonical form (`webaddr.canon_address` leaves it unchanged: no white space, no empty query or fragment, the
    scheme and host in lower case), and a repository's name made only of dots is none."""
    try:
        parts = urlsplit(address)
        port = parts.port
    except (ValueError, TypeError, AttributeError):
        return None
    if parts.scheme != "https" or parts.hostname != HOST or parts.netloc.lower() != HOST or port is not None or parts.query or parts.fragment:
        return None
    m = _ROOT.fullmatch(parts.path)
    if not m or m.group(1).lower() in RESERVED or set(m.group(2)) == {"."} or m.group(2).lower().endswith(".git"):
        return None
    if not _canonical(address):
        return None
    return m.group(1), m.group(2)


def repository_key(owner, repo):
    """The identity key of a repository: its root address in lower case (GitHub's names do not tell case apart)."""
    return f"https://{HOST}/{owner.lower()}/{repo.lower()}"


def _same(m, owner, repo):
    return m is not None and m.group(1).lower() == owner.lower() and m.group(2).lower() == repo.lower()


def pinned(address, owner, repo):
    """The commit (40 hex digits, in lower case) when `address` is `https://codeload.github.com/<owner>/<repo>/tar.gz/<commit>` of this repository exactly, else None."""
    try:
        parts = urlsplit(address)
        port = parts.port
    except (ValueError, TypeError, AttributeError):
        return None
    if parts.scheme != "https" or parts.hostname != CODELOAD or parts.netloc.lower() != CODELOAD or port is not None or parts.query or parts.fragment:
        return None
    m = _CODELOAD_PATH.fullmatch(parts.path)
    return m.group(3).lower() if _same(m, owner, repo) and _canonical(address) else None


def _is_request(address, owner, repo):
    try:
        parts = urlsplit(address)
        port = parts.port
    except (ValueError, TypeError, AttributeError):
        return False
    if parts.scheme != "https" or parts.hostname != HOST or parts.netloc.lower() != HOST or port is not None or parts.query or parts.fragment:
        return False
    return _same(_ARCHIVE_PATH.fullmatch(parts.path), owner, repo) and _canonical(address)


def _policy(policy, owner, repo, address):
    """The policy of the archive's request: the caller's, with the archive types and a check that refuses any hop off the two shapes **before** the caller's own check (which takes a unit of another site's day).
    Before the first hop the caller's check is also asked about the candidate's own `address`, the repository's root, which is never requested: a list that names the root (an exact address of URLhaus) still
    refuses it."""
    own = copy.copy(policy)
    own.types, own.accept = webclient.ARCHIVE_TYPES, ACCEPT
    base = policy.check
    hops = []

    def check(hop):
        first = not hops
        hops.append(hop)
        if not (_is_request(hop, owner, repo) if first else pinned(hop, owner, repo)):              # the request first, and after it only the archive at a commit: a redirect back to the request is refused, not looped
            return NOT_PINNED
        if base is None:
            return None
        return (base(address) if first else None) or base(hop)

    own.check = check
    return own


def _result(status, book_id, version_id, reason=None):
    out = {"status": status, "book_id": book_id, "version_id": version_id}
    if reason is not None:
        out["reason"] = reason
    return out


def _fetched(store, book_id, version_id):
    return stages.read(store, book_id, version_id)["stages"]["fetched"]["status"]


def _register(store, ident, book_id, version_id):
    source = store.read_version(book_id, version_id)["source"]
    store.merge_identity_keys(book_id, set_keys={"url": source["repository"], "repo_commit": source["commit"]}, add_keys={"sha256": [source["sha256"]]})
    ident.reassign("url", source["repository"], book_id)
    ident.register("sha256", source["sha256"], book_id)


def capture(store, ident, address, *, policy, max_bytes, timeout=capture_url.TIMEOUT, total_timeout=capture_url.TOTAL_TIMEOUT, auto_filed=False, fetcher=None):
    """Capture the repository whose root `address` names (`root`; any other address raises KbError and records nothing). Returns a dict whose status is:

    filed      the archive was fetched and stored, in a new book or in a book of the kind `repository` whose earlier fetch had failed;
    held       a book of the kind `repository` holds it, or (with `auto_filed`) a book that is not the crawl's holds the address: nothing was requested;
    duplicate  a book of the crawl's of another kind (a page filed before) holds the address: nothing was requested and nothing changed;
    failed     the fetch failed (a status, a timeout, an archive over `max_bytes`); the reason is recorded in the book's stage state.

    `policy` is the caller's `webclient.Policy` (the crawl's, with its hook); a refusal raises `webclient.Refused`: the policy's own refusals pass through unchanged, and those of this capture are `NOT_PINNED` and
    `NOT_ARCHIVE`."""
    found = root(address)
    if found is None:
        raise KbError("not the root address of a GitHub repository")
    if type(max_bytes) is not int or max_bytes < 1:
        raise KbError("max_bytes is a whole number of bytes, at least 1")
    owner, repo = found
    key = repository_key(owner, repo)
    asked = f"https://{HOST}/{owner}/{repo}"
    store._guard()

    book_id = (capture_url._live(store, ident, "url", key) or capture_url._live(store, ident, "url", key + "/")
               or capture_url._live(store, ident, "url", asked) or capture_url._live(store, ident, "url", asked + "/"))
    version_id = None
    if book_id:
        held = store.read_book(book_id)
        version_id = held["current_version"]
        if auto_filed and held.get("auto_filed") is not True:
            return _result("held", book_id, version_id)              # the owner's book: the crawl writes nothing into it
        if held.get("kind") != "repository":
            return _result("duplicate", book_id, version_id)          # a page of the crawl's at this address (taken before repositories were): it is not taken again
        if version_id and _fetched(store, book_id, version_id) in ("done", "skipped"):
            return _result("held", book_id, version_id)
        if version_id and stages.reconcile(store, book_id, version_id, "fetched", "original") == "adopted":
            _register(store, ident, book_id, version_id)             # an archive filed before a stop
            return _result("held", book_id, version_id)

    request = f"https://{HOST}/{owner}/{repo}/archive/HEAD.tar.gz"
    try:
        try:
            page = capture_url.policy_fetch(_policy(policy, owner, repo, address), request, max_bytes, timeout, total_timeout)
        except webclient.Refused as e:
            text = str(e)
            if text.startswith("not an expected type: ") or text.startswith("the response says it is ") or text == "the response has no Content-Type":
                raise webclient.Refused(NOT_ARCHIVE) from None        # the server's type is in the text: only a fixed one goes on
            raise
        commit = pinned(page.final, owner, repo)
        if commit is None:
            raise webclient.Refused(NOT_PINNED)                       # a 200 with no redirect, or a final address the hops did not show
        if page.body[:2] != b"\x1f\x8b":
            raise webclient.Refused(NOT_ARCHIVE)                      # (the client's sniff has refused it already)
    except FetchError as e:
        if capture_url.is_refusal(e):
            raise
        reason = textutil.clean(str(e), 300)
        if not book_id:
            book_id = ids.new_book_id()
            ident.reassign("url", key, book_id)                       # recorded first, so a stop after the book is made still finds it
            store.create_book(title=f"{owner}/{repo}", kind="repository", identity_keys={"url": key}, book_id=book_id, auto_filed=auto_filed)
            store.append_event(book_id, "found", repository=key)
        if not version_id:
            version_id = store.add_version(book_id, source={"repository": key, "address_asked": asked})
        stages.mark(store, book_id, version_id, "fetched", "failed", reason=reason, tool=TOOL)
        return _result("failed", book_id, version_id, reason)

    digest = hashlib.sha256(page.body).hexdigest()
    source = {"repository": key, "address_asked": asked, "address_request": request, "address_final": page.final, "commit": commit, "http_status": page.status, "retrieved": now(),
              "headers": page.headers, "sha256": digest, "bytes": len(page.body)}
    if fetcher:
        source["fetcher"] = fetcher            # the fetcher that filed it (`docs/specs/fetchers.md`); only a filed version's source has it
    if not book_id:
        book_id = ids.new_book_id()
        ident.reassign("url", key, book_id)
        store.create_book(title=f"{owner}/{repo}", kind="repository", identity_keys={"url": key, "repo_commit": commit}, book_id=book_id, auto_filed=auto_filed)
    if version_id:
        store.set_version_source(book_id, version_id, source)
    else:
        version_id = store.add_version(book_id, source=source)
    store.file_payload(book_id, version_id, "original", {FILE: page.body}, primary=FILE, tool=TOOL)
    _register(store, ident, book_id, version_id)
    store.append_event(book_id, "filed", repository=key, commit=commit, sha256=digest, retrieved=source["retrieved"])
    stages.mark(store, book_id, version_id, "fetched", "done", tool=TOOL)
    return _result("filed", book_id, version_id)
