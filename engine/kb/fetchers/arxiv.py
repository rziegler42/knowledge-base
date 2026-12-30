"""The fetcher `arxiv`: an arXiv paper, from its API and its PDF (`capture_arxiv`). It claims an arXiv address of an abstract or a PDF, and its claim is the paper's id
without a version (the crawl takes the latest)."""
from .. import KbError, capture_arxiv, webaddr
from . import Fetcher, Limits, Rejected, PDF_OFF

MAX_ARXIV_ID = 40          # a real id is at most 20 characters (`math.GT/0309136`); a longer one is not read as a paper's


def arxiv_id(address):
    """The id of the paper that a canonical address names (`webaddr.identity_key` reads it: the hosts of `webaddr.is_arxiv_host`, an `/abs/` or
    `/pdf/` path, a legacy id with a slash, a version and a final `.pdf` that it drops), or `None` when the address is not a paper's. The version is dropped on purpose:
    the crawl takes the latest. It makes no request."""
    try:
        key = webaddr.identity_key(address)
    except KbError:
        return None
    paper = key[6:] if key.startswith("arxiv:") else None
    return paper if paper is not None and len(paper) <= MAX_ARXIV_ID else None        # a legacy id has no length of its own: a long one is junk, and would be sent to arXiv, kept as a key and tried again


def named_version(address):
    """The id with the version an address of a paper names (`2101.00001v1` for `/abs/2101.00001v1`), or None when it names no version or
    is not a paper's (`arxiv_id`). Only the owner's `kb capture` uses it, so that the version asked for is the one captured; the claim,
    which the crawl takes, stays without a version (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`,
    increment B)."""
    import re
    from urllib.parse import urlsplit
    paper = arxiv_id(address)
    if paper is None:
        return None
    try:
        path = urlsplit(webaddr.canon_address(address)).path
    except KbError:
        return None
    found = re.search(r"v([1-9][0-9]{0,5})(?:\.pdf)?$", path, re.ASCII)
    if found is None or not path.endswith(paper + "v" + found.group(1) + (".pdf" if path.endswith(".pdf") else "")):
        return None
    try:
        base, version = capture_arxiv.parse_id(f"{paper}v{found.group(1)}")
    except KbError:
        return None
    return f"{base}v{version}" if base == paper and version is not None else None


def _prepare(limits, _row, _pdf_only):
    if limits.pdf_bytes is None:
        return Rejected(PDF_OFF)
    return {"max_bytes": limits.pdf_bytes, "timeout": limits.timeout, "total_timeout": limits.total_timeout}


def _call(store, ident, _address, claim, fn=None, **kwargs):
    return (fn or capture_arxiv.capture)(store, ident, claim, **kwargs)       # the module's capture, looked up now (a test patches it)


FETCHER = Fetcher(name="arxiv", claim=arxiv_id, call=_call, limits=Limits(max_bytes=capture_arxiv.PDF_MAX_BYTES),
                  types=capture_arxiv.METADATA_TYPES + ("application/pdf",), kinds=("preprint",),
                  held_key=lambda claim: ("arxiv", claim), prepare=_prepare)
