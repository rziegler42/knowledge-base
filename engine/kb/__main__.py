"""Command line: `python3 -m kb setup <bulk-root> <index-root> [--allow-main-disk]` and `python3 -m kb check`."""
import argparse
import json
import os
import sys

from . import (KbError, __version__, approvals, capture_arxiv, capture_file, capture_url, card, cardmake, catalog, config, convert_html,
               convert_pdf, convert_repo, convert_text, identity, index, library, models, process, read, scan, search, stages, textutil, trial)
from . import capture_any, cardmarks, cardqueue, fetchers
from . import placeapply, placement, placereview, placetrial, shelfbuild, shelfschema, shelfvectors, themerun, themereflag, themevectors, walk, weave
from . import cardsample
from . import discover
from . import agenttopics, crawlapprove, crawlguard, crawlrun, crawlschedule
from . import problem
from . import problemtrial
from . import formulas
from . import vectors
from .store import Store


# the tools the engine can describe for the owner to approve, in the order `all` prints them
DESCRIBABLE = {"kb-scan": approvals.builtin_scan_entry, "kb-html-std": convert_html.std_entry,
               "trafilatura": convert_html.trafilatura_entry, "pdftotext": convert_pdf.pdftotext_entry,
               "kb-text": convert_text.entry, "kb-repo-docs": convert_repo.entry}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="kb", description="The knowledge-base engine.")
    parser.add_argument("--version", action="version", version=f"kb {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("setup", help="create an empty library with a bulk root and an index root")
    s.add_argument("bulk_root")
    s.add_argument("index_root")
    s.add_argument("--allow-main-disk", action="store_true",
                   help="allow the bulk root to be on the main disk (the owner's choice, made once)")
    sub.add_parser("check", help="check that writing to the library is safe")
    ca_ = sub.add_parser("capture", help="fetch any address through the fetcher that claims it (a page, a PDF, a text, an arXiv paper or a GitHub repository) "
                                         "and store it in the library, under the owner's blacklist and the stored public lists")
    ca_.add_argument("address")
    ca_.add_argument("--allow-private", action="store_true", help="allow addresses on this machine or a private network (and redirects to them)")
    ca_.add_argument("--page-max-mb", type=int, default=capture_any.PAGE_MB, help="the largest page, in MiB")
    ca_.add_argument("--pdf-max-mb", type=int, default=capture_any.PDF_MB, help="the largest PDF, in MiB; 0 takes none")
    ca_.add_argument("--text-max-kb", type=int, default=capture_any.TEXT_KB, help="the largest plain text or Markdown file, in KiB (at most the page limit); 0 takes none")
    ca_.add_argument("--repo-max-mb", type=int, default=capture_any.REPO_MB, help="the largest archive of a GitHub repository, in MiB; 0 takes a repository root as a page")
    ca_.add_argument("--timeout", type=float, default=capture_url.TIMEOUT, help="seconds for each network read")
    ca_.add_argument("--total-timeout", type=float, default=capture_url.TOTAL_TIMEOUT, help="seconds for each fetch")
    c = sub.add_parser("capture-url", help="fetch one web page and store it in the library")
    c.add_argument("address")
    c.add_argument("--allow-private", action="store_true",
                   help="allow addresses on this machine or a private network (and redirects to them)")
    c.add_argument("--max-bytes", type=int, default=capture_url.MAX_BYTES, help="refuse a page larger than this")
    c.add_argument("--timeout", type=float, default=capture_url.TIMEOUT, help="seconds for each network read")
    c.add_argument("--total-timeout", type=float, default=capture_url.TOTAL_TIMEOUT, help="seconds for the whole fetch")
    ax = sub.add_parser("capture-arxiv", help="fetch an arXiv paper (its PDF and metadata) and store it in the library")
    ax.add_argument("arxiv_id", help="for example 2101.00001, 2101.00001v2 or cs/0112017; with no version, the latest")
    ax.add_argument("--allow-private", action="store_true",
                    help="allow addresses on this machine or a private network (and redirects to them)")
    ax.add_argument("--api-base", default=capture_arxiv.API_BASE, help="the arXiv API address (for a mirror or a test)")
    ax.add_argument("--pdf-base", default=capture_arxiv.PDF_BASE, help="the address PDFs are fetched under")
    ax.add_argument("--max-bytes", type=int, default=capture_arxiv.PDF_MAX_BYTES, help="refuse a PDF larger than this")
    ax.add_argument("--timeout", type=float, default=capture_url.TIMEOUT, help="seconds for each network read")
    ax.add_argument("--total-timeout", type=float, default=capture_url.TOTAL_TIMEOUT, help="seconds for each fetch")
    cf = sub.add_parser("capture-file", help="file PDF files from your disk as books of your own: each path is a file, or a folder whose .pdf files "
                                             "are taken (not its subfolders); a file the library already holds is skipped")
    cf.add_argument("paths", nargs="+", metavar="PATH")
    cf.add_argument("--max-bytes", type=int, default=capture_file.MAX_BYTES, help="refuse a file larger than this")
    d = sub.add_parser("describe-tool", help="print the approved-list entry for a tool, to review and paste into "
                                             "approved_tools in the config (it changes nothing)")
    d.add_argument("tool", nargs="?", default="kb-scan", choices=[*DESCRIBABLE, "all"],
                   help="which tool (default kb-scan); all prints them all as one list")
    sub.add_parser("tools", help="list the approved tools and say whether each still matches what was approved")
    pr = sub.add_parser("process", help="take every version through the stages it has not finished: scan, convert, index")
    pr.add_argument("--book", action="append", dest="books", metavar="BOOK_ID", help="only this book (may be repeated)")
    rc = sub.add_parser("reconvert", help="put the conversion (and the index) of books back to pending, so that `process` makes them "
                                          "again with the tools approved now; nothing is deleted")
    rc.add_argument("--book", action="append", dest="books", metavar="BOOK_ID",
                    help="only this book (may be repeated); with none, every active book, and every version of it")
    rc.add_argument("--scan", action="store_true", help="the scan as well, for when the scan tool was changed")
    sub.add_parser("index", help="build the search index again from the books")
    rd = sub.add_parser("read", help="the text at a locator that a search returned, in a bounded piece")
    rd.add_argument("book_id")
    rd.add_argument("locator", help="the locator, as JSON")
    rd.add_argument("--version", help="the version the result came from (default: the book's current version)")
    rd.add_argument("--chars", type=int, default=read.DEFAULT_CHARS, help=f"at most this many characters ({read.MIN_CHARS} to {read.MAX_CHARS})")
    rs = sub.add_parser("read-start", help="the start of a book's text, in a bounded piece, by its book id (the abstract and the introduction are usually in it)")
    rs.add_argument("book_id")
    rs.add_argument("--version", help="the version to read (default: the book's current version)")
    rs.add_argument("--chars", type=int, default=read.DEFAULT_CHARS, help=f"at most this many characters ({read.MIN_CHARS} to {read.MAX_CHARS})")
    se = sub.add_parser("search", help="keyword search; every word of the query must match, or, when no block holds them all, the blocks that hold some of them, rare words counting for most")
    se.add_argument("query")
    se.add_argument("--limit", type=int, default=search.DEFAULT_LIMIT, help=f"at most this many results (1 to {search.MAX_LIMIT})")
    se.add_argument("--kind", help="only books of this kind (for example preprint, paper, web page, repository)")
    se.add_argument("--since", metavar="YYYY-MM-DD", help="only books added on or after this UTC day")
    se.add_argument("--shelf", help="only books on this shelf, as of the last index")
    se.add_argument("--book", metavar="BOOK_ID", help="only the current version of this book, with no limit of two blocks a book")
    cp = sub.add_parser("compare", help="the blocks that the current version of one book holds and another does not, from the search index")
    cp.add_argument("book_id")
    cp.add_argument("other_id")
    sub.add_parser("models", help="list the models in the config and whether model work is on; it makes no call and prints no server")
    mt = sub.add_parser("model-try", help="send the prompt on standard input to one listed model and print its answer, marked as "
                                          "untrusted, with the record of how it was made")
    mt.add_argument("name", help="the name of the model in the config")
    cs = sub.add_parser("cards", help="make the card of each named book with the models the tasks setting of the config names; "
                                      "book text goes to those models; no model, server or address is an argument")
    cs.add_argument("--book", action="append", dest="books", metavar="BOOK_ID", required=True,
                    help="a book to make a card for (repeat for more; there is no way to cover the whole library)")
    cs.add_argument("--again", action="store_true", help="make another card for a book that has one, as a new generation")
    cs.add_argument("--form", choices=cardmake.FORMS, default=cardmake.DEFAULT_FORM,
                    help=f"the form of the card call: earlier (plain summary and neutral parts) or sentences (default {cardmake.DEFAULT_FORM})")
    cq = sub.add_parser("cards-queue", help="make the cards of many books by working through the models one at a time: plan a run (a "
                                            "snapshot of the books that need a card; nothing is sent), run it, and see where it has got "
                                            "to; book text goes to the models the tasks setting names; no model, server or address is an "
                                            "argument")
    cqs = cq.add_subparsers(dest="action", required=True)
    cqp = cqs.add_parser("plan", help="plan a run for the active, converted books that have no card; sends nothing")
    cqp.add_argument("--book", action="append", dest="books", metavar="BOOK_ID", help="limit the plan to this book (repeat for more)")
    cqp.add_argument("--again", action="store_true", help="include books that have a card, to make another as a new generation")
    cqp.add_argument("--form", choices=cardmake.FORMS, default=cardmake.DEFAULT_FORM,
                     help=f"the form of the card call for the whole run: earlier or sentences (default {cardmake.DEFAULT_FORM})")
    cqr = cqs.add_parser("run", help="run a planned run until nothing is waiting or the passes are made; it can be stopped and run again")
    cqr.add_argument("run", help="the name of the run that `plan` printed")
    cqr.add_argument("--passes", type=int, default=cardqueue.PASS_CAP, help=f"at most this many passes (1 to 10, default {cardqueue.PASS_CAP})")
    cqt = cqs.add_parser("status", help="where each book of a run has got to; no book text")
    cqt.add_argument("run", help="the name of the run")
    tr = sub.add_parser("themes-run", help="make the themes of many books: plan a run (a snapshot of the books to make themes for, and why the "
                                           "others are left out; nothing is sent), run it, and see where it has got to; book text goes to the "
                                           "models the tasks setting names for theme and theme-check; no model, server or address is an argument")
    trs = tr.add_subparsers(dest="action", required=True)
    trp = trs.add_parser("plan", help="plan a run for the active books that have a card and a conversion and no themes made with this prompt and "
                                      "model; sends nothing")
    trp.add_argument("--book", action="append", dest="books", metavar="BOOK_ID", help="limit the plan to this book (repeat for more)")
    trp.add_argument("--again", action="store_true", help="include books whose themes were made with this prompt and model, to make another generation")
    trr = trs.add_parser("run", help="run a planned run: each book is made, checked and filed as a new generation; a book that fails does not end the "
                                     "run; it can be stopped and run again")
    trr.add_argument("run", help="the name of the run that `plan` printed")
    trt = trs.add_parser("status", help="where each book of a run has got to; no book text")
    trt.add_argument("run", help="the name of the run")
    rf = sub.add_parser("themes-reflag", help="give the themes already made the flags of the rule now in force, without a call to a model: plan "
                                              "(read only: the books whose flags would change) or run (a new generation for each of them)")
    rfs = rf.add_subparsers(dest="action", required=True)
    rfs.add_parser("plan", help="the books whose themes would get other flags, the books left out and why, and the themes flagged before and after; "
                                "writes nothing")
    rfs.add_parser("run", help="file the themes of each of those books as the next generation, with the new flags and all else as it was; it can "
                               "be run again and then files nothing")
    sw = sub.add_parser("card-show", help="the card of a book, with its text between the untrusted-text markers")
    sw.add_argument("book_id")
    sw.add_argument("--version", help="the version (default: the book's current version)")
    sw.add_argument("--generation", type=int, help="the card to show (default: the newest)")
    sw.add_argument("--agent", action="store_true", help="the card as the kb helper gives it to an agent: a book that is not active is refused, as read "
                                                         "refuses it, and of the source only the address a citation shows (the final one when there is one)")
    sub.add_parser("card-index", help="build the catalog of cards again from the book folders (cards are not added to it as they are made)")
    cv = sub.add_parser("card-vectors", help="make the vectors of the cards (three neutral fields of each) with the embedding model that the config "
                                             "sets for card-embed; a vector whose text has not changed is kept; the text of those fields goes to that model")
    cv.add_argument("--again", action="store_true", help="make every vector again")
    sv = sub.add_parser("shelf-vectors", help="make the vectors of the shelves of the schema with the embedding model that the config sets for place-embed (the measured "
                                              "model only); a vector whose text has not changed is kept; the shelf texts go to that model, so run it with --check first")
    sv.add_argument("--check", action="store_true", help="print what would be sent, and send and write nothing")
    sv.add_argument("--again", action="store_true", help="make every vector again")
    pp = sub.add_parser("place-propose", help="propose a home shelf for each book that is still on the shelf default: the text of its newest card is embedded, the five nearest shelves are found "
                                              "and the chat model of the task place chooses one or says none; one line in the book's own event log, and nothing else changes; the book texts "
                                              "go to those models, so run it with --check first")
    pp.add_argument("--check", action="store_true", help="print what would be sent, and send and write nothing")
    pp.add_argument("--again", action="store_true", help="propose again for books that already have a current proposal")
    pp.add_argument("--book", action="append", metavar="BOOK_ID", help="place this book (whatever its shelf); give it once for each book")
    pp.add_argument("--prompt", choices=("place-1", "place-2"), default="place-1",
                    help="place-1 (the default, the measured prompt) or place-2, which also offers three subfields for a work broader than any of the five shelves; place-2 needs --book "
                         "and refuses a book the crawl can still work on")
    pr = sub.add_parser("place-review", help="go through the proposed shelves one book at a time in your own terminal and record your answer for each as a line of the book's own event log; "
                                             "it changes no book's shelf; it refuses unless its input is a terminal; --list prints where each book stands and needs none")
    pr.add_argument("--list", action="store_true", help="print the counts of where each book stands, read only")
    pr.add_argument("--again", action="store_true", help="ask again about books you have already answered")
    pr.add_argument("--book", action="append", metavar="BOOK_ID", help="go through this book only; give it once for each book")
    pr.add_argument("--accept-picks", action="store_true", help="print the list of books that would be answered with the model's pick (or its none), with a digest of that list (read only); "
                                                                 "with --digest, record exactly those answers, in your own terminal, if the list still has that digest; it moves no book")
    pr.add_argument("--digest", metavar="DIGEST", help="with --accept-picks: the digest on the last line of the list you read; it records the answers and needs a terminal")
    pt = sub.add_parser("place-trial", help="ask the chat model with the prompt place-2 for the books of a set (none: the books answered none; placed: 100 books moved on a place-1 pick, "
                                            "drawn with a fixed seed) and write one new report file at --out for you to read; it writes nothing in the library; the book texts go to "
                                            "the models, so run it with --check first")
    pt.add_argument("--set", required=True, choices=("none", "placed"), help="the set of books to ask about")
    pt.add_argument("--out", required=True, metavar="PATH", help="the new report file, outside the index root and the library's own folder")
    pt.add_argument("--check", action="store_true", help="name the books it would ask, and send and write nothing")
    pa = sub.add_parser("place-apply", help="print the list of books that your answers would move onto their shelves, with a digest of that list (read only); with --digest, make exactly those moves, "
                                            "in your own terminal, if the list still has that digest")
    pa.add_argument("--digest", metavar="DIGEST", help="the digest on the last line of the list you read; it makes the moves and needs a terminal")
    tv = sub.add_parser("theme-vectors", help="make the vectors of the themes (the summary, the whole description and each of the five parts of "
                                              "every theme, up to seven texts) with the embedding model that the config sets for card-embed; a vector "
                                              "whose text has not changed is kept; those texts go to that model")
    tv.add_argument("--again", action="store_true", help="make every vector again")
    tl = sub.add_parser("theme-links", help="the links between the themes: a weave is a set of links of one kind (the weave of same mechanism is the first, same problem "
                                            "the second, fit together, whose links run from a theme that provides to one that needs, the third, and alike, themes of a "
                                            "similar subject, a reference walked only on request and one step, the fourth: every command takes --kind and acts on same mechanism when it "
                                            "is not given); "
                                            "`build` and `repair` need numpy, so run them with engine/.venv/bin/python")
    tls = tl.add_subparsers(dest="links_command", required=True)
    kind_help = f"the kind of weave: one of {', '.join(weave.KINDS)} (default {weave.KIND})"
    tsh = tls.add_parser("show", help="show the links of one theme in the weave, by band of wording distance, each with the other theme as a search shows a theme "
                                      "(read only; nothing is sent to any model; needs `theme-links build` run first)")
    tsh.add_argument("book_id", help="the id of the theme's book, as theme-search prints it")
    tsh.add_argument("theme_id", help="the id of the theme")
    tsh.add_argument("--version", dest="version_id", default=None, help="the version of the book, if the file holds more than one (it holds the current one)")
    tsh.add_argument("--kind", choices=weave.KINDS, default=weave.KIND, help=kind_help)
    tst = tls.add_parser("status", help="what is waiting to be linked, and whether a repair is due (new themes reach 5 percent of the weave, or the oldest waiting book was added 30 "
                                        "days ago) or a full build is needed (more than 5 percent of the themes changed or are gone); read only, no model, no numpy")
    tst.add_argument("--kind", choices=weave.KINDS, default=weave.KIND, help=kind_help)
    trp = tls.add_parser("repair",help="add the themes that wait to the weave and put the result in place as the next generation, keeping the generation before; refused "
                                        "when a full build is needed, when nothing waits, and when none of the triggers holds unless --now; needs numpy")
    trp.add_argument("--now", action="store_true", dest="go_on", help="repair although neither trigger holds (never when a full build is needed)")
    trp.add_argument("--kind", choices=weave.KINDS, default=weave.KIND, help=kind_help)
    tbd = tls.add_parser("build", help="build the weave of a kind (same mechanism unless --kind says another) from the file of theme vectors (read only; nothing is sent to any "
                                       "model) and put it in the index root in place of the old one, keeping the generation before; needs `theme-vectors` run first")
    tbd.add_argument("--kind", choices=weave.KINDS, default=weave.KIND, help=kind_help)
    ts = sub.add_parser("theme-search", help="search the themes by meaning: the query is any text (a sentence or two about a problem), turned into "
                                             "a vector by the embedding model that the config sets for card-embed (the query goes to that model), "
                                             "and the themes are ranked by the closeness of their closest text; needs `theme-vectors` run first")
    ts.add_argument("query")
    ts.add_argument("--limit", type=int, default=catalog.DEFAULT_LIMIT, help=f"at most this many themes (1 to {catalog.MAX_LIMIT})")
    ts.add_argument("--per-book", type=int, default=themevectors.DEFAULT_PER_BOOK, dest="per_book",
                    help=f"at most this many themes of one book in the results (0 to {catalog.MAX_LIMIT}; 0 is no limit; default {themevectors.DEFAULT_PER_BOOK})")
    tw = sub.add_parser("theme-walk", help="offer an agent themes it did not ask for: each --question goes to the embedding model of the config as a search sends it; the themes found are "
                                           "the starting themes, and the links of one weave (--kind) are followed from them, a few steps (--level), into leads in two lanes, "
                                           "each with its route and whether an ordinary search of the questions returns it; pass back --seen, --from and --drop to go on, with the same --kind; "
                                           "read only, keeps no state; needs `theme-vectors` and `theme-links build` of that kind run first")
    tw.add_argument("--question", action="append", required=True, dest="questions", metavar="TEXT",
                    help=f"the problem, a restatement of it, a sub-problem (once to {walk.MAX_QUESTIONS} times)")
    tw.add_argument("--from", action="append", default=[], dest="from_refs", metavar="REF",
                    help=f"continue from this theme (a lead's ref, `book_id/version_id/theme_id`) in place of the starting themes the questions find (at most {walk.MAX_FROM})")
    tw.add_argument("--seen", action="append", default=[], metavar="REF", help=f"a theme already read: never offered, never walked through (at most {walk.MAX_REFS})")
    tw.add_argument("--drop", action="append", default=[], metavar="REF", help=f"a dead end: neither offered nor walked through (at most {walk.MAX_REFS})")
    tw.add_argument("--launcher", metavar="PATH", help="the absolute path of the workbench launcher (wb), for a caller whose PATH does not hold it; only the helper of the package gives it")
    tw.add_argument("--kind", choices=walk.KINDS, default=None,
                    help=f"the weave to walk: {weave.KIND} (the default: themes that work the same way), same-problem (other methods for the same problem), "
                         f"{weave.FIT} (from each theme to the themes that provide what it needs) or {weave.ALIKE} (themes of a similar subject, in your own field; one step)")
    tw.add_argument("--level", choices=list(walk.LEVELS), default=None, help="how far to go: narrow (1 step), medium (2), wide (3, the default for the other kinds); the default for alike is narrow, and a walk of alike takes 1 step at every level")
    tw.add_argument("--steps", type=int, default=None, help="fewer steps than the level's, never more (1 for alike)")
    tw.add_argument("--limit", type=int, default=None, help=f"at most this many leads (1 to {walk.MAX_LIMIT}; default {walk.DEFAULT_LIMIT})")
    sc = sub.add_parser("shelf-schema-check", help="check a shelf schema file (or, with --custom, a file of custom shelves) as data: the format, the slugs, the parents and "
                        "levels, cycles, and any field the file should not hold (a state, a priority or a count); prints the counts and the problems and exits 1 if there is a problem; "
                        "reads one file, writes nothing, needs no library and no config")
    sc.add_argument("path", help="the file to check")
    sc.add_argument("--custom", action="store_true", help="the file is a file of custom shelves and not the schema")
    sb = sub.add_parser("shelf-schema-build", help="build the shelf schema file from the saved OpenAlex lists, the saved Library of Congress outline and the tracked file of custom shelves "
                        "(each given by path); checks every saved page against the hash its report records and the result against the checker, writes one new file (never replaces one) "
                        "and prints the counts, the snapshot and the hash; reads files, needs no network, no library and no config")
    sb.add_argument("--openalex", required=True, metavar="DIR", help="the folder of the saved OpenAlex read (its report and pages)")
    sb.add_argument("--lcc", required=True, metavar="DIR", help="the folder of the saved Library of Congress read (its report, pages and extract)")
    sb.add_argument("--custom", required=True, metavar="FILE", help="the tracked file of custom shelves")
    sb.add_argument("--out", required=True, metavar="FILE", help="the schema file to write; it must not exist")
    cdi = sub.add_parser("crawl-discover", help="show what a refill of the candidate queue of the unattended crawl would send: the sources that are on, the "
                         "topics (the seed's and the agents' of the day), the requests and queries each source would get and whether a model would be called; reads the two files, the config and the store of agent topics (read-only), "
                         "sends nothing and writes nothing; a real refill is the runner's and needs the owner's word, so --check is required")
    cdi.add_argument("plan", help="the crawl plan file (its discovery keys are read; the rest are the runner's)")
    cdi.add_argument("topics", help="the topics file")
    cdi.add_argument("--check", action="store_true", help="show what a refill would do; required")
    # the commands of the unattended crawl's runner (plan R), kept together
    ca = sub.add_parser("crawl-approve", help="print a plain summary of your crawl plan, with the grant that approving it makes and a digest (read only); with --digest, store the approval, in your own terminal, "
                                              "if the plan, topics and allow files still have that digest")
    ca.add_argument("--plan", metavar="FILE", help="the crawl plan file (default: crawl-plan.txt in the config folder)")
    ca.add_argument("--digest", metavar="DIGEST", help="the digest on the last line of the summary you read; it stores the approval and needs a terminal")
    cc = sub.add_parser("crawl-clear", help="clear the circuit breaker of the unattended crawl; it changes nothing without --yes and without a terminal, and it does not remove the stop file")
    cc.add_argument("--yes", action="store_true", help="clear it (in your own terminal)")
    clr = sub.add_parser("crawl-list-reset", help="remove the stored copy of one public list, its record and its attempt record, so the next run downloads it afresh, with no comparison with the old copy and no wait; "
                                                  "it changes nothing without --yes, without a terminal or while a run holds the run lock")
    clr.add_argument("name", help="the list: phishing_domains or public_suffix")
    clr.add_argument("--yes", action="store_true", help="remove it (in your own terminal)")
    cr = sub.add_parser("crawl-run", help="one run of the unattended crawl: the checks in the spec's order, then the steps (the stalled rows, the lists, the earlier work, the refill and the fetch, each new book through scan, convert, judge, cards and move); exit 0 done or another run is going, 3 refused, 4 the breaker is tripped")
    cr.add_argument("--dry-run", action="store_true", help="show each check and what a run would do; it takes no lock, writes nothing and makes no request")
    ts = sub.add_parser("topic-sample", help="list books that agent topics brought in, kept and rejected, from the nearest to their topic to the farthest, each with its closeness to its topic, the judge's own verdict and a short "
                                             "extract, for you to say which are on topic; it reads only (no write), and it sends the books' texts and the topics' test questions to the embedding models on your network")
    ts.add_argument("--limit", type=int, default=30, metavar="N", help="how many books to list, from 1 to 200 (default: 30)")
    rj = sub.add_parser("rejudge-rejected", help="list the weeded books of agent topics that are close enough to their topic to be kept now (read only: it writes nothing, and it sends the books' texts and the topics' questions "
                                                 "to the embedding models on your network); with --digest, the digest of that list, move exactly those books to the holding shelf, in your own terminal and only while no crawl run holds the run lock")
    rj.add_argument("--closeness", type=float, required=True, metavar="N", help="a number from 0 to 1: the closeness to the topic that keeps a book (the plan's topic_keep_closeness)")
    rj.add_argument("--digest", metavar="DIGEST", help="the `digest` that the list you read printed; it moves the books")
    rw = sub.add_parser("rewall-rejected", help="list the queue rows that were rejected on the page of a bot check, and the kept books that are bot checks (read only: it writes nothing, calls no model and makes no request); with --digest, "
                                                "the digest of that list, make exactly those rows the refusal that another open copy is looked for after, in your own terminal and only while no crawl run holds the run lock; "
                                                "a book is never changed, and a kept book that is a bot check is only named, for withdraw-kept")
    rw.add_argument("--digest", metavar="DIGEST", help="the `digest` that the list you read printed; it reopens the rows")
    wk = sub.add_parser("withdraw-kept", help="list the kept books of agent topics that you name and that are under a closeness to their topic that you give (read only: it writes nothing, and it sends the books' texts and the "
                                              "topics' questions to the embedding models on your network); with --digest, the digest of that list, put exactly those books away (the event crawl_withdrawn, the queue row rejected, the state removed), "
                                              "in your own terminal; it never picks a book, and a named book that is not under the bound is skipped with the reason")
    wk.add_argument("--book", action="append", required=True, metavar="ID", help="the id of a book to consider; give it once for each book (1 to 50)")
    wk.add_argument("--below", type=float, required=True, metavar="N", help="a number from 0 to 1: a named book is listed only when its closeness to its topic is under it")
    wk.add_argument("--digest", metavar="DIGEST", help="the `digest` that the list you read printed; it puts exactly those books away, in your own terminal and only while no crawl run holds the run lock")
    af = sub.add_parser("abstract-refetch", help="list the crawl books that hold only the abstract page of an arXiv paper: those whose paper is to be fetched and those whose paper is now held (read only: it writes nothing); "
                                                 "with --digest, the digest of that list, queue the first again and put the second away, in your own terminal and only while no crawl run holds the run lock")
    af.add_argument("--digest", metavar="DIGEST", help="the `digest` that the list you read printed; it changes the queue and puts the books away")
    rh = sub.add_parser("release-held", help="list the crawl books that the scan held only for embedded content or a meta refresh (read only: it writes nothing and reads no stored page); with --digest, the digest of "
                                             "that list, release exactly those books so that the next crawl runs convert, index and judge them, in your own terminal and only while no crawl run holds the run lock")
    rh.add_argument("--digest", metavar="DIGEST", help="the `digest` that the list you read printed; it releases the books")
    cs_ = sub.add_parser("crawl-status", help="show the state of the unattended crawl as one JSON object: whether it runs, is stopped or paused, the approved plan, the counters against their ceilings, "
                                              "the queue, the books it filed, the last run, the disk, the lists and the holds; it only reads (no request, no model, no write)")
    cp_ = sub.add_parser("crawl-report", help="write the report of one day of the unattended crawl to crawl/report/crawl-report-YYYY-MM-DD.md in the index root and print its path; it reads the log, "
                                              "the queue and the books and writes that one file")
    cp_.add_argument("--day", metavar="YYYY-MM-DD", help="the day to report, in the plan's time zone (default: today)")
    said = ("print the text of a macOS launchd agent that runs crawl-run every 900 seconds from the engine folder, with Python's bytecode folder set to a private folder under the "
            "index root that the text names; it installs nothing, writes nothing and makes no folder: you read it, make the folder (mode 700) and install it yourself")
    cst = sub.add_parser("crawl-schedule-text", help=said, description=said)
    cst.add_argument("--python", metavar="PATH", default="python3", help="the python program the agent runs: python3 (the default) or a full path, which launchd may need")
    cst.add_argument("--path", metavar="FOLDER", default=None, help="the folder that holds wb, which the agent's PATH gets (default: the folder of the wb found on your own PATH)")
    said = ("the crawl topics that agents add beside the owner's seed topics, within a bound (docs/specs/crawl-topics.md): add, renew, fulfill or list "
            "them, list the books one brought in, or, the owner's alone, remove one; the store is crawl/agent-topics.sqlite in the index root; prints one JSON object")
    ctp = sub.add_parser("crawl-topic", help=said, description=said)
    ctsub = ctp.add_subparsers(dest="action", required=True)
    cta = ctsub.add_parser("add", help="add a topic for the crawl, in general words that name no project, person or anything private: "
                                       "the topic is sent out as search words; refused over the limit of topics added or renewed in a period")
    cta.add_argument("--topic", required=True, help=f"the topic, at most {agenttopics.MAX_TOPIC} characters")
    cta.add_argument("--reason", required=True, help=f"why it is needed, at most {agenttopics.MAX_REASON} characters")
    cta.add_argument("--project", required=True, help=f"the project that needs it, at most {agenttopics.MAX_PROJECT} characters")
    ctr = ctsub.add_parser("renew", help="renew a live topic before it expires, at most once a period; it counts against the limit")
    ctr.add_argument("--topic", required=True)
    ctf = ctsub.add_parser("fulfill", help="mark a topic that the named project added as fulfilled: the books it needed are in the library, and it stops counting against the limit")
    ctf.add_argument("--topic", required=True)
    ctf.add_argument("--reason", required=True, help=f"what answered it, at most {agenttopics.MAX_REASON} characters")
    ctf.add_argument("--project", required=True, help="the project that added it")
    ctm = ctsub.add_parser("remove", help="the owner's: take an agent topic out of the crawl; its record stays")
    ctm.add_argument("--topic", required=True)
    ctsub.add_parser("list", help="every agent topic ever added, with its status, project, reason and dates")
    ctb = ctsub.add_parser("books", help="the books one agent topic brought in, newest first, and the counts of its other rows; reads only, "
                                         "and shows no address, no project or reason, and no title of a book that is not active")
    ctb.add_argument("--topic", required=True, help="the agent topic, in any spelling of it")
    ctb.add_argument("--since", metavar="YYYY-MM-DD", default=None, help="only books added on or after this UTC date")
    ctb.add_argument("--limit", type=int, default=agenttopics.DEFAULT_BOOKS,
                     help=f"at most this many books, 1 to {agenttopics.MAX_BOOKS} (default {agenttopics.DEFAULT_BOOKS})")
    said = ("the works whose page was a bot check and that have no other copy, and the sites that served a bot check (docs/plans/2026-12-18-find-another-copy-when-a-page-is-a-bot-check.md); "
            "read only: it writes nothing and makes no request")
    sub.add_parser("crawl-walled", help=said, description=said)
    said = ("the requests of agents for one specific work, within a bound (docs/specs/crawl-topics.md): add or list them, or, the owner's alone, "
            "remove one or link a book filed by hand to one; the store is crawl/agent-works.sqlite in the index root; prints one JSON object")
    cwp = sub.add_parser("crawl-work", help=said, description=said)
    cwsub = cwp.add_subparsers(dest="action", required=True)
    cwa = cwsub.add_parser("add", help="ask the crawl for one work, named by its arXiv id, its DOI or its title, or for one source by its address: an id goes "
                                       "to arXiv, a DOI or a title to OpenAlex and an address to the site it names, so write nothing private; refused past "
                                       "the most requests open at once")
    cwn = cwa.add_mutually_exclusive_group(required=True)
    cwn.add_argument("--arxiv", metavar="ID", help="the paper's arXiv id, such as 2101.00001")
    cwn.add_argument("--doi", metavar="DOI", help="the work's DOI, such as 10.1234/abc.56, and no address")
    cwn.add_argument("--title", metavar="TITLE", help="the work's whole title, at most 300 characters; it is found only if one work has exactly this title")
    cwn.add_argument("--address", metavar="URL", help="the http or https address of a page, a PDF, a text or a GitHub repository, at most 1,000 characters "
                                                     "once canonical; it is checked against the owner's blacklist and the public lists, and sent to that site")
    cwa.add_argument("--reason", required=True, help=f"why it is wanted, at most {agenttopics.MAX_REASON} characters")
    cwa.add_argument("--project", required=True, help=f"the project that wants it, at most {agenttopics.MAX_PROJECT} characters")
    cwk = cwsub.add_parser("link", help="the owner's: end a request, open or ended with a reason, as available with a book filed by hand; refused for a "
                                        "request removed or available already, one the crawl is serving, and a book that is not active with a filed file and a card; "
                                        "link an open request while no crawl run is in progress")
    cwk.add_argument("--id", required=True, help="the request's id, as crawl-work list prints it")
    cwk.add_argument("--book", required=True, help="the book's id")
    cwl = cwsub.add_parser("list", help="every request ever made, with what became of it")
    cwl.add_argument("--project", default=None, help="only the requests of this project")
    cwr = cwsub.add_parser("remove", help="the owner's: the crawl does nothing more for the request; its record stays")
    cwr.add_argument("--id", required=True, help="the request's id, as list shows it")
    from . import usednotes
    said = ("used notes: which book an agent read for a piece of work in a project and what it changed (docs/specs/reading.md, \"Used notes\"); "
            "the store is used-notes.sqlite in the index root; a note is an agent's claim; prints one JSON object")
    unp = sub.add_parser("used", help=said, description=said)
    unsub = unp.add_subparsers(dest="action", required=True)
    una = unsub.add_parser("add", help="record that a book was read for a piece of work and what it changed; the same note on one UTC day is one note; "
                                       f"refused past {usednotes.PER_DAY} notes in 24 hours, or {usednotes.PER_PROJECT} for one project")
    una.add_argument("--book", required=True, help="the book's id")
    una.add_argument("--changed", required=True, choices=usednotes.CHANGED, help="what the book changed in the project")
    una.add_argument("--found-by", required=True, choices=usednotes.FOUND_BY, help="how the agent came to the book")
    una.add_argument("--project", required=True, help=f"the project, at most {agenttopics.MAX_PROJECT} characters")
    unr = unsub.add_parser("report", help=f"the owner's: the notes of the last {usednotes.KEEP_DAYS} days, counted over all and by project; reads only")
    unr.add_argument("--project", default=None, help="only this project's notes")
    unr.add_argument("--since", metavar="YYYY-MM-DD", default=None, help="only notes of this UTC day and later")
    unc = unsub.add_parser("clear", help="the owner's: delete the notes of the days before a day")
    unc.add_argument("--before", metavar="YYYY-MM-DD", required=True, help="the first UTC day whose notes are kept")
    said = ("one project's changes to its agent topics and paper requests since it last looked, oldest first and paged, with the books its "
            "topics brought in; reads only, but for --seen")
    rnp = sub.add_parser("request-news", help=said, description=said)
    rnp.add_argument("--project", required=True, help=f"the project, at most {agenttopics.MAX_PROJECT} characters")
    rnp.add_argument("--seen", metavar="CURSOR", default=None, help="record the cursor a reply gave as the project's look; prints the project and the cursor recorded, and no news")
    cx = sub.add_parser("card-search", help="keyword search of the cards; every word of the query must match in one card")
    cx.add_argument("query")
    cx.add_argument("--book", metavar="BOOK_ID", help="only the cards of this book")
    cx.add_argument("--meaning", action="store_true", help="search by meaning: the query is any text (a sentence or two about a problem), turned "
                    "into a vector by the embedding model that the config sets for card-embed (the query goes to that model), and the cards are "
                    "ranked by the closeness of their vectors; needs `card-vectors` run first; takes no --in and no --book")
    cx.add_argument("--in", dest="within", choices=list(catalog.SIDES), default=None,
                    help="where to look: all, summary (the card in the words of its source) or neutral (the five neutral fields)")
    cx.add_argument("--limit", type=int, default=catalog.DEFAULT_LIMIT, help=f"at most this many results (1 to {catalog.MAX_LIMIT})")
    ps = sub.add_parser("problem-search", help="search by meaning for each of one to five sub-problems (a problem put in general terms and "
                        "split by the caller) and print each one's ranked books and one list of the books found; each sub-problem goes to "
                        "the embedding model that the config sets for card-embed, with its query prefix, and, only with --names, to the chat "
                        "model that the config sets for problem-names; needs "
                        "`card-vectors` run first; give the sub-problems after `--`")
    ps.add_argument("sub_problems", nargs="+", metavar="SUB_PROBLEM", help=f"a sub-problem, at most {problem.MAX_SUB_CHARS} characters")
    ps.add_argument("--limit", type=int, default=problem.DEFAULT_LIMIT, help=f"at most this many books from each sub-problem (1 to {problem.MAX_LIMIT})")
    ps.add_argument("--launcher", metavar="PATH", help="the absolute path of the workbench launcher (wb), for a caller whose PATH does not hold it")
    ps.add_argument("--names", action="store_true", help="also ask the chat model set for problem-names what fields call each sub-problem, "
                    "search the words of each name and add what is found as `by_name`; the sub-problems are sent to that model")
    ps.add_argument("--within", type=int, metavar="SECONDS", help="how long the whole command may take, for a caller with a time limit: "
                    "the part of --names takes what is left of it, at most a minute, and is left out when too little is left")
    tp = sub.add_parser("trial-problems", help="run a corpus of problems through four searches (the text, the cards by keyword, the cards by "
                        "meaning, and the problem search) and write a report of the place of each expected book; both files are held outside "
                        "the repository; the problem texts and the sub-problems of the corpus go to the embedding model's server and to "
                        "nothing else; the report holds numbers and decides nothing; --check reads the corpus and the library and sends nothing")
    tp.add_argument("corpus", help="the corpus file (JSON): problems, expected and home titles, keyword queries and sub-problems")
    tp.add_argument("report", help="the report file to write")
    tp.add_argument("--replace", action="store_true", help="replace a report that exists")
    tp.add_argument("--check", action="store_true", help="read the corpus and the library, resolve the titles and print what would be run; "
                    "send nothing and write nothing")
    tr = sub.add_parser("trial", help="run a corpus of questions against the library and write a report of what the search of the cards and "
                                       "the search of the text find; both files are held outside the repository; no model is called "
                                       "and nothing in the library changes")
    tr.add_argument("corpus", help="the corpus file (JSON): questions, queries and the books that answer them")
    tr.add_argument("report", help="the report file to write")
    tr.add_argument("--replace", action="store_true", help="replace a report that exists")
    cs = sub.add_parser("card-sample", help="draw a blind sample of card items, with passages of the book, to be labelled; the files are held "
                                            "outside the repository; no model is called and nothing in the library changes")
    cs.add_argument("outdir", help="the folder to write the sample in (new or empty)")
    cs.add_argument("--items", type=int, default=None, help="the number of items (default 80; not to be given with --marks)")
    cs.add_argument("--marks", nargs="+", metavar="MARK=N", help="draw N items of each mark, inferred and stated, from the newest card of "
                    "each version, mixed; the items file does not say which is which, the key does. The count of each mark is split "
                    "equally over the fields given with --field (topics, key_ideas or caveats), and the size of the sample is the sum "
                    "of the counts (for example --marks inferred=60 stated=60 --field topics --field key_ideas)")
    cs.add_argument("--calibration", type=int, default=15, help="the number of items in the calibration subset (default 15)")
    cs.add_argument("--added", type=int, default=0, help="the number of items to draw from those that a second round added to the cards "
                    "(default 0); they are counted in the sample and marked in the key")
    cs.add_argument("--seed", type=int, default=None, help="the seed (default: a random one, recorded in the key)")
    cs.add_argument("--book", action="append", help="a book to draw from; repeat for several (default: every book that has a card)")
    cs.add_argument("--generation", type=int, action="append", help="a card generation to draw from; repeat for several "
                                                                    "(default: the newest card of each version)")
    cs.add_argument("--field", action="append", choices=list(cardsample.FIELDS), help="a field to draw from; repeat for several "
                                                                                  "(default: every field)")
    cm = sub.add_parser("card-marks", help="count the items of the cards marked stated and inferred, by field and by form of the card; "
                                           "prints numbers only, calls no model and changes nothing")
    cm.add_argument("--book", action="append", help="a book to count; repeat for several (default: every active book that has a card)")
    cm.add_argument("--generation", type=int, action="append", help="a card generation to count; repeat for several "
                                                                    "(default: the newest card of each version)")
    ca = sub.add_parser("card-accuracy", help="count the labels of a sample by generation and field")
    ca.add_argument("items", help="the labelled items file")
    ca.add_argument("key", help="the key file of the sample")
    ca.add_argument("--by-mark", action="store_true", help="also report the labels for each mark, overall and for each field "
                    "(needs the key of a sample drawn with --marks)")
    cg = sub.add_parser("card-agreement", help="compare two labellings of the same items")
    cg.add_argument("first")
    cg.add_argument("second")
    args = parser.parse_args(argv)
    try:
        if args.command == "card-sample":
            print(json.dumps(cardsample.sample(Store.open(write=False), args.outdir, items=args.items, calibration=args.calibration,
                                               seed=args.seed, generations=args.generation, books=args.book, added=args.added, fields=args.field,
                                               marks=cardsample.parse_marks(args.marks) if args.marks is not None else None),
                             indent=1))
            return 0
        if args.command == "card-marks":
            print(json.dumps(cardmarks.counts(Store.open(write=False), generations=args.generation, books=args.book), indent=1))
            return 0
        if args.command == "card-accuracy":
            print(json.dumps(cardsample.accuracy(args.items, args.key, by_mark=args.by_mark), indent=1))
            return 0
        if args.command == "card-agreement":
            print(json.dumps(cardsample.agreement(args.first, args.second), indent=1))
            return 0
        if args.command == "trial":
            print(json.dumps(trial.run(Store.open(write=False), args.corpus, args.report, replace=args.replace), indent=1))
            return 0
        if args.command == "cards-queue":
            cfg = config.load()
            store = Store.open() if args.action != "status" else Store.open(write=False)
            if args.action == "plan":
                out = cardqueue.plan(store, cfg, book_ids=args.books, again=args.again, form=args.form)
            elif args.action == "run":
                out = cardqueue.run(store, cfg, args.run, passes=args.passes)
            else:
                out = cardqueue.status(store, args.run)
            print(json.dumps(out, indent=1))
            if args.action == "run" and out["counts"]["failed"]:
                print(f"{out['counts']['failed']} book could not be carded", file=sys.stderr)
                return 1
            return 0
        if args.command == "themes-run":
            store = Store.open() if args.action != "status" else Store.open(write=False)
            if args.action == "plan":
                out = themerun.plan(store, config.load(), book_ids=args.books, again=args.again)
            elif args.action == "run":
                out = themerun.run(store, config.load(), args.run)
            else:
                out = themerun.status(store, args.run)
            print(json.dumps(out, indent=1))
            if args.action == "run":
                if out["stopped"]:
                    print(out["stopped"], file=sys.stderr)
                    return 1
                if out["counts"]["failed"]:
                    print(f"{out['counts']['failed']} book could not be given themes", file=sys.stderr)
                    return 1
            return 0
        if args.command == "themes-reflag":
            if args.action == "plan":
                out = themereflag.plan(Store.open(write=False))
            else:
                out = themereflag.run(Store.open())
            print(json.dumps(out, indent=1))
            if args.action == "run" and out["failed"]:
                print(f"{len(out['failed'])} books could not be given the new flags", file=sys.stderr)
                return 1
            return 0
        if args.command == "card-index":
            counts = catalog.rebuild(Store.open())
            print(json.dumps(counts))
            if counts["failed"]:
                print(f"{counts['failed']} book or card could not be read and is not in the catalog", file=sys.stderr)
                return 1
            return 0
        if args.command == "card-vectors":
            counts = vectors.build(Store.open(), config.load(), again=args.again)
            print(json.dumps(counts))
            if counts["left_out"]:
                print(f"{counts['left_out']} book or card could not be read and has no vectors", file=sys.stderr)
                return 1
            return 0
        if args.command == "shelf-vectors":
            cfg = config.load()
            if args.check:
                print(shelfvectors.describe(cfg, index_root=cfg["index_root"], again=args.again))
                return 0
            print(json.dumps(shelfvectors.build(Store.open(), cfg, again=args.again)))
            return 0
        if args.command == "place-propose":
            cfg = config.load()
            if args.check:
                print(placement.describe(Store.open(write=False), cfg, book_ids=args.book, again=args.again, prompt=args.prompt))
                return 0
            print(json.dumps(placement.propose(Store.open(), cfg, book_ids=args.book, again=args.again, prompt=args.prompt)))
            return 0
        if args.command == "place-review":
            if args.digest is not None and not args.accept_picks:
                raise KbError("--digest goes with --accept-picks")
            if args.accept_picks:
                if args.list or args.again or args.book:
                    raise KbError("--accept-picks cannot be given with --list, --again or --book")
                if args.digest is not None:
                    print(json.dumps(placereview.accept_picks(Store.open(), args.digest)))
                    return 0
                print(placereview.accept_preview(Store.open(write=False))[0])
                return 0
            if args.list:
                print(json.dumps(placereview.listing(Store.open(write=False))))
                return 0
            print(json.dumps(placereview.review(Store.open(), book_ids=args.book, again=args.again)))
            return 0
        if args.command == "place-trial":
            got = placetrial.run(Store.open(write=False), config.load(), args.set, args.out, check=args.check)
            print(got if args.check else json.dumps(got))
            return 0
        if args.command == "place-apply":
            if args.digest is not None:
                print(json.dumps(placeapply.apply(Store.open(), args.digest)))
                return 0
            print(placeapply.preview(Store.open(write=False))[0])
            return 0
        if args.command == "theme-vectors":
            counts = themevectors.build(Store.open(), config.load(), again=args.again)
            print(json.dumps(counts))
            if counts["unreadable"]:
                print(f"{counts['unreadable']} book could not be read and has no vectors", file=sys.stderr)
                return 1
            return 0
        if args.command == "theme-links":
            cfg = config.load()
            if args.links_command in ("status", "repair"):
                store = Store.open(write=False)   # the age of a book is read, nothing is written
                if args.links_command == "status":
                    print(json.dumps(weave.status(cfg["index_root"], cfg, store, kind=args.kind), indent=1))
                else:
                    print(json.dumps(weave.repair(cfg["index_root"], cfg, store, force=args.go_on, kind=args.kind)))
            elif args.links_command == "show":
                print(json.dumps(weave.show(cfg["index_root"], cfg, Store.open(write=False), args.book_id, args.theme_id, version_id=args.version_id, kind=args.kind),
                                 indent=1))                # the library is asked only for the date a waiting book was added
            else:
                print(json.dumps(weave.build(cfg["index_root"], cfg, kind=args.kind)))
            return 0
        if args.command == "shelf-schema-check":
            found = shelfschema.report(args.path, custom=args.custom)
            print(json.dumps(found, indent=1))
            return 1 if found["problems"] else 0
        if args.command == "shelf-schema-build":
            print(json.dumps(shelfbuild.run(args.openalex, args.lcc, args.custom, args.out), indent=1))
            return 0
        if args.command == "theme-walk":
            cfg = config.load()
            print(json.dumps(walk.theme_walk(cfg["index_root"], cfg, Store.open(write=False), args.questions, args.from_refs, args.seen, args.drop, level=args.level, steps=args.steps, limit=args.limit,
                                          launcher=args.launcher, kind=args.kind), indent=1))
            return 0
        if args.command == "theme-search":
            cfg = config.load()
            print(json.dumps(themevectors.search(cfg["index_root"], cfg, args.query, limit=args.limit, per_book=args.per_book), indent=1))
            return 0
        if args.command == "card-search":
            if args.meaning:
                if args.within is not None or args.book is not None:
                    raise KbError("a search by meaning takes no --in and no --book")
                cfg = config.load()
                found = vectors.search(cfg["index_root"], cfg, args.query, limit=args.limit)
            else:
                found = catalog.search(config.load()["index_root"], args.query, limit=args.limit, book_id=args.book,
                                       within=args.within or "all")
            print(json.dumps(found, indent=1))
            return 0
        if args.command == "crawl-discover":
            if not args.check:
                raise KbError("a real refill of the queue is the runner's and needs the owner's word: run with --check to see what it would send")
            import datetime
            from . import crawlplan, crawltopics
            try:
                root = config.load()["index_root"]
            except (KbError, KeyError, TypeError):
                root = None   # no library set up: there is no store of agent topics to read
            agent = None
            if isinstance(root, str):
                try:
                    full = crawlplan.read_plan(args.plan)
                except KbError as e:   # discovery's own reader is the tolerant one; the agent topics need the full plan's bound
                    agent = {"topics": [], "dropped": [], "unusable": f"the full crawl plan cannot be read, so no agent topic is shown: {e}"}
                else:
                    agent = agenttopics.for_refill(root, now=datetime.datetime.now(datetime.timezone.utc), bound=crawlplan.agent_bound(full),
                                                   seed=[t[0] for t in crawltopics.read_topics(args.topics)], weight=full["agent_topics_weight"],
                                                   upgrade=False)   # the check writes nothing: a store of the old shape is read as it is
            print(json.dumps(discover.check(args.plan, args.topics, agent=agent), indent=1))
            return 0
        if args.command == "crawl-approve":
            cfg = config.load()
            plan_path = args.plan or os.path.join(config.config_dir(), "crawl-plan.txt")
            out = crawlapprove.approve(cfg["index_root"], cfg, plan_path, digest=args.digest)
            print(out[0] if args.digest is None else json.dumps(out))
            return 0
        if args.command == "crawl-run":
            return crawlrun.run_unattended(config.load(), dry_run=args.dry_run)
        if args.command == "crawl-clear":
            crawlguard.clear(config.load()["index_root"], yes=args.yes)
            print("the circuit breaker is cleared; the stop file and any site stopped for the day are as they were")
            return 0
        if args.command == "crawl-list-reset":
            removed = crawlguard.reset_list(config.load()["index_root"], args.name, yes=args.yes)
            print(f"{args.name}: removed {', '.join(removed)}; the next run downloads the list afresh" if removed else f"{args.name}: nothing was stored; the next run downloads the list")
            return 0
        if args.command == "crawl-schedule-text":
            wb_dir = args.path
            if wb_dir is None:
                import shutil
                found = shutil.which("wb")
                wb_dir = os.path.dirname(os.path.abspath(found)) if found else None
            sys.stdout.write(crawlschedule.text(config.load()["index_root"], os.path.dirname(os.path.dirname(os.path.realpath(__file__))), args.python, wb_dir))
            return 0
        if args.command == "crawl-topic":
            import datetime
            cfg = config.load()
            out = agenttopics.command(cfg["index_root"], cfg, args.action, topic=getattr(args, "topic", None), reason=getattr(args, "reason", None),
                                      project=getattr(args, "project", None), since=getattr(args, "since", None),
                                      limit=getattr(args, "limit", agenttopics.DEFAULT_BOOKS), now=datetime.datetime.now(datetime.timezone.utc))
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "crawl-walled":
            from . import crawlwalled
            cfg = config.load()
            sys.stdout.write(crawlwalled.command(cfg["index_root"], Store.open(write=False), os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))))
            return 0
        if args.command == "crawl-work":
            import datetime
            from . import agentworks
            cfg = config.load()
            kind = next((k for k in agentworks.KINDS if getattr(args, k, None) is not None), None)
            out = agentworks.command(cfg["index_root"], cfg, args.action, kind=kind, value=getattr(args, kind) if kind else None,
                                     reason=getattr(args, "reason", None), project=getattr(args, "project", None), request=getattr(args, "id", None),
                                     book=getattr(args, "book", None), now=datetime.datetime.now(datetime.timezone.utc))
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "used":
            import datetime
            from . import usednotes
            cfg = config.load()
            now = datetime.datetime.now(datetime.timezone.utc)
            if args.action == "add":
                out = usednotes.add(cfg["index_root"], book=args.book, changed=args.changed, found_by=args.found_by, project=args.project,
                                    now=now, library=Store(cfg, write=False))
            elif args.action == "report":
                out = usednotes.report(cfg["index_root"], now=now, project=args.project, since=args.since)
            else:
                out = usednotes.clear(cfg["index_root"], before=args.before)
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "request-news":
            import datetime
            from . import requestnews
            cfg = config.load()
            now = datetime.datetime.now(datetime.timezone.utc)
            if args.seen is not None:
                out = requestnews.seen(cfg["index_root"], project=args.project, cursor=args.seen, now=now)
            else:
                out = requestnews.news(cfg["index_root"], cfg, project=args.project, now=now)
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "topic-sample":
            import datetime
            from . import topicsample
            cfg = config.load()
            print(json.dumps(topicsample.sample(Store.open(write=False), cfg, datetime.datetime.now(datetime.timezone.utc), limit=args.limit), indent=1))
            return 0
        if args.command == "rejudge-rejected":
            import datetime
            from . import crawlrejudge
            cfg = config.load()
            print(json.dumps(crawlrejudge.command(Store.open(write=args.digest is not None), cfg, datetime.datetime.now(datetime.timezone.utc), args.closeness, args.digest,
                                                  is_tty=lambda: sys.stdin.isatty() and sys.stdout.isatty()), indent=1))
            return 0
        if args.command == "rewall-rejected":
            import datetime
            from . import crawlrewall
            print(json.dumps(crawlrewall.command(Store.open(write=args.digest is not None), datetime.datetime.now(datetime.timezone.utc), args.digest,
                                                 is_tty=lambda: sys.stdin.isatty() and sys.stdout.isatty()), indent=1))
            return 0
        if args.command == "withdraw-kept":
            import datetime
            from . import crawlwithdraw
            cfg = config.load()
            print(json.dumps(crawlwithdraw.command(Store.open(write=args.digest is not None), cfg, datetime.datetime.now(datetime.timezone.utc), args.below, args.book, args.digest,
                                                   is_tty=lambda: sys.stdin.isatty() and sys.stdout.isatty()), indent=1))
            return 0
        if args.command == "abstract-refetch":
            import datetime
            from . import crawlrefetch
            print(json.dumps(crawlrefetch.command(Store.open(write=args.digest is not None), datetime.datetime.now(datetime.timezone.utc), args.digest,
                                                  is_tty=lambda: sys.stdin.isatty() and sys.stdout.isatty()), indent=1))
            return 0
        if args.command == "release-held":
            from . import crawlrelease
            print(json.dumps(crawlrelease.command(Store.open(write=args.digest is not None), args.digest, is_tty=lambda: sys.stdin.isatty() and sys.stdout.isatty()), indent=1))
            return 0
        if args.command in ("crawl-status", "crawl-report"):
            import datetime
            import re
            from . import crawlplan, crawlreport, crawlstatus
            cfg = config.load()
            now = datetime.datetime.now(datetime.timezone.utc)
            if args.command == "crawl-status":
                print(json.dumps(crawlstatus.status(cfg["index_root"], cfg["bulk_root"], read_plan=crawlplan.read_plan, store=Store.open(write=False), now=now), indent=1))
                return 0
            if args.day is not None and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", args.day):
                raise KbError("--day is a date written YYYY-MM-DD")
            try:
                day = None if args.day is None else datetime.date.fromisoformat(args.day)
            except ValueError:
                raise KbError("--day is a date written YYYY-MM-DD") from None
            print(json.dumps(crawlreport.make_report(cfg["index_root"], read_plan=crawlplan.read_plan, now=now, day=day, store=Store.open(write=False)), indent=1))
            return 0
        if args.command == "trial-problems":
            print(json.dumps(problemtrial.run(Store.open(write=False), config.load(), args.corpus, args.report, replace=args.replace,
                                              check=args.check), indent=1))
            return 0
        if args.command == "problem-search":
            cfg = config.load()
            print(problem.render(problem.search(cfg["index_root"], cfg, args.sub_problems, limit=args.limit, launcher=args.launcher,
                                                names=args.names, within=args.within)))
            return 0
        if args.command == "cards":
            cfg = config.load()
            for task in models.REQUIRED_TASKS:  # model work on and a model set for each task that is needed, before any book is touched
                models.choose(cfg, task)
            cardmake.pieces_limit(cfg)  # and the number of pieces to read, if the config sets one
            reports = cardmake.run(Store.open(), cfg, args.books, again=args.again, form=args.form)
            for report in reports:
                print(json.dumps(report))
            failed = [r for r in reports if r["status"] == "failed"]
            if failed:
                print(f"{len(failed)} book could not be carded", file=sys.stderr)
            return 1 if failed else 0
        if args.command == "card-show":
            store = Store.open(write=False)
            root = store.read_book(args.book_id)
            if args.agent and root.get("state") != "active":
                raise KbError(f"the book is not active ({textutil.clean(str(root.get('state')), 20)})")
            version_id = args.version or root.get("current_version")
            if not version_id:
                raise KbError("the book has no version")
            number, shown = card.read(store, args.book_id, version_id, generation=args.generation)
            shown = card.with_book_title(store, shown, root)   # a card made with no title is shown with its book's title now, as a search shows it
            recorded = store.read_version(args.book_id, version_id).get("source") if args.agent else None
            if args.agent and isinstance(recorded, dict) and isinstance(recorded.get("address_final"), str):
                # decided from the version's record, as a citation decides, so a final address the card did not keep still hides the one asked
                shown = dict(shown, source={k: v for k, v in shown["source"].items() if k != "address_asked"})
            out = {"untrusted": True, "book_id": shown["book_id"], "version_id": shown["version_id"]}
            text = f"{search.MARKER}\n{card.render(shown)}\n{read.END_MARKER}"
            facts = {"generation": number, "shelf": shown["shelf"], "partial": card.shown_partial(shown), "scan_status": shown["scan"]["status"]}
            if args.agent:  # an agent reads from the top, often a bounded piece: the content first, and of how it was made only the counts
                out.update(text=text, **facts, support_check=card.support_check(shown))
            else:
                out.update(**facts, made=shown["made"], text=text)
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "models":
            print(json.dumps(models.status(config.load()), indent=1))
            return 0
        if args.command == "model-try":
            raw = sys.stdin.buffer.read(models.MAX_PROMPT + 1)
            if len(raw) > models.MAX_PROMPT:
                raise KbError(f"the prompt is too large: the bridge takes {models.MAX_PROMPT} bytes")
            try:
                prompt = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise KbError("the prompt is not UTF-8 text") from None
            out = models.run_job(config.load(), args.name, prompt, models.TRY_JOB)
            # the answer is the model's text: it is shown between the markers, and withheld if it holds the words of one
            shown = textutil.title(out["values"]["answer"], 2000) or "[the answer was withheld: it holds the words of an untrusted-text marker]"
            out["values"]["answer"] = f"{search.MARKER}\n{shown}\n{read.END_MARKER}"
            print(json.dumps(out, indent=1))
            return 0
        if args.command == "describe-tool":
            entries = [make() for make in DESCRIBABLE.values()] if args.tool == "all" else DESCRIBABLE[args.tool]()
            print(json.dumps(entries, indent=1))
            return 0
        if args.command == "process":
            print(json.dumps(process.process(Store.open(), book_ids=args.books), indent=1))
            return 0
        if args.command == "reconvert":
            store = Store.open()
            cfg = config.load()
            try:  # the entry the conversion would use is the first of that name that handles web pages
                std_used = approvals.find_for("kb-html-std", "html", cfg)["version"]
            except KbError:
                std_used = None
            if std_used != __version__:
                print(f"warning: kb-html-std {__version__} is not the entry `process` would use (the first one on the list is "
                      f"{std_used or 'missing'}), so it cannot make this with it; run `python3 -m kb describe-tool all`, replace the "
                      f"list in the config with its entries, and check `python3 -m kb tools` first", file=sys.stderr)
            if args.scan:
                try:
                    approvals.find(scan.TOOL_NAME, scan.TOOL_VERSION, cfg)
                except KbError:
                    print(f"warning: {scan.TOOL_NAME} {scan.TOOL_VERSION} is not on the approved list, so `process` cannot make the scan again; "
                          f"run `python3 -m kb describe-tool all`, put its entries in the config, and check `python3 -m kb tools` first",
                          file=sys.stderr)
            report = stages.redo_books(store, args.books, scan=args.scan, reason="made again at the owner's command")
            print(json.dumps(report, indent=1))
            failed = [r for r in report if "error" in r]
            if failed:
                print(f"{len(failed)} version could not be read and was left as it was", file=sys.stderr)
            return 1 if failed else 0
        if args.command == "index":
            counts = index.rebuild(Store.open())
            print(json.dumps(counts))
            if counts["failed"]:
                print(f"{counts['failed']} book or version could not be read and is not in the index", file=sys.stderr)
                return 1
            return 0
        if args.command == "read":
            out = read.read(Store.open(write=False), args.book_id, args.locator, version_id=args.version, chars=args.chars)
            print(json.dumps(out, indent=1))
            if out["status"] not in ("found", "found_by_text"):
                print(f"{out['status']}: the passage was not read", file=sys.stderr)
                return 1
            return 0
        if args.command == "read-start":
            out = read.start(Store.open(write=False), args.book_id, version_id=args.version, chars=args.chars)
            print(json.dumps(out, indent=1))
            if out["status"] not in ("found", "found_by_text"):
                print(f"{out['status']}: the text was not read", file=sys.stderr)
                return 1
            return 0
        if args.command == "search":
            notes = []
            found = search.search(config.load()["index_root"], args.query, limit=args.limit, kind=args.kind, since=args.since, shelf=args.shelf, book=args.book, notes=notes)
            formulas.annotate(found)
            print(json.dumps(found, indent=1))
            for note in notes:
                print(note, file=sys.stderr)
            if not found and not any(search.NOT_IN_LIBRARY in note for note in notes):  # on standard error, so the list a reader parses is unchanged; a kind or shelf that no book has was named above
                print(f"no results: the book has no passage with these words{' under these filters' if args.kind or args.shelf or args.since else ''}; try fewer words or other words" if args.book else
                      "no results: none of the words is in the library, leaving out words such as `what` and `the`; try fewer words or other words, or `problem-search` to search by meaning", file=sys.stderr)
            return 0
        if args.command == "compare":
            print(json.dumps(search.compare(config.load()["index_root"], args.book_id, args.other_id), indent=1))
            return 0
        if args.command == "tools":
            cfg = config.load()
            rows, healthy = [], True
            for entry in approvals.approved_tools(cfg):
                try:
                    approvals.check_pins(entry)
                    approvals.check_reads(entry, cfg)
                    status = "ok"
                except KbError as e:
                    status, healthy = str(e), False
                rows.append({"name": entry["name"], "version": entry["version"], "formats": entry["formats"],
                             "status": status})
            print(json.dumps(rows, indent=1))
            return 0 if healthy else 1
        if args.command == "capture-arxiv":
            store = Store.open()
            fetcher = fetchers.by_name("arxiv")          # the command is the name of one fetcher: it keeps its route, with the check of the hosts other fetchers hold
            out = fetcher.capture(store, identity.Identity(store.cfg["index_root"]), None, args.arxiv_id,
                                  allow_private=args.allow_private, api_base=args.api_base,
                                  pdf_base=args.pdf_base, max_bytes=args.max_bytes, timeout=args.timeout,
                                  total_timeout=args.total_timeout, hop_check=fetchers.hop_check(fetcher))
            print(json.dumps(out))
            if out["status"] == "failed":
                print(f"failed: {out['reason']}", file=sys.stderr)
                return 1
            return 0
        if args.command == "capture-file":
            store = Store.open()
            counts = {"filed": 0, "duplicate": 0, "refused": 0, "skipped": 0}
            with capture_file.locks(store.cfg["index_root"]):          # its own lock and the crawl's run lock (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment D)
                for row in capture_file.load(store, identity.Identity(store.cfg["index_root"]), args.paths, max_bytes=args.max_bytes):
                    counts[row["status"]] += 1
                    print(json.dumps({k: v for k, v in row.items() if v is not None}), flush=True)
                    if row["status"] == "refused":
                        print(f"refused: {row['file_name']}: {row['reason']}", file=sys.stderr, flush=True)
            print(", ".join(f"{name} {n}" for name, n in counts.items()))
            return 1 if counts["refused"] else 0
        if args.command == "capture":
            store = Store.open()
            index_root = store.cfg["index_root"]
            plan = capture_any.plan_of()
            out = capture_any.capture(store, identity.Identity(index_root), args.address, index_root=index_root, plan=plan,
                                      limits=capture_any.limits(page_mb=args.page_max_mb, pdf_mb=args.pdf_max_mb, text_kb=args.text_max_kb, repo_mb=args.repo_max_mb,
                                                                timeout=args.timeout, total_timeout=args.total_timeout),
                                      allow_private=args.allow_private, matcher=capture_any.load_matcher(plan, index_root))
            print(json.dumps(out))
            if out["status"] == "failed":
                print(f"failed: {out['reason']}", file=sys.stderr)
                return 1
            return 0
        if args.command == "capture-url":
            store = Store.open()
            fetcher = fetchers.by_name("web")            # the command is the name of one fetcher: it keeps its route, with the check of the hosts other fetchers hold
            out = fetcher.capture(store, identity.Identity(store.cfg["index_root"]), args.address, None,
                                  allow_private=args.allow_private, max_bytes=args.max_bytes,
                                  timeout=args.timeout, total_timeout=args.total_timeout, hop_check=fetchers.hop_check(fetcher))
            print(json.dumps(out))
            if out["status"] == "failed":
                print(f"failed: {out['reason']}", file=sys.stderr)
                return 1
            return 0
        if args.command == "setup":
            first_time = not config.exists()
            out = {"library_id": library.setup(args.bulk_root, args.index_root, allow_main_disk=args.allow_main_disk)}
            if first_time:
                print(library.NOTICE, file=sys.stderr)
        else:
            out = {"library_id": library.check_writable()["library_id"]}
    except KbError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"failed: {e.strerror or e}: {e.filename or ''}".rstrip(": "), file=sys.stderr)
        return 1
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
