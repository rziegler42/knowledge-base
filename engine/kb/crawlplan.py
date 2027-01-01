"""The crawl plan file and its reader (`docs/specs/population.md`, "The crawl plan"; the plan `2026-11-16-build-the-safeguards-of-the-unattended-crawl`, Increment A).

The plan is the owner's one plain-text file, kept outside the repository: `[section]` lines and `key = value` lines, a `#` starting a comment anywhere in a line, every key with the spec's default. `read_plan(path)` returns a
**flat dictionary of every key** (the defaults for the keys the file leaves out). The reader is strict: an unknown section or key, a value of the wrong kind or out of range, a key in another section than its own and a key
given twice in a section are refused, **with the number of the line and never its text** (what a plan line says is the owner's, but a message may reach a log). A file that is a link, not a plain file, over 64 KiB, not
UTF-8 or holding a NUL is refused.

The keys that discovery reads (`discover.PLAN`) are taken from discovery's own table, so the two readers cannot disagree on them; the list settings are checked by `weblists.check_plan`, which takes them. `lists_plan(plan)`
and `discovery_plan(plan)` hand those two modules exactly the keys they take. `day_of(now, timezone)` is the day of a time in the plan's `timezone` (`local` or an IANA name), which is the day of every ceiling.
This module reads one file and nothing else: no network, no config and no environment variable of its own (a `~` in a path is expanded by `os.path.expanduser`, which reads the home folder, and `local` is the machine's zone)."""
import datetime
import os
import re
import zoneinfo

from . import KbError, crawltopics, discover, scan_tool, weblists, webaddr

MAX_BYTES = 64 * 1024
HOME = "~/.config/knowledge-base/"
# the kinds of scan finding that hold a book unless the plan says otherwise: the hostile ones (the spec's list), and never the three that almost every page has. `embedded_content` (a frame or an object on a page)
# does not hold by the owner's direction of 2026-12-07: the converter never loads what a frame points to, and half the pages it held embedded only an analytics frame (the plan
# `2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh`)
DEFAULT_HOLD = ("encrypted", "javascript", "launch_action", "embedded_files", "xfa_forms", "external_actions", "rich_media", "scan_incomplete", "malformed", "meta_refresh")
NEVER_HOLD = ("script_elements", "event_handlers", "pattern_in_binary_data")
_SECTION = re.compile(r"\[([a-z_]+)\]")
_LINE = re.compile(r"([a-z_][a-z0-9_]*)[ \t]*=(.*)")
_WHOLE = re.compile(r"[0-9]{1,9}")
_NUMBER = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,15})?")
_SIGNED = re.compile(r"-?[0-9]{1,9}(?:\.[0-9]{1,15})?")
# key: (section, kind, default, lowest, highest); discovery's keys are its own
PLAN = dict(discover.PLAN)
PLAN.update({
    "fetches_per_day": ("limits", "int", 20, 1, 10_000),
    "filed_total": ("limits", "int", 200, 1, 1_000_000),
    "per_domain_per_day": ("limits", "int", 3, 1, 1000),
    "stalled_refill_gap_min": ("limits", "int", 60, 5, 1440),   # minutes between refills made because too few queued rows can be taken now
    "stalled_refills_per_day": ("limits", "int", 12, 1, 288),   # and the most of them in a day of the plan's zone
    "batch": ("limits", "int", 8, 1, 1000),
    "cards_per_day": ("limits", "int", 30, 1, 10_000),
    "retries": ("limits", "int", 3, 1, 20),
    "fetch_timeout_s": ("limits", "int", 60, 1, 3600),
    "timezone": ("limits", "timezone", "local", None, None),
    "min_gap_s": ("pacing", "number", 8, 0, 3600),
    "min_gap_arxiv_s": ("pacing", "number", 8, 0, 3600),    # the gap between requests to arXiv (its API host and its PDF host are one site); a file that does not name it gets the file's own `min_gap_s`
    "jitter": ("pacing", "number", 0.5, 0, 3600),
    "user_agent": ("pacing", "choice", "browser", ("browser", "generic"), None),
    "bulk_floor_gb": ("disk", "number", 50, 0, 1_000_000),
    "index_floor_gb": ("disk", "number", 10, 0, 1_000_000),
    "consecutive_failures": ("breaker", "int", 8, 1, 1000),
    "failure_share": ("breaker", "share_over_zero", 0.5, 0, 1),
    "window": ("breaker", "int", 20, 1, 1000),
    "model_down_minutes": ("breaker", "int", 30, 1, 10_080),
    "domain_refusals": ("breaker", "int", 3, 1, 100),
    "phishing_domains": ("lists", "list", weblists.DEFAULTS["phishing_domains"], None, None),
    "urlhaus_recent": ("lists", "list", weblists.DEFAULTS["urlhaus_recent"], None, None),
    "phishing_domains_url": ("lists", "list", weblists.DEFAULTS["phishing_domains_url"], None, None),
    "phishing_domains_format": ("lists", "list", weblists.DEFAULTS["phishing_domains_format"], None, None),
    "public_suffix_url": ("lists", "list", weblists.DEFAULTS["public_suffix_url"], None, None),
    "refresh_hours": ("lists", "list", weblists.DEFAULTS["refresh_hours"], None, None),
    "list_max_mb": ("lists", "list", weblists.DEFAULTS["list_max_mb"], None, None),
    "list_min_share": ("lists", "list", weblists.DEFAULTS["list_min_share"], None, None),
    "list_max_change": ("lists", "list", weblists.DEFAULTS["list_max_change"], None, None),
    "urlhaus_keep_days": ("lists", "list", weblists.DEFAULTS["urlhaus_keep_days"], None, None),
    "pinned_hosts": ("lists", "hosts", list(weblists.DEFAULTS["pinned_hosts"]), None, None),
    "hold_kinds": ("scan", "kinds", list(DEFAULT_HOLD), None, None),
    "threshold": ("judge", "threshold", None, -1, 1),
    "topic_keep_closeness": ("judge", "threshold", None, 0, 1),   # an agent topic's book that no shelf keeps is kept when it is this close to its topic or a test question; empty is off (set from samples)
    "topic_floor_closeness": ("judge", "threshold", None, 0, 1),   # an agent topic's book under this closeness to its topic or a test question is weeded, whatever shelf would keep it; empty is off (0.45 from the sample of 2026-12-10)
    "min_chars": ("judge", "int", 400, 1, 100_000),
    "model_pick": ("moves", "switch", True, None, None),
    "pdf_max_mb": ("pdf", "int", 0, 0, 200),                # the largest PDF the crawl takes, in megabytes; 0 takes none (the client holds a response whole in memory, about twice its size at peak)
    "fetchers": ("fetchers", "fetchers", [], None, None),     # the fetchers that wait to be named (`fetchers.named_only`) and that the crawl takes; empty takes none
    "repo_max_mb": ("repository", "int", 0, 0, 200),        # the largest archive of a GitHub repository the crawl takes, in megabytes; 0 takes none (the client holds a response whole in memory)
    "text_max_kb": ("text", "int", 2048, 0, 16_384),        # the largest plain text or Markdown file the crawl takes, in kilobytes; 0 takes none (at most 16 MiB, under the cap of a page's request)
    "tool_rss_mb": ("pdf", "int", 2048, 64, 100_000),       # the most resident memory a scan or a converter may use before the sandbox kills it
    "themes_window_s": ("idle", "int", 600, 0, 3600),       # the seconds a run may spend after its fetch on themes, the vectors of the themes and the weave; 0 is off
    "themes_window_full_s": ("idle", "int", 3600, 0, 3600), # the same, in a run whose day has used up its fetches (never past the end of the day); 0 is the same as `themes_window_s`
    # the topics that agents add (`docs/specs/crawl-topics.md`); the keys of 2026-12-04 that went are refused (`discover.RETIRED`)
    "agent_topics_expiry_days": ("agents", "int", 30, 1, 365),  # an agent topic lasts this long from its add or its last renewal
    "agent_topics_weight": ("agents", "int", 5, 1, 999_999),    # the weight every agent topic starts at, among the seed side's topics once it has finished
    # serving a request (`docs/specs/crawl-topics.md`, "The bound: a backlog of a few days" and "Serving a request")
    "backlog_days": ("agents", "int", 3, 1, 365),               # an add is refused when its project's backlog of outstanding agent topics would pass this
    "start_rate": ("agents", "int", 5, 1, 1000),                # agent topics finished a day, until there is a measured rate
    "rate_window_days": ("agents", "int", 14, 1, 365),          # the days the measured rate is taken over
    "max_outstanding": ("agents", "int", 60, 1, 1000),          # the ceiling: outstanding agent topics over all projects
    "max_per_project": ("agents", "int", 15, 1, 1000),          # and from one project
    "max_live": ("agents", "int", 120, 1, 10_000),               # live agent topics, outstanding or finished, that the crawl reads
    "test_questions": ("agents", "int", 5, 1, 10),              # test questions written for each agent topic
    "loaded_closeness": ("agents", "share_over_zero", 0.7, 0, 1),   # a test question is answered by a card at least this close (a guess, to be measured)
    "unserved_after": ("agents", "int", 3, 1, 100),             # searches in a row that queued nothing new before a topic is unserved (one that held a new row at a stuck site does not count)
    # the requests for one specific work (`docs/specs/crawl-topics.md`, "Requests for a work")
    "requests_per_day": ("agents", "int", 10, 1, 100),          # requested works fetched in a day of the plan, counted apart from fetches_per_day
    "request_lookups_per_day": ("agents", "int", 30, 1, 1000),  # requests looked up at arXiv or OpenAlex in a day, whether or not they end in a fetch
    "requests_open": ("agents", "int", 30, 1, 1000),            # requests open at once; an add past it is refused
    # the decay of topic weights as a field fills (`docs/specs/crawl-topics.md`; the owner's numbers after increment A of its plan)
    "decay_window": ("decay", "int", 10, 1, 1000),               # a topic's last kept books that its novelty is measured on
    "decay_threshold": ("decay", "number", 0.85, 0, 1),          # a book closer than this to an earlier book is not new
    "decay_floor": ("decay", "share_over_zero", 0.25, 0, 1),     # the least share of its starting weight a topic keeps
    "shelf_group_min": ("shelves", "int", 3, 1, 100),            # books of one topic, close to one another, on `holding` that make a shelf (starting value)
    "shelf_wait_days": ("shelves", "int", 30, 1, 3650),          # days a book waits on `holding` before it gets a shelf of its own (starting value)
    "shelf_near": ("shelves", "threshold", 0.45, 0, 1),          # a book this close to a shelf on its own goes to it and makes none (the judge's threshold, until measured)
    "shelf_group_closeness": ("shelves", "threshold", 0.6, 0, 1),  # how close a book is to the mean of the group it joins (a starting value that nothing measured)
    "topics": ("files", "path", HOME + "crawl-topics.txt", None, None),
    "blacklist": ("files", "path", HOME + "crawl-blacklist.txt", None, None),
    "allow": ("files", "path", HOME + "crawl-allow.txt", None, None),
})
SECTIONS = frozenset(spec[0] for spec in PLAN.values())
_EMPTY_OK = ("hold_kinds", "threshold", "topic_keep_closeness", "topic_floor_closeness", "fetchers")


def _refuse(number, message):
    return KbError(f"the crawl plan file: line {number}: {message}")


def _default(key):
    spec = PLAN[key]
    value = spec[2]
    if spec[1] == "path":
        return os.path.expanduser(value)
    return list(value) if isinstance(value, list) else value


def defaults():
    """The plan with every key at its default (a new dictionary)."""
    return {key: _default(key) for key in PLAN}


def _number(kind, text):
    return float(text) if "." in text else int(text)


def _value(key, raw, number):
    section, kind, _default_value, low, high = PLAN[key]
    if kind == "switch":
        lower = raw.lower()
        if lower == "on" or (key == "web_search" and lower == "duckduckgo"):
            return True
        if lower == "off":
            return False
        raise _refuse(number, "the value is on or off" + (" (or duckduckgo)" if key == "web_search" else ""))
    if kind == "int":
        if not _WHOLE.fullmatch(raw):
            raise _refuse(number, "the value is a whole number")
        value = int(raw)
        if not low <= value <= high:
            raise _refuse(number, f"the value is out of range ({low} to {high})")
        return value
    if kind in ("share", "seconds", "number", "share_over_zero"):    # `share` and `seconds` are discovery's kinds, `number` is ours
        if not _NUMBER.fullmatch(raw):
            raise _refuse(number, "the value is a number")
        value = _number(kind, raw)
        if not low <= value <= high or (kind == "share_over_zero" and value == 0):
            raise _refuse(number, "the value is out of range")
        return value
    if kind == "choice":
        if raw not in low:
            raise _refuse(number, "the value is one of: " + ", ".join(low))
        return raw
    if kind == "timezone":
        if raw != "local" and raw not in zoneinfo.available_timezones():
            raise _refuse(number, "the value is local or the name of a time zone the system knows")
        return raw
    if kind == "threshold":
        if raw == "":
            return None
        if not _SIGNED.fullmatch(raw):
            raise _refuse(number, "the value is a number from -1 to 1, or empty")
        value = _number(kind, raw)
        if not low <= value <= high:
            raise _refuse(number, "the value is out of range (-1 to 1)")
        return value
    if kind == "kinds":
        if raw == "":
            return list(DEFAULT_HOLD)
        names = [part.strip() for part in raw.split(",")]
        for name in names:
            if name not in scan_tool.KINDS or name in NEVER_HOLD:
                raise _refuse(number, "a name in the list is not a kind of scan finding that can hold a book")
        if len(set(names)) != len(names):
            raise _refuse(number, "a kind is named twice")
        return names
    if kind in ("words", "domains"):     # discovery's lists for the Markdown searches, read by discovery's own parser so the two readers agree
        try:
            return discover.parse_list(kind, raw)
        except KbError:
            raise _refuse(number, "the value is 1 to 3 plain words of letters and digits" if kind == "words" else
                          "the value is 1 to 10 host names in lower case, apart by commas") from None
    if kind == "path":
        return os.path.expanduser(raw)
    if kind == "fetchers":
        if raw == "":
            return []
        from . import fetchers
        names = [part.strip() for part in raw.split(",")]
        allowed = fetchers.named_only(fetchers.registry())
        if any(name not in allowed for name in names):
            raise _refuse(number, "a name in the list is not a fetcher that waits for the plan to name it" + (f" ({', '.join(allowed)})" if allowed else ": there is none today"))
        if len(set(names)) != len(names):
            raise _refuse(number, "a fetcher is named twice")
        return names
    if kind == "hosts":
        names = [part.strip() for part in raw.split(",")]
        try:
            weblists.check_plan({"pinned_hosts": names})
            canonical = [webaddr.canon_host(name) for name in names]
        except (KbError, ValueError):
            raise _refuse(number, "the value is a list of sites, separated by commas") from None
        return list(dict.fromkeys(canonical))
    if kind == "list":     # the list settings are the lists module's to check
        parsed = _list_value(key, raw, number)
        try:
            weblists.check_plan({key: parsed})
        except KbError:
            raise _refuse(number, "the value is not one the lists take") from None
        return parsed
    raise AssertionError(kind)


def _list_value(key, raw, number):
    default = PLAN[key][2]
    if isinstance(default, bool):
        lower = raw.lower()
        if lower in ("on", "off"):
            return lower == "on"
        raise _refuse(number, "the value is on or off")
    if isinstance(default, (int, float)):
        if not _NUMBER.fullmatch(raw):
            raise _refuse(number, "the value is a number")
        return _number("number", raw)
    return raw


def read_plan(path):
    """The plan file at `path` as a flat dictionary of every key (the spec's default for each key the file leaves out), or a `KbError` that names a line and never quotes it."""
    return parse_plan(crawltopics.read_text(path, "the crawl plan file"))


def parse_plan(text):
    """The same from the text of a plan that has been read already (so that the bytes that are approved are the bytes that are parsed)."""
    if not isinstance(text, str):
        raise KbError("the crawl plan file: the plan is text")
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise KbError(f"the crawl plan file: it is over {MAX_BYTES // 1024} KiB")
    plan = defaults()
    section, seen, word = None, set(), None   # `word` is what the plan wrote for web_search, in lower case
    for number, raw_line in enumerate(text.removeprefix("﻿").replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        found = _SECTION.fullmatch(line)
        if found:
            section = found.group(1)
            if section not in SECTIONS:
                raise _refuse(number, "this is not a section of the plan")
            continue
        found = _LINE.fullmatch(line)
        if not found or section is None:
            raise _refuse(number, "a line is [section] or key = value, under a section")
        key, raw = found.group(1), found.group(2).strip()
        if discover.retired(key):
            raise _refuse(number, discover.retired(key))
        spec = PLAN.get(key)
        if spec is None:
            raise _refuse(number, "this is not a key of the plan")
        if spec[0] != section:
            raise _refuse(number, f"this key belongs to the section [{spec[0]}]")
        if (section, key) in seen:
            raise _refuse(number, "the key is given twice in the section")
        seen.add((section, key))
        if raw == "" and key not in _EMPTY_OK:
            raise _refuse(number, "the value is empty")
        plan[key] = _value(key, raw, number)
        if key == "web_search":
            word = raw.lower()
        if word == "duckduckgo" and plan["web_search_engine"] == "langsearch" and key in ("web_search", "web_search_engine"):
            raise _refuse(number, "web_search = duckduckgo names the engine and web_search_engine says langsearch: write web_search = on")
    if ("pacing", "min_gap_arxiv_s") not in seen:
        plan["min_gap_arxiv_s"] = plan["min_gap_s"]            # whatever the order of the lines: arXiv is paced as every site is unless the file says otherwise
    if plan["queue_low"] > plan["queue_high"]:     # the values are the plan's numbers, never the text of a line
        raise KbError(f"the crawl plan file: queue_low ({plan['queue_low']}) is over queue_high ({plan['queue_high']}): a refill would start at every run")
    if plan["max_live"] < plan["max_outstanding"]:
        raise KbError(f"the crawl plan file: max_live ({plan['max_live']}) is under max_outstanding ({plan['max_outstanding']}): the crawl would drop outstanding topics")
    if plan["github"] and plan["repo_max_mb"] == 0:   # every row GitHub's search gives is a repository, which a repo_max_mb of 0 never takes
        raise KbError("the crawl plan file: github is on and repo_max_mb is 0: every repository it found would be fetched as a page; set repo_max_mb in [repository] or turn github off")
    return plan


def lists_plan(plan):
    """The settings of the public lists as `weblists.Matcher.update` takes them: exactly its keys."""
    return {key: (list(plan[key]) if isinstance(plan[key], list) else plan[key]) for key in weblists.DEFAULTS}


def agent_bound(plan):
    """The bound of the agent topics, as `agenttopics` takes it: the backlog of a few days, its rate and its backstop, and the read side's
    bound on live topics (`docs/specs/crawl-topics.md`, "The bound: a backlog of a few days")."""
    return {"expiry_days": plan["agent_topics_expiry_days"], "backlog_days": plan["backlog_days"], "start_rate": plan["start_rate"],
            "rate_window_days": plan["rate_window_days"], "max_outstanding": plan["max_outstanding"], "max_per_project": plan["max_per_project"],
            "max_live": plan["max_live"]}


def work_bound(plan):
    """The bounds of the requests for one specific work, as `agentworks` takes them."""
    return {key: plan[key] for key in ("requests_per_day", "request_lookups_per_day", "requests_open")}


def decay_settings(plan):
    """The decay of topic weights, as `topicdecay` takes it."""
    return {"window": plan["decay_window"], "threshold": plan["decay_threshold"], "floor": plan["decay_floor"]}


def discovery_plan(plan):
    """The settings discovery reads, as `discover.normalize_plan` takes them: exactly the keys of `discover.PLAN`."""
    return {key: plan[key] for key in discover.PLAN}


def day_end(now, timezone):
    """The end of the day that `day_of(now, timezone)` names: the start of the next day in the plan's zone, as an aware time **in UTC** (`local` is the machine's zone, with its changes of the clock; a day of 23 or 25
    hours has its own end). UTC is returned so that it is compared and subtracted as a real instant: two times that share one zone object are compared by their wall clocks, which is wrong across a change of the
    clock. A time with no zone and a zone that is not known are refused as `day_of` refuses them."""
    day = datetime.date.fromisoformat(day_of(now, timezone)) + datetime.timedelta(days=1)
    start = datetime.datetime.combine(day, datetime.time.min)
    if timezone == "local":
        end = start.astimezone()                    # a time with no zone is taken as the machine's own time, changes of the clock included
    else:
        end = start.replace(tzinfo=zoneinfo.ZoneInfo(timezone))
    return end.astimezone(datetime.timezone.utc)


def day_of(now, timezone):
    """The day, as `YYYY-MM-DD`, of an aware time in the plan's zone (`local` is the machine's zone)."""
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("a time needs a time zone")
    try:
        zone = None if timezone == "local" else zoneinfo.ZoneInfo(timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError, TypeError):
        raise KbError("the plan's time zone is not one the system knows") from None
    return now.astimezone(zone).date().isoformat()
