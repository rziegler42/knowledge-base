"""Where a web page's formulas were lost (`kb.formulas` and its child)."""
import os
import tempfile
import time
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine on the path)

from kb import extract_std, formulas, formulas_child

try:
    import trafilatura
except ImportError:  # the engine's own venv has it
    trafilatura = None

PAD = ("This paragraph is long enough that an extractor keeps it as body text of the article, "
       "with several ordinary words in it. ") * 3
ONE = "The survey of the northern ridge began early in the season and "
TWO = " after which the party returned to the harbour with its notes. "


def math(prefix="", tex=None, alt=None, inner=None):
    p = prefix
    body = inner or f"<{p}msub><{p}mi>r</{p}mi><{p}mi>k</{p}mi></{p}msub>"
    if tex:
        body = f'<semantics>{body}<annotation encoding="application/x-tex">{tex}</annotation></semantics>'
    attrs = f' alttext="{alt}"' if alt else ""
    return f"<{p}math{attrs}>{body}</{p}math>"


def inline(formula):
    return f"<p>{PAD}{ONE}{formula}{TWO}{PAD}</p>"


def display(formula):
    return f"<p>{PAD}The equations for the mixed force are</p><div>{formula}</div><p>where the terms are kill rates of each side. {PAD}</p>"


def page(middle):
    return f"<html><head><title>T</title></head><body><article><h1>Title</h1><p>Opening. {PAD}</p>{middle}<p>Closing. {PAD}</p></article></body></html>"


def with_trafilatura(html):
    return trafilatura.extract(html)


def with_std(html):
    reader = extract_std.Extractor()
    reader.feed(html)
    reader.close()
    return "\n\n".join(b["text"] for b in reader.blocks)


class PlacingTest(unittest.TestCase):
    def of(self, html, text):
        out = formulas_child.marks(html, text)
        return [(k, text[:s][-12:], text[s:e]) for k, s, e in out["marks"]], out["not_placed"]

    def test_a_displayed_formula_that_is_not_in_the_text_is_missing_where_it_stood(self):
        html = page(display(math()))
        text = f"Opening. {PAD}\n\n{PAD}The equations for the mixed force are\n\nwhere the terms are kill rates of each side. {PAD}"
        self.assertEqual(self.of(html, text), ([("missing", "d force are".rjust(12, "e"), "")], 0))

    def test_a_formula_written_as_its_characters_is_flattened_if_its_markup_had_a_layout(self):
        html = page(inline(math("mml:")))
        marks, not_placed = self.of(html, f"{PAD}{ONE}rk{TWO}{PAD}")
        self.assertEqual(([(k, t) for k, _b, t in marks], not_placed), ([("flattened", "rk")], 0))

    def test_a_lone_symbol_that_is_in_the_text_is_kept_and_one_that_is_not_is_missing(self):
        html = page(inline("<math><mi>&alpha;</mi></math>"))
        self.assertEqual(self.of(html, f"{PAD}{ONE}α{TWO}{PAD}"), ([], 0))
        marks, not_placed = self.of(html, f"{PAD}{ONE}{TWO}{PAD}")
        self.assertEqual(([k for k, _b, _t in marks], not_placed), (["missing"], 0))

    def test_tex_in_the_text_is_kept(self):
        for formula, written in ((math(tex="r_{k}"), "\\(r_{k}\\)"), (math(alt="r_k"), "\\(r_k\\)"), (math(tex="r_{k}"), "\\[ r_{k} \\]")):
            self.assertEqual(self.of(page(inline(formula)), f"{PAD}{ONE}{written}{TWO}{PAD}"), ([], 0), written)

    def test_something_else_between_the_words_is_not_placed(self):
        self.assertEqual(self.of(page(inline(math())), f"{PAD}{ONE}a picture{TWO}{PAD}"), ([], 1))

    def test_words_that_occur_twice_place_nothing(self):
        html = page(inline(math()))
        self.assertEqual(self.of(html, f"{PAD}{ONE}rk{TWO}{PAD}{ONE}rk{TWO}{PAD}"), ([], 1))

    def test_too_little_text_beside_a_formula_places_nothing(self):
        self.assertEqual(self.of(f"<p>so {math()} then</p>", "so rk then"), ([], 1))

    def test_an_equation_number_the_conversion_left_out_is_stepped_over(self):
        html = page(display(math() + '<span class="equ">E3</span>'))
        text = f"{PAD}The equations for the mixed force are\n\nwhere the terms are kill rates of each side. {PAD}"
        marks, not_placed = self.of(html, text)
        self.assertEqual(([k for k, _b, _t in marks], not_placed), (["missing"], 0))

    def test_formulas_with_little_between_them_are_read_together(self):
        a = math(inner="<msub><mi>x</mi><mn>1</mn></msub>")
        b = math(inner="<msup><mi>y</mi><mn>2</mn></msup>")
        html = page(inline(f"{a} and {b}"))
        marks, _ = self.of(html, f"{PAD}{ONE}x1 and y2{TWO}{PAD}")
        self.assertEqual([(k, t) for k, _b, t in marks], [("flattened", "x1"), ("flattened", "y2")])
        marks, _ = self.of(html, f"{PAD}{ONE} and y2{TWO}{PAD}")
        self.assertEqual([(k, t) for k, _b, t in marks], [("missing", ""), ("flattened", "y2")])

    def test_formulas_that_read_in_two_ways_are_not_placed(self):
        a = math(inner="<msub><mi>x</mi><mn>1</mn></msub>")
        self.assertEqual(self.of(page(inline(f"{a}{a}")), f"{PAD}{ONE}x1{TWO}{PAD}"), ([], 2))

    def test_a_hidden_copy_of_a_formula_that_is_visible_as_text_gets_no_mark(self):
        for hide in ('style="display: none"', 'aria-hidden="true"', "hidden"):
            html = page(inline(f"<i>r</i><sub>k</sub><span {hide}>{math()}</span>"))
            self.assertEqual(self.of(html, f"{PAD}{ONE}rk{TWO}{PAD}"), ([], 1), hide)

    def test_a_hidden_formula_with_no_visible_copy_is_missing(self):
        html = page(inline(f'<span style="display:none">{math()}</span><img src="f.svg">'))
        marks, not_placed = self.of(html, f"{PAD}{ONE}{TWO}{PAD}")
        self.assertEqual(([k for k, _b, _t in marks], not_placed), (["missing"], 0))

    def test_hidden_words_are_not_words_of_the_page(self):
        html = page(inline(f'{math()}<span style="display:none">a note nobody sees</span>'))
        marks, not_placed = self.of(html, f"{PAD}{ONE}{TWO}{PAD}")
        self.assertEqual(([k for k, _b, _t in marks], not_placed), (["missing"], 0))

    def test_a_head_that_never_ends_is_refused(self):
        with self.assertRaises(formulas_child.Refused):
            formulas_child.marks(f"<html><head><title>T</title><p>{PAD}{math()}</p>", PAD)

    def test_an_empty_formula_is_no_formula(self):
        self.assertEqual(self.of(page(inline("<math></math>")), f"{PAD}{ONE}{TWO}{PAD}"), ([], 0))

    def test_what_is_inside_a_script_is_no_formula(self):
        self.assertEqual(self.of(page(inline("<script>'<math><mi>x</mi></math>'</script>")), f"{PAD}{ONE}{TWO}{PAD}"), ([], 0))

    def test_a_page_nested_past_the_bound_is_refused(self):
        with self.assertRaises(formulas_child.Refused):
            formulas_child.marks("<div>" * (formulas_child.MAX_DEPTH + 1), "")
        formulas_child.marks("<div>" * formulas_child.MAX_DEPTH, "")

    def test_a_page_with_more_formulas_than_the_bound_is_refused(self):
        with mock.patch.object(formulas_child, "MAX_FORMULAS", 3):
            formulas_child.marks(math() * 3, "")
            with self.assertRaises(formulas_child.Refused):
                formulas_child.marks(math() * 4, "")

    def test_a_formula_that_never_ends_is_refused(self):
        with self.assertRaises(formulas_child.Refused):
            formulas_child.marks("<p>text <math><mi>x</mi>", "text")

    def test_markup_that_is_not_well_formed_is_read_as_far_as_it_goes(self):
        html = page(inline("<math><msub><mi>r<mi>k</math>"))
        marks, not_placed = self.of(html, f"{PAD}{ONE}rk{TWO}{PAD}")
        self.assertEqual(([k for k, _b, _t in marks], not_placed), (["flattened"], 0))


@unittest.skipIf(trafilatura is None, "trafilatura is not installed here")
class RealExtractorTest(unittest.TestCase):
    """The same small pages through the two extractors the engine uses: what is marked follows what each one really left."""

    def kinds(self, html, extract):
        out = formulas.compare(html.encode(), extract(html))
        self.assertIsInstance(out, formulas.Checked)
        return [m[0] for m in out.marks], out.not_placed

    def test_inline_prefixed(self):
        self.assertEqual(self.kinds(page(inline(math("mml:"))), with_trafilatura), (["flattened"], 0))

    def test_inline_plain(self):
        for extract in (with_trafilatura, with_std):
            self.assertEqual(self.kinds(page(inline(math())), extract), (["missing"], 0), extract.__name__)

    def test_inline_with_tex(self):
        self.assertEqual(self.kinds(page(inline(math(alt="r_k"))), with_trafilatura), ([], 0))
        self.assertEqual(self.kinds(page(inline(math(tex="r_{k}"))), with_trafilatura), ([], 0))
        self.assertEqual(self.kinds(page(inline(math(tex="r_{k}"))), with_std), (["missing"], 0))

    def test_displayed(self):
        for formula in (math("mml:"), math()):
            self.assertEqual(self.kinds(page(display(formula)), with_trafilatura), (["missing"], 0))
        self.assertEqual(self.kinds(page(display(math())), with_std), (["missing"], 0))

    def test_a_lone_symbol(self):
        self.assertEqual(self.kinds(page(inline("<mml:math><mml:mi>&alpha;</mml:mi></mml:math>")), with_trafilatura), ([], 0))
        self.assertEqual(self.kinds(page(inline("<math><mi>&alpha;</mi></math>")), with_trafilatura), (["missing"], 0))


class ChildTest(unittest.TestCase):
    PAGE = page(inline(math())).encode()
    TEXT = f"{PAD}{ONE}{TWO}{PAD}"

    def child(self, source):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "child.py")
        with open(path, "w") as f:
            f.write(source)
        self.addCleanup(os.rmdir, folder)
        self.addCleanup(os.remove, path)
        return mock.patch.object(formulas, "CHILD", path)

    def answers(self, answer):
        return self.child(f"import sys\nsys.stdin.read()\nsys.stdout.write({answer!r})\n")

    def test_the_real_child_answers(self):
        out = formulas.compare(self.PAGE, self.TEXT)
        self.assertEqual(([m[0] for m in out.marks], out.not_placed), (["missing"], 0))

    def test_a_page_with_no_formula_markup_starts_no_process(self):
        with mock.patch("subprocess.Popen", side_effect=AssertionError):
            self.assertEqual(formulas.compare(b"<p>plain</p>", "plain"), formulas.Checked((), 0))

    def test_a_child_that_hangs_is_killed(self):
        with self.child("import time\ntime.sleep(30)\n"):
            self.assertIs(formulas.compare(self.PAGE, self.TEXT, seconds=0.3), formulas.NOT_CHECKED)

    def test_a_child_that_grows_past_the_memory_limit_is_killed(self):
        with self.child("import time\nheld = bytearray(200 * 1024 * 1024)\ntime.sleep(30)\n"), mock.patch.object(formulas, "MAX_CHILD_MB", 100):
            began = time.monotonic()
            self.assertIs(formulas.compare(self.PAGE, self.TEXT, seconds=20), formulas.NOT_CHECKED)
            self.assertLess(time.monotonic() - began, 10)

    def test_a_child_whose_memory_cannot_be_read_is_not_waited_for(self):
        with self.child("import time\ntime.sleep(30)\n"), mock.patch.object(formulas, "_rss_kb", return_value=None):
            began = time.monotonic()
            self.assertIs(formulas.compare(self.PAGE, self.TEXT, seconds=20), formulas.NOT_CHECKED)
            self.assertLess(time.monotonic() - began, 10)

    def test_the_child_sets_itself_a_time_to_end_even_if_its_launcher_ignored_the_alarm(self):
        with mock.patch("signal.alarm") as alarm, mock.patch("signal.signal") as handler, mock.patch("json.load", return_value={"html": "", "text": ""}), mock.patch("json.dump"):
            formulas_child.main()
        handler.assert_called_once_with(formulas_child.signal.SIGALRM, formulas_child.signal.SIG_DFL)
        alarm.assert_called_once_with(formulas_child.ALARM_SECONDS)

    def test_the_search_deadline_ends_the_child_whatever_seconds_it_was_given(self):
        with self.child("import time\ntime.sleep(30)\n"):
            began = time.monotonic()
            self.assertIs(formulas.compare(self.PAGE, self.TEXT, seconds=20, until=time.monotonic() + 0.3), formulas.NOT_CHECKED)
            self.assertLess(time.monotonic() - began, 5)

    def test_markup_is_looked_for_after_the_page_is_decoded(self):
        hidden = self.PAGE.replace(b"<html>", b'<html><meta charset="iso-2022-jp">').replace(b"math", b"m\x1b(Bath")
        self.assertNotIn(b"math", hidden)
        out = formulas.compare(hidden, self.TEXT)
        self.assertEqual(([m[0] for m in out.marks], out.not_placed), (["missing"], 0))

    def test_a_child_that_dies(self):
        with self.child("raise SystemExit(3)\n"):
            self.assertIs(formulas.compare(self.PAGE, self.TEXT), formulas.NOT_CHECKED)

    def test_an_answer_that_fails_the_check(self):
        bad = ["", "[]", "{}", '{"marks": [], "not_placed": -1}', '{"marks": [], "not_placed": 2001}', '{"marks": [["other", 1, 1]], "not_placed": 0}',
               '{"marks": [["missing", 1, 2]], "not_placed": 0}', '{"marks": [["flattened", 2, 2]], "not_placed": 0}',
               '{"marks": [["missing", 999999, 999999]], "not_placed": 0}', '{"marks": [["missing", 5, 5], ["missing", 4, 4]], "not_placed": 0}',
               '{"marks": [["missing", 1.0, 1.0]], "not_placed": 0}', '{"marks": [[[], 1, 1]], "not_placed": 0}', '{"marks": [[{}, 1, 1]], "not_placed": 0}', '{"marks": [], "not_placed": 0, "more": 1}', "[" * 100000]
        for answer in bad:
            with self.answers(answer):
                self.assertIs(formulas.compare(self.PAGE, self.TEXT), formulas.NOT_CHECKED, answer[:80])

    def test_an_answer_at_and_over_the_size_bound(self):
        answer = '{"marks": [], "not_placed": 0}'
        with mock.patch.object(formulas, "MAX_ANSWER_BYTES", len(answer)), self.answers(answer):
            self.assertEqual(formulas.compare(self.PAGE, self.TEXT), formulas.Checked((), 0))
        with mock.patch.object(formulas, "MAX_ANSWER_BYTES", len(answer) - 1), self.answers(answer):
            self.assertIs(formulas.compare(self.PAGE, self.TEXT), formulas.NOT_CHECKED)

    def test_a_text_at_and_over_the_size_bound(self):
        with mock.patch.object(formulas, "MAX_TEXT_BYTES", len(self.TEXT)):
            self.assertIsInstance(formulas.compare(self.PAGE, self.TEXT), formulas.Checked)
            self.assertIs(formulas.compare(self.PAGE, self.TEXT + "x"), formulas.NOT_CHECKED)

    def test_the_child_gets_no_environment(self):
        with self.child('import os, sys, json\nsys.stdin.read()\nsys.stdout.write(json.dumps({"marks": [], "not_placed": 1 if "KB_TEST_SECRET" in os.environ else 0}))\n'):
            with mock.patch.dict(os.environ, {"KB_TEST_SECRET": "x"}):
                self.assertEqual(formulas.compare(self.PAGE, self.TEXT), formulas.Checked((), 0))


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "page.html")
        self.store = mock.Mock(**{"payload_dir.return_value": self.folder, "bulk": os.path.dirname(self.folder)})
        self.conversion = mock.Mock(text=ChildTest.TEXT)
        self.addCleanup(os.rmdir, self.folder)

    def write(self, data):
        with open(self.path, "wb") as f:
            f.write(data)
        self.addCleanup(os.remove, self.path)

    def check(self, tool="trafilatura", primary="page.html"):
        return formulas.check(self.store, "b", "v1", {"primary": primary}, {"tool": tool}, self.conversion)

    def test_a_conversion_that_is_not_of_a_web_page_is_nothing(self):
        self.assertIsNone(self.check(tool="pdftotext", primary="paper.pdf"))
        self.assertIsNone(self.check(primary="text.md"))

    def test_a_web_page_is_checked(self):
        self.write(ChildTest.PAGE)
        self.assertEqual([m[0] for m in self.check().marks], ["missing"])

    def test_a_page_that_is_not_there(self):
        self.assertIs(self.check(), formulas.NOT_CHECKED)

    def test_a_page_that_is_a_link(self):
        os.symlink(__file__, self.path)
        self.addCleanup(os.remove, self.path)
        self.assertIs(self.check(), formulas.NOT_CHECKED)

    def test_a_folder_that_the_store_will_not_give_as_it_is_a_link(self):
        self.write(ChildTest.PAGE)
        self.store.payload_dir.return_value = None
        self.assertIs(self.check(), formulas.NOT_CHECKED)

    def test_a_folder_that_leads_out_of_the_library_through_a_link_higher_up(self):
        self.write(ChildTest.PAGE)
        self.store.bulk = tempfile.mkdtemp()
        self.addCleanup(os.rmdir, self.store.bulk)
        self.assertIs(self.check(), formulas.NOT_CHECKED)

    def test_a_page_at_and_over_the_size_bound(self):
        self.write(ChildTest.PAGE)
        with mock.patch.object(formulas, "MAX_PAGE_BYTES", len(ChildTest.PAGE)):
            self.assertIsInstance(self.check(), formulas.Checked)
        with mock.patch.object(formulas, "MAX_PAGE_BYTES", len(ChildTest.PAGE) - 1):
            self.assertIs(self.check(), formulas.NOT_CHECKED)


if __name__ == "__main__":
    unittest.main()
