"""The judgement of a crawled book (`kb/crawljudge.py`, the judgement of Increment J of the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`).

A book is judged once, on the converted text of its stored version: the text must be a real document (at least `min_chars`, and not an error page, a login page or a
menu), and its best match among the home shelves of the schema must reach the plan's `threshold`, using the title and the first 1,500 characters embedded by the
existing embedding entry against the shelf vectors. Every test runs on a temporary library, a fake embedding function passed as `embed` and fixture shelf vectors;
none makes a model call or a request, or reads the owner's config, plan or key. Run them with
`python3 -B -W error::ResourceWarning -m unittest engine.tests.test_crawljudge`."""
import datetime
import json
import math
import os
import re
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests.test_models import fake_vector
from engine.tests.test_shelfmatch import schema_data
from engine.tests.test_shelfvectors import MEASURED, ShelfCase
from engine.tests.test_store import StoreCase

from kb import agentworks as agenttopics_works
from kb import KbError, agenttopics, convert, crawlbooks, crawljudge, crawlplan, crawlqueue, crawlstate, libshelves, shelfmatch, shelfvectors, stages, topickeep

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)
DIGEST = "a" * 32
DIM = 20
SCHEMA = shelfmatch.schema_from_data(schema_data())
ALL = list(SCHEMA.home) + [slug for level in shelfmatch.COARSE for slug in SCHEMA.levels[level]]
SPARE = DIM - 1  # an axis that no shelf has, so that a vector can be made with a chosen closeness to one shelf
VECTORS = {slug: [1.0 if i == n else 0.0 for i in range(DIM)] for n, slug in enumerate(ALL)}
LOADED = {"meta": {"model": MEASURED}, "vectors": VECTORS, "schema": SCHEMA, "identity": "x"}
ENTRY = ("emb", {"dimension": DIM, "model": MEASURED, "kind": "embedding"})
SENTENCE = "The controller keeps the plant stable when the load changes. "
BASE = SENTENCE.strip()


def vector_for(slug, score):
    """A unit vector whose cosine with the vector of the shelf `slug` is `score`, and with every other shelf 0."""
    v = [0.0] * DIM
    v[ALL.index(slug)] = score
    v[SPARE] = math.sqrt(1 - score * score)
    return v


def document(slug="pid", score=0.8, chars=600, marker=True):
    """A real document of at least `chars` characters whose fake embedding is close to `slug` by `score`."""
    text = f"[[{slug} {score}]] " if marker else ""
    while len(text) < chars:
        text += SENTENCE
    return text


def exact(n):
    """A text of exactly `n` characters (with sentences in it, and no white space at either end)."""
    k = max(2, (n - 5) // (len(BASE) + 1))
    text = " ".join([BASE] * k)
    assert len(text) <= n
    return text + "x" * (n - len(text))


class FakeEmbed:
    """The embedding function that is passed as `embed`: it answers with the vector that the marker `[[slug score]]` in the text asks for, and notes each call."""

    def __init__(self, model=MEASURED, dimension=DIM, fail=None, vectors=None):
        self.model, self.dimension, self.fail, self.vectors, self.calls = model, dimension, fail, vectors, []

    def __call__(self, cfg, name, texts, launcher=None, root=None, kind="document"):
        self.calls.append({"name": name, "texts": list(texts), "kind": kind})
        if self.fail is not None:
            raise self.fail
        if self.vectors is not None:
            return {"model": self.model, "dimension": self.dimension, "vectors": self.vectors}
        out = []
        for text in texts:
            found = re.search(r"\[\[([a-z-]+) (-?[0-9.]+)\]\]", text)
            out.append(vector_for(found.group(1), float(found.group(2))))
        return {"model": self.model, "dimension": self.dimension, "vectors": out}


@contextmanager
def shelves(loaded=LOADED, entry=ENTRY):
    with mock.patch.object(shelfvectors, "entry_for", return_value=entry) as entry_for, mock.patch.object(shelfvectors, "load", return_value=loaded) as load:
        yield entry_for, load


def below(score, shelf="pid", threshold=0.4):
    return crawljudge.below_threshold(shelf, score, threshold)


def plan(**over):
    p = crawlplan.defaults()
    p.update({"threshold": 0.4, "min_chars": 400, "retries": 3})
    p.update(over)
    return p


class TextRulesTest(unittest.TestCase):
    """What a real document is. Each rule is a fixed number or word list in `crawljudge`."""

    def check(self, text, **over):
        return crawljudge.is_document(text, plan(**over))

    def test_a_document_of_enough_characters_is_one(self):
        self.assertEqual(self.check(document(chars=800)), (True, None))

    def test_a_text_under_min_chars_is_not_one_and_one_of_exactly_min_chars_is(self):
        self.assertEqual(len(exact(400)), 400)
        self.assertEqual(self.check(exact(400)), (True, None))
        self.assertEqual(self.check(exact(399)), (False, crawljudge.NOT_LONG_ENOUGH))
        self.assertEqual(self.check(exact(400), min_chars=401), (False, crawljudge.NOT_LONG_ENOUGH))
        self.assertEqual(self.check(exact(400), min_chars=400), (True, None))

    def test_the_length_is_counted_after_white_space_is_made_one_space_and_the_ends_are_cut(self):
        padded = "   \n\n\t " + exact(399) + " \n\n   \n\n  "
        self.assertEqual(self.check(padded), (False, crawljudge.NOT_LONG_ENOUGH))
        self.assertEqual(self.check("   \n\n\t " + exact(400) + " \n\n   \n\n  "), (True, None))
        spaced = "x" + " " * 1000 + "y. z."
        self.assertEqual(self.check(spaced, min_chars=7), (True, None))        # "x y. z." is seven characters
        self.assertEqual(self.check(spaced, min_chars=8), (False, crawljudge.NOT_LONG_ENOUGH))

    def test_an_error_page_is_not_a_document(self):
        for phrase in ("404 Not Found", "Page not found", "403 Forbidden", "Access denied", "500 Internal Server Error", "Service Unavailable", "Bad gateway",
                       "Too many requests", "Something went wrong", "This page does not exist", "Please verify you are human"):
            text = f"{phrase}. The page you asked for could not be shown. " + "Go back to the home page and try again later. " * 12
            with self.subTest(phrase=phrase):
                self.assertGreaterEqual(len(text), 400)
                self.assertEqual(self.check(text), (False, crawljudge.ERROR_PAGE))

    def test_an_error_phrase_only_counts_at_the_start_of_a_short_text(self):
        long_text = "404 Not Found. " + document(chars=2200, marker=False)
        self.assertEqual(self.check(long_text), (True, None))
        late = ("x" * 340) + " Page not found. " + SENTENCE * 5
        self.assertEqual(self.check(late), (True, None))
        early = ("x" * 280) + " Page not found. " + SENTENCE * 8
        self.assertEqual(self.check(early), (False, crawljudge.ERROR_PAGE))
        head = "Page not found. "
        over = head + exact(2001 - len(head))
        self.assertEqual(len(over), 2001)
        self.assertEqual(self.check(over), (True, None))
        just = head + exact(2000 - len(head))
        self.assertEqual(len(just), 2000)
        self.assertEqual(self.check(just), (False, crawljudge.ERROR_PAGE))

    def test_an_ordinary_short_text_that_says_something_was_not_found_is_a_document(self):
        text = "The effect was not found in the second cohort. " + SENTENCE * 10
        self.assertEqual(self.check(text), (True, None))

    def test_a_login_page_is_not_a_document(self):
        text = "Sign in to continue. Username: Password: Forgot your password? Create an account. Remember me. " * 6
        self.assertGreaterEqual(len(text), 400)
        self.assertEqual(self.check(text), (False, crawljudge.LOGIN_PAGE))

    def test_two_login_words_are_not_enough_and_a_long_text_with_many_is_still_a_document(self):
        two = "Sign in with your password. " + SENTENCE * 20
        self.assertEqual(self.check(two), (True, None))
        many = "Sign in. Username. Password. " + SENTENCE * 100
        self.assertGreater(len(many), 3000)
        self.assertEqual(self.check(many), (True, None))
        three = "Sign in. Username. Password. " + SENTENCE * 20
        self.assertEqual(self.check(three), (False, crawljudge.LOGIN_PAGE))

    def test_the_same_login_word_said_three_times_is_one_word(self):
        text = "Password. Password. Password. " + SENTENCE * 20
        self.assertEqual(self.check(text), (True, None))

    def test_a_menu_is_not_a_document(self):
        text = "\n\n".join(["Home", "About us", "Products", "Pricing", "Blog", "Careers", "Contact", "Support", "Sitemap", "Terms of use", "Privacy"] * 5)
        self.assertGreaterEqual(len(" ".join(text.split())), 400)
        self.assertEqual(self.check(text), (False, crawljudge.MENU_PAGE))

    def test_a_list_of_links_with_no_sentence_is_not_a_document(self):
        text = " | ".join(f"Section {n}" for n in range(80))
        self.assertGreaterEqual(len(text), 400)
        self.assertEqual(self.check(text), (False, crawljudge.MENU_PAGE))

    def test_one_sentence_is_not_enough_and_two_are(self):
        words = " ".join(["word"] * 100)
        self.assertEqual(self.check(words + ".", min_chars=10), (False, crawljudge.MENU_PAGE))
        self.assertEqual(self.check(words + ". " + words + ".", min_chars=10), (True, None))
        for mark in ("!", "?", "。", "！", "？"):
            with self.subTest(mark=mark):
                self.assertEqual(self.check(words + mark + " " + words + mark, min_chars=10), (True, None))

    def test_a_text_with_no_sentence_that_is_long_is_left_to_the_judgement_of_the_shelves(self):
        text = " ".join(["word"] * 610)
        self.assertGreater(len(text), 3000)
        self.assertEqual(self.check(text), (True, None))

    def test_a_page_of_short_blocks_with_a_long_paragraph_in_it_is_a_document(self):
        blocks = ["Home.", "About.", "Contact.", "Blog.", "Docs.", "News.", "Jobs.", "Help."] * 2 + [SENTENCE * 6]
        self.assertEqual(self.check("\n\n".join(blocks)), (True, None))

    def test_eight_short_blocks_are_a_menu_and_seven_are_not(self):
        eight = "\n\n".join(f"Item {n} is here." for n in range(8))
        self.assertEqual(self.check(eight, min_chars=10), (False, crawljudge.MENU_PAGE))
        seven = "\n\n".join(f"Item {n} is here." for n in range(7))
        self.assertEqual(self.check(seven, min_chars=10), (True, None))

    def test_the_share_of_short_blocks_is_eighty_percent_and_a_short_block_is_forty_characters(self):
        short = ["Home."] * 8
        mid = ["A line of ordinary prose that is rather longer than forty characters."] * 3
        self.assertEqual(self.check("\n\n".join(short + mid[:2]), min_chars=10), (False, crawljudge.MENU_PAGE))   # 8 of 10
        self.assertEqual(self.check("\n\n".join(short[:7] + mid), min_chars=10), (True, None))                      # 7 of 10
        forty = "x" * 39 + "."
        forty_one = "x" * 40 + "."
        self.assertEqual(len(forty), 40)
        self.assertEqual(self.check("\n\n".join([forty] * 8), min_chars=10), (False, crawljudge.MENU_PAGE))
        self.assertEqual(self.check("\n\n".join([forty_one] * 8), min_chars=10), (True, None))

    def test_a_block_over_two_hundred_characters_is_not_a_menu(self):
        long_block = "y" * 199 + "."
        self.assertEqual(self.check("\n\n".join(["Home."] * 9 + [long_block]), min_chars=10), (False, crawljudge.MENU_PAGE))
        self.assertEqual(self.check("\n\n".join(["Home."] * 9 + ["y" * 200 + "."]), min_chars=10), (True, None))

    ANUBIS = ("Making sure you're not a bot!\n\nLoading...\n\nThis is a measure against bots and malicious requests similar to a CAPTCHA. However, instead of having to do work "
              "yourself, your browser is given a calculation task that it has to solve to ensure that it is a valid client. This concept is called Proof of Work. The task is "
              "calculated in a few seconds and you are granted access to the website.\n\nPlease note that the site requires modern JavaScript features.")

    def test_a_bot_check_is_not_a_document_and_has_its_own_fixed_reason(self):
        self.assertEqual(crawljudge.BOT_CHECK, "the page is a bot check")          # one fixed sentence: no text of the page is in it
        self.assertGreaterEqual(len(self.ANUBIS), 400)
        self.assertEqual(self.check(self.ANUBIS), (False, crawljudge.BOT_CHECK))
        cloudflare = "Checking your browser before accessing the website. This process is automatic. Your browser will redirect shortly. " * 3
        self.assertEqual(self.check(cloudflare), (False, crawljudge.BOT_CHECK))
        captcha = "Please complete the CAPTCHA below to continue to the repository. " + "This helps us keep the service open for people. " * 12
        self.assertEqual(self.check(captcha), (False, crawljudge.BOT_CHECK))

    def test_every_phrase_of_the_list_alone_is_a_bot_check(self):
        for phrase in crawljudge.BOT_CHECK_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.check(f"{phrase.capitalize()}. " + "The page is shown while the visit is looked at. " * 12), (False, crawljudge.BOT_CHECK))
                self.assertEqual(self.check(phrase.upper()), (False, crawljudge.BOT_CHECK))

    def test_the_bound_is_2000_characters_after_white_space_is_made_one_space(self):
        def of_length(n, phrase="captcha"):
            text = (phrase + ". " + "Lorem ipsum dolor sit amet. " * 200)[:n - 1] + "x"
            self.assertEqual(len(" ".join(text.split())), n)
            return text
        self.assertEqual(crawljudge.BOT_CHECK_MAX_CHARS, 2000)
        self.assertEqual(self.check(of_length(2000)), (False, crawljudge.BOT_CHECK))
        self.assertEqual(self.check(of_length(2001)), (True, None))
        self.assertEqual(self.check("captcha " + "\n\n" * 500 + of_length(1980, phrase="more")), (False, crawljudge.BOT_CHECK))       # the white space is not counted

    def test_a_bot_check_shorter_than_min_chars_is_still_a_bot_check_and_not_too_short(self):
        short = "Checking your browser before accessing the site. Please wait."
        self.assertLess(len(short), 400)
        self.assertEqual(self.check(short), (False, crawljudge.BOT_CHECK))
        self.assertEqual(self.check(self.ANUBIS, min_chars=5000), (False, crawljudge.BOT_CHECK))
        self.assertEqual(self.check("\n\n   Making sure you're not a bot!  \n\n"), (False, crawljudge.BOT_CHECK))      # white space is made one space first
        self.assertEqual(self.check(""), (False, crawljudge.NOT_LONG_ENOUGH))
        self.assertEqual(self.check("   \n  "), (False, crawljudge.NOT_LONG_ENOUGH))

    def test_a_bot_check_comes_before_the_error_login_and_menu_rules(self):
        both = "Access denied. Making sure you're not a bot. Proof of Work. " + "Please wait a moment. " * 30
        self.assertEqual(self.check(both), (False, crawljudge.BOT_CHECK))
        login = "Sign in. Username. Password. Checking your browser before accessing the site."
        self.assertEqual(self.check(login), (False, crawljudge.BOT_CHECK))

    def test_a_page_that_only_says_access_denied_stays_an_error_page(self):
        text = "Access denied. You do not have permission to view this page. " + "Go back to the home page and try again later. " * 12
        self.assertEqual(self.check(text), (False, crawljudge.ERROR_PAGE))

    def test_a_long_text_that_talks_about_captchas_is_not_a_bot_check(self):
        text = "A CAPTCHA is a test that tells computers from people, and a proof of work is another. " + document(chars=crawljudge.BOT_CHECK_MAX_CHARS + 500, marker=False)
        self.assertGreater(len(text), crawljudge.BOT_CHECK_MAX_CHARS)
        self.assertEqual(self.check(text), (True, None))
        wall_then_text = "Making sure you're not a bot! " + document(chars=crawljudge.BOT_CHECK_MAX_CHARS + 100, marker=False)
        self.assertEqual(self.check(wall_then_text), (True, None))          # a text over the bound is never a bot check, whatever it says first

    def test_a_short_real_page_with_no_wall_wording_is_not_a_bot_check(self):
        abstract = "Combat prediction in StarCraft. We study attrition models and test them on replays. " * 6
        self.assertEqual(self.check(abstract), (True, None))

    def test_the_rules_are_applied_in_the_order_short_error_login_menu(self):
        self.assertEqual(self.check("404 Not Found"), (False, crawljudge.NOT_LONG_ENOUGH))
        both = "404 Not Found. Sign in. Username. Password. " + "Back to the start. " * 30
        self.assertEqual(self.check(both), (False, crawljudge.ERROR_PAGE))
        login_menu = "Sign in. Username. Password. " + "\n\n".join(f"Item {n} is here." for n in range(12))
        self.assertEqual(self.check(login_menu, min_chars=10), (False, crawljudge.LOGIN_PAGE))

    def test_upper_case_is_the_same_and_a_text_that_is_not_text_is_refused(self):
        self.assertEqual(self.check("PAGE NOT FOUND. " + "Go back to the start page. " * 20), (False, crawljudge.ERROR_PAGE))
        for bad in (None, 5, b"abc", ["a"]):
            with self.subTest(bad=bad), self.assertRaises(KbError):
                self.check(bad)

    def test_min_chars_must_be_a_whole_number_of_at_least_one(self):
        for bad in (None, 0, -1, 1.5, True, "400"):
            with self.subTest(min_chars=bad), self.assertRaises(KbError):
                crawljudge.is_document(document(), plan(min_chars=bad))


    def test_the_boundary_of_a_login_page_is_3000_characters_and_that_of_a_menu_of_prose_is_3000(self):
        login = "Sign in. Username. Password. "
        at = login + exact(3000 - len(login))
        self.assertEqual(len(at), 3000)
        self.assertEqual(self.check(at), (False, crawljudge.LOGIN_PAGE))
        over = login + exact(3001 - len(login))
        self.assertEqual(len(over), 3001)
        self.assertEqual(self.check(over), (True, None))
        words = " ".join(["word"] * 600)[:2999]
        self.assertEqual(self.check(words + "x"), (False, crawljudge.MENU_PAGE))
        self.assertEqual(len(words + "x"), 3000)
        self.assertEqual(self.check(words + "xx"), (True, None))

    def test_every_error_phrase_of_the_list_is_one(self):
        phrases = ("page not found", "404 not found", "error 404", "404 error", "403 forbidden", "error 403", "access denied", "internal server error", "500 error", "service unavailable",
                   "bad gateway", "gateway timeout", "too many requests", "something went wrong", "this page does not exist", "this page doesn't exist", "this page is not available",
                   "page you requested", "verify you are human", "enable javascript", "enable cookies", "unusual traffic", "request blocked", "are you a robot")
        self.assertEqual(set(phrases), set(crawljudge.ERROR_PHRASES))
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.check(phrase + ". " + "Please go back to the start page and try again later. " * 10), (False, crawljudge.ERROR_PAGE))

    def test_every_login_word_of_the_list_is_one(self):
        words = ("sign in", "log in", "login", "password", "username", "forgot", "create an account", "remember me", "two-factor", "email address")
        self.assertEqual(set(words), set(crawljudge.LOGIN_MARKERS))
        for word in words:
            others = [w for w in words if w != word and word not in w and w not in word][:2]
            text = " ".join(w.capitalize() + "." for w in [word] + others) + " " + SENTENCE * 20
            with self.subTest(word=word):
                self.assertEqual(self.check(text), (False, crawljudge.LOGIN_PAGE))
                without = " ".join(w.capitalize() + "." for w in others) + " " + SENTENCE * 20
                self.assertEqual(self.check(without), (True, None))

    def test_lines_that_are_apart_by_one_line_feed_are_one_block(self):
        verse = "\n".join(f"Short line {n}." for n in range(12))
        self.assertEqual(self.check(verse, min_chars=10), (True, None))

    def test_blank_lines_in_a_row_are_not_blocks(self):
        text = "\n\n\n\n".join(f"Item {n} is here." for n in range(7))
        self.assertEqual(self.check(text, min_chars=10), (True, None))
        spaced = "\n\n \n\n".join(f"Item {n} is here." for n in range(7))
        self.assertEqual(self.check(spaced, min_chars=10), (True, None))

    def test_the_white_space_in_a_block_is_one_space_when_its_length_is_counted(self):
        padded = "\n\n".join(["Home." + " " * 60] * 8)
        self.assertEqual(self.check(padded, min_chars=10), (False, crawljudge.MENU_PAGE))

    def test_a_plan_that_is_not_a_dictionary_refuses(self):
        with self.assertRaises(KbError):
            crawljudge.is_document(document(), "not a plan")
        with self.assertRaises(KbError):
            crawljudge.is_document(document(), None)

    def test_the_title_that_is_not_text_is_not_sent(self):
        self.assertEqual(crawljudge.embedded_text(5, "Body."), "Body.")
        self.assertEqual(crawljudge.embedded_text(None, "Body."), "Body.")
        self.assertEqual(crawljudge.embedded_text("   ", "Body."), "Body.")
        self.assertEqual(crawljudge.embedded_text("Title", "Body."), "Title\n\nBody.")


class JudgeTest(unittest.TestCase):
    """`judge(store, cfg, plan, book_id, version_id, embed)`: the verdict on a text, with no record kept."""

    def judge(self, text, title="A page", embed=None, p=None, loaded=LOADED, entry=ENTRY):
        embed = embed or FakeEmbed()
        store = mock.Mock()
        store.cfg = {"index_root": "/index"}
        with shelves(loaded, entry) as mocks, mock.patch.object(crawljudge, "converted_text", return_value=(title, text)):
            self.mocks = mocks
            return crawljudge.judge(store, {"models_on": True}, p or plan(), "book", "v1", embed=embed), embed

    def test_a_best_match_at_the_threshold_is_kept_with_its_shelf_and_score(self):
        (ok, score, shelf, reason), embed = self.judge(document("pid", 0.4))
        self.assertEqual((ok, shelf, reason), (True, "pid", None))
        self.assertAlmostEqual(score, 0.4, places=9)
        self.assertEqual(len(embed.calls), 1)

    def test_a_best_match_over_the_threshold_is_kept_and_one_under_it_is_not(self):
        (ok, score, shelf, reason), _ = self.judge(document("robot-control", 0.9))
        self.assertEqual((ok, shelf, reason), (True, "robot-control", None))
        self.assertAlmostEqual(score, 0.9, places=9)
        (ok, score, shelf, reason), _ = self.judge(document("gene-editing", 0.39))
        self.assertEqual((ok, shelf), (False, "gene-editing"))
        self.assertAlmostEqual(score, 0.39, places=9)
        self.assertEqual(reason, crawljudge.below_threshold("gene-editing", score, 0.4))
        for part in ("gene-editing", "0.390", "0.4"):
            self.assertIn(part, reason)

    def test_the_threshold_is_read_from_the_plan_and_may_be_negative(self):
        self.assertTrue(self.judge(document("pid", 0.39), p=plan(threshold=0.3))[0][0])
        v = [0.0] * DIM                      # every home shelf is the same distance away, under zero
        for slug in SCHEMA.home:
            v[ALL.index(slug)] = -0.3
        v[SPARE] = 0.5
        want = -0.3 / math.sqrt(9 * 0.09 + 0.25)
        (ok, score, shelf, _), _ = self.judge(document(marker=False), embed=FakeEmbed(vectors=[v]), p=plan(threshold=-0.5))
        self.assertEqual((ok, shelf), (True, SCHEMA.home[0]))
        self.assertAlmostEqual(score, want, places=9)
        self.assertFalse(self.judge(document(marker=False), embed=FakeEmbed(vectors=[v]), p=plan(threshold=-0.2))[0][0])

    def test_only_a_home_shelf_can_be_the_best_match_whatever_a_coarser_shelf_is_nearer(self):
        v = [0.0] * DIM
        v[ALL.index("engineering")] = 1.0     # a field shelf: nearer than any home shelf, which are all 0 here but pid
        v[ALL.index("pid")] = 0.1
        (ok, score, shelf, _), _ = self.judge(document(marker=False), embed=FakeEmbed(vectors=[v]))
        self.assertEqual(shelf, "pid")
        self.assertIn(shelf, SCHEMA.home)
        self.assertAlmostEqual(score, 0.1 / math.sqrt(1.01), places=9)
        self.assertFalse(ok)

    def test_a_custom_shelf_is_a_home_shelf(self):
        (ok, _, shelf, _), _ = self.judge(document("handicrafts", 0.7))
        self.assertEqual((ok, shelf), (True, "handicrafts"))

    def test_a_tie_goes_to_the_shelf_that_comes_first_in_the_schema(self):
        v = [0.0] * DIM
        v[ALL.index("process-control")] = 1.0
        v[ALL.index("robot-control")] = 1.0
        (_, _, shelf, _), _ = self.judge(document(marker=False), embed=FakeEmbed(vectors=[v]))
        self.assertEqual(shelf, "process-control")

    def test_what_is_embedded_is_the_title_and_the_first_1500_characters_as_a_document_in_one_call(self):
        body = "[[pid 0.8]] " + "".join(f"{n % 10}" for n in range(3000)) + " End. Last. Done."
        (_, _, _, _), embed = self.judge(body, title="The   Title")
        (call,) = embed.calls
        self.assertEqual((call["name"], call["kind"], len(call["texts"])), ("emb", "document", 1))
        self.assertEqual(call["texts"][0], "The Title" + "\n\n" + body[:1500])

    def test_a_text_under_1500_characters_is_sent_whole_with_its_white_space_made_plain(self):
        body = "[[pid 0.8]] " + SENTENCE * 8 + "\n\n" + SENTENCE * 8
        self.assertLess(len(body), 1500)
        _, embed = self.judge(body, title="T")
        self.assertEqual(embed.calls[0]["texts"][0], "T" + "\n\n" + " ".join(body.split()))

    def test_the_text_is_cut_at_exactly_1500_characters_after_it_is_made_plain(self):
        body = "[[pid 0.8]] " + "x" * 3000 + ". Done. Done."
        _, embed = self.judge(body, title="T")
        self.assertEqual(embed.calls[0]["texts"][0].count("x"), 1500 - len("[[pid 0.8]] "))

    def test_the_title_is_cut_to_300_characters_and_may_be_empty(self):
        _, embed = self.judge(document("pid", 0.8), title="t" * 500)
        self.assertEqual(embed.calls[0]["texts"][0].split("\n\n")[0], "t" * 300)
        _, embed = self.judge(document("pid", 0.8), title="")
        self.assertTrue(embed.calls[0]["texts"][0].startswith("[[pid"))
        _, embed = self.judge(document("pid", 0.8), title=None)
        self.assertTrue(embed.calls[0]["texts"][0].startswith("[[pid"))

    def test_control_and_invisible_characters_are_not_sent(self):
        body = "[[pid 0.8]] a\x00b\x1b[31mc" + chr(0x202e) + chr(0x200b) + "d " + SENTENCE * 20
        _, embed = self.judge(body, title="Ti\x07tle" + chr(0x202e))
        sent = embed.calls[0]["texts"][0]
        self.assertFalse([c for c in sent if not c.isprintable() and c != "\n"])
        self.assertNotIn(chr(0x202e), sent)
        self.assertNotIn(chr(0x200b), sent)
        self.assertTrue(sent.startswith("Title"))

    def test_a_text_that_is_not_a_document_is_rejected_with_no_score_no_model_call_and_no_shelf_vectors_read(self):
        for text, reason in (("short", crawljudge.NOT_LONG_ENOUGH), ("Page not found. " + "Go back to the start page. " * 20, crawljudge.ERROR_PAGE)):
            with self.subTest(reason=reason):
                (ok, score, shelf, got), embed = self.judge(text)
                self.assertEqual((ok, score, shelf, got, embed.calls), (False, None, None, reason, []))
                self.mocks[1].assert_not_called()
                self.mocks[0].assert_not_called()

    def test_a_bot_check_is_rejected_with_its_fixed_reason_no_score_no_model_call_and_no_shelf_vectors_read(self):
        wall = "Making sure you're not a bot! This is a measure against bots. Proof of Work. " * 3
        (ok, score, shelf, got), embed = self.judge(wall)
        self.assertEqual((ok, score, shelf, got, embed.calls), (False, None, None, crawljudge.BOT_CHECK, []))
        self.mocks[1].assert_not_called()
        self.mocks[0].assert_not_called()

    def test_an_empty_or_odd_threshold_refuses_before_anything_else(self):
        for bad in (None, True, False, "0.4", float("nan"), float("inf"), 1.01, -1.01, [0.4]):
            with self.subTest(threshold=bad):
                embed = FakeEmbed()
                store = mock.Mock()
                with shelves() as (entry_for, load), mock.patch.object(crawljudge, "converted_text") as text, self.assertRaises(KbError):
                    crawljudge.judge(store, {}, plan(threshold=bad), "b", "v", embed=embed)
                self.assertEqual((embed.calls, entry_for.call_count, load.call_count, text.call_count, store.method_calls), ([], 0, 0, 0, []))

    def test_the_threshold_may_be_minus_one_zero_or_one(self):
        for good in (-1, 0, 1, -1.0, 0.0, 1.0):
            with self.subTest(threshold=good):
                self.judge(document("pid", 0.5), p=plan(threshold=good))

    def test_a_missing_key_of_the_plan_or_a_plan_that_is_not_a_dictionary_refuses(self):
        for key in ("threshold", "min_chars"):
            p = plan()
            del p[key]
            with self.subTest(missing=key), self.assertRaises(KbError):
                self.judge(document(), p=p)
        with self.assertRaises(KbError):
            self.judge(document(), p="not a plan")

    def test_a_refusal_of_the_entry_or_the_vectors_comes_before_any_model_call_and_is_not_a_failed_try(self):
        for target in ("entry_for", "load"):
            embed = FakeEmbed()
            store = mock.Mock()
            store.cfg = {"index_root": "/index"}
            with shelves(), mock.patch.object(shelfvectors, target, side_effect=KbError("no shelf vectors")), \
                    mock.patch.object(crawljudge, "converted_text", return_value=("T", document())), self.assertRaises(KbError) as raised:
                crawljudge.judge(store, {}, plan(), "b", "v", embed=embed)
            with self.subTest(target=target):
                self.assertNotIsInstance(raised.exception, crawljudge.ModelFailed)
                self.assertEqual(embed.calls, [])

    def test_the_shelf_vectors_are_loaded_from_the_index_root_of_the_store_with_the_config(self):
        store = mock.Mock()
        store.cfg = {"index_root": "/the/index"}
        cfg = {"models_on": True, "marker": 1}
        with shelves() as (entry_for, load), mock.patch.object(crawljudge, "converted_text", return_value=("T", document())):
            crawljudge.judge(store, cfg, plan(), "b", "v", embed=FakeEmbed())
        load.assert_called_once_with("/the/index", cfg)
        entry_for.assert_called_once_with(cfg)

    def test_a_model_that_fails_is_a_failed_try_and_not_a_verdict_and_what_it_says_is_not_kept(self):
        for fail in (KbError("the bridge is down: Authorization: Bearer SECRETKEY1234567890"), OSError(5, "I/O error")):
            with self.subTest(fail=type(fail).__name__), self.assertRaises(crawljudge.ModelFailed) as raised:
                self.judge(document(), embed=FakeEmbed(fail=fail))
            self.assertIsInstance(raised.exception, KbError)
            self.assertEqual(raised.exception.why, crawljudge.MODEL_FAILED)
            self.assertNotIn("SECRETKEY", str(raised.exception) + raised.exception.why)

    def test_an_answer_of_the_wrong_shape_is_a_failed_try(self):
        good = vector_for("pid", 0.8)
        cases = (("no vectors", {"model": MEASURED, "dimension": DIM, "vectors": []}), ("two vectors", {"model": MEASURED, "dimension": DIM, "vectors": [good, good]}),
                 ("a short vector", {"model": MEASURED, "dimension": DIM, "vectors": [good[:-1]]}), ("a vector that is not a list", {"model": MEASURED, "dimension": DIM, "vectors": ["x"]}),
                 ("a vector of zeros", {"model": MEASURED, "dimension": DIM, "vectors": [[0.0] * DIM]}), ("not a dict", [good]), ("no vectors key", {"model": MEASURED}),
                 ("a nan", {"model": MEASURED, "dimension": DIM, "vectors": [[float("nan")] + good[1:]]}), ("vectors not a list", {"model": MEASURED, "vectors": "abc"}))
        for name, got in cases:
            with self.subTest(name=name), self.assertRaises(crawljudge.ModelFailed) as raised:
                self.judge(document(), embed=lambda *a, **k: got)
            self.assertEqual(raised.exception.why, crawljudge.MODEL_ANSWER_BAD)

    def test_a_model_the_bridge_names_other_than_the_measured_one_is_a_refusal_and_not_a_failed_try(self):
        with self.assertRaises(KbError) as raised:
            self.judge(document(), embed=FakeEmbed(model="another-model:7b"))
        self.assertNotIsInstance(raised.exception, crawljudge.ModelFailed)
        other = dict(LOADED, meta={"model": "another-model:7b"})
        with self.assertRaises(KbError) as raised:
            self.judge(document(), loaded=other)
        self.assertNotIsInstance(raised.exception, crawljudge.ModelFailed)

    def test_vectors_that_cannot_make_a_space_are_a_refusal_before_the_model_is_asked(self):
        broken = dict(LOADED, vectors={slug: v for slug, v in VECTORS.items() if slug != "pid"})
        embed = FakeEmbed()
        with self.assertRaises(KbError) as raised:
            self.judge(document(), embed=embed, loaded=broken)
        self.assertNotIsInstance(raised.exception, crawljudge.ModelFailed)
        self.assertEqual(embed.calls, [])

    def test_a_model_that_the_bridge_and_the_vectors_both_name_but_that_is_not_the_measured_one_is_refused(self):
        other = dict(LOADED, meta={"model": "another-model:7b"})
        with self.assertRaises(KbError) as raised:
            self.judge(document(), embed=FakeEmbed(model="another-model:7b"), loaded=other)
        self.assertNotIsInstance(raised.exception, crawljudge.ModelFailed)

    def test_a_vector_of_another_width_than_the_entry_says_is_a_failed_try(self):
        entry = ("emb", {"dimension": DIM - 1, "model": MEASURED, "kind": "embedding"})
        with self.assertRaises(crawljudge.ModelFailed):
            self.judge(document(), entry=entry)

    def test_a_score_equal_to_the_threshold_is_kept_and_one_a_hair_under_is_not(self):
        (_, score, _, _), _ = self.judge(document("pid", 0.5))
        self.assertTrue(self.judge(document("pid", 0.5), p=plan(threshold=score))[0][0])
        self.assertFalse(self.judge(document("pid", 0.5), p=plan(threshold=math.nextafter(score, 2)))[0][0])

    def test_the_score_is_a_plain_float_in_the_range_of_a_score(self):
        (_, score, _, _), _ = self.judge(document("pid", 1.0 - 1e-12))
        self.assertIs(type(score), float)
        self.assertTrue(-1.0 <= score <= 1.0)

    def test_an_embed_that_is_not_given_is_the_engines_own(self):
        store = mock.Mock()
        store.cfg = {"index_root": "/i"}
        with shelves(), mock.patch.object(crawljudge, "converted_text", return_value=("T", document())), \
                mock.patch.object(crawljudge.models, "embed", side_effect=FakeEmbed()) as engine:
            crawljudge.judge(store, {"c": 1}, plan(), "b", "v")
        engine.assert_called_once()
        self.assertEqual(engine.call_args.args[:2], ({"c": 1}, "emb"))
        self.assertEqual(engine.call_args.kwargs, {"kind": "document"})

    def test_the_text_that_is_judged_is_asked_of_the_reader_of_the_converted_text_for_this_book_and_version(self):
        store = mock.Mock()
        store.cfg = {"index_root": "/i"}
        with shelves(), mock.patch.object(crawljudge, "converted_text", return_value=("T", document())) as reader:
            crawljudge.judge(store, {}, plan(), "the-book", "the-version", embed=FakeEmbed())
        reader.assert_called_once_with(store, "the-book", "the-version")


class ConvertedTextTest(StoreCase):
    """The text that is judged is the converted text of the stored version, and only that."""

    def version(self, title="The Title"):
        book = self.store.create_book(title=title, kind="preprint", auto_filed=True)
        version = self.store.add_version(book, label="v1")
        stages.mark(self.store, book, version, "fetched", "done")
        stages.mark(self.store, book, version, "scanned", "skipped", reason="no tool")
        return book, version

    def conversion(self, *texts):
        return convert.build([{"kind": "paragraph", "level": 0, "text": t} for t in texts])

    def test_the_converted_text_of_the_version_in_use_and_the_title_of_the_book_are_given(self):
        book, version = self.version()
        stages.mark(self.store, book, version, "converted", "done")
        with mock.patch.object(convert, "load_in_use", return_value=({"tool": "t"}, self.conversion("First block.", "Second block."), {})) as loaded:
            title, text = crawljudge.converted_text(self.store, book, version)
        self.assertEqual((title, text), ("The Title", "First block.\n\nSecond block."))
        loaded.assert_called_once_with(self.store, book, version)

    def test_a_version_that_is_not_converted_is_refused_and_nothing_is_read_of_it(self):
        book, version = self.version()
        with mock.patch.object(convert, "load_in_use") as loaded, self.assertRaises(KbError):
            crawljudge.converted_text(self.store, book, version)
        loaded.assert_not_called()
        stages.mark(self.store, book, version, "converted", "failed", reason="it broke")
        with mock.patch.object(convert, "load_in_use") as loaded, self.assertRaises(KbError):
            crawljudge.converted_text(self.store, book, version)
        loaded.assert_not_called()

    def test_a_converted_version_with_no_conversion_in_use_is_refused(self):
        book, version = self.version()
        stages.mark(self.store, book, version, "converted", "done")
        with mock.patch.object(convert, "load_in_use", return_value=None), self.assertRaises(KbError):
            crawljudge.converted_text(self.store, book, version)

    def test_a_book_with_no_title_gives_an_empty_one(self):
        book, version = self.version(title="")
        stages.mark(self.store, book, version, "converted", "done")
        with mock.patch.object(convert, "load_in_use", return_value=({}, self.conversion("Text."), {})):
            self.assertEqual(crawljudge.converted_text(self.store, book, version)[0], "")

    def test_the_card_and_the_original_of_the_book_are_not_opened(self):
        book, version = self.version()
        stages.mark(self.store, book, version, "converted", "done")
        opened = []
        real = os.open

        def spy(path, *a, **k):
            opened.append(str(path))
            return real(path, *a, **k)

        with mock.patch.object(convert, "load_in_use", return_value=({}, self.conversion("Text."), {})), mock.patch.object(os, "open", spy):
            crawljudge.converted_text(self.store, book, version)
        self.assertFalse([p for p in opened if "card" in os.path.basename(p) or "/original" in p])


class RecordCase(StoreCase):
    """A temporary library with a queue, and crawl books that the crawl has filed; the text of a book is given to the judgement by a fake reader."""
    fake_text = True

    def setUp(self):
        super().setUp()
        self.addCleanup(os.umask, os.umask(0o077))
        self.conn = crawlqueue.connect(self.index)
        self.addCleanup(self.conn.close)
        self.texts = {}
        if self.fake_text:
            patcher = mock.patch.object(crawljudge, "converted_text", side_effect=lambda store, book, version: self.texts[book])
            patcher.start()
            self.addCleanup(patcher.stop)
        shelf = shelves()
        self.entry_for, self.load = shelf.__enter__()
        self.addCleanup(shelf.__exit__, None, None, None)
        self.cfg = {"models_on": True}

    def crawl_book(self, text=None, title="A page", status="kept", candidate=None, topic=None):
        stamp = "2026-11-16T05:00:00Z"
        number = len(self.texts)
        cursor = self.conn.execute("INSERT INTO candidates (identity_key, address, source, status, domain, reason, added, updated) VALUES (?,?,?,?,?,?,?,?)",
                                   (f"k{number}", f"https://example.org/{number}", crawlqueue.SOURCES[0], status, "example.org", None, stamp, stamp))
        row = cursor.lastrowid
        book = self.store.create_book(title=title, kind="preprint", auto_filed=True)
        version = self.store.add_version(book, label="v1")
        crawlbooks.record_found(self.store, book, candidate=row if candidate is None else candidate, source=crawlqueue.SOURCES[0], found_from=None, topic=topic, run="r1", plan_digest=DIGEST)
        self.texts[book] = (title, document() if text is None else text)
        return book, version, row

    def judge_book(self, book, version, embed=None, p=None, run="r1", now=NOW):
        embed = embed or FakeEmbed()
        return crawljudge.judge_book(self.store, self.conn, self.cfg, p or plan(), book, version, run, now, embed=embed), embed

    def events(self, book):
        return list(self.store.read_events(book))

    def named(self, book, name):
        return [e for e in self.events(book) if e.get("event") == name]

    def row(self, row):
        return dict(zip(("status", "reason", "updated"), self.conn.execute("SELECT status, reason, updated FROM candidates WHERE id = ?", (row,)).fetchone()))

    def log_lines(self):
        folder = Path(self.index) / "crawl" / "log"
        if not folder.exists():
            return []
        return [json.loads(line) for path in sorted(folder.iterdir()) for line in path.read_text().splitlines()]


class BotCheckRowTest(RecordCase):
    """A book that is a bot check ends its row `failed`, not `rejected`, and charges the site that answered (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment B)."""
    WALL = "Making sure you're not a bot! This is a measure against bots. Proof of Work. " * 3

    def wall_book(self, final="https://repo.example.edu/handle/1/2", asked="https://doi.org/10.1/x", text=None, **kw):
        book, version, row = self.crawl_book(self.WALL if text is None else text, **kw)
        if final is not None:
            self.store.append_event(book, "filed", address_asked=asked, address_final=final, sha256="0" * 64, retrieved="2026-11-16T05:00:00Z")
        self.conn.execute("UPDATE candidates SET book_id = ? WHERE id = ?", (book, row))
        return book, version, row

    def full_row(self, row):
        cur = self.conn.execute("SELECT * FROM candidates WHERE id = ?", (row,))
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))

    def counters(self):
        return dict(((day, key), n) for day, key, n in self.conn.execute("SELECT day, key, n FROM counters"))

    def test_the_row_ends_failed_with_the_fixed_reason_its_book_weeded_with_its_own_event_reason(self):
        book, version, row = self.wall_book()
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["reason"]), ("rejected", crawljudge.BOT_CHECK))
        full = self.full_row(row)
        self.assertEqual((full["status"], full["reason"], full["book_id"], full["next_try"]), ("failed", crawlstate.BOT_CHECK_ROW, book, None))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["reason"], event["stage"], self.store.read_book(book)["state"]), (crawljudge.BOT_CHECK, "judge", "weeded"))

    def test_the_site_charged_is_the_one_of_the_final_address_and_never_the_resolver(self):
        book, version, _ = self.wall_book()
        self.judge_book(book, version)
        self.assertEqual(self.counters(), {("2026-11-16", "refusal:example.edu"): 1})
        self.assertNotIn(("2026-11-16", "refusal:doi.org"), self.counters())

    def test_the_site_is_named_by_the_suffix_list_when_there_is_one(self):
        from kb import webaddr
        suffixes = webaddr.parse_suffixes(b"uk\nac.uk\n")
        book, version, _ = self.wall_book(final="https://eprints.ox.ac.uk/1/")
        embed = FakeEmbed()
        crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed, suffixes=suffixes)
        self.assertEqual(list(self.counters()), [("2026-11-16", "refusal:ox.ac.uk")])

    def test_a_book_with_no_address_or_a_bad_one_charges_no_site_and_its_row_still_ends_failed(self):
        for final in (None, "", "not an address", "https:///x", 5):
            with self.subTest(final=final):
                book, version, row = self.wall_book(final=None)
                if final is not None:
                    self.store.append_event(book, "filed", address_asked="https://doi.org/10.1/x", address_final=final, sha256="0" * 64, retrieved="2026-11-16T05:00:00Z")
                self.judge_book(book, version)
                self.assertEqual(self.full_row(row)["status"], "failed")
        self.assertEqual(self.counters(), {})

    def test_the_row_of_a_requested_work_ends_failed_too_and_keeps_its_link_to_the_request(self):
        book, version, row = self.wall_book()
        crawlstate.link_work(self.conn, "0123456789abcdef", row, made=True)
        with mock.patch.object(agenttopics_works, "open_requests", return_value=[{"id": "0123456789abcdef"}]):
            got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], self.full_row(row)["status"]), ("rejected", "failed"))
        self.assertEqual(crawlstate.work_links(self.conn), {"0123456789abcdef": (row, True)})

    def test_a_death_between_the_weeding_and_the_row_is_finished_the_next_run_as_failed_and_charged_once(self):
        book, version, row = self.wall_book()
        crawlbooks.record_rejected(self.store, book, crawljudge.BOT_CHECK, None, "judge")      # the event was written, the state and the row were not
        self.assertEqual(self.full_row(row)["status"], "kept")
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["reason"], embed.calls), ("already_rejected", crawljudge.BOT_CHECK, []))
        self.assertEqual((self.full_row(row)["status"], self.counters()), ("failed", {("2026-11-16", "refusal:example.edu"): 1}))
        self.judge_book(book, version)
        self.assertEqual(self.counters(), {("2026-11-16", "refusal:example.edu"): 1})          # the row is no longer kept: nothing is charged again

    def test_a_row_that_is_not_kept_is_left_alone(self):
        book, version, row = self.wall_book()
        self.conn.execute("UPDATE candidates SET status = 'rejected', reason = 'earlier' WHERE id = ?", (row,))
        self.judge_book(book, version)
        self.assertEqual((self.full_row(row)["status"], self.full_row(row)["reason"], self.counters()), ("rejected", "earlier", {}))

    def test_a_reason_that_is_not_a_bot_check_still_rejects_its_row(self):
        book, version, row = self.crawl_book("Short.")
        self.conn.execute("UPDATE candidates SET book_id = ? WHERE id = ?", (book, row))
        self.judge_book(book, version)
        full = self.full_row(row)
        self.assertEqual((full["status"], full["reason"], self.counters()), ("rejected", crawljudge.NOT_LONG_ENOUGH, {}))

    def test_a_resolver_that_served_the_wall_itself_is_charged_nothing(self):
        for final in ("https://doi.org/10.1/x", "https://dx.doi.org/10.1/x", "https://hdl.handle.net/1/2"):
            with self.subTest(final=final):
                book, version, row = self.wall_book(final=final)
                self.judge_book(book, version)
                self.assertEqual(self.full_row(row)["status"], "failed")
        self.assertEqual(self.counters(), {})

    def test_the_wall_site_is_read_from_the_filed_event_and_a_fault_is_none(self):
        book, _, _ = self.wall_book()
        self.assertEqual(crawljudge.wall_site(self.store, book), "example.edu")
        self.assertIsNone(crawljudge.wall_site(self.store, "NOSUCHBOOK0000000000000000"))
        other, _, _ = self.wall_book(final=None)
        self.assertIsNone(crawljudge.wall_site(self.store, other))


class RequestedWorkTest(RecordCase):
    """A book whose row serves a request for one work is not judged by its nearness to a shelf (plan `2026-12-17-let-an-agent-ask-for-one-specific-paper`, increment C)."""

    def linked(self, text, **kw):
        book, version, row = self.crawl_book(text, **kw)
        crawlstate.link_work(self.conn, "0123456789abcdef", row, made=True)
        patcher = mock.patch.object(agenttopics_works, "open_requests", return_value=[{"id": "0123456789abcdef"}])
        self.opened = patcher.start()
        self.addCleanup(patcher.stop)
        return book, version, row

    def test_a_book_whose_row_serves_a_request_by_address_is_kept_whatever_its_nearness(self):
        # the plan `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`, increment B
        book, version, row = self.linked(document("gene-editing", 0.2))
        self.opened.return_value = [{"id": "0123456789abcdef", "by": "address"}]
        got, _embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], self.store.read_book(book)["state"], self.row(row)["status"]), ("kept", "active", "kept"))

    def test_when_the_store_of_requests_cannot_be_read_a_linked_book_is_left_for_the_next_run(self):
        # whether its request is open is not known: it is neither weeded for its nearness nor kept as a requested work
        book, version, row = self.linked(document("gene-editing", 0.2))
        self.opened.side_effect = KbError("the store of requests cannot be read")
        got, embed = self.judge_book(book, version)
        self.assertEqual(got["outcome"], "later")
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"], self.named(book, "crawl_judged"), self.named(book, "crawl_rejected"), embed.calls),
                         ("active", "kept", [], [], []))
        self.opened.side_effect = None                           # readable again: judged at the next run
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["via"]), ("kept", "request"))

    def test_when_the_store_of_requests_cannot_be_read_a_book_of_no_request_is_judged_as_before(self):
        self.linked(document("gene-editing", 0.2))
        self.opened.side_effect = KbError("the store of requests cannot be read")
        book, version, _ = self.crawl_book(document("gene-editing", 0.2))
        got, _ = self.judge_book(book, version)
        self.assertEqual(got["outcome"], "rejected")

    def test_after_the_owner_removed_the_request_it_is_judged_as_any_book(self):
        book, version, _ = self.linked(document("gene-editing", 0.2))
        self.opened.return_value = []
        got, _ = self.judge_book(book, version)
        self.assertEqual(got["outcome"], "rejected")

    def test_it_is_kept_under_the_threshold_and_its_score_is_recorded(self):
        book, version, row = self.linked(document("gene-editing", 0.2))
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["via"]), ("kept", True, "request"))
        (event,) = self.named(book, "crawl_judged")
        self.assertEqual((event["ok"], event["shelf"], event["via"]), (True, "gene-editing", "request"))
        self.assertAlmostEqual(event["score"], 0.2, places=9)
        root = self.store.read_book(book)
        self.assertEqual((root["state"], self.row(row)["status"], self.named(book, "crawl_rejected"), len(embed.calls)), ("active", "kept", [], 1))

    def test_one_a_shelf_keeps_is_kept_as_any_book(self):
        book, version, _ = self.linked(document("pid", 0.7))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"], got.get("via")), ("kept", "pid", None))

    def test_a_text_that_is_not_a_document_is_still_weeded(self):
        book, version, row = self.linked("too short")
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], self.row(row)["status"], self.store.read_book(book)["state"]), ("rejected", "rejected", "weeded"))

    def test_a_bot_check_is_weeded_and_not_kept_as_a_requested_work(self):
        book, version, row = self.linked("Making sure you're not a bot! Proof of Work. " * 4)
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["reason"], embed.calls, self.store.read_book(book)["state"]), ("rejected", crawljudge.BOT_CHECK, [], "weeded"))

    def test_the_floor_of_a_topic_does_not_weed_it(self):
        book, version, _ = self.linked(document("pid", 0.7), topic="work:0123456789abcdef")
        keeper = mock.Mock(keeps=True, floor=0.99, cut=0.5)
        keeper.key.return_value = "k"
        keeper.closeness.return_value = 0.01
        got = crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=FakeEmbed(), keeper=keeper)
        self.assertEqual(got["outcome"], "kept")
        keeper.closeness.assert_not_called()

    def test_a_book_of_another_row_is_judged_as_before_whatever_its_topic_says(self):
        self.linked(document("pid", 0.7))
        book, version, _ = self.crawl_book(document("gene-editing", 0.2), topic="work:0123456789abcdef")
        got, _ = self.judge_book(book, version)
        self.assertEqual(got["outcome"], "rejected")


class JudgeBookTest(RecordCase):
    def test_a_book_that_reaches_the_threshold_is_kept_and_its_best_shelf_is_recorded(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["shelf"], got["reason"]), ("kept", True, "pid", None))
        self.assertAlmostEqual(got["score"], 0.7, places=9)
        (event,) = self.named(book, "crawl_judged")
        self.assertEqual((event["ok"], event["shelf"]), (True, "pid"))
        self.assertAlmostEqual(event["score"], 0.7, places=9)
        self.assertEqual((self.named(book, "crawl_rejected"), self.store.read_book(book)["state"], self.row(row)["status"]), ([], "active", "kept"))
        self.assertEqual(len(embed.calls), 1)

    def test_a_book_under_the_threshold_is_weeded_with_the_reason_and_the_score_and_its_row_is_rejected(self):
        book, version, row = self.crawl_book(document("gene-editing", 0.2))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["shelf"]), ("rejected", False, "gene-editing"))
        self.assertAlmostEqual(got["score"], 0.2, places=9)
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual(event["stage"], "judge")
        self.assertEqual(event["reason"], got["reason"])
        self.assertAlmostEqual(event["score"], 0.2, places=9)
        self.assertIn("gene-editing", event["reason"])
        self.assertEqual(self.store.read_book(book)["state"], "weeded")
        self.assertEqual(self.named(book, "crawl_judged"), [])
        state = self.row(row)
        self.assertEqual((state["status"], state["reason"], state["updated"]), ("rejected", got["reason"], "2026-11-16T12:00:00Z"))

    def test_a_weeded_book_keeps_its_files_and_is_not_removed(self):
        book, version, _ = self.crawl_book(document("gene-editing", 0.1))
        self.judge_book(book, version)
        self.assertEqual(self.store.read_book(book)["state"], "weeded")
        self.assertTrue(os.path.isfile(self.store.book_file(book)))
        self.assertTrue(os.path.isdir(self.store.version_dir(book, version)))
        self.assertEqual(self.store.read_version(book, version)["version_id"], version)

    def test_a_text_that_is_not_a_document_is_weeded_with_no_score_and_no_model_call(self):
        book, version, row = self.crawl_book("too short")
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["score"], got["shelf"], got["reason"]), ("rejected", False, None, None, crawljudge.NOT_LONG_ENOUGH))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["reason"], event["score"], event["stage"]), (crawljudge.NOT_LONG_ENOUGH, None, "judge"))
        self.assertEqual((embed.calls, self.row(row)["status"], self.store.read_book(book)["state"]), ([], "rejected", "weeded"))

    def test_a_bot_check_is_weeded_with_its_reason_and_no_score_and_no_model_call(self):
        book, version, row = self.crawl_book("Checking your browser before accessing the site. Please wait.")
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["score"], got["shelf"], got["reason"]), ("rejected", False, None, None, crawljudge.BOT_CHECK))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["reason"], event["score"], event["stage"]), (crawljudge.BOT_CHECK, None, "judge"))
        self.assertEqual((embed.calls, self.store.read_book(book)["state"]), ([], "weeded"))

    def test_the_verdict_is_recorded_once_and_a_second_call_does_not_ask_the_model_again(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        first, embed = self.judge_book(book, version)
        again, second = self.judge_book(book, version)
        self.assertEqual((again["outcome"], again["ok"], again["shelf"]), ("already_kept", True, "pid"))
        self.assertAlmostEqual(again["score"], first["score"], places=9)
        self.assertEqual((len(embed.calls), len(second.calls)), (1, 0))
        self.assertEqual(len(self.named(book, "crawl_judged")), 1)
        self.assertEqual(len(self.log_lines()), 1)

    def test_a_server_that_would_answer_differently_the_second_time_is_not_asked(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        self.judge_book(book, version)
        self.texts[book] = ("A page", document("gene-editing", 0.0))
        again, second = self.judge_book(book, version, embed=FakeEmbed(fail=KbError("boom")))
        self.assertEqual((again["outcome"], again["shelf"], second.calls), ("already_kept", "pid", []))

    def test_a_rejection_is_found_again_and_the_model_is_not_asked_again(self):
        book, version, _ = self.crawl_book(document("gene-editing", 0.1))
        first, _ = self.judge_book(book, version)
        again, second = self.judge_book(book, version)
        self.assertEqual((again["outcome"], again["ok"], again["shelf"], again["reason"]), ("already_rejected", False, None, first["reason"]))
        self.assertAlmostEqual(again["score"], 0.1, places=9)
        self.assertEqual((second.calls, len(self.named(book, "crawl_rejected")), len(self.log_lines())), ([], 1, 1))

    def test_a_row_left_kept_by_a_death_between_the_weeding_and_the_row_is_finished_without_the_model(self):
        book, version, row = self.crawl_book(document("gene-editing", 0.1))
        with mock.patch.object(crawljudge.crawlstate, "reject_kept", side_effect=RuntimeError("died")), self.assertRaises(RuntimeError):
            self.judge_book(book, version)
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"]), ("weeded", "kept"))
        again, second = self.judge_book(book, version)
        self.assertEqual((again["outcome"], second.calls, self.row(row)["status"]), ("already_rejected", [], "rejected"))
        self.assertEqual(self.row(row)["reason"], self.named(book, "crawl_rejected")[0]["reason"])
        self.assertEqual(len(self.log_lines()), 1)

    def test_a_row_that_is_not_kept_is_left_as_it_is(self):
        book, version, row = self.crawl_book(document("gene-editing", 0.1), status="rejected")
        before = self.row(row)
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], self.row(row), len(self.log_lines())), ("rejected", before, 1))

    def test_a_verdict_that_says_no_with_no_rejection_is_finished_without_the_model(self):
        book, version, row = self.crawl_book(document("pid", 0.9))
        self.store.append_event(book, "crawl_judged", score=0.1, shelf="gene-editing", ok=False)
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["shelf"], embed.calls), ("rejected", False, "gene-editing", []))
        self.assertAlmostEqual(got["score"], 0.1, places=9)
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"]), ("weeded", "rejected"))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["stage"], event["reason"]), ("judge", crawljudge.below_threshold("gene-editing", 0.1, 0.4)))
        self.assertEqual(got["reason"], event["reason"])
        self.assertAlmostEqual(event["score"], 0.1, places=9)

    def test_the_newest_verdict_is_the_one_that_counts(self):
        book, version, _ = self.crawl_book(document("pid", 0.9))
        self.store.append_event(book, "crawl_judged", score=0.1, shelf="gene-editing", ok=False)
        self.store.append_event(book, "crawl_judged", score=0.8, shelf="pid", ok=True)
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"], embed.calls), ("already_kept", "pid", []))

    def test_a_candidate_number_that_is_not_in_the_queue_is_left_alone(self):
        book, version, row = self.crawl_book(document("gene-editing", 0.1), candidate=99999)
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], self.store.read_book(book)["state"], self.row(row)["status"]), ("rejected", "weeded", "kept"))
        self.assertEqual(self.log_lines()[0]["candidate"], 99999)

    def test_a_found_event_whose_candidate_is_not_a_number_is_logged_with_none(self):
        book = self.store.create_book(title="A page", kind="preprint", auto_filed=True)
        version = self.store.add_version(book, label="v1")
        self.store.append_event(book, "crawl_found", candidate="x", source=crawlqueue.SOURCES[0], plan_digest=DIGEST)
        self.texts[book] = ("A page", document("pid", 0.7))
        got, _ = self.judge_book(book, version)
        self.assertEqual(got["outcome"], "kept")
        self.assertIsNone(self.log_lines()[0]["candidate"])

    def test_a_book_the_crawl_filed_with_no_found_event_is_refused(self):
        book = self.store.create_book(title="A page", kind="preprint", auto_filed=True)
        version = self.store.add_version(book, label="v1")
        self.texts[book] = ("A page", document())
        embed = FakeEmbed()
        with self.assertRaises(KbError):
            crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed)
        self.assertEqual((embed.calls, self.log_lines()), ([], []))

    def test_a_book_weeded_at_another_stage_leaves_its_row_alone_and_is_not_judged(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        crawlbooks.weed(self.store, book, "the capture failed", None, "capture")
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["reason"], embed.calls, self.row(row)["status"], self.log_lines()), ("already_rejected", "the capture failed", [], "kept", []))

    def test_a_verdict_of_no_that_has_no_numbers_is_weeded_with_a_plain_reason(self):
        book, version, row = self.crawl_book(document("pid", 0.9))
        self.store.append_event(book, "crawl_judged", score="high", shelf=5, ok=False)
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["score"], got["shelf"], got["reason"], embed.calls), ("rejected", None, None, "judged out before", []))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["reason"], event["score"]), ("judged out before", None))

    def test_a_stored_verdict_with_odd_numbers_or_names_is_read_as_far_as_it_is_sound(self):
        cases = ((True, "pid", None, "judged out before"), (1.0, "pid", 1.0, below(1.0)), (-1.0, "pid", -1.0, below(-1.0)), (1.5, "pid", None, "judged out before"),
                 (0.1, "", 0.1, "judged out before"), (0.1, 5, 0.1, "judged out before"), ("high", "pid", None, "judged out before"), (None, "pid", None, "judged out before"),
                 (0.1, None, 0.1, "judged out before"), (float("nan"), "pid", None, "judged out before"), (float("inf"), "pid", None, "judged out before"))
        for score, shelf, want_score, want_reason in cases:
            with self.subTest(score=score, shelf=shelf):
                book, version, _ = self.crawl_book(document("pid", 0.9))
                self.store.append_event(book, "crawl_judged", score=score, shelf=shelf, ok=False)
                got, embed = self.judge_book(book, version)
                self.assertEqual((got["outcome"], got["score"], embed.calls), ("rejected", want_score, []))
                self.assertEqual(got["reason"], want_reason)
                self.assertEqual(self.named(book, "crawl_rejected")[0]["reason"], got["reason"])

    def test_a_stored_kept_verdict_with_odd_numbers_or_names_gives_none_for_them(self):
        for score, shelf, want_score, want_shelf in ((0.5, "pid", 0.5, "pid"), ("high", "pid", None, "pid"), (True, "pid", None, "pid"), (7, "pid", None, "pid"), (0.5, "", 0.5, None),
                                                      (0.5, 5, 0.5, None), (1, "pid", 1.0, "pid"), (-1, "pid", -1.0, "pid")):
            with self.subTest(score=score, shelf=shelf):
                book, version, _ = self.crawl_book(document("pid", 0.9))
                self.store.append_event(book, "crawl_judged", score=score, shelf=shelf, ok=True)
                got, embed = self.judge_book(book, version)
                self.assertEqual((got["outcome"], got["ok"], got["score"], got["shelf"], embed.calls), ("already_kept", True, want_score, want_shelf, []))

    def test_a_stored_rejection_with_odd_values_gives_none_for_them_and_still_repairs_the_row(self):
        book, version, row = self.crawl_book(document("pid", 0.9))
        self.store.append_event(book, "crawl_rejected", reason=5, score="x", stage="judge")
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["score"], got["reason"], embed.calls, self.row(row)["status"]), ("already_rejected", None, None, [], "rejected"))
        book, version, row = self.crawl_book(document("pid", 0.9))
        self.store.append_event(book, "crawl_rejected", reason="because", score=0.25, stage="judge")
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["score"], got["reason"]), (0.25, "because"))

    def test_a_model_that_fails_is_a_failed_try_and_not_a_verdict(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        got, embed = self.judge_book(book, version, embed=FakeEmbed(fail=KbError("the bridge is down")))
        self.assertEqual((got["outcome"], got["ok"], got["score"], got["shelf"], got["reason"]), ("retry", None, None, None, crawljudge.MODEL_FAILED))
        (failed,) = self.named(book, "crawl_step_failed")
        self.assertEqual((failed["step"], failed["run"], failed["reason"]), ("judge", "r1", crawljudge.MODEL_FAILED))
        self.assertEqual((self.named(book, "crawl_judged"), self.named(book, "crawl_rejected")), ([], []))
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"]), ("active", "kept"))
        retry, second = self.judge_book(book, version)
        self.assertEqual((retry["outcome"], len(second.calls)), ("kept", 1))

    def test_with_charge_off_a_model_that_fails_is_left_to_the_caller_and_nothing_is_written_for_the_book(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        before, lines = self.events(book), self.log_lines()
        for fail in (FakeEmbed(fail=KbError("the bridge is down")), FakeEmbed(vectors=[])):
            got = crawljudge.judge_book(self.store, self.conn, self.cfg, plan(retries=1), book, version, "r1", NOW, embed=fail, charge=False)
            self.assertEqual((got["outcome"], got["ok"], got["score"], got["shelf"]), ("model_failed", None, None, None))
            self.assertIn(got["reason"], (crawljudge.MODEL_FAILED, crawljudge.MODEL_ANSWER_BAD))
        self.assertEqual((self.events(book), self.log_lines(), self.store.read_book(book)["state"], self.row(row)["status"]), (before, lines, "active", "kept"))
        self.assertEqual(crawlbooks.step_failures(self.store, book, "judge"), 0)

    def test_with_charge_off_a_verdict_is_given_as_before(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        got = crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=FakeEmbed(), charge=False)
        self.assertEqual(got["outcome"], "kept")

    def test_charge_failed_try_charges_one_try_and_parks_at_the_retries_and_writes_only_the_judges_own_sentences(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        p = plan(retries=2)
        first = crawljudge.charge_failed_try(self.store, self.conn, p, book, "CANARY text from elsewhere", "r1", NOW, 10)
        self.assertEqual((first["outcome"], first["reason"]), ("retry", crawljudge.MODEL_FAILED))
        second = crawljudge.charge_failed_try(self.store, self.conn, p, book, crawljudge.MODEL_ANSWER_BAD, "r1", NOW, 10)
        self.assertEqual(second["outcome"], "parked")
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"], crawlbooks.step_failures(self.store, book, "judge")), ("weeded", "rejected", 2))
        self.assertNotIn("CANARY", json.dumps([self.events(book), self.log_lines()]))
        self.assertEqual([(x["step"], x["outcome"]) for x in self.log_lines()], [("judge", "failed"), ("judge", "rejected")])

    def test_charge_failed_try_refuses_a_book_that_is_not_the_crawls(self):
        other = self.store.create_book(title="Owner book", kind="preprint")
        with self.assertRaises(KbError):
            crawljudge.charge_failed_try(self.store, self.conn, plan(), other, crawljudge.MODEL_FAILED, "r1", NOW)
        self.assertEqual(crawlbooks.step_failures(self.store, other, "judge"), 0)

    def test_a_model_answer_that_is_unusable_is_a_failed_try_with_its_own_reason(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        got, _ = self.judge_book(book, version, embed=FakeEmbed(vectors=[]))
        self.assertEqual((got["outcome"], got["reason"]), ("retry", crawljudge.MODEL_ANSWER_BAD))

    def test_at_the_plans_retries_the_book_is_parked_weeded_with_stage_judge_and_its_row_is_rejected(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        p = plan(retries=2)
        first, _ = self.judge_book(book, version, embed=FakeEmbed(fail=KbError("the bridge is down")), p=p)
        self.assertEqual(first["outcome"], "retry")
        second, _ = self.judge_book(book, version, embed=FakeEmbed(fail=KbError("the bridge is down")), p=p)
        self.assertEqual(second["outcome"], "parked")
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual((event["stage"], event["score"]), ("judge", None))
        self.assertIn("failed 2 times", event["reason"])
        self.assertEqual(second["reason"], event["reason"])
        self.assertEqual((self.store.read_book(book)["state"], self.row(row)["status"], self.row(row)["reason"]), ("weeded", "rejected", event["reason"]))
        self.assertEqual(crawlbooks.step_failures(self.store, book, "judge"), 2)
        third, embed = self.judge_book(book, version, p=p)
        self.assertEqual((third["outcome"], embed.calls), ("already_rejected", []))

    def test_a_book_that_is_final_already_is_not_judged_and_nothing_is_written(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        crawlbooks.record_held(self.store, book, ["javascript"])
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], embed.calls, self.named(book, "crawl_judged"), self.log_lines(), self.row(row)["status"]), ("final", [], [], [], "kept"))

    def test_a_book_the_crawl_did_not_file_is_refused(self):
        book = self.store.create_book(title="Mine", kind="preprint", auto_filed=False)
        version = self.store.add_version(book, label="v1")
        self.texts[book] = ("Mine", document())
        embed = FakeEmbed()
        with self.assertRaises(KbError):
            crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed)
        self.assertEqual((embed.calls, self.store.read_events(book), self.log_lines()), ([], [], []))

    def test_a_forged_event_on_a_book_that_is_not_auto_filed_is_refused(self):
        book = self.store.create_book(title="Mine", kind="preprint", auto_filed=False)
        version = self.store.add_version(book, label="v1")
        self.store.append_event(book, "crawl_found", candidate=1, source=crawlqueue.SOURCES[0], plan_digest=DIGEST)
        self.texts[book] = ("Mine", document())
        embed = FakeEmbed()
        with self.assertRaises(KbError):
            crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed)
        self.assertEqual((embed.calls, self.named(book, "crawl_judged"), self.log_lines()), ([], [], []))

    def test_an_empty_threshold_refuses_before_any_model_call_and_writes_nothing(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        embed = FakeEmbed()
        with self.assertRaises(KbError):
            crawljudge.judge_book(self.store, self.conn, self.cfg, plan(threshold=None), book, version, "r1", NOW, embed=embed)
        self.assertEqual((embed.calls, self.named(book, "crawl_judged"), self.named(book, "crawl_step_failed"), self.log_lines(), self.row(row)["status"]), ([], [], [], [], "kept"))

    def test_a_refusal_of_the_entry_or_the_vectors_is_not_a_failed_try(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        embed = FakeEmbed()
        self.entry_for.side_effect = KbError("no embedding entry is set")
        with self.assertRaises(KbError):
            self.judge_book(book, version, embed=embed)
        self.assertEqual((embed.calls, self.named(book, "crawl_step_failed"), self.named(book, "crawl_judged"), self.log_lines()), ([], [], [], []))

    def test_a_model_the_bridge_names_as_another_is_a_refusal_with_nothing_recorded(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        with self.assertRaises(KbError):
            self.judge_book(book, version, embed=FakeEmbed(model="another-model:7b"))
        self.assertEqual((self.named(book, "crawl_step_failed"), self.named(book, "crawl_judged"), self.log_lines()), ([], [], []))

    def test_the_judged_text_is_what_the_reader_of_the_converted_text_gives(self):
        book, version, _ = self.crawl_book(document("pid", 0.7), title="Own Title")
        _, embed = self.judge_book(book, version)
        self.assertTrue(embed.calls[0]["texts"][0].startswith("Own Title"))
        self.assertIn("[[pid 0.7]]", embed.calls[0]["texts"][0])

    def test_one_judge_line_is_logged_for_each_book_judged_with_counts_and_the_score_and_no_text_of_the_page(self):
        book, version, row = self.crawl_book("[[pid 0.7]] SECRETPAGEWORD " + SENTENCE * 20, title="TITLEWORD")
        self.judge_book(book, version)
        (line,) = self.log_lines()
        self.assertEqual((line["step"], line["outcome"], line["run"], line["candidate"], line["book"], line["host"]), ("judge", "ok", "r1", row, book, None))
        self.assertEqual(line["n"], len(self.texts[book][1]))
        self.assertEqual(line["reason"], "score 0.700 shelf pid")
        self.assertIsNotNone(line["seconds"])
        raw = json.dumps(line)
        self.assertNotIn("SECRETPAGEWORD", raw)
        self.assertNotIn("TITLEWORD", raw)
        self.assertEqual(line["ts"], "2026-11-16T12:00:00Z")

    def test_the_lines_of_a_rejection_a_short_text_and_a_failure_say_so(self):
        book, version, row = self.crawl_book(document("gene-editing", 0.1))
        self.judge_book(book, version)
        short, short_version, short_row = self.crawl_book("short")
        self.judge_book(short, short_version)
        failing, failing_version, failing_row = self.crawl_book(document("pid", 0.7))
        self.judge_book(failing, failing_version, embed=FakeEmbed(fail=KbError("down")))
        lines = self.log_lines()
        self.assertEqual([(l["outcome"], l["candidate"]) for l in lines], [("rejected", row), ("rejected", short_row), ("failed", failing_row)])
        self.assertIn("gene-editing", lines[0]["reason"])
        self.assertEqual((lines[1]["reason"], lines[1]["n"], lines[1]["seconds"]), (crawljudge.NOT_LONG_ENOUGH, 5, None))
        self.assertEqual((lines[2]["reason"], lines[2]["n"]), (crawljudge.MODEL_FAILED, len(self.texts[failing][1])))

    def test_a_parked_book_is_logged_as_rejected_with_its_reason(self):
        book, version, row = self.crawl_book(document("pid", 0.7))
        self.judge_book(book, version, embed=FakeEmbed(fail=KbError("down")), p=plan(retries=1))
        (line,) = self.log_lines()
        self.assertEqual((line["outcome"], line["candidate"]), ("rejected", row))
        self.assertIn("failed 1 times", line["reason"])

    def test_a_log_that_cannot_be_written_stops_the_judgement(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        with mock.patch.object(crawljudge.crawllog.Log, "write", side_effect=KbError("the log cannot be written")), self.assertRaises(KbError):
            self.judge_book(book, version)

    def long_name(self, n=52):
        return ("wnt-beta-catenin-signaling-in-development-and-cancer-" + "x" * n)[:n]

    def test_a_kept_book_whose_shelf_name_is_long_is_judged_and_its_line_shows_the_name_cut(self):
        name = self.long_name()
        book, version, row = self.crawl_book(document("pid", 0.7))
        with mock.patch.object(crawljudge, "_verdict", return_value=(True, 0.7, name, None)):
            got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["ok"], got["shelf"]), ("kept", True, name))
        (event,) = self.named(book, "crawl_judged")
        self.assertEqual(event["shelf"], name)
        (line,) = self.log_lines()
        self.assertEqual((line["outcome"], line["reason"]), ("ok", "score 0.700 shelf " + name[:36] + "..."))

    def test_a_rejected_book_whose_shelf_name_is_long_is_weeded_with_the_whole_name_and_its_line_shows_it_cut(self):
        name = self.long_name()
        book, version, row = self.crawl_book(document("pid", 0.1))
        with mock.patch.object(crawljudge, "_verdict", return_value=(False, 0.1, name, below(0.1, name))):
            got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["reason"]), ("rejected", below(0.1, name)))
        (event,) = self.named(book, "crawl_rejected")
        self.assertEqual(event["reason"], below(0.1, name))
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", below(0.1, name)))
        (line,) = self.log_lines()
        self.assertEqual(line["reason"], below(0.1, name[:36] + "..."))

    def test_the_line_of_a_rejection_finished_later_shows_the_name_cut_too(self):
        name = self.long_name()
        book, version, row = self.crawl_book(document("pid", 0.1))
        with mock.patch.object(crawljudge, "_verdict", return_value=(False, 0.1, name, below(0.1, name))), \
                mock.patch.object(crawljudge.crawlstate, "reject_kept", side_effect=RuntimeError("died")), self.assertRaises(RuntimeError):
            self.judge_book(book, version)
        again, _ = self.judge_book(book, version)
        self.assertEqual((again["outcome"], self.row(row)["status"]), ("already_rejected", "rejected"))
        (line,) = self.log_lines()
        self.assertEqual(line["reason"], below(0.1, name[:36] + "..."))

    def test_a_name_of_39_characters_is_logged_whole_and_one_of_40_is_cut(self):
        for size, shown in ((39, self.long_name(39)), (40, self.long_name(40)[:36] + "...")):
            with self.subTest(size=size):
                book, version, row = self.crawl_book(document("pid", 0.7))
                with mock.patch.object(crawljudge, "_verdict", return_value=(True, 0.7, self.long_name(size), None)):
                    self.judge_book(book, version)
                self.assertEqual(self.log_lines()[-1]["reason"], "score 0.700 shelf " + shown)

    def test_the_run_must_be_a_name_and_now_a_time_with_a_zone_and_nothing_is_recorded_if_not(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        embed = FakeEmbed()
        for bad in ("a b", "", None, 5):
            with self.subTest(run=bad), self.assertRaises(KbError):
                self.judge_book(book, version, embed=embed, run=bad)
        for bad in (datetime.datetime(2026, 11, 16, 12), None, "2026-11-16"):
            with self.subTest(now=bad), self.assertRaises(KbError):
                self.judge_book(book, version, embed=embed, now=bad)
        self.assertEqual((self.named(book, "crawl_judged"), embed.calls), ([], []))

    def test_a_secret_in_what_a_model_says_reaches_nothing_that_is_kept(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        got, _ = self.judge_book(book, version, embed=FakeEmbed(fail=KbError("Authorization: Bearer SECRETKEY1234567890")))
        self.assertNotIn("SECRETKEY", json.dumps(got) + json.dumps(self.events(book)) + json.dumps(self.log_lines()))

    def test_the_stage_and_the_step_of_the_record_are_judge(self):
        book, version, _ = self.crawl_book(document("pid", 0.7))
        self.judge_book(book, version, embed=FakeEmbed(fail=KbError("down")))
        self.assertEqual(self.named(book, "crawl_step_failed")[0]["step"], "judge")
        self.assertEqual(self.log_lines()[0]["step"], "judge")


class MadeShelvesTest(RecordCase):
    """The shelves the system made (`libshelves`, Increment B of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`) are read with the schema, and a file that cannot be used never stops the judgement."""

    def made(self, name, slug_vector):
        return libshelves.add(self.store, self.cfg, SCHEMA, name, "Works on a new subject.", "topic-key", ["b1"], slug_vector)

    def test_a_made_shelf_nearer_than_any_shelf_of_the_schema_is_the_best_shelf_and_keeps_the_book(self):
        row = self.made("Brand New", vector_for("pid", 0.9))
        book, version, _ = self.crawl_book(document("pid", 0.3))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"]), ("kept", row["slug"]))
        self.assertGreater(got["score"], 0.6)
        (event,) = self.named(book, "crawl_judged")
        self.assertEqual(event["shelf"], row["slug"])

    def test_a_book_a_made_shelf_keeps_waits_on_holding_with_a_verdict_that_names_the_shelf(self):
        """The plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`: the move step offers schema shelves only, so the book is held and the shelf step takes it to its shelf."""
        row = self.made("Brand New", vector_for("pid", 0.9))
        for topic in ("An agent topic", "A seed topic", None):
            book, version, _ = self.crawl_book(document("pid", 0.3), topic=topic)
            got, _ = self.judge_book(book, version)
            self.assertEqual((got["outcome"], got["ok"], got["shelf"], got.get("via")), ("kept", True, row["slug"], "made-shelf"), repr(topic))
            read = self.store.read_book(book)
            self.assertEqual((read["shelf"], read["state"]), ("holding", "active"), repr(topic))
            (held,) = self.named(book, "crawl_held_by_topic")
            self.assertIn("near a shelf the system made", held["reason"])
            self.assertIn(row["slug"], held["reason"])
            (judged,) = self.named(book, "crawl_judged")
            self.assertEqual((judged["ok"], judged["via"], judged["shelf"]), (True, "made-shelf", row["slug"]))
            self.assertNotIn("closeness", judged)

    def test_a_book_a_shelf_of_the_schema_keeps_stays_on_default_with_no_hold(self):
        self.made("Far Away", vector_for("gene-editing", 0.9))
        book, version, _ = self.crawl_book(document("pid", 0.7), topic="An agent topic")
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["shelf"], got.get("via"), self.store.read_book(book)["shelf"], self.named(book, "crawl_held_by_topic")), ("pid", None, "default", []))

    def test_a_stop_between_the_hold_and_the_verdict_is_finished_by_the_next_run(self):
        row = self.made("Brand New", vector_for("pid", 0.9))
        book, version, _ = self.crawl_book(document("pid", 0.3))
        with mock.patch.object(crawlbooks, "record_judged", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.judge_book(book, version)
        self.assertEqual((self.store.read_book(book)["shelf"], self.named(book, "crawl_judged")), ("holding", []))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got.get("via"), got["shelf"]), ("kept", "made-shelf", row["slug"]))
        self.assertEqual((len(self.named(book, "crawl_held_by_topic")), len(self.named(book, "crawl_judged"))), (1, 1))

    def test_a_book_left_on_holding_with_no_hold_whose_next_verdict_is_a_schema_shelf_goes_back_to_default(self):
        """A stop between the shelf and the hold event, then a file of made shelves that cannot be used: the verdict is the schema's, and the book is not left on `holding` where no step sees it."""
        book, version, _ = self.crawl_book(document("pid", 0.7))
        self.store.set_shelf(book, "holding")
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"], got.get("via")), ("kept", "pid", None))
        self.assertEqual((self.store.read_book(book)["shelf"], self.named(book, "crawl_held_by_topic")), ("default", []))

    def test_a_book_held_with_its_event_whose_next_verdict_is_a_schema_shelf_goes_back_to_default_and_is_never_grouped(self):
        """A stop between the hold event and the verdict, then a verdict on a shelf of the schema (the file of made shelves cannot be used, say): the book leaves `holding`, so the shelf step never sees it and a seed-topic
        or no-topic book can never found a shelf."""
        from kb import crawlholding, shelfmake
        for topic in ("A seed topic", None):
            book, version, _ = self.crawl_book(document("pid", 0.7), topic=topic)
            crawlholding.set_on_holding(self.store, book, "near a shelf the system made, brand-new at 0.700")
            got, _ = self.judge_book(book, version)
            self.assertEqual((got["outcome"], got["shelf"], got.get("via")), ("kept", "pid", None), repr(topic))
            self.assertEqual(self.store.read_book(book)["shelf"], "default", repr(topic))
            rows, _, _ = shelfmake.holding_books(self.store, self.cfg, NOW, FakeEmbed())
            self.assertNotIn(book, [r["id"] for r in rows], repr(topic))

    def test_a_verdict_by_a_made_shelf_takes_no_closeness(self):
        book, _, _ = self.crawl_book(document("pid", 0.3))
        with self.assertRaises(KbError):
            crawlbooks.record_judged(self.store, book, 0.7, "brand-new", True, via="made-shelf", closeness=0.5)
        with self.assertRaises(KbError):
            crawlbooks.record_judged(self.store, book, 0.7, "brand-new", False, via="made-shelf")
        self.assertTrue(crawlbooks.record_judged(self.store, book, 0.7, "brand-new", True, via="made-shelf"))
        self.assertEqual(self.named(book, "crawl_judged")[0]["via"], "made-shelf")

    def test_a_made_shelf_far_from_the_text_changes_nothing(self):
        self.made("Far Away", vector_for("gene-editing", 0.9))
        book, version, _ = self.crawl_book(document("pid", 0.7))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"]), ("kept", "pid"))
        self.assertAlmostEqual(got["score"], 0.7, places=9)
        self.assertEqual([line for line in self.log_lines() if line["outcome"] == "skipped"], [])

    def test_a_file_that_cannot_be_used_is_said_once_for_the_book_and_the_schema_alone_judges_it(self):
        path = libshelves.path_of(self.store.cfg["index_root"])
        with open(path, "wb") as f:
            f.write(b"junk")
        os.chmod(path, 0o600)
        book, version, _ = self.crawl_book(document("pid", 0.7))
        got, _ = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"]), ("kept", "pid"))
        skipped = [line for line in self.log_lines() if line["outcome"] == "skipped"]
        self.assertEqual([(line["step"], line["reason"]) for line in skipped], [("judge", libshelves.NOT_USABLE)])
        self.assertNotIn("junk", json.dumps(self.log_lines()))


TOPIC = "Cribbage scoring"
TOPIC_MARK = " [[pid 0.1]]"              # what the fake embedding of the topic's text and its question are made from: a vector that is nearly all on the spare axis


class TopicTest(RecordCase):
    """The judge's second test for the books of an agent topic (`topickeep`, Increment C of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`): a book that no shelf keeps (here `gene-editing` at 0.3 under the
    threshold 0.4) is kept by its topic when its closeness to the topic or a test question reaches the cut-off; it is then on `holding`, with a verdict that says `via` topic."""

    def keeper(self, cut=0.8, questions=("How is a hand scored?" + TOPIC_MARK,)):
        return topickeep.Keeper(cut, {agenttopics.key_of(TOPIC): (TOPIC + TOPIC_MARK, list(questions))})

    def book(self, topic=TOPIC, slug="gene-editing", score=0.3, text=None):
        return self.crawl_book(document(slug, score) if text is None else text, topic=topic)

    def judge_with(self, book, version, keeper, embed=None):
        embed = embed or FakeEmbed()
        return crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed, keeper=keeper), embed

    def test_with_no_keeper_a_book_under_the_threshold_is_weeded_as_it_always_was(self):
        book, version, row = self.book()
        got, embed = self.judge_with(book, version, None)
        self.assertEqual((got["outcome"], len(embed.calls), self.store.read_book(book)["shelf"], self.store.read_book(book)["state"]), ("rejected", 1, "default", "weeded"))
        self.assertNotIn("via", got)

    def test_an_agent_book_close_to_its_topic_is_kept_on_holding_with_a_verdict_that_says_why(self):
        book, version, row = self.book()
        got, embed = self.judge_with(book, version, self.keeper())
        self.assertEqual((got["outcome"], got["ok"], got["via"], got["shelf"]), ("kept", True, "topic", "gene-editing"))
        self.assertGreater(got["closeness"], 0.9)
        self.assertEqual(len(embed.calls), 2)                                  # the book, and the topic with its question in one call
        self.assertEqual(len(embed.calls[1]["texts"]), 2)
        read = self.store.read_book(book)
        self.assertEqual((read["shelf"], read["state"]), ("holding", "active"))
        (judged,) = self.named(book, "crawl_judged")
        self.assertEqual((judged["ok"], judged["via"], judged["shelf"]), (True, "topic", "gene-editing"))
        self.assertAlmostEqual(judged["score"], 0.3, places=9)
        self.assertAlmostEqual(judged["closeness"], got["closeness"], places=9)
        self.assertEqual(len(self.named(book, "crawl_held_by_topic")), 1)
        self.assertEqual((self.named(book, "crawl_rejected"), self.row(row)["status"]), ([], "kept"))
        self.assertEqual([line["outcome"] for line in self.log_lines()], ["ok"])
        self.assertIn("kept by its topic", self.log_lines()[0]["reason"])

    def test_a_book_under_the_cut_off_is_weeded_as_before_and_stays_off_holding(self):
        book, version, row = self.book()
        got, _ = self.judge_with(book, version, self.keeper(cut=0.999))
        self.assertEqual((got["outcome"], self.store.read_book(book)["shelf"], self.named(book, "crawl_held_by_topic"), self.row(row)["status"]), ("rejected", "default", [], "rejected"))

    def test_the_cut_off_is_inclusive(self):
        book, version, _ = self.book()
        first, _ = self.judge_with(book, version, self.keeper(cut=0.5))
        closeness = first["closeness"]
        other, version2, _ = self.book()
        got, _ = self.judge_with(other, version2, self.keeper(cut=closeness))
        self.assertEqual(got["outcome"], "kept")

    def test_a_row_of_a_seed_topic_or_with_no_topic_is_weeded_whatever_its_closeness_and_asks_no_second_call(self):
        for topic in ("A seed topic", None, ""):
            book, version, _ = self.book(topic=topic)
            got, embed = self.judge_with(book, version, self.keeper(cut=0.0))
            self.assertEqual((got["outcome"], len(embed.calls), self.store.read_book(book)["shelf"]), ("rejected", 1, "default"), repr(topic))

    def test_a_topic_written_with_another_case_or_spacing_is_the_same_topic(self):
        book, version, _ = self.book(topic="  CRIBBAGE   scoring ")
        got, _ = self.judge_with(book, version, self.keeper())
        self.assertEqual(got["outcome"], "kept")

    def test_a_book_that_is_not_a_document_is_weeded_whatever_its_closeness_and_asks_no_call(self):
        book, version, _ = self.book(text="too short")
        got, embed = self.judge_with(book, version, self.keeper(cut=0.0))
        self.assertEqual((got["outcome"], embed.calls, self.store.read_book(book)["shelf"]), ("rejected", [], "default"))

    def test_a_book_a_shelf_keeps_is_not_asked_about_its_topic(self):
        book, version, _ = self.book(slug="pid", score=0.7)
        got, embed = self.judge_with(book, version, self.keeper(cut=0.0))
        self.assertEqual((got["outcome"], got.get("via"), len(embed.calls), self.store.read_book(book)["shelf"]), ("kept", None, 1, "default"))
        self.assertNotIn("via", self.named(book, "crawl_judged")[0])

    def test_the_topic_is_embedded_once_for_all_the_books_of_one_run(self):
        keeper, embed = self.keeper(), FakeEmbed()
        for _ in range(3):
            book, version, _ = self.book()
            self.judge_with(book, version, keeper, embed)
        self.assertEqual(len(embed.calls), 4)                                  # three books and the topic once

    def test_a_stop_between_the_shelf_and_the_verdict_leaves_a_book_on_holding_that_the_next_run_finishes(self):
        book, version, _ = self.book()
        keeper = self.keeper()
        with mock.patch.object(crawlbooks, "record_judged", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.judge_with(book, version, keeper)
        self.assertEqual((self.store.read_book(book)["shelf"], self.named(book, "crawl_judged")), ("holding", []))
        got, _ = self.judge_with(book, version, keeper)
        self.assertEqual((got["outcome"], got["via"]), ("kept", "topic"))
        self.assertEqual((len(self.named(book, "crawl_held_by_topic")), len(self.named(book, "crawl_judged"))), (1, 1))

    def test_a_book_set_on_holding_that_the_next_run_does_not_keep_is_weeded_and_goes_back_to_default(self):
        book, version, row = self.book()
        with mock.patch.object(crawlbooks, "record_judged", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.judge_with(book, version, self.keeper())
        self.assertEqual(self.store.read_book(book)["shelf"], "holding")
        got, _ = self.judge_with(book, version, self.keeper(cut=0.999))
        self.assertEqual(got["outcome"], "rejected")
        read = self.store.read_book(book)
        self.assertEqual((read["state"], read["shelf"], self.row(row)["status"]), ("weeded", "default", "rejected"))

    def test_a_second_judgement_of_a_kept_book_changes_nothing(self):
        book, version, _ = self.book()
        keeper = self.keeper()
        self.judge_with(book, version, keeper)
        got, embed = self.judge_with(book, version, keeper)
        self.assertEqual((got["outcome"], embed.calls), ("already_kept", []))
        self.assertEqual((len(self.events(book)), self.store.read_book(book)["shelf"]), (len(self.events(book)), "holding"))

    def test_a_model_that_fails_on_the_topic_is_a_failed_try_and_the_book_is_left_alone(self):
        book, version, _ = self.book()
        embed = FakeEmbed()
        real = embed.__call__
        def second_fails(cfg, name, texts, launcher=None, root=None, kind="document"):
            if embed.calls:
                embed.calls.append({})
                raise KbError("down")
            return real(cfg, name, texts, kind=kind)
        got, _ = self.judge_with(book, version, self.keeper(), second_fails)
        self.assertEqual(got["outcome"], "retry")
        self.assertEqual((self.store.read_book(book)["shelf"], self.named(book, "crawl_held_by_topic"), self.named(book, "crawl_judged")), ("default", [], []))

    def test_a_book_that_is_no_longer_active_is_not_set_on_holding_and_is_weeded(self):
        book, version, _ = self.book()
        self.store.set_state(book, "removed")
        got, _ = self.judge_with(book, version, self.keeper())
        self.assertNotEqual(got.get("via"), "topic")
        self.assertEqual((self.store.read_book(book)["shelf"], self.named(book, "crawl_held_by_topic")), ("default", []))

    def test_a_verdict_by_topic_needs_its_closeness_and_a_yes(self):
        book, version, _ = self.book()
        for kw in (dict(via="topic"), dict(closeness=0.5), dict(via="other", closeness=0.5), dict(via="topic", closeness=2.0)):
            with self.assertRaises(KbError, msg=str(kw)):
                crawlbooks.record_judged(self.store, book, 0.3, "pid", True, **kw)
        with self.assertRaises(KbError):
            crawlbooks.record_judged(self.store, book, 0.3, "pid", False, via="topic", closeness=0.5)
        self.assertEqual(self.named(book, "crawl_judged"), [])


class TopicFloorTest(RecordCase):
    """The floor on closeness to the topic (plan `2026-12-10-set-a-floor-on-closeness-to-the-topic-for-agent-topic-books`, Increment A): a book of an agent topic that a shelf or the topic test would keep is weeded when its closeness to its topic is under `topic_floor_closeness`."""

    def keeper(self, floor=0.9, cut=0.8, keeps=True):
        return topickeep.Keeper(cut, {agenttopics.key_of(TOPIC): (TOPIC + TOPIC_MARK, ["How is a hand scored?" + TOPIC_MARK])}, floor=floor, keeps=keeps)

    def book(self, topic=TOPIC, slug="pid", score=0.7):
        return self.crawl_book(document(slug, score), topic=topic)

    def judge_with(self, book, version, keeper, embed=None, charge=True):
        embed = embed or FakeEmbed()
        return crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r1", NOW, embed=embed, keeper=keeper, charge=charge), embed

    def test_a_book_a_shelf_of_the_schema_keeps_is_weeded_under_the_floor_with_a_reason_that_names_both_numbers(self):
        book, version, row = self.book()
        got, embed = self.judge_with(book, version, self.keeper(floor=0.99))
        self.assertEqual((got["outcome"], got["ok"]), ("rejected", False))
        self.assertRegex(got["reason"], r"^closeness to its topic 0\.[0-9]{3} is under the floor 0\.990$")
        read = self.store.read_book(book)
        self.assertEqual((read["state"], read["shelf"], self.row(row)["status"]), ("weeded", "default", "rejected"))
        self.assertEqual((self.named(book, "crawl_judged"), self.named(book, "crawl_held_by_topic")), ([], []))
        self.assertEqual(len(embed.calls), 2)                                  # the book, and the topic with its question
        self.assertEqual([line["outcome"] for line in self.log_lines()], ["rejected"])

    def test_the_same_book_over_the_floor_is_kept_by_its_shelf_as_before(self):
        book, version, row = self.book()
        got, _ = self.judge_with(book, version, self.keeper(floor=0.5))
        self.assertEqual((got["outcome"], got["shelf"], got.get("via")), ("kept", "pid", None))
        self.assertEqual((self.store.read_book(book)["shelf"], self.row(row)["status"]), ("default", "kept"))

    def test_a_closeness_equal_to_the_floor_is_kept_and_one_under_it_is_weeded(self):
        for closeness, outcome in ((0.45, "kept"), (0.4499, "rejected")):
            book, version, _ = self.book()
            keeper = self.keeper(floor=0.45)
            with mock.patch.object(keeper, "closeness", return_value=closeness):
                got, _ = self.judge_with(book, version, keeper)
            self.assertEqual(got["outcome"], outcome, closeness)

    def test_a_book_a_made_shelf_keeps_is_weeded_under_the_floor_and_a_book_that_waited_on_holding_goes_back_to_default(self):
        row = libshelves.add(self.store, self.cfg, SCHEMA, "Brand New", "Works on a new subject.", "topic-key", ["b1"], vector_for("pid", 0.9))
        book, version, queue_row = self.crawl_book(document("pid", 0.3), topic=TOPIC)
        with mock.patch.object(crawlbooks, "record_judged", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.judge_with(book, version, self.keeper(floor=0.0))
        self.assertEqual(self.store.read_book(book)["shelf"], "holding")
        got, _ = self.judge_with(book, version, self.keeper(floor=0.999))
        self.assertEqual(got["outcome"], "rejected")
        read = self.store.read_book(book)
        self.assertEqual((read["state"], read["shelf"], self.row(queue_row)["status"]), ("weeded", "default", "rejected"))
        self.assertIn("under the floor", got["reason"])
        self.assertNotEqual(got["shelf"], None)
        self.assertEqual(row["slug"], got["shelf"])

    def test_a_book_the_topic_test_would_keep_is_weeded_when_the_floor_is_over_the_cut_off_and_its_closeness(self):
        book, version, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        got, _ = self.judge_with(book, version, self.keeper(floor=0.999, cut=0.5))
        self.assertEqual(got["outcome"], "rejected")
        self.assertIn("under the floor", got["reason"])
        self.assertEqual(self.named(book, "crawl_held_by_topic"), [])
        other, version2, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        got, _ = self.judge_with(other, version2, self.keeper(floor=0.5, cut=0.5))
        self.assertEqual((got["outcome"], got["via"]), ("kept", "topic"))

    def test_a_book_no_shelf_keeps_and_under_the_cut_off_is_weeded_with_the_reason_of_its_shelf_not_the_floor(self):
        book, version, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        got, _ = self.judge_with(book, version, self.keeper(floor=0.999, cut=0.97))
        self.assertEqual((got["outcome"], got["reason"]), ("rejected", below(0.3, "gene-editing")))

    def test_with_the_keep_rule_off_the_floor_never_keeps_a_book_and_a_book_no_shelf_keeps_asks_no_second_call(self):
        book, version, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        got, embed = self.judge_with(book, version, self.keeper(floor=0.0, cut=0.0, keeps=False))
        self.assertEqual((got["outcome"], len(embed.calls), self.store.read_book(book)["shelf"], got["reason"]), ("rejected", 1, "default", below(0.3, "gene-editing")))

    def test_with_the_floor_empty_a_book_a_shelf_keeps_asks_no_second_call(self):
        book, version, _ = self.book()
        got, embed = self.judge_with(book, version, self.keeper(floor=None))
        self.assertEqual((got["outcome"], got.get("via"), len(embed.calls)), ("kept", None, 1))

    def test_a_seed_topic_a_book_with_no_topic_and_a_book_that_is_not_a_document_are_not_touched_by_the_floor(self):
        for topic in ("A seed topic", None, ""):
            book, version, _ = self.book(topic=topic)
            got, embed = self.judge_with(book, version, self.keeper(floor=0.999))
            self.assertEqual((got["outcome"], len(embed.calls)), ("kept", 1), repr(topic))
        book, version, _ = self.crawl_book("too short", topic=TOPIC)
        got, embed = self.judge_with(book, version, self.keeper(floor=0.999))
        self.assertEqual((got["outcome"], embed.calls), ("rejected", []))

    def test_a_topic_embedding_that_fails_for_a_book_a_shelf_keeps_defers_the_book_and_writes_nothing(self):
        book, version, row = self.book()
        embed = FakeEmbed()
        real = embed.__call__

        def second_fails(cfg, name, texts, launcher=None, root=None, kind="document"):
            if embed.calls:
                embed.calls.append({})
                raise KbError("down")
            return real(cfg, name, texts, kind=kind)

        got, _ = self.judge_with(book, version, self.keeper(floor=0.5), second_fails, charge=False)
        self.assertEqual(got["outcome"], "model_failed")
        read = self.store.read_book(book)
        self.assertEqual((read["state"], read["shelf"], self.row(row)["status"]), ("active", "default", "kept"))
        self.assertEqual((self.named(book, "crawl_judged"), self.named(book, "crawl_rejected")), ([], []))

    def test_a_book_already_kept_is_not_measured_again(self):
        book, version, _ = self.book()
        self.judge_with(book, version, self.keeper(floor=0.5))
        got, embed = self.judge_with(book, version, self.keeper(floor=0.999))
        self.assertEqual((got["outcome"], embed.calls), ("already_kept", []))


class RejudgedTest(RecordCase):
    """A rejection that a `crawl_rejudged` event supersedes is not final for the judge (`crawlbooks.live`, Increment E of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`)."""
    keeper, book, judge_with = TopicTest.keeper, TopicTest.book, TopicTest.judge_with

    def weeded(self):
        book, version, row = self.book()
        got, _ = self.judge_with(book, version, None)
        self.assertEqual((got["outcome"], self.store.read_book(book)["state"]), ("rejected", "weeded"))
        return book, version

    def test_a_weeded_book_is_still_already_rejected(self):
        book, version = self.weeded()
        got, embed = self.judge_with(book, version, self.keeper())
        self.assertEqual((got["outcome"], len(embed.calls)), ("already_rejected", 0))

    def test_a_rejudged_book_is_judged_again_and_kept_by_its_topic(self):
        book, version = self.weeded()
        self.assertTrue(crawlbooks.record_rejudged(self.store, book, 0.9))
        self.store.set_state(book, "active")
        got, embed = self.judge_with(book, version, self.keeper())
        self.assertEqual((got["outcome"], got.get("via"), self.store.read_book(book)["shelf"]), ("kept", "topic", "holding"))
        self.assertEqual(len(embed.calls), 2)

    def test_a_rejudged_book_that_the_topic_does_not_keep_is_weeded_again_with_a_new_rejection(self):
        book, version = self.weeded()
        crawlbooks.record_rejudged(self.store, book, 0.9)
        self.store.set_state(book, "active")
        got, _ = self.judge_with(book, version, self.keeper(cut=0.999))
        self.assertEqual((got["outcome"], self.store.read_book(book)["state"], len(self.named(book, "crawl_rejected"))), ("rejected", "weeded", 2))
        again, embed = self.judge_with(book, version, self.keeper())
        self.assertEqual((again["outcome"], len(embed.calls)), ("already_rejected", 0))


class WiringTest(RecordCase):
    """The text comes through the real reader of the converted text, with only the stored conversion faked."""
    fake_text = False

    def test_a_converted_version_is_judged_on_its_stored_conversion_and_the_title_of_its_book(self):
        book, version, row = self.crawl_book(title="Wired Title")
        stages.mark(self.store, book, version, "fetched", "done")
        stages.mark(self.store, book, version, "scanned", "skipped", reason="no tool")
        stages.mark(self.store, book, version, "converted", "done")
        conversion = convert.build([{"kind": "paragraph", "level": 0, "text": document("pid", 0.7, chars=500)}])
        with mock.patch.object(convert, "load_in_use", return_value=({}, conversion, {})):
            got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], got["shelf"]), ("kept", "pid"))
        self.assertTrue(embed.calls[0]["texts"][0].startswith("Wired Title"))
        self.assertIn("[[pid 0.7]]", embed.calls[0]["texts"][0])

    def test_a_version_that_is_not_converted_is_refused_with_nothing_recorded(self):
        book, version, row = self.crawl_book()
        embed = FakeEmbed()
        with self.assertRaises(KbError):
            self.judge_book(book, version, embed=embed)
        self.assertEqual((embed.calls, self.named(book, "crawl_step_failed"), self.named(book, "crawl_judged"), self.log_lines(), self.row(row)["status"]), ([], [], [], [], "kept"))


class ContractTest(ShelfCase):
    """The judgement over the real file of shelf vectors that `shelfvectors.build` makes and the real `shelfvectors.load` and `entry_for`."""

    def embed(self, cfg, name, texts, launcher=None, root=None, kind="document"):
        return {"model": MEASURED, "dimension": 4, "vectors": [fake_vector(t, 4) for t in texts]}

    def test_the_best_match_is_the_nearest_home_shelf_of_the_real_vectors_and_the_score_is_its_cosine(self):
        self.build()
        real_load = shelfvectors.load
        loaded = self.load()
        text = document(chars=700, marker=False) + "End."
        store = mock.Mock()
        store.cfg = {"index_root": self.store.cfg["index_root"]}
        with mock.patch.object(crawljudge, "converted_text", return_value=("Title", text)), \
                mock.patch.object(shelfvectors, "load", side_effect=lambda root, cfg: real_load(root, cfg, schema_path=self.schema_path)):
            ok, score, shelf, reason = crawljudge.judge(store, self.mcfg, plan(threshold=-1), "b", "v", embed=self.embed)
        query = shelfmatch.unit(fake_vector("Title" + "\n\n" + " ".join(text.split())[:1500], 4))
        home = loaded["schema"].home
        cosines = {slug: sum(a * b for a, b in zip(query, shelfmatch.unit(loaded["vectors"][slug]))) for slug in home}
        best = max(home, key=lambda slug: (cosines[slug], -home.index(slug)))
        self.assertEqual((ok, shelf, reason), (True, best, None))
        self.assertAlmostEqual(score, cosines[best], places=6)

    def test_an_embedding_entry_that_is_not_the_measured_one_is_refused_before_any_call(self):
        self.build()
        calls = []
        store = mock.Mock()
        store.cfg = {"index_root": self.store.cfg["index_root"]}
        other = dict(self.mcfg)
        other["models"] = {"emb": dict(self.mcfg["models"]["emb"], model="another-model:7b")}
        with mock.patch.object(crawljudge, "converted_text", return_value=("T", document(marker=False) + "End.")), self.assertRaises(KbError):
            crawljudge.judge(store, other, plan(threshold=-1), "b", "v", embed=lambda *a, **k: calls.append(a))
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
