"""The owner's capture of any address through the fetcher that claims it (`docs/specs/fetchers.md`, "The callers"; the plan
`2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, Increment B).

`capture(store, ident, address, *, index_root, plan, limits, allow_private, matcher, registry=None, pacer=None)` puts the address in its canonical form, asks the
registry which fetcher takes it, and captures it through that fetcher under **one shared-client policy**:

- the honest generic user agent, whatever the crawl plan's `user_agent` says, as `capture-url` sends;
- the crawl plan's pacing (`min_gap_s` and `jitter`, and `min_gap_arxiv_s` for `arxiv.org`), on the shared pacer, so a capture keeps the crawl's spacing of a site;
- the content types of the kinds that are on: pages, then text and PDF only when their limit is on, as `crawlfetch.build` sets them;
- as its check on every hop, the fetcher's `hop_check` (the hosts other fetchers hold, with the same registry) around `crawllists.address_hook`: the stop file, the
  owner's blacklist and the stored copies of the public lists.

It returns the capture's dict with `fetcher` added, and `lists` when no stored copy of a public block list is in use. A refusal, before or during the fetch, is a
`KbError` and records nothing. `limits(...)` makes the caller's limits from the command's sizes, and `load_matcher(plan, index_root)` the matcher of the lists.
This module makes no request of its own and reads no list from the network."""
import datetime
import os

from . import KbError, config, crawllists, crawlplan, fetchers, webaddr, webclient
from . import capture_url

MIB, KIB = 1024 * 1024, 1024
PAGE_MB, PDF_MB, TEXT_KB, REPO_MB = 20, 50, 2048, 50       # the command's defaults: a page as `capture-url`'s cap, a PDF as an arXiv paper's, a text as the crawl plan's
ARXIV_SITE = "arxiv.org"                                    # arXiv's API host and its PDF host are one site to the pacer, as in the crawl
OWNER_ONLY = "owner blacklist only"


def limits(*, page_mb=PAGE_MB, pdf_mb=PDF_MB, text_kb=TEXT_KB, repo_mb=REPO_MB, timeout=capture_url.TIMEOUT, total_timeout=capture_url.TOTAL_TIMEOUT):
    """The caller's limits (`fetchers.CallerLimits`) as the crawl maps them: 0 turns a kind off, a text is at most the page cap, and a request's cap is the larger of the
    page cap and the PDF cap. A page cap of 0, or a size that is not a whole number from 0, is a `KbError`."""
    for name, value in (("page", page_mb), ("PDF", pdf_mb), ("text", text_kb), ("repository", repo_mb)):
        if type(value) is not int or value < 0:
            raise KbError(f"the {name} limit is a whole number from 0")
    if page_mb < 1:
        raise KbError("the page limit is at least 1")
    for name, value in (("timeout", timeout), ("total timeout", total_timeout)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
            raise KbError(f"the {name} is a number of seconds above 0")
    page = page_mb * MIB
    pdf = pdf_mb * MIB or None
    text = min(text_kb * KIB, page) or None
    repo = repo_mb * MIB or None
    return fetchers.CallerLimits(max(page, pdf or 0), timeout, total_timeout, pdf, text, repo, page)


def plan_of(path=None):
    """The crawl plan the command reads: the file (`crawl-plan.txt` in the config folder), or the spec's defaults when it is missing, with the owner's blacklist and allow
    file then looked for in the config folder. A file that cannot be read is a `KbError`."""
    path = path or os.path.join(config.config_dir(), "crawl-plan.txt")
    if os.path.lexists(path):
        return crawlplan.read_plan(path)
    plan = crawlplan.defaults()
    plan["blacklist"] = os.path.join(config.config_dir(), "crawl-blacklist.txt")
    plan["allow"] = os.path.join(config.config_dir(), "crawl-allow.txt")
    return plan


def load_matcher(plan, index_root, now=None):
    """The matcher of the owner's blacklist, the allow file and the stored copies of the public lists, as the crawl's lists step builds it, with no request; and,
    when the plan turns URLhaus recent mode on, the URLs URLhaus gave that the crawl kept (their state is read, never the key, and nothing is asked of URLhaus)."""
    from . import urlhaus, weblists
    folder = crawllists.lists_folder(index_root)
    matcher = weblists.Matcher(plan["blacklist"], plan["allow"], folder, plan["pinned_hosts"])
    if plan.get("urlhaus_recent"):
        urlhaus.Source(folder, os.path.join(config.config_dir(), crawllists.KEY_FILE)).load_into(
            matcher, now or datetime.datetime.now(datetime.timezone.utc), crawlplan.lists_plan(plan))
    return matcher


def _policy(fetcher, plan, limits, allow_private, matcher, index_root, registry, pacer):
    types = capture_url.PAGE_TYPES + (capture_url.TEXT_TYPES if limits.text_bytes else ()) + (("application/pdf",) if limits.pdf_bytes else ())
    gap, jitter = plan["min_gap_s"], plan["jitter"]
    return webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=gap, jitter=jitter, max_redirects=capture_url.MAX_REDIRECTS, follow_redirects=True, types=types,
                            check=fetchers.hop_check(fetcher, crawllists.address_hook(index_root, matcher), registry), allow_private=bool(allow_private),
                            suffixes=matcher.suffixes() or None, pacer=pacer, site_gaps={ARXIV_SITE: (plan.get("min_gap_arxiv_s", gap), jitter)},
                            host_gaps=webclient.arxiv_host_gaps(plan.get("min_gap_arxiv_s", gap), jitter),
                            type_caps={t: limits.text_bytes for t in capture_url.TEXT_TYPES} if limits.text_bytes else None)


def capture(store, ident, address, *, index_root, plan, limits, allow_private, matcher, registry=None, pacer=None):
    """See the module's text."""
    if not isinstance(address, str):
        raise KbError("the address is text")
    try:
        address = webaddr.canon_address(address)
    except KbError as e:
        raise KbError(f"the address is not usable: {e}") from None
    fetcher, claim, prepared = fetchers.choose(address, lambda f, c: f.prepare(limits, {}, False), registry)
    if isinstance(prepared, fetchers.Rejected):
        raise KbError(prepared.reason)
    if fetcher is None:
        raise KbError("no fetcher takes the address")
    policy = _policy(fetcher, plan, limits, allow_private, matcher, index_root, registry, pacer)
    kwargs = fetchers.apply_limits(fetcher, policy, dict(prepared))
    if fetcher.name == "arxiv":
        from .fetchers import arxiv
        claim = arxiv.named_version(address) or claim          # the owner's capture keeps the version the address names; the crawl's claim has none
    try:
        out = fetcher.capture(store, ident, address, claim, policy=policy, auto_filed=False, **kwargs)
    except webclient.Refused as e:
        raise KbError(str(e)) from None                    # the client's text, already cleaned and cut; nothing was recorded
    out = {**out, "fetcher": fetcher.name}
    if not matcher.stored_lists():
        out["lists"] = OWNER_ONLY
    return out
