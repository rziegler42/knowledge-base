"""The fetcher `github-repo`: a GitHub repository's root, taken as the archive of its default branch at a commit (`capture_repo`). Its claim is `(owner, repository)`."""
from .. import capture_repo, webclient
from . import Fetcher, PASS, Reason

NO_COMMIT = "no commit in the final address"               # a repository whose archive was not at a commit of it (`capture_repo.NOT_PINNED`)
NOT_ARCHIVE = "not a repository archive"                    # (`capture_repo.NOT_ARCHIVE`)


def _claim(address):
    return capture_repo.root(address)


def _prepare(limits, _row, pdf_only):
    if limits.repo_bytes is None or pdf_only:
        return PASS                  # repositories are off, or the row must arrive as a PDF: the address is a page's
    return {"max_bytes": limits.repo_bytes, "timeout": limits.timeout, "total_timeout": limits.total_timeout}


def _call(store, ident, address, _claim_, fn=None, **kwargs):
    return (fn or capture_repo.capture)(store, ident, address, **kwargs)


FETCHER = Fetcher(name="github-repo", claim=_claim, call=_call, types=webclient.ARCHIVE_TYPES, kinds=("repository",),
                  held_key=lambda claim: ("url", capture_repo.repository_key(*claim)), duplicate_requested=False, prepare=_prepare,
                  reasons=(Reason(capture_repo.NOT_PINNED, "rejected", NO_COMMIT, "the file could not be used"),
                           Reason(capture_repo.NOT_ARCHIVE, "rejected", NOT_ARCHIVE, "the file could not be used")))
