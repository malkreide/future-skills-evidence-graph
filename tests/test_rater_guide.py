"""The rater's guide as it is handed out: a PDF built from the Markdown.

What is guarded here is the round, not the layout: that nothing addressed
to the project lead reaches a rater, that the picture of the sheet is the
sheet they will open, and that a build which cannot finish says so instead
of leaving an older PDF in its place.
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_rater_guide as brg  # noqa: E402
import worksheet_xlsx as wx  # noqa: E402

import openpyxl  # noqa: E402

BROWSER = brg.find_browser(None)


def _figure(html: str) -> str:
    """The picture of the rating sheet, cut out of a built page."""
    start = html.index('<table class="xl-grid">')
    return html[start:html.index("</table>", start)]


def _cells(row: str) -> int:
    return len(re.findall(r"<t[hd][ >]", row))


def _text(page: str) -> str:
    """What a reader sees of a page's <main>, tags and spacing aside."""
    main = page[page.index("<main>"):page.index("</main>")]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", main)).strip()


class _Guide(unittest.TestCase):
    def setUp(self) -> None:
        self.guide = brg.GUIDE.read_text(encoding="utf-8")
        self.worksheet = json.loads(brg.WORKSHEET.read_text(encoding="utf-8"))
        self.rated = list(self.worksheet["protocol"]["rated_fields"])


class OperatorNoteTests(_Guide):
    def test_the_note_for_the_project_lead_is_cut(self) -> None:
        # Precondition, or the assertion below proves nothing: the note is
        # there, and it says what must not travel.
        self.assertIn("Für die Projektleitung", self.guide)
        self.assertNotIn("Projektleitung", brg.strip_operator_note(self.guide))

    def test_no_comment_reaches_the_built_page(self) -> None:
        # Invisible in the PDF, readable in the HTML that is printed and in
        # the screen version.
        html = brg.body(self.guide, self.rated)
        self.assertNotIn("<!--", html)
        self.assertNotIn("Projektleitung", html)

    def test_a_comment_the_script_does_not_know_stops_the_build(self) -> None:
        cases = {
            "a figure nobody can draw": "# T\n\n## Worum es geht\n\n<!-- bild:gibt-es-nicht -->\n\n## Was du brauchst\n",
            "a second note further down": "# T\n\n## Worum es geht\n\n<!-- intern: nicht weitergeben -->\n\n## Was du brauchst\n",
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(SystemExit) as stop:
                brg.body(text, self.rated)
            self.assertIn("Kommentar", str(stop.exception))


class FigureTests(_Guide):
    """The picture of the rating sheet against the workbook it stands for."""

    def setUp(self) -> None:
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        xlsx = Path(self._tmp.name) / "bogen.xlsx"
        wx.export_workbook(copy.deepcopy(self.worksheet), xlsx)
        self.book = openpyxl.load_workbook(xlsx)
        self.figure = _figure(brg.body(self.guide, self.rated))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_guide_and_script_know_the_same_figures(self) -> None:
        asked = set(re.findall(r"<!-- bild:([a-z-]+) -->", self.guide))
        self.assertEqual(asked, {*brg.STATIC_FIGURES, brg.RATING_FIGURE})

    def test_it_shows_the_first_yellow_columns_of_the_workbook_in_their_order(self) -> None:
        header = [cell.value for cell in self.book[wx.SHEET_RATING][1]]
        yellow = [name for name in header if name in self.rated]
        drawn = [re.sub(r"<[^>]+>", "", head)
                 for head in re.findall(r'<th class="c-in[^"]*">(.*?)</th>', self.figure)]
        self.assertEqual(drawn, yellow[:brg.SHOWN_COLUMNS])
        self.assertEqual(len(drawn), brg.SHOWN_COLUMNS)

    def test_the_open_list_is_the_list_of_that_column(self) -> None:
        first = self.rated[0]
        sheet, cells = self.book.defined_names[f"lst_{first}"].attr_text.split("!")
        offered = [cell.value for (cell,) in self.book[sheet.strip("'")][cells.replace("$", "")]]
        drawn = re.findall(r"<div>([^<]+)</div>", self.figure[self.figure.index('class="dd-list"'):])
        self.assertEqual(drawn, offered)

    def test_the_open_list_is_not_cut_off_below(self) -> None:
        # The list hangs under its cell and ends where the table ends. With
        # two rows under it, the sixth value of claim_type was cut off.
        longest = max(wx.VOCABULARIES, key=lambda field: len(wx.VOCABULARIES[field]))
        for rated in (self.rated, [longest, *self.rated]):
            with self.subTest(first=rated[0]):
                figure = _figure(brg.body(self.guide, rated))
                rows_below = figure.count("<tr>") - 1  # the head row carries a class
                values = len(wx.VOCABULARIES[rated[0]])
                self.assertGreaterEqual(rows_below * brg.GRID_ROW_PX, values * brg.LIST_VALUE_PX)

    def test_every_row_has_the_cells_of_the_head(self) -> None:
        for rated in (self.rated, self.rated[:2], self.rated[:brg.SHOWN_COLUMNS]):
            with self.subTest(columns=len(rated)):
                rows = _figure(brg.body(self.guide, rated)).split("<tr")[1:]
                self.assertEqual({_cells(row) for row in rows}, {_cells(rows[0])})

    def test_a_sheet_with_fewer_columns_gets_no_more_than_it_has(self) -> None:
        # A narrowed pass has two yellow columns. A picture with three, and
        # an arrow to more, would show the rater a sheet they do not have.
        html = brg.body(self.guide, self.rated[:2])
        figure = _figure(html)
        self.assertEqual(len(re.findall(r'<th class="c-in', figure)), 2)
        self.assertNotIn("c-more", figure)
        self.assertNotIn("Weitere gelbe Spalten", html)
        self.assertIn("Weitere gelbe Spalten", brg.body(self.guide, self.rated))

    def test_a_first_column_without_a_list_stops_the_build(self) -> None:
        free_text = next(iter(sorted(wx.AGE_FIELDS)))
        self.assertNotIn(free_text, wx.VOCABULARIES)
        with self.assertRaises(SystemExit) as stop:
            brg.body(self.guide, [free_text, *self.rated])
        self.assertIn(free_text, str(stop.exception))


class PageTests(_Guide):
    def setUp(self) -> None:
        super().setUp()
        self.html = brg.body(self.guide, self.rated)

    def test_tables_arrive_as_tables(self) -> None:
        written = sum(1 for line in self.guide.splitlines() if re.match(r"\|\s*-{3,}\s*\|", line))
        self.assertGreater(written, 0)
        self.assertEqual(self.html.count("<table>"), written)

    def test_the_summary_box_opens_and_closes_once(self) -> None:
        opened = self.html.index('<section class="intro">')
        closed = self.html.index("</section>")
        self.assertEqual((self.html.count("<section"), self.html.count("</section>")), (1, 1))
        self.assertLess(opened, self.html.index("Das Wichtigste in Kürze"))
        self.assertLess(self.html.index("Das Wichtigste in Kürze"), closed)
        self.assertLess(closed, self.html.index("Was du brauchst"))

    def test_a_guide_without_a_heading_the_layout_hangs_on_stops_the_build(self) -> None:
        for heading in ("## Worum es geht", "## Was du brauchst"):
            with self.subTest(heading), self.assertRaises(SystemExit) as stop:
                brg.body(self.guide.replace(heading, "## Anders"), self.rated)
            self.assertIn(heading[3:], str(stop.exception))

    def test_print_and_screen_say_the_same(self) -> None:
        printed = _text(brg.print_page(self.html))
        self.assertIn("Bewertungsbogen ausfüllen", printed)
        self.assertEqual(_text(brg.screen_page(self.html, self.rated)), printed)

    def test_the_page_that_is_printed_loads_nothing(self) -> None:
        # The PDF must come out the same without a network, and printing it
        # must not call out to anyone.
        page = brg.print_page(self.html)
        self.assertEqual(re.findall(r"https?://|\bsrc=|@import|url\(", page), [])


class BrowserLookupTests(unittest.TestCase):
    def test_a_named_browser_wins_and_is_taken_at_its_word(self) -> None:
        on_path = {"chromium": "/usr/bin/chromium"}.get
        self.assertEqual(brg.find_browser("/x/chrome", {"CHROME": "/y/chrome"}, on_path), "/x/chrome")
        self.assertEqual(brg.find_browser(None, {"CHROME": "/y/chrome"}, on_path), "/y/chrome")

    def test_without_a_name_the_path_is_searched_in_the_stated_order(self) -> None:
        last = brg.BROWSER_NAMES[-1]
        self.assertEqual(brg.find_browser(None, {}, {last: f"/usr/bin/{last}"}.get), f"/usr/bin/{last}")
        both = {name: f"/usr/bin/{name}" for name in brg.BROWSER_NAMES}
        self.assertEqual(brg.find_browser(None, {}, both.get), f"/usr/bin/{brg.BROWSER_NAMES[0]}")

    def test_no_browser_is_none_not_a_guess(self) -> None:
        self.assertIsNone(brg.find_browser(None, {}, lambda name: None))


class BuildTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.out = Path(self._tmp.name) / "handout"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_main(self, *args: str, find=brg.find_browser) -> tuple[int, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = brg.main(["--out", str(self.out), *args], find=find)
        return code, stderr.getvalue()

    def test_without_a_browser_the_pages_are_written_and_the_run_fails(self) -> None:
        code, said = self.run_main(find=lambda explicit: None)
        self.assertEqual(code, 1)
        self.assertTrue((self.out / brg.PRINT_NAME).is_file())
        self.assertTrue((self.out / brg.SCREEN_NAME).is_file())
        self.assertFalse((self.out / brg.PDF_NAME).exists())
        self.assertIn("--browser", said)
        self.assertIn("--html-only", said)

    def test_html_only_asks_for_no_browser_and_succeeds(self) -> None:
        def never(explicit):
            raise AssertionError("looked for a browser")

        code, _ = self.run_main("--html-only", find=never)
        self.assertEqual(code, 0)
        self.assertTrue((self.out / brg.PRINT_NAME).is_file())

    def test_an_older_pdf_does_not_outlive_a_run_that_prints_none(self) -> None:
        # Otherwise yesterday's PDF sits beside today's pages and goes out.
        for args, find in ((["--html-only"], brg.find_browser), ([], lambda explicit: None)):
            with self.subTest(args=args):
                self.out.mkdir(parents=True, exist_ok=True)
                (self.out / brg.PDF_NAME).write_bytes(b"%PDF von gestern")
                self.run_main(*args, find=find)
                self.assertFalse((self.out / brg.PDF_NAME).exists())

    def test_a_browser_that_prints_nothing_fails_the_run(self) -> None:
        # The Python interpreter stands in for a browser that starts and
        # leaves no PDF: it rejects the first flag and exits non-zero.
        with self.assertRaises(SystemExit) as stop:
            self.run_main("--browser", sys.executable)
        self.assertIn("Nicht gedruckt", str(stop.exception))
        self.assertFalse((self.out / brg.PDF_NAME).exists())

    def test_a_browser_that_is_not_there_fails_the_run(self) -> None:
        with self.assertRaises(SystemExit) as stop:
            self.run_main("--browser", str(self.out / "kein-browser"))
        self.assertIn("Nicht gedruckt", str(stop.exception))

    @unittest.skipUnless(BROWSER, "no Chromium or Chrome on this machine")
    def test_a_real_browser_prints_the_guide(self) -> None:
        import pypdf  # noqa: PLC0415 -- only this test reads a PDF

        code, said = self.run_main()
        self.assertEqual((code, said), (0, ""))
        pdf = self.out / brg.PDF_NAME
        self.assertEqual(pdf.read_bytes()[:5], b"%PDF-")
        pages = pypdf.PdfReader(str(pdf)).pages
        self.assertGreaterEqual(len(pages), 1)
        # Compared without spaces: where a PDF's text is cut into words
        # depends on the font the machine printed with.
        text = re.sub(r"\s+", "", "".join(page.extract_text() for page in pages))
        # First and last heading: the whole guide went to print, not a page of it.
        for heading in ("Bewertungsbogen ausfüllen", "Wenn etwas nicht klappt"):
            with self.subTest(heading):
                self.assertIn(heading.replace(" ", ""), text)


if __name__ == "__main__":
    unittest.main()
