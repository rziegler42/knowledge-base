"""The crawl step that makes the shelves that are due (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date, Increment H).

It runs in the chain **after the move**, not after the judge: a book is moved off `holding` only when it is ended, which the move step does once the card is made (`shelfapply`), so a shelf made before the move step
has run would find its books not ready. Each pass it reads the books on `holding`, the vectors of the shelves (the schema's and the file of shelves the system made), and the topics that have ended, asks
`shelfmake.plan` what is due, and gives the answer to `shelfapply.run`, which assigns books to a near shelf, makes the shelves and moves the books, and finishes what a stopped pass left.

**It is bounded.** At most `MAX_MAKE` shelves are made in a run (counted on the run's context, over the two passes of the chain); the stop file and the run's time budget are looked at before each shelf; a pass that finds nothing due writes nothing. **It never ends the run:** inputs
that cannot be read (the model server, the shelf vectors, the plan's refusal of its input) are said in one fixed line of the log and the run goes on, and the books wait where they are. The catalog lock is not held
around the work (`shelfapply` takes it for one book at a time, and it is not re-entrant). One line of the log, step `shelf`, says the counts and fixed sentences, never an address, a title, a topic or a name."""
from . import KbError, crawlguard, crawlrun, libshelves, shelfapply, shelfmake, shelfname, shelfvectors

MAX_MAKE = 20                                  # the most shelves one run makes, over both passes of the chain (my call; the rest wait for the next run)
INPUTS = "the books on holding or the vectors of the shelves could not be read, so no shelf was made in this pass"
PLAN_REFUSED = "the plan of the shelves refused its input, so no shelf was made in this pass"
APPLY_FAILED = "the shelves could not be made or the books moved in this pass (the catalog or the store refused), and the next pass goes on from where this one stopped"
NO_MODEL = "the naming model could not be asked, so the shelves were named from their topics' own text"


def gather(library, ctx, embed=None):
    """What `shelfmake.plan` is given: `{"rows", "shelves", "topics", "ended", "schema", "notes"}`. `KbError` when the embedding entry or the shelf vectors are not set up or the model fails (the caller says so and goes on)."""
    now = ctx.clock()
    ended, why_topics = shelfmake.ended_topics(ctx.index_root, now)
    loaded = shelfvectors.load(ctx.index_root, ctx.cfg)
    shelves, topics, why_file = shelfmake.shelf_vectors(library, ctx.cfg)
    if not isinstance(getattr(ctx, "holding_vectors", None), dict):              # kept on the run's context: the chain runs this step twice
        ctx.holding_vectors = {}
    rows, _skipped, _truncated = shelfmake.holding_books(library, ctx.cfg, now, embed=embed, known=ctx.holding_vectors)
    return {"rows": rows, "shelves": shelves, "topics": topics, "ended": ended, "schema": loaded["schema"], "notes": [w for w in (why_topics, why_file) if w]}


def _reason(report, extra):
    parts = ["made %d, moved %d, recorded %d, assigned %d, waiting %d, naming failed %d" % (len(report["made"]), len(report["moved"]), len(report["recorded"]), len(report["assigned"]),
                                                                                       len(report["not_ready"]), report["naming_failed"])]
    if report["stopped"]:
        parts.append("stopped")
    if report["embed_failed"]:
        parts.append("the embedding failed")
    if report["problem"]:
        parts.append(report["problem"])
    return "; ".join(parts + extra)


def _anything(report):
    """Whether the pass did or met something worth a line. Books that only wait for more of their topic (`not_ready`) are not: a pass
    with nothing else writes no line, and a line written for another event still says how many wait."""
    return bool(report["made"] or report["moved"] or report["recorded"] or report["assigned"] or report["naming_failed"] or report["embed_failed"] or report["stopped"] or report["problem"])


def make_step(open_store=None, inputs=None, chat=None, embed=None, apply=None):
    """The function of `ctx` that is the step. `open_store`, `inputs` (`gather`), `chat` (`shelfname.chat_for`), `embed` and `apply` (`shelfapply.run`) replace the real ones (tests)."""

    def say(ctx, outcome, reason, n=None):
        try:
            ctx.log.write("shelf", outcome, reason=ctx.log.safe(reason), n=n, now=ctx.clock())
        except KbError:
            pass                                                                    # a log that cannot take a line does not stop the run

    def step(ctx):
        if crawlguard.stop_requested(ctx.index_root) or crawlrun.spent(ctx):
            return
        from . import store as library_store
        try:
            library = (open_store or library_store.Store.open)()
            data = (inputs or gather)(library, ctx, embed)
        except Exception:                                                           # whatever a damaged store or a model does, it never ends the run
            say(ctx, "skipped", INPUTS)
            return
        extra = list(data.get("notes", []))
        rows = data["rows"]
        planned = {"assign": [], "make": [], "wait": []}
        refused = False
        if rows or data["shelves"] or data["ended"]:
            try:
                planned = shelfmake.plan(rows, data["shelves"], data["ended"], group_min=ctx.plan["shelf_group_min"], wait_days=ctx.plan["shelf_wait_days"], near=ctx.plan["shelf_near"],
                                         group_closeness=ctx.plan["shelf_group_closeness"], topics=data.get("topics") or {})
            except Exception:
                planned, refused = {"assign": [], "make": [], "wait": []}, True
                extra.append(PLAN_REFUSED)
        made_before = getattr(ctx, "shelves_made", 0)                                # the bound is for the run: the chain runs this step twice with one context
        planned["make"] = planned["make"][:max(0, MAX_MAKE - made_before)]
        if not rows and not planned["assign"] and not planned["make"] and not _file_exists(ctx):
            if extra:
                say(ctx, "skipped", "; ".join(extra))
            return
        try:
            ask = (chat or shelfname.chat_for)(ctx.cfg)
        except KbError:
            ask = None
            extra.append(NO_MODEL)

        def stopped():
            return crawlguard.stop_requested(ctx.index_root) or crawlrun.spent(ctx)

        try:
            report = (apply or shelfapply.run)(library, ctx.cfg, data["schema"], planned, rows, chat=ask, embed=embed, now=ctx.clock(), stopped=stopped)
        except (KbError, OSError):                                                  # a catalog that is busy or a store that fails in a move: said, and the run goes on
            say(ctx, "failed", APPLY_FAILED)
            return
        ctx.shelves_made = made_before + len(report["made"])
        if not (_anything(report) or extra or refused):
            return
        failed = report["problem"] or report["embed_failed"] or (report["naming_failed"] and not report["made"])
        say(ctx, "skipped" if refused and not failed else "failed" if failed else "ok", _reason(report, extra), n=len(report["made"]))

    return step


def _file_exists(ctx):
    import os
    return os.path.exists(libshelves.path_of(ctx.index_root))


step = make_step()
