"""The crawl plan file and its reader (`kb/crawlplan.py`, Increment A of the plan `2026-11-16-build-the-safeguards-of-the-unattended-crawl`).

The plan is the owner's one plain-text file (`docs/specs/population.md`, "The crawl plan"): `[section]` lines and `key = value` lines, a `#` starting a comment, every key with a default. The reader is strict: an unknown
section or key, a value of the wrong kind or out of range, a key in the wrong section and a key given twice are refused with the line number, and never the text of the line. It agrees with discovery's own reader on every key
that discovery reads. No test reads the owner's plan or config.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlplan`."""
import datetime
import os
import re
import tempfile
import time
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, crawlfetch, crawlplan, discover, scan_tool, weblists

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "crawl", "plan-discovery-only.txt")
SPEC = os.path.join(os.path.dirname(os.path.dirname(HERE)), "docs", "specs", "population.md")
CANARY = "CANARY-text-from-a-plan-line-7c1d"


def spec_example():
    """The example plan in the spec, as the spec writes it."""
    with open(SPEC, encoding="utf-8") as f:
        text = f.read()
    start = text.index("### The crawl plan")
    block = re.search(r"```\n(\[limits\].*?)\n```", text[start:], re.S)
    return block.group(1) + "\n"


class Files(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.realpath(self._tmp.name)

    def write(self, text, name="plan.txt", mode=0o600):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(path, mode)
        return path

    def read(self, text):
        return crawlplan.read_plan(self.write(text))

    def refused(self, text, *words):
        with self.assertRaises(KbError) as caught:
            self.read(text)
        message = str(caught.exception)
        for word in words:
            self.assertIn(word, message)
        self.assertNotIn(CANARY, message)
        return message


class Defaults(Files):
    def test_the_default_of_the_gap_of_arxiv_in_a_dictionary_of_defaults_is_the_default_of_min_gap_s(self):
        plan = crawlplan.defaults()
        self.assertEqual(plan["min_gap_arxiv_s"], plan["min_gap_s"])

    def test_an_empty_file_is_a_plan_with_every_default_of_the_spec(self):
        plan = self.read("")
        home = os.path.expanduser("~/.config/knowledge-base/")
        expected = {
            "fetches_per_day": 20, "filed_total": 200, "per_domain_per_day": 3, "batch": 8, "cards_per_day": 30, "queue_low": 10, "queries_per_topic": 3,
            "queue_high": 30, "max_pages": 5, "seed_share": 0.2,
            "backlog_days": 3, "start_rate": 5, "rate_window_days": 14, "max_outstanding": 60, "max_per_project": 15, "max_live": 120,
            "test_questions": 5, "loaded_closeness": 0.7, "unserved_after": 3,
            "queued_total": 20000, "queued_per_domain": 50, "site_backlog": 40, "stalled_refill_gap_min": 60, "stalled_refills_per_day": 12, "retries": 3, "fetch_timeout_s": 60, "timezone": "local",
            "min_gap_s": 8, "min_gap_arxiv_s": 8, "jitter": 0.5, "user_agent": "browser",
            "bulk_floor_gb": 50, "index_floor_gb": 10,
            "consecutive_failures": 8, "failure_share": 0.5, "window": 20, "model_down_minutes": 30, "domain_refusals": 3,
            "openalex": True, "openalex_key": False, "arxiv": True, "wikipedia": True, "web_search": False, "web_search_engine": "duckduckgo", "wander_share": 0.2, "wander_depth": 2, "wander_per_work": 5,
            "gap_openalex_s": 1, "gap_arxiv_s": 3, "gap_wikipedia_s": 1, "gap_web_search_s": 30, "web_search_per_day": 20,
            "github": False, "gap_github_s": 10, "github_per_day": 20, "github_min_stars": 10, "github_size_factor": 2, "github_query_words": 3,
            "web_search_markdown_share": 0, "web_search_markdown_words": ["markdown", "README"], "web_search_markdown_domains": ["raw.githubusercontent.com"],
            "phishing_domains": True, "urlhaus_recent": False, "phishing_domains_format": "domains", "refresh_hours": 12, "list_max_mb": 50, "list_min_share": 0.5, "list_max_change": 0.3,
            "urlhaus_keep_days": 30, "pinned_hosts": ["openalex.org", "arxiv.org", "wikipedia.org", "api.langsearch.com"],
            "agent_topics_expiry_days": 30, "agent_topics_weight": 5,
            "requests_per_day": 10, "request_lookups_per_day": 30, "requests_open": 30,
            "decay_window": 10, "decay_threshold": 0.85, "decay_floor": 0.25,
            "shelf_group_min": 3, "shelf_wait_days": 30, "shelf_near": 0.45, "shelf_group_closeness": 0.6,
            "threshold": None, "topic_keep_closeness": None, "topic_floor_closeness": None, "min_chars": 400, "model_pick": True, "pdf_max_mb": 0, "text_max_kb": 2048, "repo_max_mb": 0, "fetchers": [], "tool_rss_mb": 2048, "themes_window_s": 600, "themes_window_full_s": 3600,
            "topics": home + "crawl-topics.txt", "blacklist": home + "crawl-blacklist.txt", "allow": home + "crawl-allow.txt",
        }
        for key, value in expected.items():
            self.assertEqual(plan[key], value, key)
        self.assertEqual(plan["phishing_domains_url"], "https://phish.co.za/latest/phishing-domains-ACTIVE.txt")
        self.assertEqual(plan["public_suffix_url"], "https://publicsuffix.org/list/public_suffix_list.dat")
        self.assertEqual(set(plan), set(expected) | {"phishing_domains_url", "public_suffix_url", "hold_kinds"})

    def test_the_shipped_default_has_the_sources_with_unresolved_terms_off_and_no_threshold(self):
        plan = self.read("")
        self.assertFalse(plan["web_search"])
        self.assertFalse(plan["openalex_key"])
        self.assertFalse(plan["urlhaus_recent"])
        self.assertIsNone(plan["threshold"])

    def test_the_default_scan_kinds_that_hold_are_the_hostile_ones_and_never_the_three_that_every_page_has(self):
        plan = self.read("")
        self.assertEqual(set(plan["hold_kinds"]), {"encrypted", "javascript", "launch_action", "embedded_files", "xfa_forms", "external_actions", "rich_media", "scan_incomplete", "malformed", "meta_refresh"})
        self.assertNotIn("embedded_content", plan["hold_kinds"])                  # the owner's direction of 2026-12-07: a frame on a page no longer holds it (the plan `2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh`)
        self.assertTrue(set(plan["hold_kinds"]) <= set(scan_tool.KINDS))
        for never in ("script_elements", "event_handlers", "pattern_in_binary_data"):
            self.assertNotIn(never, plan["hold_kinds"])

    def test_under_the_default_plan_markdown_html_holds_for_a_meta_refresh_and_not_for_a_script_or_a_frame(self):
        from kb import crawlsteps
        plan = self.read("")
        caveat = lambda kind: [{"kind": kind, "count": 1}]                       # noqa: E731
        held = {kind: bool(crawlsteps._hold_kinds(plan, caveat(kind))) for kind in ("meta_refresh", "script_elements", "embedded_content", "javascript_urls", "event_handlers", "malformed")}
        self.assertEqual(held, {"meta_refresh": True, "script_elements": False, "embedded_content": False, "javascript_urls": False, "event_handlers": False, "malformed": True})

    def test_text_max_kb_is_a_whole_number_of_kilobytes_from_0_to_16384_in_its_own_section(self):
        self.assertEqual(self.read("[text]\ntext_max_kb = 0\n")["text_max_kb"], 0)
        self.assertEqual(self.read("[text]\ntext_max_kb = 16384\n")["text_max_kb"], 16384)
        self.assertLessEqual(16384 * 1024, crawlfetch.PAGE_MAX_BYTES)            # so a text never needs a larger request than a page
        for bad in ("-1", "16385", "1.5", "lots"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.read(f"[text]\ntext_max_kb = {bad}\n")

    def test_repo_max_mb_is_a_whole_number_of_megabytes_from_0_to_200_in_its_own_section_and_0_by_default(self):
        self.assertEqual(self.read("")["repo_max_mb"], 0)
        self.assertEqual(self.read("[repository]\nrepo_max_mb = 200\n")["repo_max_mb"], 200)
        for bad in ("-1", "201", "1.5", "lots"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.read(f"[repository]\nrepo_max_mb = {bad}\n")

    def test_the_example_in_the_spec_is_a_valid_plan_and_equals_the_defaults(self):
        self.assertEqual(self.read(spec_example()), self.read(""))

    def test_two_reads_give_separate_dictionaries(self):
        first = self.read("")
        first["pinned_hosts"].append("evil.example")
        first["hold_kinds"].append("evil")
        first["batch"] = 999
        second = self.read("")
        self.assertEqual(second["pinned_hosts"], ["openalex.org", "arxiv.org", "wikipedia.org", "api.langsearch.com"])
        self.assertNotIn("evil", second["hold_kinds"])
        self.assertEqual(second["batch"], 8)


class Values(Files):
    def test_values_are_read_in_their_kinds(self):
        plan = self.read("""
[limits]
fetches_per_day = 5        # a comment
batch=2
timezone = Europe/London
[pacing]
min_gap_s = 2.5
jitter = 1
user_agent = generic
[disk]
bulk_floor_gb = 100.5
[breaker]
failure_share = 1
[sources]
web_search = duckduckgo
openalex = off
[lists]
phishing_domains = off
urlhaus_recent = on
refresh_hours = 6
pinned_hosts = Arxiv.org., openalex.org,  wikipedia.org
[scan]
hold_kinds = encrypted, javascript
[judge]
threshold = 0.42
min_chars = 500
[moves]
model_pick = off
[files]
topics = ~/somewhere/topics.txt
""")
        self.assertEqual((plan["fetches_per_day"], plan["batch"], plan["timezone"]), (5, 2, "Europe/London"))
        self.assertEqual((plan["min_gap_s"], plan["jitter"], plan["user_agent"], plan["bulk_floor_gb"], plan["failure_share"]), (2.5, 1, "generic", 100.5, 1))
        self.assertEqual(plan["min_gap_arxiv_s"], 2.5)             # a file that does not name it gets the file's own min_gap_s
        self.assertEqual((plan["web_search"], plan["openalex"], plan["phishing_domains"], plan["urlhaus_recent"], plan["refresh_hours"]), (True, False, False, True, 6))
        self.assertEqual(plan["pinned_hosts"], ["arxiv.org", "openalex.org", "wikipedia.org"])
        self.assertEqual(plan["hold_kinds"], ["encrypted", "javascript"])
        self.assertEqual((plan["threshold"], plan["min_chars"], plan["model_pick"]), (0.42, 500, False))
        self.assertEqual(plan["topics"], os.path.expanduser("~/somewhere/topics.txt"))
        self.assertEqual(plan["blacklist"], os.path.expanduser("~/.config/knowledge-base/crawl-blacklist.txt"))

    def test_a_path_is_expanded_for_the_home_folder_and_not_otherwise_changed(self):
        plan = self.read("[files]\ntopics = /abs/../odd//path/topics.txt\nblacklist = relative/black.txt\nallow = ~other/allow.txt\n")
        self.assertEqual(plan["topics"], "/abs/../odd//path/topics.txt")
        self.assertEqual(plan["blacklist"], "relative/black.txt")
        self.assertEqual(plan["allow"], os.path.expanduser("~other/allow.txt"))

    def test_pdfs_are_off_by_default_and_the_two_keys_are_whole_numbers_in_range(self):
        plan = self.read("")
        self.assertEqual((plan["pdf_max_mb"], plan["tool_rss_mb"]), (0, 2048))
        self.assertEqual(self.read("[pdf]\npdf_max_mb = 20\ntool_rss_mb = 1024\n")["pdf_max_mb"], 20)
        self.assertEqual(self.read("[pdf]\npdf_max_mb = 0\n")["pdf_max_mb"], 0)
        self.assertEqual(self.read("[pdf]\ntool_rss_mb = 64\n")["tool_rss_mb"], 64)
        self.assertEqual(self.read("[pdf]\npdf_max_mb = 200\n")["pdf_max_mb"], 200)                  # the ends of both ranges are in
        self.assertEqual(self.read("[pdf]\ntool_rss_mb = 100000\n")["tool_rss_mb"], 100000)
        for key, bad in (("pdf_max_mb", "-1"), ("pdf_max_mb", "201"), ("pdf_max_mb", "1000"), ("pdf_max_mb", "2.5"), ("pdf_max_mb", "abc"), ("pdf_max_mb", ""), ("tool_rss_mb", "63"), ("tool_rss_mb", "0"),
                         ("tool_rss_mb", "100001"), ("tool_rss_mb", "1.5"), ("tool_rss_mb", "x")):
            with self.subTest(f"{key}={bad}"):
                self.refused(f"[pdf]\n{key} = {bad}\n", "line 2")

    def test_the_window_of_the_idle_time_is_600_seconds_by_default_and_a_whole_number_from_0_to_3600(self):
        self.assertEqual(self.read("")["themes_window_s"], 600)
        for good in (0, 1, 600, 3600):
            self.assertEqual(self.read(f"[idle]\nthemes_window_s = {good}\n")["themes_window_s"], good)
        for bad in ("-1", "3601", "100000", "2.5", "abc", "", "1e3", "600s", "0x10"):
            with self.subTest(bad):
                self.refused(f"[idle]\nthemes_window_s = {bad}\n", "line 2")

    def test_the_long_window_of_a_day_with_no_fetches_left_is_3600_seconds_by_default_and_a_whole_number_from_0_to_3600(self):
        self.assertEqual(self.read("")["themes_window_full_s"], 3600)
        for good in (0, 1, 600, 3600):
            self.assertEqual(self.read(f"[idle]\nthemes_window_full_s = {good}\n")["themes_window_full_s"], good)
            self.assertEqual(self.read(f"[idle]\nthemes_window_full_s = {good}\n")["themes_window_s"], 600)       # the other key is not touched
        for bad in ("-1", "3601", "100000", "2.5", "abc", "", "1e3", "3600s", "0x10", "True", "None"):
            with self.subTest(bad):
                self.refused(f"[idle]\nthemes_window_full_s = {bad}\n", "line 2")

    def test_the_long_window_key_belongs_to_the_idle_section_and_nowhere_else(self):
        for section in ("limits", "pdf", "files", "judge", "breaker"):
            with self.subTest(section):
                self.refused(f"[{section}]\nthemes_window_full_s = 60\n", "line 2")

    def test_the_window_key_belongs_to_the_idle_section_and_nowhere_else(self):
        for section in ("limits", "pdf", "files", "judge"):
            with self.subTest(section):
                self.refused(f"[{section}]\nthemes_window_s = 60\n", "line 2")

    def test_the_two_pdf_keys_belong_to_their_own_section_and_nowhere_else(self):
        for text in ("[limits]\npdf_max_mb = 5\n", "[files]\ntool_rss_mb = 128\n"):
            with self.subTest(text):
                self.refused(text, "line 2")

    def test_the_threshold_is_empty_by_default_and_read_as_a_number_in_range(self):
        self.assertIsNone(self.read("[judge]\nthreshold =\n")["threshold"])
        self.assertIsNone(self.read("[judge]\nthreshold =   # nothing yet\n")["threshold"])
        for good, value in (("0", 0), ("0.5", 0.5), ("-0.25", -0.25), ("1", 1), ("-1", -1)):
            self.assertEqual(self.read(f"[judge]\nthreshold = {good}\n")["threshold"], value)
        for bad in ("abc", "nan", "inf", "1.01", "-1.01", "1e3", "0x1", "0.5.5", "--1", "+0.5 0"):
            with self.subTest(bad):
                self.refused(f"[judge]\nthreshold = {bad}\n", "line 2")

    def test_the_topic_keep_closeness_is_empty_by_default_and_read_as_a_number_from_0_to_1(self):
        self.assertIsNone(self.read("")["topic_keep_closeness"])
        self.assertIsNone(self.read("[judge]\ntopic_keep_closeness =\n")["topic_keep_closeness"])
        for good, value in (("0", 0), ("0.5", 0.5), ("1", 1)):
            self.assertEqual(self.read(f"[judge]\ntopic_keep_closeness = {good}\n")["topic_keep_closeness"], value)
        for bad in ("abc", "nan", "inf", "1.01", "-0.1", "-1", "1e3", "0x1"):
            with self.subTest(bad):
                self.refused(f"[judge]\ntopic_keep_closeness = {bad}\n", "line 2")

    def test_the_topic_floor_closeness_is_empty_by_default_and_read_as_a_number_from_0_to_1(self):
        self.assertIsNone(self.read("")["topic_floor_closeness"])
        self.assertIsNone(self.read("[judge]\ntopic_floor_closeness =\n")["topic_floor_closeness"])
        for good, value in (("0", 0), ("0.45", 0.45), ("1", 1)):
            self.assertEqual(self.read(f"[judge]\ntopic_floor_closeness = {good}\n")["topic_floor_closeness"], value)
        for bad in ("abc", "nan", "inf", "1.01", "-0.1", "-1", "1e3", "0x1"):
            with self.subTest(bad):
                self.refused(f"[judge]\ntopic_floor_closeness = {bad}\n", "line 2")

    def test_the_keys_of_the_shelves_the_system_makes_have_their_starting_values_and_ranges(self):
        plan = self.read("")
        self.assertEqual((plan["shelf_group_min"], plan["shelf_wait_days"], plan["shelf_near"], plan["shelf_group_closeness"]), (3, 30, 0.45, 0.6))
        got = self.read("[shelves]\nshelf_group_min = 5\nshelf_wait_days = 60\nshelf_near = 0.5\nshelf_group_closeness = 0.7\n")
        self.assertEqual((got["shelf_group_min"], got["shelf_wait_days"], got["shelf_near"], got["shelf_group_closeness"]), (5, 60, 0.5, 0.7))
        for key, bad in (("shelf_group_min", "0"), ("shelf_group_min", "1.5"), ("shelf_group_min", "101"), ("shelf_wait_days", "0"), ("shelf_wait_days", "3651"), ("shelf_near", "1.01"), ("shelf_near", "-0.1"),
                         ("shelf_near", "nan"), ("shelf_near", ""), ("shelf_group_closeness", "2"), ("shelf_group_closeness", "")):
            with self.subTest(f"{key} {bad}"):
                self.refused(f"[shelves]\n{key} = {bad}\n", "line 2")
        self.refused("[judge]\nshelf_near = 0.5\n", "line 2")                           # a key in another section than its own

    def test_an_empty_hold_list_means_the_default_and_a_list_may_be_all_the_kinds_the_scan_knows_but_never_the_three_that_do_not_hold(self):
        default = self.read("")["hold_kinds"]
        self.assertEqual(self.read("[scan]\nhold_kinds =\n")["hold_kinds"], default)
        every = [k for k in scan_tool.KINDS if k not in ("script_elements", "event_handlers", "pattern_in_binary_data")]
        self.assertEqual(self.read("[scan]\nhold_kinds = " + ", ".join(every) + "\n")["hold_kinds"], every)
        for bad in ("script_elements", "event_handlers", "pattern_in_binary_data", "encrypted, nonsense", "encrypted,,javascript", ",", "encrypted encrypted", "Encrypted", "encrypted, encrypted"):
            with self.subTest(bad):
                self.refused(f"[scan]\nhold_kinds = {bad}\n", "line 2")

    def test_the_switches_take_on_and_off_in_any_case_and_web_search_also_duckduckgo(self):
        for text, value in (("on", True), ("ON", True), ("Off", False), ("off", False)):
            self.assertEqual(self.read(f"[sources]\narxiv = {text}\n")["arxiv"], value)
        self.assertTrue(self.read("[sources]\nweb_search = DuckDuckGo\n")["web_search"])
        for bad in ("yes", "true", "1", "maybe", "", "on off"):
            with self.subTest(bad):
                self.refused(f"[sources]\narxiv = {bad}\n", "line 2")
        self.refused("[sources]\nopenalex = duckduckgo\n", "line 2")

    def test_the_engine_of_the_web_search_is_duckduckgo_unless_the_plan_says_langsearch_and_no_other_word_is_taken(self):
        self.assertEqual(self.read("")["web_search_engine"], "duckduckgo")
        for word in ("duckduckgo", "langsearch"):
            self.assertEqual(self.read(f"[sources]\nweb_search_engine = {word}\n")["web_search_engine"], word)
        for bad in ("bing", "LangSearch", "on", "off", "", "brave", "langsearch duckduckgo", "langsearch.com"):
            with self.subTest(bad):
                self.refused(f"[sources]\nweb_search_engine = {bad}\n", "line 2")
        self.refused("[limits]\nweb_search_engine = langsearch\n", "line 2")  # a key of the plan in another section than its own is refused
        plan = self.read("[sources]\nweb_search = duckduckgo\n")
        self.assertEqual((plan["web_search"], plan["web_search_engine"]), (True, "duckduckgo"))   # the old word still turns the search on, with the old engine
        plan = self.read("[sources]\nweb_search = on\nweb_search_engine = langsearch\n")
        self.assertEqual((plan["web_search"], plan["web_search_engine"]), (True, "langsearch"))

    def test_web_search_named_duckduckgo_with_the_engine_langsearch_is_a_contradiction_and_is_refused_in_either_order(self):
        self.refused("[sources]\nweb_search = duckduckgo\nweb_search_engine = langsearch\n", "line 3")
        self.refused("[sources]\nweb_search_engine = langsearch\nweb_search = duckduckgo\n", "line 3")
        self.refused("[sources]\nweb_search = DuckDuckGo\nweb_search_engine = langsearch\n", "line 3")
        for fine in ("[sources]\nweb_search = on\nweb_search_engine = langsearch\n", "[sources]\nweb_search = duckduckgo\nweb_search_engine = duckduckgo\n",
                     "[sources]\nweb_search = off\nweb_search_engine = langsearch\n", "[sources]\nweb_search = duckduckgo\n"):
            with self.subTest(fine):
                self.read(fine)

    def test_the_openalex_key_is_a_switch_that_is_off_unless_the_plan_says_on(self):
        self.assertFalse(self.read("")["openalex_key"])
        for text, value in (("on", True), ("ON", True), ("Off", False), ("off", False)):
            self.assertEqual(self.read(f"[sources]\nopenalex_key = {text}\n")["openalex_key"], value)
        for bad in ("yes", "true", "1", "", "duckduckgo", "openalex.key", "on off"):
            with self.subTest(bad):
                self.refused(f"[sources]\nopenalex_key = {bad}\n", "line 2")
        self.refused("[limits]\nopenalex_key = on\n", "line 2")  # a key of the plan in another section than its own is refused

    def test_the_gap_of_arxiv_is_its_own_when_the_file_names_it_and_the_files_min_gap_s_when_it_does_not_in_any_order(self):
        self.assertEqual(self.read("[pacing]\nmin_gap_arxiv_s = 90\nmin_gap_s = 2\n")["min_gap_arxiv_s"], 90)
        self.assertEqual(self.read("[pacing]\nmin_gap_s = 2\nmin_gap_arxiv_s = 90\n")["min_gap_arxiv_s"], 90)
        self.assertEqual(self.read("[pacing]\nmin_gap_arxiv_s = 0\nmin_gap_s = 20\n")["min_gap_arxiv_s"], 0)
        self.assertEqual(self.read("[pacing]\nmin_gap_s = 20\n")["min_gap_arxiv_s"], 20)
        self.assertEqual(self.read("[pacing]\njitter = 3\nmin_gap_s = 20\n")["min_gap_arxiv_s"], 20)
        self.assertEqual(self.read("[limits]\nbatch = 2\n")["min_gap_arxiv_s"], 8)    # neither is named: the default of min_gap_s

    def test_whole_numbers_and_numbers_are_checked_for_kind_and_range(self):
        cases = [("limits", "fetches_per_day", ["abc", "1.5", "-1", "0", "1e3", "10000000000", "10001", "", "0x10", "1_0"]), ("limits", "retries", ["0", "21", "x"]),
                 ("limits", "fetch_timeout_s", ["0", "3601"]), ("pacing", "min_gap_s", ["-1", "3601", "x"]), ("pacing", "min_gap_arxiv_s", ["-1", "3601", "x", ""]), ("pacing", "jitter", ["-0.1", "3601"]), ("disk", "bulk_floor_gb", ["-1", "x", "1e9"]),
                 ("breaker", "failure_share", ["0", "1.01", "-0.5", "x"]), ("breaker", "window", ["0", "1001"]), ("breaker", "model_down_minutes", ["0", "10081"]),
                 ("breaker", "domain_refusals", ["0", "101"]), ("limits", "queued_total", ["0", "1000001"]), ("sources", "wander_share", ["1.5", "-0.1"]), ("judge", "min_chars", ["0", "x", "100001"]),
                 ("lists", "refresh_hours", ["0", "0.5", "8761", "x"]), ("lists", "list_max_mb", ["0", "251"]), ("lists", "urlhaus_keep_days", ["0", "3651"])]
        for section, key, bad_values in cases:
            for bad in bad_values:
                with self.subTest(key=key, bad=bad):
                    self.refused(f"[{section}]\n{key} = {bad}\n", "line 2")

    def test_the_timezone_is_local_or_a_name_the_system_knows(self):
        self.assertEqual(self.read("[limits]\ntimezone = local\n")["timezone"], "local")
        self.assertEqual(self.read("[limits]\ntimezone = America/New_York\n")["timezone"], "America/New_York")
        self.assertEqual(self.read("[limits]\ntimezone = UTC\n")["timezone"], "UTC")
        for bad in ("Mars/Base", "../x", "/etc/localtime", "America/", "LOCAL", "utc ", "a" * 80):
            with self.subTest(bad):
                self.refused(f"[limits]\ntimezone = {bad}\n", "line 2")

    def test_the_user_agent_is_browser_or_generic(self):
        for bad in ("Mozilla/5.0", "honest", ""):
            with self.subTest(bad):
                self.refused(f"[pacing]\nuser_agent = {bad}\n", "line 2")

    def test_the_list_settings_are_those_the_lists_module_takes_and_nothing_wider(self):
        for text in ("phishing_domains_url = http://x.example/list", "phishing_domains_url = ftp://x.example/list", "public_suffix_url =", "pinned_hosts = com", "pinned_hosts = bad host",
                     "pinned_hosts =", "phishing_domains_format = xml", "list_min_share = 1.5", "list_max_change = -0.1", "phishing_domains = maybe"):
            with self.subTest(text):
                self.refused(f"[lists]\n{text}\n", "line 2")

    def test_a_site_named_twice_in_the_pinned_list_is_kept_once_in_its_first_place(self):
        self.assertEqual(self.read("[lists]\npinned_hosts = openalex.org, ARXIV.org, arxiv.org., openalex.org\n")["pinned_hosts"], ["openalex.org", "arxiv.org"])

    def test_the_list_switches_take_only_on_and_off(self):
        for key in ("phishing_domains", "urlhaus_recent"):
            for bad in ("yes", "true", "1", "duckduckgo"):
                with self.subTest(key=key, bad=bad):
                    self.refused(f"[lists]\n{key} = {bad}\n", "line 2")

    def test_the_settings_handed_on_are_copies(self):
        plan = self.read("")
        lists = crawlplan.lists_plan(plan)
        lists["pinned_hosts"].append("evil.example")
        self.assertEqual(plan["pinned_hosts"], ["openalex.org", "arxiv.org", "wikipedia.org", "api.langsearch.com"])
        self.assertEqual(crawlplan.discovery_plan(plan), {key: plan[key] for key in discover.PLAN})

    def test_the_lists_settings_and_the_discovery_settings_can_be_handed_on_as_those_modules_take_them(self):
        plan = self.read(spec_example())
        lists = crawlplan.lists_plan(plan)
        self.assertEqual(set(lists), set(weblists.DEFAULTS))
        self.assertEqual(weblists.check_plan(lists)["refresh_hours"], 12)
        disc = crawlplan.discovery_plan(plan)
        self.assertEqual(set(disc), set(discover.PLAN))
        self.assertEqual(discover.normalize_plan(disc), discover.normalize_plan({}))


class Agreement(Files):
    def test_discoverys_own_reader_and_this_one_agree_on_every_key_both_read(self):
        for path in (FIXTURE, self.write(spec_example(), "spec.txt"),
                     self.write("[limits]\nqueue_low = 7\nqueue_high = 9\nqueries_per_topic = 5\nqueued_total = 99\nqueued_per_domain = 4\n[sources]\nopenalex = off\nweb_search = duckduckgo\nwander_share = 0.5\n"
                                "gap_arxiv_s = 4\nweb_search_per_day = 3\n", "mixed.txt")):
            theirs = discover.read_plan(path)
            ours = crawlplan.read_plan(path)
            self.assertTrue(theirs)
            for key, value in theirs.items():
                self.assertEqual(ours[key], value, (path, key))
                self.assertIs(type(ours[key]), type(value), (path, key))

    def test_the_owners_discovery_file_is_a_valid_plan_with_the_defaults_for_the_runners_keys(self):
        plan = crawlplan.read_plan(FIXTURE)
        self.assertEqual(plan["batch"], 8)
        self.assertFalse(plan["web_search"])
        self.assertEqual(plan["queue_low"], 100)

    def test_a_value_that_discovery_refuses_this_reader_refuses_too(self):
        for text in ("[limits]\nqueue_low = -1\n", "[limits]\nqueue_high = 2001\n", "[sources]\nwander_share = 2\n", "[sources]\ngap_arxiv_s = 3601\n", "[sources]\nopenalex = maybe\n",
                     "[limits]\nqueued_total = x\n", "[sources]\nweb_search_per_day = 1001\n"):
            path = self.write(text, "bad.txt")
            with self.assertRaises(KbError):
                discover.normalize_plan(discover.read_plan(path))      # discovery reads the grammar, and checks the range when it normalises
            with self.assertRaises(KbError):
                crawlplan.read_plan(path)


class Shape(Files):
    def test_a_section_that_is_not_one_of_the_plans_is_refused_alone_or_with_keys(self):
        self.refused("[bogus]\n", "line 1")
        self.refused("[bogus]\nbatch = 1\n", "line 1")
        self.refused("[limits]\nbatch = 1\n[files_extra]\n", "line 3")

    def test_an_unknown_section_or_key_is_refused_and_the_message_does_not_quote_it(self):
        for text in (f"[{CANARY.lower().replace('-', '_')}]\n", "[limits]\nunknown_key = 1\n", f"[limits]\n{CANARY.lower().replace('-', '_')} = 1\n", "[Limits]\nbatch = 1\n", "[]\n", "[limits\nbatch = 1\n"):
            with self.subTest(text[:30]):
                message = self.refused(text, "line")
                self.assertNotIn("unknown_key", message)

    def test_a_key_in_the_wrong_section_is_refused_and_says_which_section_it_belongs_to(self):
        message = self.refused("[sources]\nbatch = 5\n", "line 2", "[limits]")
        self.assertNotIn("batch", message)
        self.refused("[limits]\nopenalex = on\n", "line 2", "[sources]")
        self.refused("[files]\nthreshold = 1\n", "line 2", "[judge]")

    def test_a_key_given_twice_in_a_section_is_refused(self):
        self.refused("[limits]\nbatch = 2\nbatch = 3\n", "line 3")
        self.refused("[limits]\nbatch = 2\n[limits]\nbatch = 3\n", "line 4")

    def test_a_section_may_be_written_twice_if_no_key_is_repeated(self):
        plan = self.read("[limits]\nbatch = 2\n[sources]\narxiv = off\n[limits]\nretries = 5\n")
        self.assertEqual((plan["batch"], plan["retries"], plan["arxiv"]), (2, 5, False))

    def test_a_line_that_is_neither_a_section_nor_a_key_or_comes_before_any_section_is_refused(self):
        for text in ("just some text\n", "batch = 5\n", "[limits]\n= 5\n", "[limits]\nbatch 5\n", "[limits]\nbatch == 5\n", "[limits] # trailing\n x\n", f"[limits]\n{CANARY}\n", "[limits]\n  = \n"):
            with self.subTest(text[:30]):
                self.refused(text, "line")

    def test_comments_blank_lines_a_byte_order_mark_and_other_line_ends_are_taken(self):
        plan = self.read("﻿# first\r\n\r\n[limits]  # the section\r\nbatch = 2 # two\r\n\r\n  retries = 4\r\n")
        self.assertEqual((plan["batch"], plan["retries"]), (2, 4))
        self.assertEqual(self.read("[limits]\rbatch = 3\r")["batch"], 3)

    def test_a_refusal_names_the_line_and_never_quotes_it(self):
        message = self.refused(f"# a comment\n\n[limits]\nbatch = {CANARY}\n", "line 4")
        self.assertNotIn("batch", message)
        message = self.refused(f"[limits]\n{CANARY} = 1\n", "line 2")
        self.assertNotIn(CANARY, message)
        message = self.refused(f"[files]\ntopics = {CANARY}\nblacklist =\n", "line 3")
        self.assertNotIn(CANARY, message)

    def test_a_value_may_not_be_empty_except_for_the_threshold_and_the_hold_list(self):
        for key, section in (("batch", "limits"), ("topics", "files"), ("timezone", "limits"), ("phishing_domains_format", "lists"), ("min_chars", "judge")):
            with self.subTest(key):
                self.refused(f"[{section}]\n{key} =\n", "line 2")

    def test_a_value_may_hold_a_hash_inside_a_path_only_as_a_comment_start(self):
        self.assertEqual(self.read("[files]\ntopics = /a/b # c\n")["topics"], "/a/b")


class FileProblems(Files):
    def test_a_missing_file_a_folder_a_link_a_pipe_and_a_path_that_is_not_a_path_are_refused(self):
        with self.assertRaises(KbError):
            crawlplan.read_plan(os.path.join(self.dir, "missing.txt"))
        os.mkdir(os.path.join(self.dir, "folder"))
        with self.assertRaises(KbError):
            crawlplan.read_plan(os.path.join(self.dir, "folder"))
        real = self.write("[limits]\nbatch = 2\n", "real.txt")
        os.symlink(real, os.path.join(self.dir, "link.txt"))
        with self.assertRaises(KbError):
            crawlplan.read_plan(os.path.join(self.dir, "link.txt"))
        os.mkfifo(os.path.join(self.dir, "pipe.txt"))
        with self.assertRaises(KbError):
            crawlplan.read_plan(os.path.join(self.dir, "pipe.txt"))
        for bad in (None, 5, "", b"x", "a\x00b"):
            with self.subTest(repr(bad)):
                with self.assertRaises(KbError):
                    crawlplan.read_plan(bad)

    def test_a_file_over_64_kib_or_not_utf8_or_with_a_nul_is_refused(self):
        with self.assertRaises(KbError):
            crawlplan.read_plan(self.write("# " + "x" * 70000 + "\n", "big.txt"))
        edge = "# " + "x" * (65536 - 3) + "\n"
        self.assertEqual(len(edge.encode()), 65536)
        crawlplan.read_plan(self.write(edge, "edge.txt"))
        with self.assertRaises(KbError):
            crawlplan.read_plan(self.write(edge + "#", "over.txt"))
        path = os.path.join(self.dir, "latin.txt")
        with open(path, "wb") as f:
            f.write(b"[limits]\nbatch = 2 # caf\xe9\n")
        with self.assertRaises(KbError):
            crawlplan.read_plan(path)
        with self.assertRaises(KbError):
            crawlplan.read_plan(self.write("[limits]\nbatch = 2\x00\n", "nul.txt"))

    def test_the_reader_makes_no_network_request_and_reads_nothing_but_the_one_file(self):
        with open(os.path.join(ENGINE_DIR, "kb", "crawlplan.py"), encoding="utf-8") as f:
            source = f.read()
        for word in ("socket", "urllib.request", "http.client", "subprocess", "webclient", "os.environ", "config.load"):
            self.assertNotIn(word, source, word)


class Days(unittest.TestCase):
    def test_the_day_of_a_time_is_a_day_in_the_plans_zone(self):
        t = datetime.datetime(2026, 11, 16, 3, 30, tzinfo=datetime.timezone.utc)
        self.assertEqual(crawlplan.day_of(t, "UTC"), "2026-11-16")
        self.assertEqual(crawlplan.day_of(t, "America/New_York"), "2026-11-15")      # 22:30 the evening before
        self.assertEqual(crawlplan.day_of(t, "Asia/Tokyo"), "2026-11-16")
        self.assertEqual(crawlplan.day_of(t.replace(hour=15), "Asia/Tokyo"), "2026-11-17")

    def test_a_day_at_a_change_of_clock_has_no_repeat_and_no_gap(self):
        zone = "America/New_York"
        before = datetime.datetime(2026, 3, 8, 6, 59, tzinfo=datetime.timezone.utc)      # 01:59 EST, a minute before the clocks go forward
        after = datetime.datetime(2026, 3, 8, 7, 1, tzinfo=datetime.timezone.utc)        # 03:01 EDT
        self.assertEqual((crawlplan.day_of(before, zone), crawlplan.day_of(after, zone)), ("2026-03-08", "2026-03-08"))
        late = datetime.datetime(2026, 3, 9, 3, 59, tzinfo=datetime.timezone.utc)        # 23:59 EDT the same evening
        later = datetime.datetime(2026, 3, 9, 4, 1, tzinfo=datetime.timezone.utc)        # 00:01 EDT the next day
        self.assertEqual((crawlplan.day_of(late, zone), crawlplan.day_of(later, zone)), ("2026-03-08", "2026-03-09"))
        fall_a = datetime.datetime(2026, 11, 1, 5, 30, tzinfo=datetime.timezone.utc)     # 01:30 EDT, the first of two 01:30
        fall_b = datetime.datetime(2026, 11, 1, 6, 30, tzinfo=datetime.timezone.utc)     # 01:30 EST, the second
        self.assertEqual((crawlplan.day_of(fall_a, zone), crawlplan.day_of(fall_b, zone)), ("2026-11-01", "2026-11-01"))

    def test_the_end_of_a_day_is_the_start_of_the_next_in_the_plans_zone(self):
        utc = datetime.timezone.utc
        t = datetime.datetime(2026, 11, 16, 3, 30, tzinfo=utc)
        self.assertEqual(crawlplan.day_end(t, "UTC"), datetime.datetime(2026, 11, 17, 0, 0, tzinfo=utc))
        self.assertEqual(crawlplan.day_end(t, "America/New_York"), datetime.datetime(2026, 11, 16, 5, 0, tzinfo=utc))       # 00:00 EST of the 16th
        self.assertEqual(crawlplan.day_end(t, "Asia/Tokyo"), datetime.datetime(2026, 11, 16, 15, 0, tzinfo=utc))
        for zone in ("UTC", "America/New_York", "Asia/Tokyo"):
            end = crawlplan.day_end(t, zone)
            self.assertNotEqual(crawlplan.day_of(end - datetime.timedelta(seconds=1), zone), crawlplan.day_of(end, zone))     # the last second of the day, and the first of the next
            self.assertEqual(crawlplan.day_of(end - datetime.timedelta(seconds=1), zone), crawlplan.day_of(t, zone))
        for zone in ("UTC", "America/New_York", "Asia/Tokyo", "local"):
            self.assertIs(crawlplan.day_end(t, zone).tzinfo, datetime.timezone.utc, zone)           # an instant in UTC, so that the arithmetic with the run's clock is on real instants

    def test_the_end_of_a_day_that_has_no_midnight_in_common_with_the_utc_day_and_the_ends_of_a_month_and_a_year(self):
        utc = datetime.timezone.utc
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 11, 30, 23, 59, 59, tzinfo=utc), "UTC"), datetime.datetime(2026, 12, 1, 0, 0, tzinfo=utc))
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 12, 31, 23, 59, 59, tzinfo=utc), "UTC"), datetime.datetime(2027, 1, 1, 0, 0, tzinfo=utc))
        self.assertEqual(crawlplan.day_end(datetime.datetime(2028, 2, 28, 12, 0, tzinfo=utc), "UTC"), datetime.datetime(2028, 2, 29, 0, 0, tzinfo=utc))       # a leap year
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 11, 17, 0, 0, tzinfo=utc), "UTC"), datetime.datetime(2026, 11, 18, 0, 0, tzinfo=utc))       # at the start, the whole day is left

    def test_the_end_of_a_day_of_25_hours_and_of_a_day_of_23_hours(self):
        utc = datetime.timezone.utc
        zone = "America/New_York"
        fall = datetime.datetime(2026, 11, 1, 4, 0, tzinfo=utc)                      # 00:00 EDT, the start of a day of 25 hours
        self.assertEqual(crawlplan.day_end(fall, zone), datetime.datetime(2026, 11, 2, 5, 0, tzinfo=utc))       # 00:00 EST
        self.assertEqual(crawlplan.day_end(fall, zone) - fall, datetime.timedelta(hours=25))
        spring = datetime.datetime(2026, 3, 8, 5, 0, tzinfo=utc)                     # 00:00 EST, the start of a day of 23 hours
        self.assertEqual(crawlplan.day_end(spring, zone), datetime.datetime(2026, 3, 9, 4, 0, tzinfo=utc))       # 00:00 EDT
        self.assertEqual(crawlplan.day_end(spring, zone) - spring, datetime.timedelta(hours=23))

    def test_the_end_of_a_day_in_local_is_the_zone_of_the_machine_with_its_changes_of_clock(self):
        utc = datetime.timezone.utc
        saved = os.environ.get("TZ")
        self.addCleanup(lambda: (os.environ.pop("TZ", None) if saved is None else os.environ.__setitem__("TZ", saved), time.tzset()))
        os.environ["TZ"] = "America/New_York"
        time.tzset()
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 11, 20, 3, 0, tzinfo=utc), "local"), datetime.datetime(2026, 11, 20, 5, 0, tzinfo=utc))       # 22:00 EST of the 19th: the day ends at 00:00 EST of the 20th (05:00Z)
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 11, 1, 4, 0, tzinfo=utc), "local") - datetime.datetime(2026, 11, 1, 4, 0, tzinfo=utc), datetime.timedelta(hours=25))
        os.environ["TZ"] = "Asia/Tokyo"
        time.tzset()
        self.assertEqual(crawlplan.day_end(datetime.datetime(2026, 11, 16, 3, 30, tzinfo=utc), "local"), datetime.datetime(2026, 11, 16, 15, 0, tzinfo=utc))

    def test_local_is_the_zone_of_the_machine(self):
        t = datetime.datetime(2026, 11, 16, 3, 30, tzinfo=datetime.timezone.utc)
        saved = os.environ.get("TZ")
        self.addCleanup(lambda: (os.environ.pop("TZ", None) if saved is None else os.environ.__setitem__("TZ", saved), time.tzset()))
        os.environ["TZ"] = "America/Los_Angeles"
        time.tzset()
        self.assertEqual(crawlplan.day_of(t, "local"), "2026-11-15")
        os.environ["TZ"] = "Asia/Tokyo"
        time.tzset()
        self.assertEqual(crawlplan.day_of(t, "local"), "2026-11-16")

    def test_the_end_of_a_day_refuses_a_time_without_a_zone_and_a_zone_that_is_not_known_as_the_day_does(self):
        with self.assertRaises(KbError):
            crawlplan.day_end(datetime.datetime(2026, 11, 16, 3, 30), "UTC")
        with self.assertRaises(KbError):
            crawlplan.day_end(datetime.datetime(2026, 11, 16, 3, 30, tzinfo=datetime.timezone.utc), "Mars/Olympus")
        with self.assertRaises(KbError):
            crawlplan.day_end("2026-11-16", "UTC")

    def test_a_time_without_a_zone_or_a_zone_that_is_not_known_is_refused(self):
        with self.assertRaises(KbError):
            crawlplan.day_of(datetime.datetime(2026, 11, 16), "UTC")
        with self.assertRaises(KbError):
            crawlplan.day_of("2026-11-16", "UTC")
        with self.assertRaises(KbError):
            crawlplan.day_of(datetime.datetime(2026, 11, 16, tzinfo=datetime.timezone.utc), "Mars/Base")


class AgentKeys(Files):
    """The bound of the agent topics in the plan (plan `2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment C)."""

    def test_the_keys_are_read_in_their_section(self):
        plan = self.read("[agents]\nseed_share = 0.3\n"
                         "agent_topics_expiry_days = 60\nagent_topics_weight = 3\nbacklog_days = 4\nstart_rate = 6\nrate_window_days = 21\n"
                         "max_outstanding = 40\nmax_per_project = 20\nmax_live = 80\n")
        # the bound of 2026-12-05 (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment B): the backlog, not the period
        self.assertEqual(crawlplan.agent_bound(plan), {"expiry_days": 60, "backlog_days": 4, "start_rate": 6, "rate_window_days": 21,
                                                       "max_outstanding": 40, "max_per_project": 20, "max_live": 80})
        self.assertEqual((plan["seed_share"], plan["agent_topics_weight"]), (0.3, 3))
        self.assertEqual(crawlplan.discovery_plan(plan)["seed_share"], 0.3)

    def test_a_bad_value_of_each_key_is_refused(self):
        for key, value in (("seed_share", "1.5"), ("seed_share", "x"), ("agent_topics_expiry_days", "0"), ("agent_topics_expiry_days", "366"), ("agent_topics_weight", "0"),
                           ("agent_topics_weight", "1000000")):
            with self.subTest(key=key, value=value):
                with self.assertRaises(KbError):
                    self.read(f"[agents]\n{key} = {value}\n")

    def test_a_key_in_another_section_is_refused(self):
        with self.assertRaises(KbError):
            self.read("[limits]\nseed_share = 0.1\n")

    def test_no_new_key_clashes_with_an_old_one(self):
        names = [k for k in crawlplan.PLAN if k.startswith("agent_topics_")]
        self.assertEqual(len(names), 2)
        self.assertTrue(all(crawlplan.PLAN[k][0] == "agents" for k in names))
        self.assertEqual(len(set(crawlplan.PLAN)), len(crawlplan.PLAN))


class WorkRequestKeys(Files):
    """The bounds of the requests for one specific work (plan `2026-12-17-let-an-agent-ask-for-one-specific-paper`, increment B)."""

    def test_the_keys_are_read_and_are_the_bound(self):
        plan = self.read("[agents]\nrequests_per_day = 4\nrequest_lookups_per_day = 12\nrequests_open = 7\n")
        self.assertEqual(crawlplan.work_bound(plan), {"requests_per_day": 4, "request_lookups_per_day": 12, "requests_open": 7})
        self.assertEqual(crawlplan.work_bound(self.read("")), {"requests_per_day": 10, "request_lookups_per_day": 30, "requests_open": 30})

    def test_a_bad_value_or_section_is_refused(self):
        for text in ("[agents]\nrequests_per_day = 0\n", "[agents]\nrequests_per_day = 101\n", "[agents]\nrequest_lookups_per_day = 0\n",
                     "[agents]\nrequest_lookups_per_day = 1001\n", "[agents]\nrequests_open = 0\n", "[agents]\nrequests_open = 1001\n",
                     "[limits]\nrequests_per_day = 10\n"):
            with self.subTest(text=text), self.assertRaises(KbError):
                self.read(text)


class RequestKeys(Files):
    """The keys of the small queue and of serving a request (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment A;
    `docs/specs/crawl-topics.md`, the table of keys)."""

    TEXT = ("[limits]\nqueue_low = 4\nqueue_high = 40\nmax_pages = 7\n"
            "[agents]\nseed_share = 0.3\nbacklog_days = 2\nstart_rate = 8\nrate_window_days = 21\nmax_outstanding = 12\nmax_per_project = 6\nmax_live = 24\n"
            "test_questions = 4\nloaded_closeness = 0.65\nunserved_after = 5\n")

    def test_the_keys_are_read_in_their_sections(self):
        plan = self.read(self.TEXT)
        got = {key: plan[key] for key in ("queue_low", "queue_high", "max_pages", "seed_share", "backlog_days", "start_rate", "rate_window_days",
                                          "max_outstanding", "max_per_project", "max_live", "test_questions", "loaded_closeness", "unserved_after")}
        self.assertEqual(got, {"queue_low": 4, "queue_high": 40, "max_pages": 7, "seed_share": 0.3, "backlog_days": 2, "start_rate": 8,
                               "rate_window_days": 21, "max_outstanding": 12, "max_per_project": 6, "max_live": 24, "test_questions": 4,
                               "loaded_closeness": 0.65, "unserved_after": 5})

    def test_discovery_gets_the_keys_of_the_refill(self):
        disc = crawlplan.discovery_plan(self.read(self.TEXT))
        self.assertEqual((disc["queue_high"], disc["max_pages"], disc["seed_share"]), (40, 7, 0.3))

    def test_a_bad_value_of_each_key_is_refused(self):
        for section, key, value in (("limits", "queue_high", "0"), ("limits", "queue_high", "2001"), ("limits", "max_pages", "0"),
                                    ("limits", "max_pages", "101"), ("agents", "seed_share", "1.5"), ("agents", "seed_share", "x"),
                                    ("agents", "backlog_days", "0"), ("agents", "backlog_days", "366"), ("agents", "start_rate", "0"),
                                    ("agents", "start_rate", "1001"), ("agents", "rate_window_days", "0"), ("agents", "rate_window_days", "366"),
                                    ("agents", "max_outstanding", "0"), ("agents", "max_outstanding", "1001"), ("agents", "max_per_project", "0"),
                                    ("agents", "max_live", "0"), ("agents", "max_live", "10001"), ("agents", "test_questions", "0"),
                                    ("agents", "test_questions", "11"), ("agents", "loaded_closeness", "0"), ("agents", "loaded_closeness", "1.1"),
                                    ("agents", "unserved_after", "0"), ("agents", "unserved_after", "101")):
            with self.subTest(key=key, value=value):
                with self.assertRaises(KbError):
                    self.read(f"[{section}]\n{key} = {value}\n")

    def test_a_key_in_another_section_is_refused(self):
        for text in ("[agents]\nqueue_high = 30\n", "[limits]\nmax_live = 60\n", "[sources]\nseed_share = 0.2\n"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    self.read(text)

    def test_a_queue_low_over_the_queue_high_is_refused_and_named(self):
        message = self.refused("[limits]\nqueue_low = 31\n", "queue_low", "queue_high")
        self.assertIn("31", message)
        self.refused("[limits]\nqueue_low = 50\nqueue_high = 40\n", "queue_low", "queue_high")
        self.assertEqual(self.read("[limits]\nqueue_low = 40\nqueue_high = 40\n")["queue_low"], 40)

    def test_the_markdown_searches_words_and_domains_are_read_as_discovery_reads_them(self):
        # plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment E
        text = "[sources]\nweb_search_markdown_share = 0.2\nweb_search_markdown_words = markdown docs\nweb_search_markdown_domains = raw.githubusercontent.com, docs.example.org\n"
        plan = self.read(text)
        self.assertEqual((plan["web_search_markdown_share"], plan["web_search_markdown_words"], plan["web_search_markdown_domains"]),
                         (0.2, ["markdown", "docs"], ["raw.githubusercontent.com", "docs.example.org"]))
        self.assertEqual(discover.read_plan(self.write(text, "md.txt"))["web_search_markdown_words"], plan["web_search_markdown_words"])
        for bad in ("web_search_markdown_words = a b c d", "web_search_markdown_words = site:x", "web_search_markdown_domains = Raw.example.org",
                    "web_search_markdown_domains = x.org/p", "web_search_markdown_share = 1.5"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.read("[sources]\n" + bad + "\n")

    def test_github_on_with_no_repository_archive_is_refused_and_named(self):
        # plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment D: every row GitHub gives is a repository
        self.refused("[sources]\ngithub = on\n", "github", "repo_max_mb")
        self.refused("[repository]\nrepo_max_mb = 0\n[sources]\ngithub = on\n", "github", "repo_max_mb")
        plan = self.read("[sources]\ngithub = on\ngithub_min_stars = 50\n[repository]\nrepo_max_mb = 25\n")
        self.assertEqual((plan["github"], plan["github_min_stars"], plan["repo_max_mb"]), (True, 50, 25))
        self.assertFalse(self.read("[sources]\ngithub = off\n")["github"])

    def test_a_max_live_under_the_max_outstanding_is_refused_and_named(self):
        self.refused("[agents]\nmax_live = 29\n", "max_live", "max_outstanding")
        self.assertEqual(self.read("[agents]\nmax_outstanding = 10\nmax_live = 10\n")["max_live"], 10)

    def test_each_retired_key_is_refused_with_its_successors_names(self):
        # plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment F; `docs/specs/crawl-topics.md`, acceptance 6
        for section, key, successors in (("agents", "agent_topics_per_period", ("backlog_days", "max_outstanding")),
                                         ("agents", "agent_topics_period_days", ("backlog_days", "max_outstanding")),
                                         ("agents", "agent_topics_share", ("seed_share",)),
                                         ("limits", "discover_target", ("queue_high",))):
            with self.subTest(key=key):
                self.refused(f"[{section}]\n{key} = 1\n", key, "no longer", *successors)
                self.refused(f"[sources]\n{key} = 1\n", key, *successors)      # in any section
                self.assertNotIn(key, crawlplan.PLAN)


class DecayKeys(Files):
    """The decay of topic weights in the plan (increment D)."""

    def test_the_keys_are_read_in_their_section(self):
        plan = self.read("[decay]\ndecay_window = 20\ndecay_threshold = 0.9\ndecay_floor = 0.5\n")
        self.assertEqual(crawlplan.decay_settings(plan), {"window": 20, "threshold": 0.9, "floor": 0.5})

    def test_a_bad_value_of_each_key_is_refused(self):
        for key, value in (("decay_window", "0"), ("decay_window", "1001"), ("decay_threshold", "1.5"), ("decay_threshold", "x"),
                           ("decay_floor", "0"), ("decay_floor", "1.1")):
            with self.subTest(key=key, value=value):
                with self.assertRaises(KbError):
                    self.read(f"[decay]\n{key} = {value}\n")



class FetchersKey(unittest.TestCase):
    """The key that turns a fetcher on (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Increment B)."""

    def registry(self):
        from kb import fetchers
        from kb.fetchers import web
        return (fetchers.Fetcher(name="site-api", claim=lambda a: None, call=None, named_only=True),
                fetchers.Fetcher(name="other-api", claim=lambda a: None, call=None, named_only=True), web.FETCHER)

    def test_the_key_is_empty_by_default_and_may_be_empty(self):
        self.assertEqual(crawlplan.defaults()["fetchers"], [])
        self.assertEqual(crawlplan.parse_plan("[fetchers]\nfetchers =\n")["fetchers"], [])

    def test_a_name_must_be_a_fetcher_taken_only_when_named(self):
        from kb import fetchers
        for raw in ("web", "arxiv", "nothing", "site-api,", "Site-Api"):
            with self.subTest(raw):
                with mock.patch.object(fetchers, "registry", self.registry):
                    with self.assertRaises(KbError):
                        crawlplan.parse_plan(f"[fetchers]\nfetchers = {raw}\n")
        with self.assertRaises(KbError):                                       # today no fetcher is named only, so no name is taken
            crawlplan.parse_plan("[fetchers]\nfetchers = site-api\n")

    def test_names_are_kept_once_each_in_order(self):
        from kb import fetchers
        with mock.patch.object(fetchers, "registry", self.registry):
            self.assertEqual(crawlplan.parse_plan("[fetchers]\nfetchers = other-api, site-api\n")["fetchers"], ["other-api", "site-api"])
            with self.assertRaises(KbError):
                crawlplan.parse_plan("[fetchers]\nfetchers = site-api, site-api\n")


if __name__ == "__main__":
    unittest.main()
