"""The `idle` step of the unattended crawl: themes in the time that is left after the fetch (`docs/specs/population.md`, "The idle window"; the plan
`2026-11-18-use-the-idle-time-of-the-loop-for-themes-and-the-weave`, increment B).

After the fetch a run may spend `themes_window_s` seconds (the plan's `[idle]` section; 0 is off) making the themes of the books that have none, and **gives the
time back at a deadline**, so that the next run starts on time. What this step guards:

- **The order** (plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment B): in the vectors' share of the window (`VECTORS_SHARE`, its first quarter)
  the vectors of the cards, then those of the themes; then the themes, until `WEAVE_KEEP_S` before the window's end; then the weave, kind by kind. So the vectors of the
  themes made in a window are made at the start of the next. A build cut at the share's end, or one that fails, is logged and the window goes on.
- **The window is the earlier of `themes_window_s` and what the run has left of its own time budget** (`ctx.deadline`). A run that was refused, stopped or tripped,
  or whose budget is spent, never reaches this point (`crawlrun.attach_point`).
- **In a run whose day has used up `fetches_per_day` the window is the earliest of `themes_window_full_s`, the run's deadline and the end of the crawl's day** (`_long_end`;
  plan `2026-11-19-lengthen-the-idle-window-once-the-days-fetches-are-used-up`): no new book can arrive until the day ends, so the time is the window's to use, and no
  work of it begins after the counters reset. A counter that cannot be read (a plan error, a database error, no queue on the context) gives the short window.
- **A `stop` function is given to `themerun.run`** and says true when the stop file is there, when the deadline has come, or when a disk floor refuses; it is looked
  at before every book and before every model call, so a window ends at most one model call after its deadline. A book that is cut keeps the pieces it has answered
  (the run's journal) and is made the next time, with no try charged.
- **Which books.** The active books that have a card, a conversion in use and **no theme generation of any version at all**, oldest first, at most `BATCH` for
  each plan. A book that has themes of any prompt or model, or a generation with no themes, is not planned: a change of the prompt or the model is `themes-run`'s, run by
  the owner, and the window cannot spend its time on a whole library's themes. The test is `themerun._assess`, the one `themerun.plan` uses, after one cheap test, so
  that a library whose books all have themes costs a listing of generations and no conversion is loaded. **A book whose themes failed in an earlier window for a
  reason of its own comes after the others** (plan `2027-01-01-try-books-whose-themes-failed-before-after-the-others-in-the-idle-window`): `themerefused` keeps a
  note of its failures, raised for a refused answer or an unexpected error, and for a failed call once the probe of the model entries asked for that batch has
  answered and the run was not stopped by failures in a row; a noted book is assessed and planned only when the batch has room, fewest failures first, and the
  note is removed when the window makes the book. So a book that is refused in every window no longer spends the themes' time of each before the others.
- **The card lock has one owner, `themerun.run`**, which takes it before any model call; this step takes none (a second holder, even in this process, is refused). A
  refusal of the lock ends the part with the reason `locked` and no model call, and the run that was planned stays for a later window.
- **A book that fails is not tried again in the same window.** `themerun.run` already tries it twice; a later batch leaves it out. Three books in a row that fail for a
  reason that is not a refused answer end the window, as they end `themes-run`.
- **A book whose prompt overflows the model's window is set aside, not failed.** `themerun` fails it for good at the first try and notes it (`themeoverflow`); the window writes a `skipped` line with the reason `overflow`, asks no
  model entry, does not count it among the three that end the window, and no later window plans it until its version, the model, the prompt or the piece size changes.
- **A model that does not answer is not the book's fault.** After a run with a failed try the two model entries of the themes (`theme`, `theme-check`) are asked one
  short call each, in that order, the first that does not answer ends the asking, and its own down clock (`crawlguard.record_entry`) runs; once it has been down for
  `model_down_minutes` the breaker trips (`model_down`) and the run ends.

One `themes` line is written for each book that ended in the window (`ok`, or `failed` for a try that will be repeated), and one `idle` line for the window with the
seconds used, the number of books made and why it ended: `deadline`, `nothing to do`, `stopped`, `disk`, `locked`, `settings`, `off` or `failed`. Every line holds a fixed
sentence, a number or a book's id, never a word of a book or of a reply.

The module makes no request and reads no environment variable; `themerun` makes the calls through the configured entries."""
import datetime
import os
import sqlite3

from . import KbError, crawlguard, crawlplan, crawlrun, crawlstate, theme, themeextract, themerefused, themerun, themevectors, vectors
from . import store as library_store
from . import weave as library_weave

BATCH = 20                                    # books in one plan
TASKS = ("theme", "theme-check")              # the tasks whose entries the themes call, in the order they are asked
EMBED_TASKS = ("card-embed",)                 # the task whose entry the vectors call
VECTORS_SHARE = 0.25                          # the part of the window, at its start, in which the vectors of the cards and then of the themes are made; a guess to tune (plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment B): in a window of 300 seconds 75, about 25 for the cards' build (21 to 29 seconds in the crawl log of 2026-12-31) and 50 for the themes', about 250 to 450 texts by `_theme_fit`
CARD_VECTORS_SHARE = 0.5                      # the part of the vectors' share that the vectors of the cards may use; the vectors of the themes have the rest of the share (the same plan)
EMBED_GROUP = 40                              # texts in one call to the embedding entry: about 19 seconds, so that a stop is looked at about that often (a call may hold 3,906)
SECONDS_A_TEXT, SECONDS_A_CALL, BUILD_OVERHEAD_S = 0.35, 5.0, 5.0   # measured on 2026-11-18: an embedding call of 5, 30 and 110 texts took 6.8, 20.9 and 44.4 seconds; the build of the card vectors reads and writes for about 5 (the build of the theme vectors has costs of its own: `THEME_FIXED_S`, `THEME_SECONDS_A_TEXT`)
THEME_FIXED_S = 36                            # the bounded build of the theme vectors apart from its calls, which patches a clone of the file: its read took 32.9 to 33.5 seconds, a patch of 40 or 1,500 texts 33.0 and 33.1 seconds in all, and ten patches of 40 in a row 362.1 seconds, about 36 each, on a clone of the owner's 3.9 GB file with 10,024 texts waiting, the crawl loop running and the embedding a stub (2027-01-01; plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment A, its Result)
THEME_SECONDS_A_TEXT = 0.03                   # the calls of the theme vectors, a text: the two builds of the crawl log of 2026-12-31, 1,439 texts in 170 seconds and 1,701 in 174, less the old build's fixed part (a count of 28.2 seconds and a build of 99.4 apart from its calls, plan `2026-12-31-count-the-theme-texts-that-wait-from-their-hashes-so-the-weave-gets-its-turn`, its Result), over their texts: 88.8 seconds for 3,140 texts, 0.028 a text, calls of 40 texts included
THEME_BATCH_MAX = 2000                        # the most texts one build of the theme vectors sends, about a minute of calls and 20 MB of vectors held; the part runs builds one after another while the time holds another, so that a late stop loses one build at most (a starting value, same plan)
MARGIN = 0.75                                 # the part of the time left that an estimate may use
MIN_BATCH = 20                                # fewer texts than this are not begun, when the time left is what limits the batch and more are waiting
LOCK_LOOK_S, LOCK_WRITE_S = 0.0, 5.0              # seconds to wait for the lock of the vector file: none to look at it, a few at the write (the catalog's wait is two minutes, in which no stop is looked at)
WEAVE_RESERVE_S = 45                          # the seconds kept for the repair of the weave of a kind, and the least left for it: a status takes about 7 and a small repair about 32 (2026-12-02, 15,763 themes, 21 waiting); a due repair takes longer, which the reserve does not cover, and a repair that has begun is not cut: in the crawl log of 2026-12-02, same mechanism 76 and 80 s, same problem 88 and 97 s; with the candidates sorted once, measured with the crawl stopped on a copy of 21,708 themes (weaves of 19,570 and 19,002, with 1,161 and 1,127 waiting), same mechanism 81 s and same problem 88 s on 2026-12-03, against 90 and 117 s before the change on 2026-12-02; fit together, measured on 2026-12-02 at 16,400 themes with 892 waiting and the crawl stopped, a status 11 s and a repair 78 s
WEAVE_LOOK_S = 25                             # the look at the weave of one kind that is not due: 19 to 23 seconds in the crawl log of 2026-12-31 (a guess to tune, same plan)
WEAVE_KEEP_S = (len(library_weave.KINDS) - 1) * WEAVE_LOOK_S + WEAVE_RESERVE_S   # the end of the window that the themes leave to the weave: a look at each kind after the first, and the reserve for the last to begin a repair (120 seconds with four kinds)
WEAVE_STEPS = {"same-mechanism": "weave", "same-problem": "weave-same-problem", "fit-together": "weave-fit-together", "alike": "weave-alike"}   # the step of the log that each kind of weave is logged under
OFF, NOTHING, STOPPED, DEADLINE, DISK, LOCKED, SETTINGS, FAILED = "off", "nothing to do", "stopped", "deadline", "disk", "locked", "settings", "failed"
LOCK_REFUSED = "another run holds the lock of the queue"       # what `cardstate.lock` says to a second holder
_OUTCOME = {DEADLINE: "ok", NOTHING: "skipped", STOPPED: "skipped", DISK: "skipped", LOCKED: "skipped", SETTINGS: "skipped", OFF: "skipped", FAILED: "failed"}


def _eligible(library, cfg, index_root, leave_out):
    """The books to plan next: up to `BATCH`, not in `leave_out`; oldest first the books with no note of `themerefused` for their version in use, then, when the
    batch has room, those with one, fewest failures first and then by id. A noted book is not assessed while the others fill the batch; a note that cannot be
    read is no note (`themerefused.count`), so that book takes its place by age."""
    extraction = themerun._current(cfg)[2]
    records = themerun._earlier_records(index_root)
    chosen, noted = [], []
    for book_id in sorted(library.list_books()):
        if book_id in leave_out:
            continue
        try:
            book = library.read_book(book_id)
            version_id = book.get("current_version")
            if book.get("state") != "active" or not version_id or any(theme.generations(library, book_id, v) for v in library.version_ids(book_id)):
                continue
            failures = themerefused.count(index_root, book_id, version_id)
            if failures:
                noted.append((failures, book_id))
                continue
            if themerun._assess(library, book_id, extraction, False, records)[0] != "make":
                continue
        except KbError:
            continue
        chosen.append(book_id)
        if len(chosen) >= BATCH:
            return chosen
    for _, book_id in sorted(noted):
        if len(chosen) >= BATCH:
            break
        try:
            if themerun._assess(library, book_id, extraction, False, records)[0] != "make":
                continue
        except KbError:
            continue
        chosen.append(book_id)
    return chosen


def _long_end(ctx, began):
    """The end of a window in a run whose day has used up `fetches_per_day`, or `None` when the window is the short one: the earliest of `themes_window_full_s` after `began`, the run's deadline and the end of the
    crawl's day (so that no work of the window begins after the day's counters reset). `None` too when `themes_window_full_s` is 0, when the context has no queue, and **when the counter cannot be read**: an error of the
    plan's own checks (`KbError`) or of the queue's database (`sqlite3.Error`, which a closed connection and a locked file raise) means "not used up", never the long window by mistake. Any other error is a fault of the code and propagates."""
    full = ctx.plan["themes_window_full_s"]
    conn = getattr(ctx, "conn", None)
    if not full or conn is None:
        return None
    try:
        used, limit = crawlstate.ceilings(conn, ctx.plan, began)["fetch"]
        if used < limit:
            return None
        return min(began + datetime.timedelta(seconds=full), ctx.deadline, crawlplan.day_end(began, ctx.plan["timezone"]))
    except (KbError, sqlite3.Error):
        return None


def _answers(ctx, probe, answered, tasks=TASKS):
    """Ask each distinct model entry of `tasks` (the themes' by default) one short call, in their order, and note each answer in the entry's own down clock (a trip of a clock ends the
    run). An entry that answered earlier in this step (`answered`) is not asked again. Returns `"ok"` when every entry answered, `"down"` at the first that did not, or the
    reason of a quiet end when the stop file or the time budget appeared between two probes."""
    asked = set(answered)
    for task in tasks:
        try:
            entry = crawlguard.entry_of(ctx.cfg, task)
        except KbError:
            continue
        if not entry or entry in asked:
            continue
        if asked:
            if crawlguard.stop_requested(ctx.index_root):
                return STOPPED
            if crawlrun.spent(ctx):
                return DEADLINE
        asked.add(entry)
        try:
            ok = bool((probe or crawlguard.probe_entry)(ctx.cfg, task))
        except (KbError, OSError):
            ok = False
        tripped = crawlguard.record_entry(ctx.index_root, entry, ok, ctx.clock(), ctx.plan)
        if tripped is not None:
            ctx.trip(*tripped)
            raise crawlrun.BreakerTripped()
        if not ok:
            return "down"
        answered.add(entry)
    return "ok"


def _own_fault(reason):
    """Whether the reason of a failed item is the book's without asking a model entry: a refused answer, or an unexpected error of the program on the book's data."""
    return reason == "refused" or (isinstance(reason, str) and reason.startswith("an unexpected error ("))


def _note(ctx, book_id, version_id, made=False):
    """Raise the note of `themerefused` for a book whose themes failed, or remove it for a book made; a note that cannot be written leaves the book as it was."""
    try:
        if made:
            themerefused.remove(ctx.index_root, book_id, version_id)
        else:
            themerefused.raise_count(ctx.index_root, book_id, version_id)
    except KbError:
        pass


def _book_lines(ctx, report):
    """One `themes` line for each book of the report that was made (`ok`), failed a try (`failed`) or was dropped by the run or set aside because its prompt overflowed the model's window (`skipped`, with its fixed reason). Returns the
    number made, the books that failed, the books that were dropped (neither is to be planned again in this window) and the books and versions that failed as a call
    (the reason `failed`), whose notes wait for the probe of the model entries. The note of a book made is removed, and that of a book that failed for a reason
    of its own (`_own_fault`) raised."""
    made, failed, dropped, calls = 0, set(), set(), []
    for item in report["items"]:
        if item["status"] == "done":
            made += 1
            _note(ctx, item["book_id"], item["version_id"], made=True)
            stats = item["stats"] or {}
            ctx.log.write("themes", "ok", book=item["book_id"], n=stats.get("calls"), seconds=stats.get("seconds"), now=ctx.clock())
        elif item["status"] == "failed" and item["reason"] == "overflow":
            dropped.add(item["book_id"])      # set aside, not failed: its prompt does not fit the window of the model, which says nothing about the model, so no entry is asked and the book is not planned again
            ctx.log.write("themes", "skipped", book=item["book_id"], reason="overflow", now=ctx.clock())
        elif item["status"] == "failed" or (item["status"] == "waiting" and item["attempts"] > 0):
            failed.add(item["book_id"])
            ctx.log.write("themes", "failed", book=item["book_id"], reason=item["reason"] or None, now=ctx.clock())
            if _own_fault(item["reason"]):
                _note(ctx, item["book_id"], item["version_id"])
            elif item["reason"] == "failed":
                calls.append((item["book_id"], item["version_id"]))
        elif item["status"] == "dropped":
            dropped.add(item["book_id"])
            ctx.log.write("themes", "skipped", book=item["book_id"], reason=item["reason"] or None, now=ctx.clock())
    return made, failed, dropped, calls


def _fit(seconds_left):
    """The most texts that an embedding of `seconds_left` seconds can send, by the measured cost (a fixed part, a part for each call of `EMBED_GROUP` texts and a part for each text),
    using only `MARGIN` of the time. Never below zero."""
    usable = seconds_left * MARGIN - BUILD_OVERHEAD_S
    return max(0, int(usable // (SECONDS_A_TEXT + SECONDS_A_CALL / EMBED_GROUP)))


def _theme_fit(seconds_left):
    """The most texts that one build of the theme vectors can send in `seconds_left` seconds, by its measured cost (`THEME_FIXED_S` and `THEME_SECONDS_A_TEXT`), using only
    `MARGIN` of the time left after the fixed part, which is measured closely (the owner's choice of 2027-01-01, plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`,
    step 3 of Increment B), and at most `THEME_BATCH_MAX`. Never below zero."""
    usable = (seconds_left - THEME_FIXED_S) * MARGIN
    return max(0, min(THEME_BATCH_MAX, int(usable // THEME_SECONDS_A_TEXT)))


def make_step(open_store=None, statvfs=None, probe=None, launcher=None, root=None, weave=None):
    """The function for the `idle` point. `open_store`, `statvfs` (the free-space reader), `probe` (the probe of one model entry, given the config and the task), `launcher`, `root`
    and `weave` (the module that repairs the weave: `_np`, `status`, `repair`) replace the real ones (tests)."""
    read_space = statvfs or os.statvfs
    weaving = weave or library_weave

    def step(ctx):
        window = ctx.plan["themes_window_s"]
        began = ctx.clock()
        made, reason, ran_out = 0, OFF, False     # `ran_out`: a part of the window ended for want of time, and not for want of work
        try:
            if window == 0:
                return
            reason = FAILED                                            # what the line says if the read of the day's counter, below, is a fault of the code
            end = _long_end(ctx, began) or min(began + datetime.timedelta(seconds=window), ctx.deadline)
            vectors_end = began + (end - began) * VECTORS_SHARE
            themes_end = end - datetime.timedelta(seconds=WEAVE_KEEP_S)

            def stopper(until, why):
                def stop():
                    """True when no more work is to be started: the stop file, the time `until`, or a disk floor; once said, it stays said (in `why`)."""
                    if not why:
                        if crawlguard.stop_requested(ctx.index_root):
                            why.append(STOPPED)
                        elif ctx.clock() >= until:
                            why.append(DEADLINE)
                        else:
                            try:
                                crawlguard.check_disk(ctx.cfg["bulk_root"], ctx.index_root, ctx.plan, statvfs=read_space)
                            except KbError:
                                why.append(DISK)
                    return bool(why)
                return stop

            why, vectors_why, themes_why = [], [], []
            stop, stop_vectors, stop_themes = stopper(end, why), stopper(vectors_end, vectors_why), stopper(themes_end, themes_why)

            def say(step_name, outcome, why_text=None, n=None, since=None):
                seconds = int((ctx.clock() - since).total_seconds()) if since is not None else None
                ctx.log.write(step_name, outcome, reason=why_text, n=n, seconds=seconds, now=ctx.clock())

            reason = FAILED                                            # what the window says if an error leaves it before a normal end sets another reason
            if stop():
                reason = why[0]
                return
            library = (open_store or library_store.Store.open)()
            try:
                themerun._current(ctx.cfg)
            except KbError:
                reason = SETTINGS
                return

            # ---- 1. the vectors of the cards that have none, in a batch that fits their part of the vectors' share
            outcome = _card_vectors(ctx, library, stop_vectors, vectors_why, vectors_end, say, probe, launcher, root)
            if outcome == "limited":
                ran_out = True
            elif outcome is not None:
                reason = outcome
                return
            if stop():
                reason = why[0]
                return

            # ---- 2. the vectors of the themes, in builds that fit the rest of the vectors' share
            outcome = _vectors(ctx, library, stop_vectors, vectors_why, vectors_end, say, probe, launcher, root)
            if outcome == "limited":
                ran_out = True
            elif outcome is not None:
                reason = outcome
                return
            if stop():
                reason = why[0]
                return

            # ---- 3. the themes, until the time that the weave keeps
            leave_out, answered = set(), set()
            while not stop_themes():
                chosen = _eligible(library, ctx.cfg, ctx.index_root, leave_out)
                if not chosen:
                    break
                planned = themerun.plan(library, ctx.cfg, book_ids=chosen)
                if planned["books"] == 0:
                    break
                try:
                    report = themerun.run(library, ctx.cfg, planned["run"], launcher=launcher, root=root, stop=stop_themes)
                except KbError as error:
                    reason = LOCKED if str(error) == LOCK_REFUSED else FAILED
                    return
                done, failed, dropped, calls = _book_lines(ctx, report)
                made += done
                leave_out |= failed | dropped
                if failed:
                    if stop_themes():                                  # at the end of the share, or with the stop file there, no model entry is asked
                        break
                    asked_before = len(answered)
                    verdict = _answers(ctx, probe, answered)
                    if verdict == "down":
                        reason = FAILED
                        return
                    if verdict != "ok":
                        reason = verdict
                        return
                    if len(answered) > asked_before and report["stopped"] is None:
                        for book_id, version_id in calls:                  # the entries answered now, and the run was not stopped by failures in a row: the failed call was the book's
                            _note(ctx, book_id, version_id)
                if themes_why:
                    break
                if report["stopped"] is not None:
                    reason = FAILED
                    return
                if not (done or failed or dropped):                    # a pass that made nothing, failed nothing and dropped nothing would be planned again for ever
                    break
            if themes_why and themes_why[0] == DEADLINE:
                ran_out = True                                         # the time of the themes is spent: the rest of the window is the weave's
            if stop():
                reason = why[0]
                return

            # ---- 4. the weave, when a repair is due
            woven = _weave(ctx, library, end, say, weaving)
            if woven == "stopped":
                reason = STOPPED
                return
            if woven == "limited":
                ran_out = True
            reason = DEADLINE if ran_out else NOTHING
        except crawlrun.BreakerTripped:
            reason = FAILED
            raise
        finally:                                                       # the window's own line, whatever ended it
            used = int((ctx.clock() - began).total_seconds())
            outcome = ("ok" if made or ran_out else "skipped") if reason in (NOTHING, DEADLINE) else _OUTCOME[reason]
            ctx.log.write("idle", outcome, reason=reason, n=made, seconds=used, now=ctx.clock())

    return step


def _card_vectors(ctx, library, stop, why, end, say, probe, launcher, root):
    """The `card_vectors` part of the window (plan `2026-11-20-refresh-the-card-vectors-in-the-idle-window-and-tell-the-skills-what-the-search-covers`): the vectors of the card texts that have none, which the search by
    meaning (`pose-a-problem`) reads, in a batch of whole cards that fits `CARD_VECTORS_SHARE` of the time to `end`, the end of the vectors' share (plan
    `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment B), so that the vectors of the themes have the rest. Returns None when it went well
    or had nothing to do **or failed** (a failure is logged and counted, and a failure that repeats, such as a model that is not the one that made the vectors kept, must not starve the vectors of the themes,
    the themes and the weave, which come after it), `"limited"` when the time held back a batch **or the end of the share cut the build**, or the reason that ends the window (`STOPPED` or `DISK` from the stop). A build that is cut writes nothing."""
    since = ctx.clock()
    try:
        crawlguard.entry_of(ctx.cfg, "card-embed")
    except KbError:
        say("card_vectors", "skipped", SETTINGS)
        return None
    try:
        waiting = vectors.waiting_texts(library, ctx.cfg)
    except (KbError, OSError):                                         # a failure of this part is its own: it is logged, and the vectors of the themes and the weave still have their turn
        say("card_vectors", "failed", "the texts that wait could not be counted", since=since)
        return None
    if waiting == 0:
        say("card_vectors", "skipped", "nothing waits", since=since)
        return None
    fit = _fit((end - ctx.clock()).total_seconds() * CARD_VECTORS_SHARE)
    batch = min(waiting, fit)
    if batch < min(MIN_BATCH, waiting):                                # the time limits the batch below the least, and more are waiting: a longer window will do it
        say("card_vectors", "skipped", "waits for a longer window", since=since)
        return "limited"
    try:
        with vectors.write_lock(ctx.index_root, LOCK_LOOK_S):          # looked at before the work, which a lock refused at the write would lose
            pass
    except vectors.Busy:
        say("card_vectors", "skipped", LOCKED, since=since)
        return None
    except KbError:
        say("card_vectors", "failed", "the lock of the catalog could not be opened", since=since)
        return None
    try:
        built = vectors.build(library, ctx.cfg, launcher=launcher, root=root, stop=stop, max_texts=(batch if batch < waiting else None), group=EMBED_GROUP, lock_wait=LOCK_WRITE_S)
    except themeextract.Cut:
        return _cut(say, "card_vectors", why, since)
    except vectors.Busy:                                               # taken between the look and the write: the work is lost, and no model is to blame
        say("card_vectors", "skipped", LOCKED, since=since)
        return None
    except (KbError, OSError):
        say("card_vectors", "failed", "the vectors could not be made", since=since)
        _answers(ctx, probe, set(), tasks=EMBED_TASKS)                 # a model that does not answer is counted; a trip ends the run
        return None
    say("card_vectors", "ok", n=built["texts_sent"], since=since)
    return "limited" if batch < waiting else None


SHARE_ENDED = "the share of the vectors ended"
COPIED = "the file was copied, not cloned"                      # on the `ok` line of a build that had to copy the file: its overrun is accepted, and no build follows it in the window
NONE_FITTED = "no theme fitted the bound"                      # a build that sent nothing while texts wait: a theme left out whole, which the owner's `theme-vectors` makes


def _cut(say, step_name, why, since):
    """The line and the return of a build of vectors that its stop cut: at the end of the vectors' share the window goes on (`"limited"`); the stop file or a disk floor end it."""
    cause = why[0] if why else STOPPED
    if cause == DEADLINE:
        say(step_name, "skipped", SHARE_ENDED, since=since)
        return "limited"
    say(step_name, "skipped", cause, since=since)
    return cause


def _vectors(ctx, library, stop, why, end, say, probe, launcher, root):
    """The `theme_vectors` part of the window: the vectors of the themes that have none, in builds that fit the time to `end`, the end of the vectors' share (plan
    `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, Increment B). Each build patches the file (`themevectors.build` with `max_texts`, Increment A), sends at
    most `_theme_fit` of the time left, and asks for at least `MIN_BATCH` (`least`); the part runs one build after another while the time holds another and more wait. No
    count is made first: what waits, and a bound below the least, come from the build's result. When the time left holds no least batch, nothing is read and the part is
    `"limited"`. Returns None when it went well, had nothing to do **or failed** (logged, and the embedding entry asked, as for the cards: the themes and the weave still have
    their turn), `"limited"` when the time held back a build or the end of the share cut one, or the reason that ends the window (`STOPPED` or `DISK` from the stop). A build
    that is cut writes nothing. A build that had to copy the file, where no clone can be made, is not followed by another in the same window: its overrun is accepted."""
    try:
        crawlguard.entry_of(ctx.cfg, "card-embed")
    except KbError:
        say("theme_vectors", "skipped", SETTINGS)
        return None
    builds = 0
    while True:
        since = ctx.clock()
        bound = _theme_fit((end - ctx.clock()).total_seconds())
        if bound < MIN_BATCH:                                          # no least batch fits: nothing is read, a longer window will do it
            if not builds:
                say("theme_vectors", "skipped", "waits for a longer window", since=since)
            return "limited"
        try:
            with themevectors.lock(ctx.index_root, wait=LOCK_LOOK_S):  # looked at before the work, which a lock refused at the write would lose
                pass
        except themevectors.Busy:
            say("theme_vectors", "skipped", LOCKED, since=since)
            return None
        except KbError:
            say("theme_vectors", "failed", "the lock of the vectors could not be opened", since=since)
            return None
        try:
            built = themevectors.build(library, ctx.cfg, launcher=launcher, root=root, stop=stop, max_texts=bound, least=MIN_BATCH, group=EMBED_GROUP,
                                       lock_wait=LOCK_WRITE_S)
        except themeextract.Cut:
            return _cut(say, "theme_vectors", why, since)
        except themevectors.Busy:                                      # taken between the look and the write, or the file changed under the read: the work is lost, and no model is to blame
            say("theme_vectors", "skipped", LOCKED, since=since)
            return None
        except (KbError, OSError):
            say("theme_vectors", "failed", "the vectors could not be made", since=since)
            _answers(ctx, probe, set(), tasks=EMBED_TASKS)             # a model that does not answer is counted; a trip ends the run
            return None
        if built.get("waiting") == 0:
            if not builds:
                say("theme_vectors", "skipped", "nothing waits", since=since)
            return None
        if built.get("limited"):
            say("theme_vectors", "skipped", "waits for a longer window", since=since)
            return "limited"
        if built["texts_sent"] == 0:                                   # texts wait and none was sent: a build again would send nothing again
            if built.get("written"):                                   # rows that needed no text were patched all the same
                say("theme_vectors", "ok", n=0, since=since)
            else:
                say("theme_vectors", "skipped", NONE_FITTED, since=since)
            return "limited"
        copied = built.get("copied") == "copy"
        say("theme_vectors", "ok", COPIED if copied else None, n=built["texts_sent"], since=since)
        builds += 1
        if built["texts_sent"] >= built["waiting"]:
            return None
        if copied:                                                     # a copy's overrun is not repeated in the window
            return "limited"


def _weave(ctx, library, end, say, weaving):
    """The `weave` part of the window: the repair of the weave of each kind in turn (`weaving.KINDS`, the first kind first), for each only when it is due, never a full build,
    and only with the least time left **at the moment that kind is looked at**, so that a repair of an earlier kind that takes the time leaves the later ones for the next
    window. A kind is logged under its own step (`WEAVE_STEPS`), with the same outcomes and the same fixed reasons; a refusal or a skip of one kind does not stop the others,
    but a stop file made while an earlier kind was repaired keeps the later ones from being looked at (a repair makes no call of a model, but it is work, and the stop file ends the window).
    Returns `"limited"` when too little time was left for any kind, `"stopped"` when a stop file ended it, otherwise None."""
    limited = False
    for number, kind in enumerate(weaving.KINDS):
        if number and crawlguard.stop_requested(ctx.index_root):
            return "stopped"
        if _weave_kind(ctx, library, end, say, weaving, kind) == "limited":
            limited = True
    return "limited" if limited else None


def _weave_kind(ctx, library, end, say, weaving, kind):
    step_name = WEAVE_STEPS[kind]
    since = ctx.clock()
    if (end - ctx.clock()).total_seconds() < WEAVE_RESERVE_S:
        say(step_name, "skipped", "too little time")
        return "limited"
    try:
        weaving._np()
    except KbError:
        say(step_name, "skipped", "numpy is not installed")
        return None
    try:
        state = weaving.status(ctx.index_root, ctx.cfg, library, kind=kind)
    except KbError:
        say(step_name, "skipped", "no weave", since=since)
        return None
    if state["full_build_needed"]:
        say(step_name, "skipped", "a full build is needed", since=since)
        return None
    if not state["repair_due"]:
        say(step_name, "skipped", "not due", n=state["waiting"]["total"], since=since)
        return None
    try:
        done = weaving.repair(ctx.index_root, ctx.cfg, library, kind=kind)
    except KbError:
        say(step_name, "failed", "the repair was refused", since=since)
        return None
    say(step_name, "ok", n=done.get("themes_added"), since=since)
    return None


step = make_step()
