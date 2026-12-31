"""The `lists` point of a crawl run (`docs/specs/population.md`, "Sites that are off limits" and "A key is a credential"; the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`, Increment D).

`make_step(fetch=None, key_path=None)` gives the function that a run attaches at its `lists` point (`step` is the one with the shared web client and the owner's key file). It

1. builds the **matcher** (`weblists.Matcher`) from the owner's blacklist (read afresh every run: a bad line is a refusal that names its number and never its text), the allow file (the plan's, which a run has made
   the **approved copy**), the stored copies of the public lists and the pinned source hosts;
2. refreshes the public lists that are due (`refresh_hours`) through the shared client under **one policy**: the honest generic user agent, the plan's gap and jitter, no credential, text types only, and an
   address hook (`list_hook`), wrapped in the general fetcher's `fetchers.hop_check` so that a hop to a host another fetcher holds (`liquipedia.net`) is refused first
   with `fetchers.HELD` (Increment E of the same plan), that refuses an address that is not https on every hop, looks at the stop file before each request and refuses an address the matcher blocks, except that the hosts of the list
   addresses (and URLhaus's, when it is on) are let through the public host lists for these downloads only, and for each list's own download the host its last accepted download
   came from when it was redirected, while its address is the plan's (`Matcher.final_hosts`; lists that share one address share it). With URLhaus on, its kept URLs are given to the matcher
   before the lists are refreshed, so a list download redirected to one is refused (the plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`, Increment C). A failed download or a list that is refused (too large, far smaller, changed too much, no valid entry) leaves the last
   good copy in use; a required list with no copy at all makes the step raise `crawlrun.StepRefused`, so that the run refuses and no step after it runs;
3. when the plan turns URLhaus recent mode on, lets `urlhaus.Source` ask for the recent URLs with the owner's key: the key is read only if the file is a plain file of the owner's with mode 600; it goes only in the
   `Auth-Key` header, over https, to its own host, in a call that follows no redirect (the client refuses anything else before a request); it is given to the log as a **secret** the moment it is read; any refusal,
   a redirect included, or a rate limit at zero stops the service for the rest of the day; and nothing that is raised inside the request reaches a log line, a report or an error with more than the name of its type;
4. logs one `list_update` line for each list (and one for each problem the matcher found with the stored copies) (`ok`, `skipped`, `failed` or `refused`, with the list's name and a reason, and never a list's text), and leaves `ctx.matcher`, `ctx.suffixes` (the Public Suffix List, which
   the policy of every later fetch is given) and `ctx.lists_report` for the steps after it.

This module makes no request of its own (the client is passed in), reads no environment variable of its own and changes no candidate row."""
import os

from . import KbError, config, crawlguard, crawlplan, crawlrun, fetchers, keyfile, urlhaus, webclient, weblists

LISTS_FOLDER = "lists"
KEY_FILE = "urlhaus.key"
LIST_TYPES = ("text/plain",)
OUTCOMES = {"updated": "ok", "ok": "ok", "unchanged": "skipped", "not-due": "skipped", "off": "skipped", "skipped": "skipped", "off-for-the-day": "skipped",
            "failed": "failed", "busy": "failed", "refused": "refused"}


def lists_folder(index_root):
    """Where the stored lists and the URLhaus state are kept: `<index root>/crawl/lists`, mode 700."""
    return os.path.join(os.fspath(index_root), "crawl", LISTS_FOLDER)


def _count(result):
    value = result.get("entries")
    if isinstance(value, dict):
        return len(value)
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _log(log, now, name, result):
    status = result.get("status")
    detail = result.get("reason") or status
    log.write("list_update", OUTCOMES.get(status, "failed"), reason=log.safe(f"{name}: {detail}"), n=_count(result), now=now)


def address_hook(index_root, matcher):
    """The policy's address hook: the stop file is looked at before each request, and an address the matcher blocks is not requested."""
    def check(address):
        if crawlguard.stop_requested(index_root):
            return "the stop file is present"
        return matcher.blocked(address) or None
    return check


def list_hook(index_root, matcher, exempt=frozenset(), extra=None):
    """The check of the list downloads and of the URLhaus request: an address that is not https is refused (the client asks it on every hop, so a step down to http is refused before
    any request is sent there), then the stop file is looked at and the matcher asked, with `exempt` hosts, and those `extra()` gives at the time (the recorded final host of the
    list being downloaded), let through its public host lists."""
    def check(address):
        if not isinstance(address, str) or not address.lower().startswith("https://"):
            return "a list is downloaded over https only"
        if crawlguard.stop_requested(index_root):
            return "the stop file is present"
        return matcher.blocked(address, exempt=exempt | (extra() if extra is not None else frozenset())) or None
    return check


def _remember_key(log, key_path):
    try:
        log.add_secrets([keyfile.read_key(key_path)])
    except KbError:
        pass                                                      # no usable key: the source says so itself, and no request is made


def _run(ctx, fetch, key_path):
    plan, log, now = ctx.plan, ctx.log, ctx.clock()
    folder = lists_folder(ctx.index_root)
    try:
        matcher = weblists.Matcher(plan["blacklist"], plan["allow"], folder, plan["pinned_hosts"])      # the folder is made by the matcher's refresh and by the URLhaus source, in mode 700
    except KbError as e:                       # `ListError` is one: its message is safe to log and names a line, not its text
        raise crawlrun.StepRefused(f"the lists, the owner's blacklist or the allow file cannot be used: {e}") from None
    lists_plan = crawlplan.lists_plan(plan)
    try:
        cfg = weblists.check_plan(lists_plan)
        exempt = weblists.list_hosts(cfg) | ({urlhaus.HOST} if plan["urlhaus_recent"] else set())   # the list downloads are not blocked by a host list naming their own hosts; other steps' are
    except KbError as e:
        raise crawlrun.StepRefused(f"the lists cannot be refreshed: {e}") from None
    if plan["urlhaus_recent"]:
        try:
            urlhaus.Source(folder, key_path).load_into(matcher, now, lists_plan)     # the kept URLs block a list download that is redirected to one; the key is not read here
        except Exception as e:                                                    # the lists are refreshed without them; said, by the type of what was raised only
            log.write("list_update", "failed", reason=log.safe(f"urlhaus_recent: the kept URLs could not be given to the matcher before the lists ({type(e).__name__})"), now=now)
    names_by_url = {}
    for name, _switch, key, _required in weblists.LISTS:
        names_by_url.setdefault(cfg[key], set()).add(name)
    current = set()                                                               # the recorded final host of the list being downloaded, let through for its own download only
    hook = fetchers.hop_check(fetchers.by_name("web"), list_hook(ctx.index_root, matcher, exempt, extra=lambda: frozenset(current)))   # a hop to a host another fetcher holds is refused first, with its fixed reason
    policy = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=plan["min_gap_s"], jitter=plan["jitter"], follow_redirects=True, types=LIST_TYPES, check=hook,
                              suffixes=matcher.suffixes() or None)

    def list_get(url, headers, max_bytes):
        try:
            finals = matcher.final_hosts(cfg)
            current.update(finals[n] for n in names_by_url.get(url, ()) if n in finals)
            return fetch(url, policy=policy, headers=headers, max_bytes=max_bytes)
        except webclient.Refused as e:
            if crawlguard.stop_requested(ctx.index_root):          # the hook refused a hop for the stop file: the run stopped it, so the list starts no hour's wait
                raise weblists.NotAsked(str(e)) from None
            raise
        finally:
            current.clear()

    try:
        report = matcher.update(list_get, now, lists_plan)
    except KbError as e:
        raise crawlrun.StepRefused(f"the lists cannot be refreshed: {e}") from None
    for name, result in report["lists"].items():
        if name != "urlhaus_recent":           # URLhaus is the next call's
            _log(log, now, name, result)
    out = {"status": "off"}
    if plan["urlhaus_recent"]:
        _remember_key(log, key_path)                              # the key is a secret of the run from the moment it is read; it is not kept anywhere else
        try:
            out = urlhaus.Source(folder, key_path).update(fetch, now, lists_plan, matcher=matcher, check=hook)
        except Exception as e:                                    # what a downloader or the source raised is named by its type only
            out = {"status": "failed", "reason": f"the request failed ({type(e).__name__})"}
    if plan["urlhaus_recent"]:
        _remember_key(log, key_path)                              # the source read the file itself: if it changed since, the value it sent is a secret too
    _log(log, now, "urlhaus_recent", out)
    for problem in matcher.problems:                              # a stored copy that does not match its record, a lists folder that is not plain: said, though the run goes on
        log.write("list_update", "failed", reason=log.safe(f"stored lists: {problem}"), now=now)
    ctx.lists_report = {"lists": report["lists"], "urlhaus": out}
    if report["stop"]:
        raise crawlrun.StepRefused(report["stop_reason"])
    ctx.matcher, ctx.suffixes = matcher, matcher.suffixes()


def make_step(fetch=None, key_path=None):
    """The step for the `lists` point. `fetch` is `webclient.get` or a stand-in with its signature (tests pass one); `key_path` is the URLhaus key file (the owner's config folder by default)."""
    def step(ctx):
        _run(ctx, fetch or webclient.get, key_path or os.path.join(config.config_dir(), KEY_FILE))
    return step


step = make_step()
