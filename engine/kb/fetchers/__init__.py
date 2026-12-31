"""The fetchers: one ordered list of the ways the engine takes a source, and the rules every caller applies through it (`docs/specs/fetchers.md`; the plan
`2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`).

A **fetcher** takes the sources of one site, or one kind of site, and declares what it takes and how. It is a frozen `Fetcher`:

- `name`;
- `claim(address)`: a pure test of a canonical address, with no request, that gives the fetcher's claim (what its capture is called with) or `None`;
- `exclusive_hosts`: the hosts no other fetcher may reach, not even through a redirect, with every host below them;
- `contacts`: the exact hosts it may reach, or `None` for any;
- `limits`: its own `Limits` (a size, two times and a least gap), each `None` for none of its own;
- `types`: every content type it may take;
- `kinds`: the kinds of book it files; `needs`: what it needs from the owner, or `None`;
- `held_key(claim)`: the identity kind and value that a caller checks before any request, or `None`;
- `duplicate_requested`: whether a duplicate it returns made a request;
- `prepare(limits, row, pdf_only)`: for the crawl, the keyword arguments of its capture, `Rejected(reason)`, or `PASS` (the address goes on to the next fetcher);
- `reasons`: the fixed refusal texts it raises, each a `Reason` with the crawl's outcome and the text an agent is shown;
- `general`: true for the one fetcher that takes any address no other takes;
- `log_secrets()`: the values the crawl names to its log as secrets before the fetcher's first request (a contact it sends), or `()`;
- `crawl_note`: for a fetcher that waits to be named, what the owner is told in the approval's summary when the plan names it (what it sends, and to whom);
- `named_only`: true for a fetcher that the crawl, and the add of a request by address, take only once the crawl plan's `fetchers` key names it (`gated`); the owner's
  `kb capture` takes it whatever the plan says;
- `call(store, ident, address, claim, **kwargs)`: its capture.

**The registry** (`REGISTRY`) is a tuple in code, the most specific first; nothing outside the engine adds to it. `choose` gives the first fetcher that claims an address and
does not pass it on, after the held hosts: an address on a host one fetcher holds goes only to that fetcher, and is refused with `HELD` when it does not take it. `hop_check`
wraps a check of a policy so that every hop is refused, before the check itself is asked, when its host is held by another fetcher or is not among the asking fetcher's
`contacts`. A host is compared in its canonical form (`webaddr.canon_host`: no case, no trailing dot, the ASCII form of a name), and a host that has none is refused
(`UNREADABLE`). Hosts are compared by name only: an IP address of a held site is not known to be the site's.

The package imports nothing of the crawl (`crawlfetch` imports it)."""
from collections import namedtuple
from dataclasses import dataclass
from urllib.parse import urlsplit

from .. import KbError, webaddr

HELD = "the site is taken only by its own fetcher"
OFF_CONTACTS = "the host is not one that its fetcher may reach"
UNREADABLE = "the host of the address cannot be read"
PDF_OFF = "pdf not safe to convert"            # `crawlfetch.PDF_REASON`: a PDF that the run does not take
NOT_TURNED_ON = "the crawl plan does not turn this fetcher on"

Limits = namedtuple("Limits", "max_bytes timeout total_timeout gap", defaults=(None, None, None, None))
Rejected = namedtuple("Rejected", "reason")
Reason = namedtuple("Reason", "text kind reason agent")      # `text` raised as a refusal; `kind` and `reason` the crawl's outcome; `agent` what request news shows
PASS = object()

# the reasons of the registry itself, which every caller may meet
OWN_REASONS = (Reason(HELD, "rejected", HELD, "the address is blocked"),
               Reason(OFF_CONTACTS, "rejected", OFF_CONTACTS, "the address is blocked"),
               Reason(UNREADABLE, "rejected", UNREADABLE, "the address is blocked"))
NAMED_REASON = Reason(NOT_TURNED_ON, "rejected", NOT_TURNED_ON, "the address is blocked")


def _none(_claim):
    return None


def _no_prepare(_limits, _row, _pdf_only):
    return PASS


def _no_secrets():
    return ()


CallerLimits = namedtuple("CallerLimits", "max_bytes timeout total_timeout pdf_bytes text_bytes repo_bytes page_bytes")   # a caller's limits, as `prepare` reads them (`None` turns a kind off)


@dataclass(frozen=True)
class Fetcher:
    name: str
    claim: object
    call: object
    exclusive_hosts: tuple = ()
    contacts: tuple = None
    limits: Limits = Limits()
    types: tuple = ()
    kinds: tuple = ()
    needs: object = None
    held_key: object = _none
    duplicate_requested: bool = True
    prepare: object = _no_prepare
    reasons: tuple = ()
    general: bool = False
    named_only: bool = False
    crawl_note: str = ""
    log_secrets: object = _no_secrets

    def capture(self, store, ident, address, claim, *, override=None, **kwargs):
        """Its capture, or `override` when the caller gives one (the crawl's tests give theirs). Its own capture is given the fetcher's name,
        which the version it files records; an override is not."""
        if override is not None:
            return self.call(store, ident, address, claim, fn=override, **kwargs)
        return self.call(store, ident, address, claim, fetcher=self.name, **kwargs)


def _host(host):
    """The canonical form of a host, or `None` when it has none."""
    if not isinstance(host, str) or not host:
        return None
    try:
        return webaddr.canon_host(host)
    except KbError:
        return None


def _within(host, hosts):
    return any(host == h or host.endswith("." + h) for h in hosts)


def _declared(hosts):
    """A fetcher's declared hosts in canonical form; one that has none is an error of the fetcher (it would never match, and a held host must not fail open)."""
    out = []
    for h in hosts:
        canon = _host(h)
        if canon is None:
            raise KbError(f"a fetcher declares a host with no canonical form: {h!r}")
        out.append(canon)
    return tuple(out)


def _registry(registry):
    if registry is None:
        from . import arxiv, github_repo, liquipedia, web       # here: they import this module
        return (arxiv.FETCHER, github_repo.FETCHER, liquipedia.FETCHER, web.FETCHER)
    return registry


def registry():
    """The registry: the fetchers in the order they are asked."""
    return _registry(None)


def by_name(name, registry=None):
    for fetcher in _registry(registry):
        if fetcher.name == name:
            return fetcher
    raise KbError(f"no fetcher is named {name!r}")


def holder(host, registry=None):
    """The fetcher that holds a host exclusively, or `None`. A host with no canonical form raises `KbError` (`UNREADABLE`): it is refused, never let through."""
    canon = _host(host)
    if canon is None:
        raise KbError(UNREADABLE)
    for fetcher in _registry(registry):
        if _within(canon, _declared(fetcher.exclusive_hosts)):
            return fetcher
    return None


def _host_of(address):
    try:
        return urlsplit(address).hostname
    except (ValueError, TypeError, AttributeError):
        return None


def _guards(fetcher, registry):
    """Whether anything is guarded by host: some fetcher holds a host, or `fetcher` limits its contacts. With nothing guarded a host is not read here at all, so a caller
    sees no change (the owner's path takes host forms that the canonical one refuses, such as a label with an underscore)."""
    return fetcher.contacts is not None or any(f.exclusive_hosts for f in _registry(registry))


def refusal(fetcher, address, registry=None):
    """The fixed reason why `fetcher` may not reach `address`, or `None`. A host with no canonical form is refused only while something is guarded by host."""
    if not _guards(fetcher, registry):
        return None
    try:
        held = holder(_host_of(address), registry)
    except KbError:
        return UNREADABLE
    if held is not None and held.name != fetcher.name:
        return HELD
    if fetcher.contacts is not None and _host(_host_of(address)) not in _declared(fetcher.contacts):      # exact hosts: a host below one is not reached
        return OFF_CONTACTS
    return None


def hop_check(fetcher, base=None, registry=None):
    """A check of a policy for `fetcher`: each hop is refused with a fixed reason when `refusal` gives one, before `base` (the caller's own check, or `None`) is asked."""

    def check(address):
        why = refusal(fetcher, address, registry)
        if why:
            return why
        return base(address) if base is not None else None

    return check


def choose(address, prepare, registry=None):
    """`(fetcher, claim, prepared)` for a canonical address: the first fetcher that claims it and that `prepare(fetcher, claim)` does not answer with `PASS`; `prepared`
    is what `prepare` answered (keyword arguments, or `Rejected`). With a held host only its holder is asked, and when it does not take the address the answer is
    `(None, None, Rejected(HELD))`. With no fetcher at all it is `(None, None, None)`. An unreadable host is `Rejected(UNREADABLE)`."""
    try:
        held = holder(_host_of(address), registry)
    except KbError:
        if any(f.exclusive_hosts for f in _registry(registry)):
            return None, None, Rejected(UNREADABLE)
        held = None
    for fetcher in _registry(registry):
        if held is not None and fetcher.name != held.name:
            continue
        claim = fetcher.claim(address)
        if claim is None:
            continue
        prepared = prepare(fetcher, claim)
        if prepared is PASS:
            continue
        return fetcher, claim, prepared
    return (None, None, Rejected(HELD)) if held is not None else (None, None, None)


def apply_limits(fetcher, policy, kwargs):
    """The fetcher's own limits over a caller's: the smaller size and times, the larger gap, and only the caller's types that the fetcher declares. `kwargs` (the capture's
    keyword arguments) is changed in place, and `policy` (a copy that the caller owns, or `None`) too; its `site_gaps` is replaced, never changed, since a shallow copy shares it."""
    own = fetcher.limits
    for key, limit in (("max_bytes", own.max_bytes), ("timeout", own.timeout), ("total_timeout", own.total_timeout)):
        if limit is not None:
            kwargs[key] = limit if kwargs.get(key) is None else min(kwargs[key], limit)      # a caller with none of its own takes the fetcher's
    declared = set(fetcher.types)
    if policy is None:
        if kwargs.get("types") is not None:
            kwargs["types"] = tuple(t for t in kwargs["types"] if t in declared)
        return kwargs
    if own.gap is not None:
        policy.gap = max(policy.gap, own.gap)
        policy.site_gaps = {site: (max(gap, own.gap), jitter) for site, (gap, jitter) in policy.site_gaps.items()}
        policy.host_gaps = {host: (max(gap, own.gap), jitter, site) for host, (gap, jitter, site) in getattr(policy, "host_gaps", {}).items()}   # asked before the site's, so raised too
    asked = kwargs.get("types")                     # the types the caller narrowed this capture to, which become the policy's (a PDF-only row's)
    policy.types = tuple(t for t in (policy.types if asked is None else asked) if t in declared)
    if "types" in kwargs:
        kwargs["types"] = policy.types
    return kwargs


def reasons(registry=None):
    """Every fixed reason a fetcher of the registry, or the registry itself, gives: what a refusal is told apart by."""
    return OWN_REASONS + (NAMED_REASON,) + tuple(r for f in _registry(registry) for r in f.reasons)


def named_only(registry=None):
    """The names of the fetchers that wait for the crawl plan to name them: the only names its `fetchers` key may hold."""
    return tuple(f.name for f in _registry(registry) if f.named_only)


def gated(prepare, names):
    """A `prepare` for `choose` under a crawl plan whose `fetchers` key holds `names`: a fetcher that waits to be named and is not is refused
    (`NOT_TURNED_ON`) before it is asked, so a held host of its stays refused to every other fetcher; every other fetcher is asked as before."""
    names = frozenset(names or ())

    def ask(fetcher, claim):
        if fetcher.named_only and fetcher.name not in names:
            return Rejected(NOT_TURNED_ON)
        return prepare(fetcher, claim)

    return ask


def listed_reasons(registry=None):
    """The reasons that a fetch of this registry can end with: the fetchers' own, and the registry's only once some fetcher holds a host or limits its contacts
    (before that no hop can be refused for one). These are the reasons the crawl lists to an agent (`crawlfetch.REASONS`), whose copy in the agents' helper must
    then be changed with them."""
    regs = _registry(registry)
    own = OWN_REASONS if any(f.exclusive_hosts or f.contacts is not None for f in regs) else ()
    named = (NAMED_REASON,) if any(f.named_only for f in regs) else ()
    return own + named + tuple(r for f in regs for r in f.reasons)
