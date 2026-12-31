"""Regression tests for the findings of the UX audit of 2026-12-31.

Each class names the check it guards (audit/findings/2026-12-31-<ID>.md).
Markup order, wiring and colour values are pinned here; focus, scrolling and
the rendered result are exercised in a browser by
audit/evidence/2026-12-31-wave1-verify.mjs, -wave2-verify.mjs and
-wave3-verify.mjs.
"""

from __future__ import annotations

import json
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
        self.assertEqual(function_body("renderDetail").count("claimItem(claim, sourceMap"), 2)
        self.assertIn("claimSources(claim, sourceMap)", function_body("claimItem"))

    def test_claim_sources_link_the_records_named_by_the_claim(self) -> None:
        body = function_body("claimSources")
        self.assertIn("claim.source_ids", body)
        self.assertIn("setSafeHref(link, source.url)", body)


class SelectionFocusTests(unittest.TestCase):
    """A11Y-001: selecting a skill never drops focus to <body>."""

    def test_a_selection_moves_focus_by_default(self) -> None:
        self.assertIn('{ focus = "card", from = null } = {}', APP_JS)
        self.assertIn('if (focus === "card") focusSelectedCard = true;', function_body("selectSkill"))

    def test_the_matrix_hands_focus_to_the_detail(self) -> None:
        self.assertIn('selectSkill(id, { focus: "detail", from:', function_body("openSkillDetail"))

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
        self.assertIn("grid-column: 1 / -1;", rule(STYLES, ".search-field"))
        self.assertNotRegex(STYLES, r"\.search-field \{[^}]*min-width")

    def test_name_matches_come_before_matches_in_claims(self) -> None:
        self.assertIn(".sort(searchComparator(query, skillComparator(", function_body("filteredSkills"))
        self.assertIn(
            "Number(nameMatches(b, query)) - Number(nameMatches(a, query)) || compare(a, b)",
            function_body("searchComparator"),
        )

    def test_a_new_search_selects_its_best_match(self) -> None:
        self.assertIn("if (best) state.selectedSkillId = best.id;", APP_JS)
        self.assertIn('els.searchInput.addEventListener("input", debouncedSearch);', APP_JS)

    def test_the_hit_count_sits_at_the_search_field_and_leads_to_the_list(self) -> None:
        field = INDEX_HTML[INDEX_HTML.index('class="search-field"') : INDEX_HTML.index('id="statusFilter"')]
        self.assertIn('id="showResults"', field)
        self.assertIn("updateShowResults(shown);", function_body("updateFilterSummary"))
        self.assertIn('els.showResults.addEventListener("click", showResults);', APP_JS)


class LoadErrorTests(unittest.TestCase):
    """USE-009: a failed load is said on top, in plain words, with a way out."""

    def test_the_message_comes_first_and_offers_a_retry(self) -> None:
        self.assertLess(INDEX_HTML.index('id="loadError"'), INDEX_HTML.index('class="intro"'))
        self.assertIn('id="retryLoad"', INDEX_HTML)
        self.assertIn('role="alert"', INDEX_HTML)

    def test_the_developer_hint_stays_in_the_console(self) -> None:
        self.assertIn("console.error(error);", function_body("start"))
        self.assertNotIn("error.message", APP_JS)

    def test_nothing_renders_zeros_without_data(self) -> None:
        self.assertIn("if (!state.loaded) return;", function_body("render"))
        self.assertIn("if (!state.loaded ||", function_body("renderLp21Comparison"))
        for tile in ("metricSkills", "metricClaims", "metricSources", "metricCandidate", "lp21GapCount"):
            self.assertIn(f'<span id="{tile}">–</span>', INDEX_HTML)


class BackButtonTests(unittest.TestCase):
    """USE-003: opening a skill adds a history entry, filters do not."""

    def test_a_chosen_skill_is_pushed_and_popstate_is_handled(self) -> None:
        self.assertIn("if (push) window.history.pushState(push", function_body("syncStateToUrl"))
        self.assertIn('window.addEventListener("popstate", handlePopState);', APP_JS)
        self.assertIn('from: "#skillList"', function_body("selectFromCard"))
        self.assertIn('from: "#lp21MatrixBody"', function_body("openSkillDetail"))

    def test_arrow_keys_do_not_fill_the_history(self) -> None:
        self.assertIn("selectSkill(cards[next].dataset.skillId);", function_body("handleSkillListKeydown"))

    def test_going_back_drops_filters_the_entry_did_not_have(self) -> None:
        body = function_body("handlePopState")
        self.assertLess(body.index("resetControls();"), body.index("applyStateFromUrl();"))


class QuotedLanguageTests(unittest.TestCase):
    """A11Y-007: English evidence on the German page is marked as English."""

    def test_quoted_fields_go_through_the_language_mark(self) -> None:
        self.assertIn('element.lang = "en"', function_body("setQuoted"))
        detail = function_body("renderDetail")
        for field in ("skill.definition}`", "mapping.competency)", "change.reason)"):
            self.assertRegex(detail, rf"quoted\([^\n]*{re.escape(field)}")
        self.assertIn("setQuoted(text, change.change)", detail)
        self.assertEqual(APP_JS.count("setQuoted(link, source.title)"), 2)
        self.assertEqual(function_body("translated").count('quoted(original, "p")'), 2)

    def test_the_rule_tells_the_curriculum_texts_from_the_english_ones(self) -> None:
        source = re.search(r"const GERMAN_WORDS = /(.*)/i;", APP_JS).group(1)
        german = re.compile(source, re.IGNORECASE)
        for path in (SITE.parent / "data" / "skills").glob("*.json"):
            for skill in json.loads(path.read_text(encoding="utf-8")):
                self.assertIsNone(german.search(skill["definition"]), skill["id"])
                self.assertIsNone(german.search(skill["uncertainty"]), skill["id"])
                if skill.get("definition_de"):
                    self.assertIsNotNone(german.search(skill["definition_de"]), skill["id"])


class TargetSizeTests(unittest.TestCase):
    """A11Y-010: 44 px for the disclosures, 24 px for links and sliders."""

    def test_minimum_heights(self) -> None:
        self.assertIn("min-height: 44px;", rule(STYLES, ".advanced-filters summary"))
        disclosure = rule(STYLES, ".score-info summary,\n.change-log summary,\n.original-text summary")
        self.assertIn("line-height: 20px;", disclosure)
        self.assertIn("padding: 12px 0;", disclosure)
        self.assertIn("min-height: 24px;", rule(STYLES, ".matrix-skill-link"))
        self.assertIn("min-height: 24px;", rule(STYLES, '.toolbar input[type="range"]'))

    def test_the_diagram_scrolls_instead_of_shrinking(self) -> None:
        narrow = ARCH_CSS.split("@media (max-width: 920px) {")[1]
        self.assertIn("overflow-x: auto;", narrow)
        self.assertRegex(narrow, r"min-width: 7\d\dpx;")


class OneCycleFilterTests(unittest.TestCase):
    """USE-004: one cycle filter, one rule, the same skills everywhere."""

    def test_there_is_one_cycle_control(self) -> None:
        self.assertEqual(INDEX_HTML.count('<option value="all">Alle Zyklen</option>'), 1)
        self.assertFalse(re.search(r"[#\"]ageFilter", INDEX_HTML + APP_JS))

    def test_list_and_comparison_share_the_selection(self) -> None:
        self.assertIn("skillMatchesCycle(skill, cycle)", function_body("filteredSkills"))
        self.assertIn("new Set(filteredSkills()", function_body("renderLp21Comparison"))
        self.assertIn("selection.has(mapping.skill_id)", function_body("renderLp21Comparison"))

    def test_old_links_keep_their_cycle(self) -> None:
        self.assertIn('LEGACY_AGE_PARAM[params.get("age")]', function_body("applyStateFromUrl"))


class PlainLanguageTests(unittest.TestCase):
    """USE-002: no raw enum values or internal terms on the page."""

    def test_trend_words_match_the_filter(self) -> None:
        block = re.search(r"const TREND_DE = \{(.*?)\n\};", APP_JS, re.DOTALL).group(1)
        labels = dict(re.findall(r'(\w+): "([^"]+)"', block))
        select = re.search(r'<select id="trendFilter">(.*?)</select>', INDEX_HTML, re.DOTALL).group(1)
        options = dict(re.findall(r'<option value="(\w+)">([^<]+)</option>', select))
        options.pop("all")
        self.assertEqual(labels, options)
        self.assertIn("TREND_DE[skill.trend]", function_body("renderDetail"))

    def test_internal_terms_are_gone(self) -> None:
        for term in ("Future Evidence", "Curriculum Mapping", "Framework-Mappings", "Mappings im Filter", ">Gap<"):
            self.assertFalse(term in INDEX_HTML + APP_JS, term)

    def test_the_change_log_is_folded(self) -> None:
        self.assertIn("changeDetails.append(item)", function_body("renderDetail"))

    def test_a_german_version_never_replaces_the_original(self) -> None:
        body = function_body("translated")
        self.assertIn("details.append(summary, quoted(original", body)
        self.assertIn("translated(claim.statement_de, claim.statement)", function_body("claimItem"))
        self.assertIn("translated(skill.uncertainty_de, skill.uncertainty", function_body("renderDetail"))

    def test_german_versions_match_their_original(self) -> None:
        # A translation that drops or changes a figure changes the evidence.
        pairs = []
        for kind, field in (("claims", "statement"), ("skills", "uncertainty")):
            for path in (SITE.parent / "data" / kind).glob("*.json"):
                for record in json.loads(path.read_text(encoding="utf-8")):
                    if f"{field}_de" in record:
                        self.assertIn(record["status"], ("reviewed", "active"), record["id"])
                        pairs.append((record["id"], record[field], record[f"{field}_de"]))
        self.assertTrue(pairs)
        for record_id, original, german in pairs:
            figures = [sorted(re.findall(r"\d+", text.replace("K-12", ""))) for text in (original, german)]
            self.assertEqual(*figures, record_id)
            self.assertNotIn("ß", german, record_id)
