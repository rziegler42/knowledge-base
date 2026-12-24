"""A GitHub repository taken at a commit (the plan `2026-12-07-take-text-markdown-and-git-repositories-from-the-web`, Increment C): the address check, the archive request with its own types, the pin from
the final address, and the book of the kind `repository` with its archive `repo.tar.gz`. The network is the fake server of `test_webclient`; `_tls_wrap` passes the socket through, so the https
addresses of GitHub reach it."""
import gzip
import hashlib
import io
import tarfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests.test_store import StoreCase
from engine.tests.test_webclient import Net, reply

from kb import KbError, identity, stages, webclient

COMMIT = "0123456789abcdef0123456789abcdef01234567"


def archive(top="repo-" + COMMIT, files=(("README.md", b"# A repository\n\nIt does things.\n"),)):
    """A small archive shaped like GitHub's: a pax global header, one top folder and its files."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT, pax_headers={"comment": COMMIT}) as tar:
        folder = tarfile.TarInfo(top)
        folder.type = tarfile.DIRTYPE
        tar.addfile(folder)
        for name, data in files:
            info = tarfile.TarInfo(f"{top}/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return gzip.compress(raw.getvalue())


ARCHIVE = archive()


def capture_repo():
    from kb import capture_repo as module
    return module


class Root(unittest.TestCase):
    def test_only_the_exact_root_of_a_github_repository_is_one(self):
        root = capture_repo().root
        self.assertEqual(root("https://github.com/Owner-1/my.repo_x"), ("Owner-1", "my.repo_x"))
        self.assertEqual(root("https://github.com/owner/repo/"), ("owner", "repo"))
        for address in ("https://github.com/owner", "https://github.com/owner/repo/tree/main", "https://github.com/owner/repo/blob/main/README.md", "https://github.com/owner/repo?tab=readme",
                        "http://github.com/owner/repo", "https://www.github.com/owner/repo", "https://gist.github.com/owner/repo", "https://github.com.evil.example/owner/repo",
                        "https://github.com/-owner/repo", "https://github.com/" + "o" * 40 + "/repo",
                        "https://github.com/owner/.", "https://github.com/owner/..", "https://github.com/owner/" + "r" * 101, "https://github.com/owner/re%2Fpo", "https://github.com/owner/re po",
                        "https://github.com/topics/python", "https://github.com/orgs/owner", "https://github.com/features/actions", "https://github.com/sponsors/owner", "https://github.com/owner/repo.git",
                        "https://github.com:8443/owner/repo", "not an address", ""):
            with self.subTest(address):
                self.assertIsNone(root(address))

    def test_an_older_owner_name_with_a_hyphen_at_the_end_or_two_in_a_row_is_a_root(self):
        # GitHub kept names made before its current rule: a hyphen at the end, or two in a row
        root = capture_repo().root
        self.assertEqual(root("https://github.com/owner-/repo"), ("owner-", "repo"))
        self.assertEqual(root("https://github.com/ow--ner/repo"), ("ow--ner", "repo"))
        self.assertEqual(root("https://github.com/a-/repo/"), ("a-", "repo"))
        self.assertIsNone(root("https://github.com/-owner/repo"))                      # never a hyphen first
        self.assertEqual(capture_repo().repository_key("Ow--ner-", "Repo"), "https://github.com/ow--ner-/repo")

    def test_the_archive_hops_of_an_older_owner_name_are_checked_as_any_other(self):
        mod = capture_repo()
        commit = "b" * 40
        for owner in ("owner-", "ow--ner"):
            with self.subTest(owner):
                self.assertTrue(mod._is_request(f"https://github.com/{owner}/repo/archive/HEAD.tar.gz", owner, "repo"))
                self.assertEqual(mod.pinned(f"https://codeload.github.com/{owner}/repo/tar.gz/{commit}", owner, "repo"), commit)
                self.assertIsNone(mod.pinned(f"https://codeload.github.com/other/repo/tar.gz/{commit}", owner, "repo"))     # the hop names the same repository
                self.assertFalse(mod._is_request("https://github.com/-owner/repo/archive/HEAD.tar.gz", "-owner", "repo"))

    def test_a_root_must_be_in_its_canonical_form_and_name_a_real_repository(self):
        # plan 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic, increment B: the search builds addresses from names
        root = capture_repo().root
        for address in ("https://github.com/owner/...", "https://github.com/owner/....", " https://github.com/owner/repo", "https://github.com/owner/repo\n",
                        "https://github.com/owner/repo?", "https://github.com/owner/repo#", "https://github.com/owner/repo/?", "https://GitHub.com/owner/repo",
                        "HTTPS://github.com/owner/repo", "https://github.com/advisories/GHSA-x", "https://github.com/copilot/chat", "https://github.com/Advisories/x"):
            with self.subTest(address):
                self.assertIsNone(root(address))
        self.assertIsNone(root("https://github.com/models/x"))
        self.assertEqual(root("https://github.com/owner/repo/"), ("owner", "repo"))     # one trailing slash stays a root (population.md, Safeguards)
        self.assertEqual(root("https://github.com/owner/.repo"), ("owner", ".repo"))    # a name with a dot and a letter is a real name
        self.assertEqual(root("https://github.com/owner/a..b"), ("owner", "a..b"))

    def test_the_hop_checks_take_only_an_address_in_its_canonical_form(self):
        # a hop is checked by the client after it canonicalises it; the checks do not rely on that (security review of increment B, Low)
        mod = capture_repo()
        commit = "a" * 40
        self.assertEqual(mod.pinned(f"https://codeload.github.com/owner/repo/tar.gz/{commit}", "owner", "repo"), commit)
        self.assertTrue(mod._is_request("https://github.com/owner/repo/archive/HEAD.tar.gz", "owner", "repo"))
        for bad in (f"https://codeload.github.com/ow\tner/repo/tar.gz/{commit}", f"https://codeload.github.com/owner/repo/tar.gz/{commit}\n",
                    f" https://codeload.github.com/owner/repo/tar.gz/{commit}", f"https://codeload.github.com/owner/repo/tar.gz/{commit}?"):
            with self.subTest(bad):
                self.assertIsNone(mod.pinned(bad, "owner", "repo"))
        for bad in ("https://github.com/ow\tner/repo/archive/HEAD.tar.gz", "https://github.com/owner/repo/archive/HEAD.tar.gz\r",
                    "https://github.com/owner/repo/archive/HEAD.tar.gz#", "https://GitHub.com/owner/repo/archive/HEAD.tar.gz"):
            with self.subTest(bad):
                self.assertFalse(mod._is_request(bad, "owner", "repo"))

    def test_the_identity_key_is_the_root_in_lower_case(self):
        self.assertEqual(capture_repo().repository_key("Owner", "Repo"), "https://github.com/owner/repo")


class Capture(StoreCase, Net):
    def setUp(self):
        StoreCase.setUp(self)
        Net.setUp(self)
        self.ident = identity.Identity(self.index)
        for host in ("github.com", "codeload.github.com", "evil.example"):
            self.dns[host] = ["93.184.216.34"]
        tls = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)
        tls.start()
        self.addCleanup(tls.stop)
        self.checked = []

    def serve(self, owner="Owner", repo="Repo", commit=COMMIT, body=ARCHIVE, ctype="application/x-gzip", location=None):
        self.srv.routes[f"/{owner}/{repo}/archive/HEAD.tar.gz"] = reply(302, headers=[("Location", location or f"https://codeload.github.com/{owner}/{repo}/tar.gz/{commit}")], body=b"", ctype="text/html")
        self.srv.routes[f"/{owner}/{repo}/tar.gz/{commit}"] = reply(200, body=body, ctype=ctype, length=False)

    def policy(self, **kw):
        def check(address):
            self.checked.append(address)
            return None
        kw.setdefault("check", check)
        return Net.policy(self, **kw)

    def take(self, address="https://github.com/Owner/Repo", max_bytes=1_000_000, **kw):
        kw.setdefault("policy", self.policy())
        return capture_repo().capture(self.store, self.ident, address, max_bytes=max_bytes, timeout=3, total_timeout=10, auto_filed=True, **kw)

    def test_a_repository_is_filed_as_its_archive_at_the_commit_github_names(self):
        self.serve()
        result = self.take()
        self.assertEqual(result["status"], "filed", result)
        book = result["book_id"]
        root = self.store.read_book(book)
        self.assertEqual((root["kind"], root["auto_filed"], root["title"]), ("repository", True, "Owner/Repo"))
        self.assertEqual(root["identity_keys"]["url"], "https://github.com/owner/repo")
        self.assertEqual(root["identity_keys"]["repo_commit"], COMMIT)
        version = self.store.read_version(book, result["version_id"])
        self.assertEqual(version["primary"], "repo.tar.gz")
        self.assertEqual((version["source"]["repository"], version["source"]["commit"]), ("https://github.com/owner/repo", COMMIT))
        self.assertEqual(version["source"]["sha256"], hashlib.sha256(ARCHIVE).hexdigest())
        self.assertEqual(stages.read(self.store, book, result["version_id"])["stages"]["fetched"]["status"], "done")
        self.assertEqual(self.ident.lookup("url", "https://github.com/owner/repo"), book)
        self.assertEqual([p for p, _h in self.srv.hits], ["/Owner/Repo/archive/HEAD.tar.gz", f"/Owner/Repo/tar.gz/{COMMIT}"])
        self.assertEqual(self.checked, ["https://github.com/Owner/Repo", "https://github.com/Owner/Repo/archive/HEAD.tar.gz", f"https://codeload.github.com/Owner/Repo/tar.gz/{COMMIT}"])

    def test_the_archive_request_takes_the_archive_types_and_the_shared_policy_is_not_changed(self):
        self.serve()
        policy = self.policy(types=("text/html",))
        self.take(policy=policy)
        self.assertEqual(policy.types, ("text/html",))
        self.assertIn("application/x-gzip", self.srv.hits[0][1]["accept"])

    def test_an_owner_and_repository_are_compared_without_case_at_codeload(self):
        self.serve(location=f"https://codeload.github.com/owner/repo/tar.gz/{COMMIT.upper()}")
        self.srv.routes[f"/owner/repo/tar.gz/{COMMIT.upper()}"] = reply(200, body=ARCHIVE, ctype="application/x-gzip")
        result = self.take()
        self.assertEqual(result["status"], "filed", result)
        self.assertEqual(self.store.read_book(result["book_id"])["identity_keys"]["repo_commit"], COMMIT)

    def test_a_redirect_anywhere_but_codeload_at_a_commit_of_the_same_repository_is_refused_before_it_is_requested(self):
        for location in ("https://evil.example/Owner/Repo/tar.gz/" + COMMIT, "https://codeload.github.com/Other/Repo/tar.gz/" + COMMIT, "https://codeload.github.com/Owner/Other/tar.gz/" + COMMIT,
                         "https://codeload.github.com/Owner/Repo/tar.gz/main", "https://codeload.github.com/Owner/Repo/tar.gz/" + COMMIT[:39], "https://codeload.github.com/Owner/Repo/zip/" + COMMIT,
                         "https://codeload.github.com/Owner/Repo/tar.gz/" + COMMIT + "/x", "https://codeload.github.com/Owner/Repo/tar.gz/" + COMMIT + "?x=1", "http://codeload.github.com/Owner/Repo/tar.gz/" + COMMIT,
                         "https://github.com/NewOwner/Repo", "https://github.com/Owner/Repo/archive/HEAD.tar.gz"):
            with self.subTest(location):
                self.srv.hits.clear()
                self.serve(location=location)
                with self.assertRaises(webclient.Refused) as caught:
                    self.take()
                self.assertEqual(str(caught.exception), "refused: " + capture_repo().NOT_PINNED)
                self.assertEqual([p for p, _h in self.srv.hits], ["/Owner/Repo/archive/HEAD.tar.gz"])
        self.assertEqual(self.store.list_books(), [])

    def test_an_answer_with_no_redirect_has_no_commit_and_is_refused(self):
        self.srv.routes["/Owner/Repo/archive/HEAD.tar.gz"] = reply(200, body=ARCHIVE, ctype="application/x-gzip")
        with self.assertRaises(webclient.Refused) as caught:
            self.take()
        self.assertEqual(str(caught.exception), capture_repo().NOT_PINNED)
        self.assertEqual(self.store.list_books(), [])

    def test_an_answer_that_is_not_an_archive_is_refused_with_a_fixed_reason(self):
        for n, (ctype, body) in enumerate((("text/html", b"<html>a page</html>"), ("application/x-gzip", b"<html>not gzip</html>"), ("application/octet-stream", b"PK\x03\x04zip"),
                                           ("application/json", b"{}"))):
            with self.subTest(ctype):
                self.serve(owner=f"O{n}", body=body, ctype=ctype)
                with self.assertRaises(webclient.Refused) as caught:
                    self.take(f"https://github.com/O{n}/Repo")
                self.assertEqual(str(caught.exception), capture_repo().NOT_ARCHIVE)
        self.assertEqual(self.store.list_books(), [])

    def test_the_policys_check_of_the_root_address_is_asked_first_and_its_refusal_stands(self):
        self.serve()
        with self.assertRaises(webclient.Refused) as caught:
            self.take(policy=self.policy(check=lambda address: "list:urlhaus_recent" if address == "https://github.com/Owner/Repo" else None))
        self.assertEqual(str(caught.exception), "refused: list:urlhaus_recent")
        self.assertEqual(self.srv.hits, [])

    def test_an_answer_with_no_content_type_is_not_an_archive(self):
        self.serve(ctype=None)
        with self.assertRaises(webclient.Refused) as caught:
            self.take()
        self.assertEqual(str(caught.exception), capture_repo().NOT_ARCHIVE)

    def test_each_archive_type_is_taken(self):
        for n, ctype in enumerate(("application/x-gzip", "application/gzip", "application/octet-stream")):
            with self.subTest(ctype):
                self.serve(owner=f"T{n}", ctype=ctype)
                self.assertEqual(self.take(f"https://github.com/T{n}/Repo")["status"], "filed")

    def test_an_archive_over_the_cap_is_a_failed_fetch_and_the_book_waits_for_no_retry_from_the_caller(self):
        self.serve()
        result = self.take(max_bytes=len(ARCHIVE) - 1)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["reason"].startswith("the response is larger than "), result)
        self.assertEqual(self.store.read_book(result["book_id"])["kind"], "repository")

    def test_a_refusal_of_the_policys_own_check_passes_through_unchanged(self):
        self.serve()
        with self.assertRaises(webclient.Refused) as caught:
            self.take(policy=self.policy(check=lambda address: "the stop file is present"))
        self.assertEqual(str(caught.exception), "refused: the stop file is present")
        self.assertEqual(self.srv.hits, [])

    def test_a_repository_held_by_any_spelling_is_not_requested_again(self):
        self.serve()
        first = self.take()
        hits = len(self.srv.hits)
        for address in ("https://github.com/Owner/Repo", "https://github.com/owner/repo", "https://github.com/OWNER/REPO/"):
            with self.subTest(address):
                again = self.take(address)
                self.assertEqual((again["status"], again["book_id"]), ("held", first["book_id"]))
        self.assertEqual(len(self.srv.hits), hits)

    def test_a_book_at_the_lower_case_root_with_a_trailing_slash_is_found(self):
        book = self.store.create_book(title="mine", kind="web page", identity_keys={"url": "https://github.com/owner/repo/"})
        self.ident.reassign("url", "https://github.com/owner/repo/", book)
        self.serve()
        result = self.take()
        self.assertEqual((result["status"], result["book_id"]), ("held", book))
        self.assertEqual(self.srv.hits, [])

    def test_a_book_of_the_owners_at_the_address_is_held_and_not_written_to(self):
        book = self.store.create_book(title="mine", kind="web page", identity_keys={"url": "https://github.com/owner/repo"})
        self.ident.reassign("url", "https://github.com/owner/repo", book)
        self.serve()
        result = self.take()
        self.assertEqual((result["status"], result["book_id"]), ("held", book))
        self.assertEqual(self.srv.hits, [])

    def test_a_page_of_the_crawls_at_the_address_is_a_duplicate_and_no_archive_is_requested(self):
        book = self.store.create_book(title="a page", kind="web page", identity_keys={"url": "https://github.com/Owner/Repo"}, auto_filed=True)
        self.ident.reassign("url", "https://github.com/Owner/Repo", book)
        self.serve()
        result = self.take()
        self.assertEqual((result["status"], result["book_id"]), ("duplicate", book))
        self.assertEqual(self.srv.hits, [])
        self.assertEqual(self.store.read_book(book)["state"], "active")

    def test_a_failed_fetch_makes_a_repository_book_that_a_later_try_fills(self):
        failed = self.take()                                                         # nothing is served: HTTP 404
        self.assertEqual(failed["status"], "failed")
        self.serve()
        again = self.take()
        self.assertEqual((again["status"], again["book_id"]), ("filed", failed["book_id"]))
        self.assertEqual(len(self.store.list_books()), 1)

    def test_an_address_that_is_not_a_repository_root_is_refused_and_records_nothing(self):
        with self.assertRaises(KbError):
            self.take("https://github.com/owner/repo/tree/main")
        self.assertEqual((self.store.list_books(), self.srv.hits), ([], []))

    def test_the_archive_is_never_opened(self):
        self.serve(body=b"\x1f\x8b" + b"not really an archive")
        with mock.patch("tarfile.open", side_effect=AssertionError("opened")), mock.patch("gzip.decompress", side_effect=AssertionError("opened")):
            self.assertEqual(self.take()["status"], "filed")


class FetcherName(Capture):
    """The name of the fetcher that filed a version is in its source (the plan `2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, Increment A)."""

    def test_a_repository_filed_through_github_repo_records_its_name(self):
        from kb.fetchers import github_repo
        self.serve()
        address = "https://github.com/Owner/Repo"
        result = github_repo.FETCHER.capture(self.store, self.ident, address, github_repo.FETCHER.claim(address), policy=self.policy(), max_bytes=1_000_000, timeout=3, total_timeout=10)
        self.assertEqual(result["status"], "filed", result)
        self.assertEqual(self.store.read_version(result["book_id"], result["version_id"])["source"]["fetcher"], "github-repo")

    def test_a_capture_called_with_no_name_writes_no_fetcher(self):
        self.serve()
        result = self.take()
        self.assertNotIn("fetcher", self.store.read_version(result["book_id"], result["version_id"])["source"])

    def test_a_failed_capture_records_no_fetcher(self):
        result = self.take(fetcher="github-repo")                    # nothing is served: HTTP 404
        self.assertEqual(result["status"], "failed", result)
        self.assertNotIn("fetcher", self.store.read_version(result["book_id"], result["version_id"])["source"])


if __name__ == "__main__":
    unittest.main()
