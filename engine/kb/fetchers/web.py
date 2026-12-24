"""The fetcher `web`: a web page, a PDF, plain text or Markdown, with one guarded GET (`capture_url`). It is the general fetcher, last in the registry: it claims every
address that has a canonical form, and its claim is that form. It looks nothing up before a request: the capture itself finds a held address, and resumes a book of an
earlier try that failed or stopped."""
from .. import KbError, capture_url, webaddr
from . import Fetcher

PDF = "application/pdf"


def _claim(address):
    try:
        return webaddr.canon_address(address)
    except KbError:
        return None


def _prepare(limits, row, pdf_only):
    kwargs = {"max_bytes": limits.max_bytes, "timeout": limits.timeout, "total_timeout": limits.total_timeout, "types": (PDF,) if pdf_only else None}
    if limits.pdf_bytes:                                     # with no PDF limit the capture is called exactly as before
        kwargs.update(pdf_max_bytes=limits.pdf_bytes, page_max_bytes=limits.page_bytes)
        title = row.get("title") if hasattr(row, "get") else None
        if isinstance(title, str) and title:
            kwargs["title"] = title          # the title the source gave, which the capture sets on a paper with none; a value that is not text (a BLOB a writer of the file stored) is no title
    if limits.text_bytes:
        kwargs["text_max_bytes"] = limits.text_bytes
    return kwargs


def _call(store, ident, address, _claim_, fn=None, **kwargs):
    return (fn or capture_url.capture)(store, ident, address, **kwargs)       # the module's capture, looked up now (a test patches it)


FETCHER = Fetcher(name="web", claim=_claim, call=_call, types=capture_url.PAGE_TYPES + capture_url.TEXT_TYPES + (PDF,), kinds=("web page", "paper", "text"),
                  prepare=_prepare, general=True)
