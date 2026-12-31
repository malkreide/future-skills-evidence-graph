"""Regression tests for the findings of the UX audit of 2026-12-31.

Each class names the check it guards (audit/findings/2026-12-31-<ID>.md).
Markup order, wiring and colour values are pinned here; focus, scrolling and
the rendered result are exercised in a browser by
audit/evidence/2026-12-31-wave1-verify.mjs.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
INDEX_HTML = (SITE / "index.html").read_text(encoding="utf-8")
APP_JS = (SITE / "assets" / "app.js").read_text(encoding="utf-8")
STYLES = (SITE / "assets" / "styles.css").read_text(encoding="utf-8")
SUBMIT_CSS = (SITE / "assets" / "submit.css").read_text(encoding="utf-8")
ARCH_CSS = (SITE / "assets" / "architektur.css").read_text(encoding="utf-8")


def function_body(name: str) -> str:
    match = re.search(rf"function {name}\([^\n]*\) \{{\n(.*?)\n\}}", APP_JS, re.DOTALL)
    assert match, f"{name} not found in app.js"
    return match.group(1)


def rule(css: str, selector: str) -> str:
    match = re.search(rf"^{re.escape(selector)} \{{(.*?)\}}", css, re.DOTALL | re.MULTILINE)
    assert match, f"{selector} not found"
    return match.group(1)


class EvidencePathTests(unittest.TestCase):
    """USE-006: every claim names and links its own source."""

    def test_supporting_and_contradicting_claims_show_their_sources(self) -> None:
        self.assertEqual(function_body("renderDetail").count("claimSources(claim, sourceMap)"), 2)

    def test_claim_sources_link_the_records_named_by_the_claim(self) -> None:
        body = function_body("claimSources")
        self.assertIn("claim.source_ids", body)
        self.assertIn("setSafeHref(link, source.url)", body)


class SelectionFocusTests(unittest.TestCase):
    """A11Y-001: selecting a skill never drops focus to <body>."""

    def test_a_selection_moves_focus_by_default(self) -> None:
        self.assertIn('{ focus = "card" } = {}', APP_JS)
        self.assertIn('if (focus === "card") focusSelectedCard = true;', function_body("selectSkill"))

    def test_the_matrix_hands_focus_to_the_detail(self) -> None:
        self.assertIn('selectSkill(id, { focus: "detail" })', function_body("openSkillDetail"))

    def test_the_detail_heading_can_take_focus(self) -> None:
        self.assertIn("title.tabIndex = -1;", function_body("renderDetail"))
        self.assertIn("heading.focus(", function_body("focusDetail"))


def _rgb(value: str) -> list[float]:
    return [int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)]


def contrast(first: list[float], second: list[float]) -> float:
    def luminance(rgb: list[float]) -> float:
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def tokens(theme: str) -> dict[str, list[float]]:
    selector = ":root" if theme == "light" else ':root[data-theme="dark"]'
    pairs = re.findall(r"--([\w-]+): (#[0-9a-f]{6});", rule(STYLES, selector))
    return {name: _rgb(value) for name, value in pairs}


class ContrastTests(unittest.TestCase):
    """A11Y-005: text at least 4.5:1, field outlines at least 3:1, both themes."""

    def test_the_formula_matches_the_wcag_reference_values(self) -> None:
        self.assertAlmostEqual(contrast(_rgb("#000000"), _rgb("#ffffff")), 21.0, places=2)
        self.assertAlmostEqual(contrast(_rgb("#777777"), _rgb("#ffffff")), 4.48, places=2)

    def test_green_text_on_its_tint(self) -> None:
        share = re.search(r"--green-tint: color-mix\(in srgb, var\(--green\) (\d+)%", STYLES)
        self.assertIsNotNone(share)
        part = int(share.group(1)) / 100
        for theme in ("light", "dark"):
            color = tokens(theme)
            tint = [g * part + s * (1 - part) for g, s in zip(color["green"], color["surface"])]
            self.assertGreaterEqual(contrast(color["green"], tint), 4.5, theme)

    def test_green_labels_use_the_tint(self) -> None:
        for css, selector in (
            (STYLES, ".pill.active"),
            (STYLES, ".chain-node"),
            (STYLES, '.view-toggle-buttons button[aria-pressed="true"]'),
            (ARCH_CSS, ".arch-tab.is-active"),
        ):
            self.assertIn("background: var(--green-tint);", rule(css, selector), selector)

    def test_submit_button_text(self) -> None:
        self.assertIn("  color: var(--surface);", rule(SUBMIT_CSS, ".submit-btn"))
        for theme in ("light", "dark"):
            color = tokens(theme)
            self.assertGreaterEqual(contrast(color["surface"], color["green"]), 4.5, theme)

    def test_form_field_outlines(self) -> None:
        for theme in ("light", "dark"):
            color = tokens(theme)
            for ground in ("surface", "surface-2"):
                self.assertGreaterEqual(contrast(color["field-border"], color[ground]), 3.0, theme)
        self.assertIn("var(--field-border)", rule(STYLES, ".toolbar input,\n.toolbar select"))
        self.assertIn("var(--field-border)", rule(SUBMIT_CSS, ".submit-card input,\n.submit-card textarea"))
        self.assertIn("var(--field-border)", rule(SUBMIT_CSS, ".dropzone"))


class SharedLinkTests(unittest.TestCase):
    """USE-007: every filter survives a shared link."""

    def test_the_url_is_written_from_the_map_it_is_read_from(self) -> None:
        for name in ("syncStateToUrl", "applyStateFromUrl"):
            self.assertIn("URL_PARAM_MAP", function_body(name), name)

    def test_the_map_covers_every_filter(self) -> None:
        def keys(constant: str) -> set[str]:
            block = re.search(rf"const {constant} = \{{(.*?)\n\}};", APP_JS, re.DOTALL)
            return set(re.findall(r"^  (\w+):", block.group(1), re.MULTILINE))

        params = {"search" if key == "q" else key for key in keys("URL_PARAM_MAP")}
        self.assertEqual(params, keys("FILTER_DEFAULTS"))


class EducatorViewTests(unittest.TestCase):
    """USE-010: "not applicable" is never shown as zero gaps."""

    def test_educator_tiles_show_a_dash_and_the_reason(self) -> None:
        body = function_body("renderLp21Comparison")
        branch = body.split('if (currentAudience() === "educator") {')[1].split("return;")[0]
        self.assertIn('tile.textContent = "–"', branch)
        self.assertNotRegex(branch, r'textContent = "0')
        self.assertIn('els.lp21SummaryNote.hidden = currentAudience() !== "educator"', body)
        self.assertIn('id="lp21SummaryNote"', INDEX_HTML)


class ResultNextToSearchTests(unittest.TestCase):
    """USE-008: the skill list follows the search, the overview comes after."""

    def test_section_order(self) -> None:
        order = [
            INDEX_HTML.index(marker)
            for marker in ('id="searchInput"', 'id="skillList"', 'id="metricSkills"', 'id="reviewFunnel"', 'id="lehrplan21"')
        ]
        self.assertEqual(order, sorted(order))

    def test_search_field_spans_columns_instead_of_outgrowing_one(self) -> None:
        self.assertNotRegex(STYLES, r"\.toolbar-fields label:first-child \{[^}]*min-width")
