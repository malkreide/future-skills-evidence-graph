"""The Excel hand-out of a blind worksheet, and the way back.

What is guarded here is the measurement, not the spreadsheet: that a rater
cannot be handed answers, that their answers land on the case they were
given for, that Excel's silent conversions are refused rather than guessed
back, and that the instrument they rated under is the one the scorer sees.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import appraisal as ap  # noqa: E402
import eval_agreement as ea  # noqa: E402
import worksheet_xlsx as wx  # noqa: E402

import openpyxl  # noqa: E402

CALIBRATION = ROOT / "eval" / "claim_prefill_calibration.json"
CATALOGUE = ROOT / "eval" / "catalog_second_rater.json"
GUIDE = ROOT / "docs" / "anleitung-bewertungsbogen.md"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class _Workbook(unittest.TestCase):
    """Export into a temp dir; hand back paths and column positions."""

    source = CALIBRATION

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.original = _load(self.source)
        self.xlsx = self.tmp / "bogen.xlsx"
        wx.export_workbook(copy.deepcopy(self.original), self.xlsx)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def open(self):
        wb = openpyxl.load_workbook(self.xlsx)
        header = [c.value for c in wb[wx.SHEET_RATING][1]]
        return wb, {name: i + 1 for i, name in enumerate(header)}

    def sign(self, wb, rater: str = "Test", day: dt.date = dt.date(2026, 10, 1)) -> None:
        ins = wb[wx.SHEET_INSTRUCTIONS]
        ins[wx.PROTOCOL_CELLS["rater"]] = rater
        ins[wx.PROTOCOL_CELLS["labeled_at"]] = day

    def save_and_import(self, wb) -> dict:
        wb.save(self.xlsx)
        return wx.import_workbook(self.xlsx)

    def problems(self, wb) -> list[str]:
        wb.save(self.xlsx)
        with self.assertRaises(wx.WorkbookError) as caught:
            wx.import_workbook(self.xlsx)
        return caught.exception.problems


class RoundTripTests(_Workbook):
    def test_an_untouched_sheet_comes_back_changed_only_in_its_protocol(self) -> None:
        wb, _ = self.open()
        self.sign(wb)
        back = self.save_and_import(wb)
        expected = copy.deepcopy(self.original)
        expected["protocol"].update(rater="Test", labeled_at="2026-10-01", blind=True, notes="")
        self.assertEqual(back, expected)

    def test_answers_land_on_their_case_not_on_their_row(self) -> None:
        # Two rows swapped wholesale -- ID and answers together, as a
        # copy-paste would. Matching by position would cross the answers.
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        ws.protection.sheet = False
        first, second = self.original["labels"][0]["key"], self.original["labels"][1]["key"]
        for c in range(1, ws.max_column + 1):
            a, b = ws.cell(2, c).value, ws.cell(3, c).value
            ws.cell(2, c).value, ws.cell(3, c).value = b, a
        # Row 2 now holds the SECOND case.
        ws.cell(2, col["evidence_certainty"]).value = "strong"
        ws.cell(3, col["evidence_certainty"]).value = "very_low"
        self.sign(wb)
        back = {item["key"]: item for item in self.save_and_import(wb)["labels"]}
        self.assertEqual(back[second]["evidence_certainty"], "strong")
        self.assertEqual(back[first]["evidence_certainty"], "very_low")

    def test_the_imported_pass_scores_and_stays_a_calibration_round(self) -> None:
        wb, col = self.open()
        for row in range(2, len(self.original["labels"]) + 2):
            wb[wx.SHEET_RATING].cell(row, col["evidence_certainty"]).value = "low"
        self.sign(wb)
        back = self.save_and_import(wb)
        out = self.tmp / "back.json"
        out.write_text(json.dumps(back), encoding="utf-8")
        comparisons = ea.second_rater_comparisons(out)
        self.assertTrue(comparisons)
        for comparison in comparisons:
            with self.subTest(comparison.field):
                self.assertTrue(comparison.calibration)
                self.assertFalse(comparison.gate_ready())
        self.assertEqual(
            back["protocol"]["appraisal_method_at_rating"],
            self.original["protocol"]["appraisal_method_at_rating"],
        )

    def test_a_blank_cell_is_null_and_null_is_a_value(self) -> None:
        # effect_direction "null" means a null FINDING; an empty cell means
        # no answer. Conflating the two would turn every null result into
        # a skipped field.
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        ws.cell(2, col["effect_direction"]).value = "null"
        ws.cell(3, col["effect_direction"]).value = "   "
        self.sign(wb)
        labels = self.save_and_import(wb)["labels"]
        self.assertEqual(labels[0]["effect_direction"], "null")
        self.assertIsNone(labels[1]["effect_direction"])


class CatalogueRoundTripTests(_Workbook):
    source = CATALOGUE

    def test_the_large_sheet_survives_and_every_cell_fits_excel(self) -> None:
        # The catalogue worksheet is ~91,000 characters; one Excel cell
        # holds 32,767. openpyxl does not enforce that, Excel does -- by
        # truncating -- so the limit is checked here rather than trusted.
        wb, _ = self.open()
        meta = wb[wx.SHEET_META]
        self.assertGreater(int(meta["B3"].value), 1)
        for row in meta.iter_rows():
            for cell in row:
                self.assertLessEqual(len(str(cell.value or "")), 32_767)
        self.sign(wb)
        back = self.save_and_import(wb)
        self.assertEqual(back["labels"], self.original["labels"])
        # And the context the catalogue adds reaches the rater.
        self.assertIn("Titel der Quelle", [c.value for c in wb[wx.SHEET_RATING][1]])


class ExportGuardTests(unittest.TestCase):
    def test_a_sheet_with_any_answer_is_refused(self) -> None:
        sheet = _load(CALIBRATION)
        sheet["labels"][3]["study_design"] = "rct"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(wx.WorkbookError) as caught:
                wx.export_workbook(sheet, Path(tmp) / "x.xlsx")
        self.assertIn(sheet["labels"][3]["key"], "\n".join(caught.exception.problems))

    def test_the_labelled_eval_set_cannot_be_handed_out(self) -> None:
        # The file with the answers in it is not a worksheet at all. The
        # likeliest accident is passing it instead of the blank sheet.
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(wx.WorkbookError):
                wx.export_workbook(
                    _load(ROOT / "eval" / "claim_prefill_labeled.json"), Path(tmp) / "x.xlsx"
                )

    def test_a_completed_pass_is_refused(self) -> None:
        sheet = _load(CALIBRATION)
        sheet["protocol"]["rater"] = "someone"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(wx.WorkbookError):
                wx.export_workbook(sheet, Path(tmp) / "x.xlsx")


class ImportGuardTests(_Workbook):
    def test_a_date_in_an_age_cell_is_refused_not_converted_back(self) -> None:
        wb, col = self.open()
        wb[wx.SHEET_RATING].cell(2, col["age_range_explicit"]).value = dt.datetime(2026, 12, 10)
        self.sign(wb)
        problems = "\n".join(self.problems(wb))
        self.assertIn("als Datum", problems)
        self.assertIn("age_range_explicit", problems)

    def test_the_age_columns_are_stored_as_text(self) -> None:
        # The cause of the date problem above, prevented at the source.
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        for field in wx.AGE_FIELDS & set(col):
            for row in range(2, len(self.original["labels"]) + 2):
                with self.subTest(field, row=row):
                    self.assertEqual(ws.cell(row, col[field]).number_format, "@")

    def test_malformed_and_reversed_bands_are_refused(self) -> None:
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        ws.cell(2, col["age_range_explicit"]).value = "8 bis 10"
        ws.cell(3, col["age_range_explicit"]).value = "12-8"
        ws.cell(4, col["age_range_explicit"]).value = 10
        self.sign(wb)
        problems = self.problems(wb)
        self.assertEqual(len(problems), 3)

    def test_a_value_outside_the_vocabulary_is_named_with_row_and_field(self) -> None:
        wb, col = self.open()
        wb[wx.SHEET_RATING].cell(5, col["study_design"]).value = "RCT"
        self.sign(wb)
        problems = self.problems(wb)
        self.assertEqual(len(problems), 1)
        self.assertIn("Zeile 5", problems[0])
        self.assertIn("study_design", problems[0])
        self.assertIn('"RCT"', problems[0])

    def test_every_problem_is_reported_at_once(self) -> None:
        wb, col = self.open()
        wb[wx.SHEET_RATING].cell(2, col["claim_type"]).value = "kausal"
        wb[wx.SHEET_RATING].cell(3, col["claim_type"]).value = "kausal"
        # No rater, no date.
        self.assertEqual(len(self.problems(wb)), 4)

    def test_a_missing_or_doubled_case_is_refused(self) -> None:
        wb, _ = self.open()
        ws = wb[wx.SHEET_RATING]
        dropped = ws.cell(3, 2).value
        ws.cell(3, 2).value = ws.cell(2, 2).value
        self.sign(wb)
        problems = "\n".join(self.problems(wb))
        self.assertIn("doppelt", problems)
        self.assertIn(dropped, problems)

    def test_an_edited_hidden_original_fails_its_checksum(self) -> None:
        wb, _ = self.open()
        meta = wb[wx.SHEET_META]
        original = str(meta["A5"].value)
        meta["A5"] = original.replace(f'"{ap.APPRAISAL_VERSION}"', '"9.9.9"', 1)
        # The edit must land, or this test passes on an untouched sheet.
        self.assertNotEqual(meta["A5"].value, original)
        self.sign(wb)
        problems = self.problems(wb)
        self.assertIn("checksum", problems[0])

    def test_moved_answer_columns_are_refused(self) -> None:
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        a, b = col["claim_type"], col["study_design"]
        ws.cell(1, a).value, ws.cell(1, b).value = ws.cell(1, b).value, ws.cell(1, a).value
        self.sign(wb)
        self.assertIn("columns", self.problems(wb)[0])

    def test_blind_no_is_carried_through(self) -> None:
        wb, _ = self.open()
        self.sign(wb)
        wb[wx.SHEET_INSTRUCTIONS][wx.PROTOCOL_CELLS["blind"]] = "nein"
        self.assertIs(self.save_and_import(wb)["protocol"]["blind"], False)


class WorkbookShapeTests(_Workbook):
    def _dropdowns(self, wb, col) -> dict[str, list[str]]:
        ws = wb[wx.SHEET_RATING]
        lists = wb[wx.SHEET_LISTS]
        by_field: dict[str, list[str]] = {}
        for dv in ws.data_validations.dataValidation:
            if dv.type != "list":
                continue
            name = dv.formula1.lstrip("=")
            ref = wb.defined_names[name].attr_text.split("!")[1].replace("$", "")
            values = [c.value for row in lists[ref] for c in row]
            column = str(dv.sqref).split(":")[0].rstrip("0123456789")
            field = [f for f, i in col.items() if wx._col(i) == column][0]
            by_field[field] = values
        return by_field

    def test_every_dropdown_offers_exactly_the_vocabulary(self) -> None:
        wb, col = self.open()
        dropdowns = self._dropdowns(wb, col)
        expected = {
            "evidence_certainty": list(ap.CERTAINTY_VALUES),
            "claim_type": list(ap.CLAIM_TYPE_VALUES),
            "claim_supported_by_source": list(ap.CLAIM_SUPPORT_VALUES),
            "study_design": list(ap.STUDY_DESIGN_VALUES),
            "effect_direction": list(ap.EFFECT_DIRECTION_VALUES),
            "evidence_strength": ["low", "moderate", "strong"],
        }
        self.assertEqual(dropdowns, expected)
        # The legacy scale is checked against the labels that use it,
        # since the appraisal module no longer carries it.
        gold = {e["gold"].get("evidence_strength") for e in _load(ROOT / "eval" / "claim_prefill_labeled.json")["examples"]}
        self.assertLessEqual(gold - {None}, set(dropdowns["evidence_strength"]))

    def test_only_the_answer_cells_are_editable(self) -> None:
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        self.assertTrue(ws.protection.sheet)
        rated = set(self.original["protocol"]["rated_fields"])
        for name, index in col.items():
            with self.subTest(name):
                self.assertEqual(ws.cell(2, index).protection.locked, name not in rated)

    def test_the_case_id_is_kept_but_out_of_sight(self) -> None:
        # Import needs the ID; the rater has no use for it. Worksheets
        # carry opaque IDs now, but a workbook made from an older sheet
        # still holds real ones -- some of which name the answer.
        wb, col = self.open()
        ws = wb[wx.SHEET_RATING]
        self.assertEqual(col["Fall-ID"], 2)
        self.assertTrue(ws.column_dimensions["B"].hidden)
        self.assertEqual(ws.cell(2, 2).value, self.original["labels"][0]["key"])

    def test_the_progress_count_covers_exactly_the_answer_block(self) -> None:
        wb, col = self.open()
        rated = self.original["protocol"]["rated_fields"]
        first, last = wx._col(col[rated[0]]), wx._col(col[rated[-1]])
        rows = len(self.original["labels"]) + 1
        self.assertEqual(
            wb[wx.SHEET_INSTRUCTIONS][wx.PROGRESS_CELL].value,
            f"=COUNTA('{wx.SHEET_RATING}'!{first}2:{last}{rows})",
        )

    def _xml(self, name: str) -> str:
        import zipfile

        with zipfile.ZipFile(self.xlsx) as z:
            return z.read(name).decode("utf-8")

    def test_excel_computes_the_count_on_open(self) -> None:
        # openpyxl writes the formula without a value. The file must tell
        # Excel to calculate on load, or the count reads empty until the
        # rater edits a cell. openpyxl sets this itself -- the test pins
        # that default on the file Excel reads, because the hand-out
        # depends on it and nothing here would notice if it changed.
        self.assertIn('fullCalcOnLoad="1"', self._xml("xl/workbook.xml"))

    def test_the_rater_meets_the_instructions_and_no_hidden_tab_is_selected(self) -> None:
        # Excel refuses a workbook whose selected tab is hidden. Also an
        # openpyxl behaviour, pinned on the raw XML for the same reason.
        import re

        wbx = self._xml("xl/workbook.xml")
        sheets = re.findall(r'<sheet [^>]*name="([^"]+)"[^>]*state="([^"]+)"', wbx)
        active = int((re.findall(r'activeTab="(\d+)"', wbx) or ["0"])[0])
        self.assertEqual(sheets[active], (wx.SHEET_INSTRUCTIONS, "visible"))
        for index, (name, state) in enumerate(sheets, start=1):
            if state != "visible":
                with self.subTest(name):
                    sheet = self._xml(f"xl/worksheets/sheet{index}.xml")
                    self.assertNotIn('tabSelected="1"', sheet)

    def test_a_rubric_row_is_tall_enough_for_its_line_breaks(self) -> None:
        # The certainty steps are laid out one level per line. A row sized
        # from the text length alone shows the first lines and hides the
        # rest, and the hidden part is the list of start levels.
        wb, _ = self.open()
        rub = wb[wx.SHEET_RUBRIC]
        broken = 0
        for row in range(2, rub.max_row + 1):
            text = str(rub.cell(row, 3).value or "")
            lines = text.count("\n") + 1
            if lines > 1:
                broken += 1
                with self.subTest(rub.cell(row, 2).value):
                    self.assertGreaterEqual(rub.row_dimensions[row].height, 13 * lines)
        self.assertGreaterEqual(broken, 3)

    def test_the_rubric_sheet_carries_every_definition_verbatim(self) -> None:
        wb, _ = self.open()
        texts = {str(c.value) for row in wb[wx.SHEET_RUBRIC].iter_rows() for c in row if c.value}
        for key, value in self.original.items():
            if not key.startswith("rubrik_"):
                continue
            for text in (value.values() if isinstance(value, dict) else [value]):
                with self.subTest(key):
                    self.assertIn(text, texts)


class LegacyFormatTests(unittest.TestCase):
    """A workbook handed out before format 2 must still come back.

    The fixture was exported by the format-1 exporter and filled like a
    rater fills it (see tests/fixtures/worksheets/README.md). Format 2
    moved the protocol cells; a workbook already with a rater has them
    where format 1 put them.
    """

    FIXTURE = ROOT / "tests" / "fixtures" / "worksheets" / "kalibrierbogen_format1_ausgefuellt.xlsx"

    def test_a_format_1_workbook_reads_back_with_its_protocol(self) -> None:
        self.assertEqual(openpyxl.load_workbook(self.FIXTURE)[wx.SHEET_META]["B1"].value, 1)
        back = wx.import_workbook(self.FIXTURE)
        self.assertEqual(back["protocol"]["rater"], "Fixture Format 1")
        self.assertEqual(back["protocol"]["labeled_at"], "2026-10-19")
        self.assertIs(back["protocol"]["blind"], True)
        self.assertEqual(back["labels"][0]["evidence_certainty"], "unverifiable")
        self.assertIsNone(back["labels"][1]["evidence_certainty"])

    def test_it_keeps_the_rules_it_was_rated_under(self) -> None:
        # The answers were given under the 1.3.0 rubric. Reading them back
        # must not restamp them with today's rules.
        back = wx.import_workbook(self.FIXTURE)
        self.assertEqual(back["protocol"]["appraisal_method_at_rating"], "1.3.0")


class InstructionsSheetTests(_Workbook):
    """The first sheet a rater sees, written for someone new to this."""

    def _text(self, wb) -> str:
        ins = wb[wx.SHEET_INSTRUCTIONS]
        return "\n".join(str(c.value) for row in ins.iter_rows() for c in row if c.value)

    def test_the_steps_end_before_the_protocol(self) -> None:
        # The calibration sheet asks for every field, so it gets every
        # conditional step: the longest instructions there are.
        wb, _ = self.open()
        ins = wb[wx.SHEET_INSTRUCTIONS]
        heading = int(wx.PROTOCOL_CELLS["rater"][1:]) - 2
        self.assertEqual(ins[f"A{heading}"].value, "Protokoll (gelbe Felder ausfüllen)")
        used = [r for r in range(wx.STEP_ROWS.start, heading) if ins[f"A{r}"].value]
        self.assertLess(max(used), heading - 1)
        self.assertGreaterEqual(len(used), 9)

    def test_more_steps_than_rows_is_refused(self) -> None:
        original = wx.STEP_ROWS
        try:
            wx.STEP_ROWS = range(8, 12)
            with self.assertRaises(ValueError):
                wx.export_workbook(copy.deepcopy(self.original), self.tmp / "zu_lang.xlsx")
        finally:
            wx.STEP_ROWS = original

    def test_the_steps_speak_of_what_this_sheet_asks(self) -> None:
        wb, _ = self.open()
        full = self._text(wb)
        self.assertIn(f"Es sind {len(self.original['protocol']['rated_fields'])} gelbe Spalten", full)
        self.assertIn("Einzige Ausnahme: In effect_direction", full)
        self.assertIn("«ALT:»", full)
        narrowed = ea.build_worksheet("claim_prefill", ["evidence_certainty", "claim_type"])
        path = self.tmp / "eng.xlsx"
        wx.export_workbook(narrowed, path)
        text = self._text(openpyxl.load_workbook(path))
        self.assertIn("Es sind 2 gelbe Spalten", text)
        self.assertNotIn("effect_direction", text)
        self.assertNotIn("«ALT:»", text)

    def test_the_sheet_sends_the_rater_to_the_procedure_in_column_order(self) -> None:
        # The certainty is derived from three earlier answers, so the sheet
        # says to work left to right and where the steps are. A sheet that
        # does not ask for the certainty carries no procedure to point to.
        wb, col = self.open()
        text = self._text(wb)
        self.assertIn("von links nach rechts ausfüllen", text)
        self.assertIn("für evidence_certainty steht dort ein Vorgehen in Schritten", text)
        for needed in ("claim_type", "study_design", "claim_supported_by_source"):
            with self.subTest(needed):
                self.assertLess(col[needed], col["evidence_certainty"])
        steps = [c.value for row in wb[wx.SHEET_RUBRIC].iter_rows(min_col=2, max_col=2)
                 for c in row if str(c.value).startswith("Schritt ")]
        self.assertEqual(steps, list(ea.certainty_procedure()))
        without = ea.build_worksheet("claim_prefill", ["claim_type", "study_design"])
        path = self.tmp / "ohne_sicherheit.xlsx"
        wx.export_workbook(without, path)
        self.assertNotIn("Vorgehen in Schritten", self._text(openpyxl.load_workbook(path)))

    def test_ai_tools_are_ruled_out_by_name(self) -> None:
        # "Nichts nachschlagen" does not cover them: an AI can translate a
        # sheet and fill it in without looking anything up, and the round
        # then measures the AI, not whether people read the rubric alike.
        wb, _ = self.open()
        text = self._text(wb)
        self.assertIn("Keine KI-Werkzeuge", text)
        self.assertIn("auch nicht zum Übersetzen", text)

    def test_the_protocol_asks_for_ai_use_to_be_declared(self) -> None:
        # The protocol says an AI-assisted pass is declared and does not
        # count. That only works if the fields the rater fills in ask for it.
        wb, _ = self.open()
        ins = wb[wx.SHEET_INSTRUCTIONS]
        for field in ("blind", "notes"):
            row = int(wx.PROTOCOL_CELLS[field][1:])
            with self.subTest(field):
                self.assertIn("KI", ins[f"D{row}"].value)

    def test_content_questions_go_to_the_debrief_not_the_notes(self) -> None:
        # The notes cell is the caveat the report prints under every
        # comparison. A question about a case would land there as one.
        wb, _ = self.open()
        ins = wb[wx.SHEET_INSTRUCTIONS]
        notes_row = int(wx.PROTOCOL_CELLS["notes"][1:])
        self.assertIn("nicht hierher", ins[f"D{notes_row}"].value)
        self.assertIn("nicht mit anderen Bewertenden", self._text(wb))


class LaptopFitTests(unittest.TestCase):
    """The text columns are frozen; the answers have to fit beside them.

    Assumed screen: a 1366-pixel laptop at 100 % scaling, which leaves
    about 1300 pixels for the grid. Format 1 froze so much text that the
    catalogue sheet showed no answer column at all there, the calibration
    sheet two -- and a rater who sees no yellow cell does not know what to
    do.
    """

    GRID_PX = 1300

    def _visible_answer_columns(self, source: Path) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bogen.xlsx"
            wx.export_workbook(_load(source), path)
            ws = openpyxl.load_workbook(path)[wx.SHEET_RATING]
        zoom = (ws.sheet_view.zoomScale or 100) / 100
        frozen_to = openpyxl.utils.column_index_from_string(ws.freeze_panes.rstrip("0123456789"))
        px = lambda width: width * 7 + 5  # noqa: E731 -- Excel's character-to-pixel rule
        frozen = 30 + sum(
            px(ws.column_dimensions[wx._col(i)].width)
            for i in range(1, frozen_to)
            if not ws.column_dimensions[wx._col(i)].hidden
        )
        answer = px(ws.column_dimensions[wx._col(frozen_to)].width)
        return int((self.GRID_PX / zoom - frozen) // answer)

    def test_at_least_three_answer_columns_are_in_view(self) -> None:
        for source in (CALIBRATION, CATALOGUE):
            with self.subTest(source.name):
                self.assertGreaterEqual(self._visible_answer_columns(source), 3)

    def test_no_text_row_is_cut_off_at_excels_height_limit(self) -> None:
        # Narrower columns mean taller rows, and Excel stops at 409
        # points. A row that hits it hides the end of its abstract.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bogen.xlsx"
            wx.export_workbook(_load(CATALOGUE), path)
            ws = openpyxl.load_workbook(path)[wx.SHEET_RATING]
        for row in range(2, ws.max_row + 1):
            with self.subTest(row=row):
                self.assertLess(ws.row_dimensions[row].height, 409)


class RaterGuideTests(_Workbook):
    """The printed step-by-step guide that goes out with the workbook.

    It reaches the rater alongside the sheet, so it is held to the sheet's
    rule: nothing in it may lead to an answer. And it describes the
    workbook to someone who has never seen one, so every label it tells
    them to look for must be one the workbook actually shows.
    """

    def setUp(self) -> None:
        super().setUp()
        self.guide = GUIDE.read_text(encoding="utf-8")

    def test_the_guide_does_not_send_its_rater_to_the_answer_key(self) -> None:
        for doc in ea.EXPOSURE_DOCS:
            with self.subTest(doc.name):
                self.assertNotIn(doc.stem, self.guide)
        for set_name in ("claim_prefill", "catalog"):
            for key in ea.primary_labels(set_name):
                with self.subTest(set_name, key=key):
                    self.assertNotIn(key, self.guide)

    def test_each_column_is_asked_the_question_the_sheet_asks(self) -> None:
        for field in [*wx.VOCABULARIES, *sorted(wx.AGE_FIELDS)]:
            with self.subTest(field):
                self.assertIn(f"| {field} | {wx.FIELD_HINTS[field]} |", self.guide)

    def test_every_label_the_guide_points_to_is_in_the_workbook(self) -> None:
        wb, col = self.open()
        ins = wb[wx.SHEET_INSTRUCTIONS]
        shown = [wx.SHEET_INSTRUCTIONS, wx.SHEET_RATING, wx.SHEET_RUBRIC]
        shown += [wx.CONTEXT_LABELS[c] for c in wx.CONTEXT_LABELS]
        shown += [ins[ref.replace("C", "B")].value for ref in wx.PROTOCOL_CELLS.values()]
        shown.append(ins[wx.PROGRESS_CELL.replace("C", "B")].value)
        shown += {
            dv.errorTitle
            for dv in wb[wx.SHEET_RATING].data_validations.dataValidation
            if dv.type == "list"
        }
        for text in shown:
            with self.subTest(text):
                self.assertIn(text, self.guide)
        self.assertIn("Nr", col)
        self.assertIn("«Nr»", self.guide)

    def test_null_is_a_listed_value_only_where_the_guide_says(self) -> None:
        # The guide tells the rater that "null" in the rubric means an
        # empty cell, and names effect_direction as the one column whose
        # list offers "null" itself. True only while no other list does.
        with_null = [f for f, values in wx.VOCABULARIES.items() if "null" in values]
        self.assertEqual(with_null, ["effect_direction"])
        self.assertIn("Einzige Ausnahme ist die Spalte effect_direction", self.guide)

    def test_the_guide_rules_out_ai_help_and_translation(self) -> None:
        # Same rule as on the sheet, in the short version a rater reads
        # first and where an English text gets too hard.
        short = self.guide[self.guide.index("## Das Wichtigste in Kürze"):self.guide.index("## Was du brauchst")]
        self.assertIn("**keine KI**", short)
        self.assertIn("**Keine KI-Werkzeuge**", self.guide)
        self.assertIn("| Ich verstehe einen englischen Text nicht. | Nicht übersetzen lassen", self.guide)
        # And the protocol rows ask for AI use to be declared.
        rows = {line.split("|")[1].strip(): line for line in self.guide.splitlines()
                if line.startswith("| **")}
        self.assertIn("keine KI benutzt", rows["**Blind bewertet?**"])
        self.assertIn("KI", rows["**Notizen**"])

    def test_the_guide_lists_the_columns_in_the_order_of_the_sheet(self) -> None:
        # The guide tells the rater to work left to right, so its table
        # has to run the way the yellow columns do.
        rated = self.original["protocol"]["rated_fields"]
        rows = [line.split("|")[1].strip() for line in self.guide.splitlines()
                if line.startswith("| ") and line.split("|")[1].strip() in rated]
        self.assertEqual(rows, rated)
        self.assertIn("**von links nach rechts**", self.guide)
        self.assertIn("nach dem Vorgehen im Blatt «Rubrik»", self.guide)

    def test_the_columns_it_lets_go_are_the_ones_the_rubric_lets_go(self) -> None:
        # "Die Spalten mit «ALT:» darfst du ganz leer lassen" restates the
        # rubric. It holds only while the rubric still says so and "ALT:"
        # marks exactly the legacy fields.
        legacy = {f for f, hint in wx.FIELD_HINTS.items() if hint.startswith("ALT:")}
        self.assertEqual(legacy, {"evidence_strength", "age_range"})
        for path in (CALIBRATION, CATALOGUE):
            with self.subTest(path.name):
                self.assertIn(
                    "Wer nur die neue Skala bewerten will, laesst beide null",
                    _load(path)["rubrik_legacy_felder"],
                )
        self.assertIn("«ALT:»", self.guide)


if __name__ == "__main__":
    unittest.main()
