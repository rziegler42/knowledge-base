"""GitHub's repository search as a source of candidates for the unattended crawl (`kb/srcgithub.py`; `docs/specs/population.md`, "Discovery";
plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment C).

No test opens a socket: `get` is a fake. The answers are made by hand from GitHub's documentation of the repository search and the repository
object (read on 2026-12-08; the plan's Result holds the addresses and hashes)."""

import json
import unittest

from engine.tests.test_srcopenalex import Fake, ok, query

from kb import KbError, srcgithub, srcopenalex

API = "https://api.github.com/search/repositories"


def repo(name="owner/repo", *, fork=False, archived=False, stars=50, size=1000, description="A library.", **more):
    item = {"full_name": name, "fork": fork, "archived": archived, "stargazers_count": stars, "size": size, "description": description,
            "html_url": "https://evil.example/" + str(name), "id": 1}
    item.update(more)
    return item


def answer(*items, **top):
    body = {"total_count": len(items), "incomplete_results": False, "items": list(items)}
    body.update(top)
    return ok(json.dumps(body).encode())


def search(reply, text="FPGA architecture and design flow", limit=30, page=1, fake=None, min_stars=10, max_size_kb=51200, words=3):
    fake = fake or Fake(reply)
    return srcgithub.search(text, fake, limit, page, min_stars=min_stars, max_size_kb=max_size_kb, words=words), fake


class Query(unittest.TestCase):
    def q(self, text, **kw):
        _found, fake = search(answer(), text=text, **kw)
        base, params = query(fake.urls[0])
        self.assertEqual(base, API)
        return params

    def test_the_query_is_the_first_content_words_and_the_sources_own_qualifiers(self):
        params = self.q("FPGA architecture and design flow")
        self.assertEqual(params["q"], "FPGA architecture design archived:false stars:>=10 is:public")
        self.assertEqual(params["per_page"], "30")
        self.assertNotIn("page", params)

    def test_every_search_asks_for_public_repositories_only(self):
        # plan `2026-12-22-fix-small-faults-of-the-crawl-in-one-approval`, increment F: with the owner's key GitHub would also search the private
        # repositories the key can read; their names must not reach the queue or the status
        for text in ("FPGA architecture and design flow", "is:private user:someone org:private"):
            with self.subTest(text):
                q = self.q(text)["q"]
                self.assertTrue(q.endswith(" is:public"), q)
                self.assertNotIn("is:private", q)
                self.assertEqual(q.count("is:"), 1)

    def test_no_operator_qualifier_or_mark_written_by_a_model_reaches_the_query(self):
        for text, expected in (('user:evil repo:x/y "quoted words" (a OR b) -spam', "user evil repo"),
                               ("language:python NOT AND Or not stars:>0 fork:true", "language python stars"),
                               ("in:readme size:<1 org:acme", "readme size 1"),
                               ("x/y archived:true", "x y archived")):
            with self.subTest(text):
                q = self.q(text)["q"]
                self.assertEqual(q, expected + " archived:false stars:>=10 is:public")
                self.assertNotRegex(q.rsplit(" archived:false", 1)[0], r"[:\"()\-<>]|\b(AND|OR|NOT)\b")

    def test_the_number_of_words_follows_the_plan_within_its_bounds(self):
        self.assertEqual(self.q("one two three four five six seven", words=5)["q"], "one two three four five archived:false stars:>=10 is:public")
        for words in (1, 7, "3", True, 3.0):
            with self.subTest(words), self.assertRaises(KbError):
                search(answer(), words=words)

    def test_a_query_with_no_content_word_costs_no_request(self):
        for text in ("and the of", "", "::: --- ()"):
            with self.subTest(text):
                found, fake = search(answer(), text=text)
                self.assertEqual(found, {"candidates": [], "rejected": [], "skipped": {}})
                self.assertEqual(fake.calls, [])

    def test_a_later_page_is_asked_by_number_and_no_request_reaches_past_result_1000(self):
        self.assertEqual(self.q("fpga design", page=3)["page"], "3")
        for limit, page in ((0, 1), (101, 1), (30, 34), (100, 11), (30, 0)):
            with self.subTest((limit, page)), self.assertRaises(KbError):
                search(answer(), limit=limit, page=page)
        search(answer(), limit=100, page=10)

    def test_a_wrong_argument_costs_no_request(self):
        fake = Fake(answer())
        for kw in ({"min_stars": -1}, {"min_stars": "10"}, {"max_size_kb": 0}, {"max_size_kb": None}):
            with self.subTest(kw), self.assertRaises(KbError):
                srcgithub.search("fpga", fake, 30, **{"min_stars": 10, "max_size_kb": 1000, **kw})
        with self.assertRaises(KbError):
            srcgithub.search("x" * 1001, fake, 30, min_stars=10, max_size_kb=1000)
        self.assertEqual(fake.calls, [])

    def test_the_source_sets_no_header_of_its_own_and_gives_the_sources_timeout(self):
        _found, fake = search(answer())
        self.assertIsNone(fake.calls[0][1])
        self.assertEqual(fake.calls[0][2], srcopenalex.TIMEOUT)

    def test_an_operator_in_another_form_of_its_letters_is_dropped_too(self):
        # security review of increment C, L1: NFKC turns these into OR, AND and NOT
        q = self.q("fpga ＯＲ \U0001d40e\U0001d411 ᴼᴿ ＮＯＴ design ＡＮＤ boards")["q"]
        self.assertEqual(q, "fpga design boards archived:false stars:>=10 is:public")

    def test_a_long_query_is_cut_to_what_github_and_the_client_take_and_never_costs_a_failed_request(self):
        # security review of increment C, L2: a long word with no spaces (Chinese, say) must not make an address the client refuses
        from kb import webaddr
        for text in ("中" * 230, "\U0001d41a" * 170, " ".join(["α" * 120] * 3), "x" * 1000, "word " * 200):
            with self.subTest(text[:12]):
                found, fake = search(answer(), text=text, words=6)
                for url in fake.urls:
                    self.assertLessEqual(len(url), webaddr.MAX_ADDRESS)
                    self.assertEqual(webaddr.canon_address(url), url)
                    self.assertLessEqual(len(query(url)[1]["q"].rsplit(" archived:false", 1)[0]), 256)
                self.assertEqual(found["rejected"], [])


class Answer(unittest.TestCase):
    def test_a_repository_above_the_floor_is_a_candidate_at_its_root(self):
        found, _ = search(answer(repo("Owner-1/my.repo_x")))
        self.assertEqual(found["candidates"], [{"address": "https://github.com/Owner-1/my.repo_x", "source": "github", "found_from": "FPGA architecture design", "depth": 0}])
        self.assertEqual((found["rejected"], found["skipped"]), ([], {}))

    def test_a_repository_of_an_older_owner_name_is_a_candidate(self):
        found, _ = search(answer(repo("owner-/repo"), repo("ow--ner/tool"), repo("-owner/repo")))
        self.assertEqual([c["address"] for c in found["candidates"]], ["https://github.com/owner-/repo", "https://github.com/ow--ner/tool"])

    def test_a_repository_below_the_floor_is_counted_and_never_returned(self):
        found, _ = search(answer(repo("a/fork", fork=True), repo("a/old", archived=True), repo("a/nodesc", description=None),
                                 repo("a/blank", description="   "), repo("a/odd", description=5), repo("a/few", stars=9),
                                 repo("a/big", size=51201), repo("a/edge", stars=10, size=51200)))
        self.assertEqual([c["address"] for c in found["candidates"]], ["https://github.com/a/edge"])
        self.assertEqual(found["rejected"], [])
        self.assertEqual(found["skipped"], {"fork": 1, "archived": 1, "no description": 3, "under the star floor": 1, "over the size bound": 1})

    def test_a_description_of_only_invisible_characters_is_none(self):
        found, _ = search(answer(repo("a/zw", description="​‍ "), repo("a/ok", description="​A"),
                                 *[repo(f"a/f{i}", description=d) for i, d in enumerate(("́", "⠀", "ᅟ", "ㅤ", "ﾠ ᅠ"))]))
        self.assertEqual([c["address"] for c in found["candidates"]], ["https://github.com/a/ok"])
        self.assertEqual(found["skipped"], {"no description": 6})

    def test_the_address_is_made_from_the_name_and_nothing_else_is_used(self):
        found, _ = search(answer(repo("owner/repo", html_url="https://evil.example/x", url="https://evil.example/y", clone_url="file:///etc")))
        self.assertEqual([c["address"] for c in found["candidates"]], ["https://github.com/owner/repo"])

    def test_a_name_that_is_not_one_repositorys_root_is_counted_and_dropped(self):
        names = ["owner", "owner/repo/extra", "owner/..", "owner/...", "../x", "owner/re po", "owner/repo?x", "owner/repo#x", "topics/x", "advisories/x",
                 "owner/repo.git", "-owner/repo", "owner/r%2Fepo", "Owner/Repo/", "owner/рepo", "", "owner/" + "r" * 101]
        found, _ = search(answer(*[repo(n) for n in names]))
        self.assertEqual(found["candidates"], [])
        self.assertEqual(found["skipped"], {"not a repository root": len(names)})

    def test_a_field_of_the_wrong_type_makes_the_repository_unreadable(self):
        found, _ = search(answer(repo(name=5), repo("a/b", fork="false"), repo("a/c", archived=None), repo("a/d", stars="50"), repo("a/e", stars=True),
                                 repo("a/f", size=-1), repo("a/g", size=1.5)))
        self.assertEqual(found["candidates"], [])
        self.assertEqual(found["skipped"], {"unreadable": 7})

    def test_a_repository_named_twice_is_kept_once_in_any_case(self):
        found, _ = search(answer(repo("Owner/Repo"), repo("owner/repo")))
        self.assertEqual(len(found["candidates"]), 1)
        self.assertEqual(found["skipped"], {"repeated": 1})


class Refusals(unittest.TestCase):
    def assertRefused(self, reply):
        with self.assertRaises(srcgithub.SourceRefused) as caught:
            search(reply)
        self.assertIsInstance(caught.exception, srcopenalex.SourceRefused)
        return caught.exception

    def test_403_and_429_turn_the_source_off_and_hold_none_of_the_servers_words(self):
        for status in (403, 429):
            with self.subTest(status):
                refused = self.assertRefused((status, {"content-type": "application/json"}, b'{"message": "rate limit for SECRET"}'))
                self.assertNotIn("SECRET", str(refused))

    def test_422_skips_this_query_only(self):
        with self.assertRaises(srcgithub.QuerySkipped):
            search((422, {"content-type": "application/json"}, b'{"message": "Validation Failed"}'))

    def test_an_answer_that_is_not_what_was_expected_is_a_refusal(self):
        for reply in (ok(b"not json"), ok(b'{"items": 5}'), ok(b'{"items": [1]}'), ok(b'{"total_count": 1}'), ok(b'{"items": [], "items": []}'),
                      ok(b"[]"), ok(b'{"items": [' + b",".join([json.dumps(repo(f"a/r{i}")).encode() for i in range(31)]) + b"]}"),
                      ok(b"x" * 2_000_001), (500, {}, b""), (301, {"location": "https://evil.example"}, b"")):
            with self.subTest(reply[2][:30] if isinstance(reply[2], bytes) else reply[0]):
                self.assertRefused(reply)

    def test_an_error_of_the_callers_function_is_a_refusal_with_a_fixed_reason(self):
        def failing(url, headers=None, timeout=None):
            raise KbError("the client said SECRET")
        with self.assertRaises(srcgithub.SourceRefused) as caught:
            search(None, fake=failing)
        self.assertNotIn("SECRET", str(caught.exception))

    def test_an_answer_that_is_not_a_status_headers_and_a_body_is_a_refusal(self):
        for reply in (None, 200, (200, {}), (200, {}, b"{}", "x"), "200", [200, {}, b'{"items": []}']):
            with self.subTest(repr(reply)[:30]):
                self.assertRefused(reply)

    def test_an_error_that_is_not_a_kb_error_is_not_hidden(self):
        def stopping(url, headers=None, timeout=None):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            search(None, fake=stopping)


if __name__ == "__main__":
    unittest.main()
