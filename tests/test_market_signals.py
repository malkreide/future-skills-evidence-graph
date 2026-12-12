"""Tests for the Arbeitsmarkt-Signale layer (scripts/market_signals.py).

The layer puts labour-market signals next to the evidence in the radar. Its
rules are what keep it honest, so each rule has a test that fails when the
rule is taken out (see the Gegenprobe table in the pull request):

- every source is ranked only within itself;
- a corridor needs two sources of different signal type AND publisher;
- proxy mappings and ranks below a source's published top N never make a
  corridor, and an unpublished rank is never read as 0;
- a source that cannot be ranked (fewer than two entries in its universe)
  gets no position, never the top one, and the validator rejects it;
- a cycle whose children enter the labour market after every expectation
  horizon gets no signal;
- the repository must hold at least two independent sources (Zwei-Quellen-Regel);
- nothing of the layer flows into the skills or their scores.
"""

from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_site  # noqa: E402
import market_signals as ms  # noqa: E402
import validate_data  # noqa: E402
from common import load_records  # noqa: E402

INDEX_HTML = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
APP_JS = (ROOT / "site" / "assets" / "app.js").read_text(encoding="utf-8")
ESCO_FIXTURE = ROOT / "tests" / "fixtures" / "esco" / "transversal_level2_v1_2_1.json"


def value_source(source_id, signal_type, publisher, values, taxonomy="tax-a", horizon=(2027, 2032)):
    return {
        "id": source_id,
        "short_label": source_id,
        "publisher": publisher,
        "signal_type": signal_type,
        "horizon": {"from": horizon[0], "to": horizon[1]},
        "taxonomy": taxonomy,
        "scale": {"kind": "wert", "unit": "Prozentpunkte"},
        "items": [{"code": code, "label": code.upper(), "value": value, "page": 1} for code, value in values.items()],
    }


def rank_source(source_id, signal_type, publisher, ranks, universe, published, taxonomy="tax-b", horizon=(2015, 2026)):
    return {
        "id": source_id,
        "short_label": source_id,
        "publisher": publisher,
        "signal_type": signal_type,
        "horizon": {"from": horizon[0], "to": horizon[1]},
        "taxonomy": taxonomy,
        "scale": {
            "kind": "rang",
            "published_ranks": published,
            "universe_codes": universe,
            "universe_source": "test",
        },
        "items": [{"code": code, "label": code, "rank": rank, "page": 1} for code, rank in ranks.items()],
    }


def crosswalk(skill_id, taxonomy, code, match="direkt"):
    return {
        "id": f"xw-{taxonomy}-{skill_id}-{code}".lower().replace(".", "-"),
        "taxonomy": taxonomy,
        "skill_id": skill_id,
        "item_code": code,
        "item_label": code,
        "match": match,
        "rationale": "Testzuordnung mit genug Begruendung.",
    }


UNIVERSE = [f"T{i}" for i in range(1, 25)]


class NormalizationTests(unittest.TestCase):
    def test_value_source_ranks_descending_with_mean_rank_for_ties(self) -> None:
        source = value_source("s", "erwartung", "A", {"a": 10, "b": 5, "c": 5, "d": 1})
        self.assertEqual(ms.source_ranks(source), {"a": 1.0, "b": 2.5, "c": 2.5, "d": 4.0})
        positions = ms.source_positions(source)
        self.assertEqual(positions["a"], 3.0)
        self.assertEqual(positions["d"], 0.0)
        self.assertEqual(positions["b"], 1.5)

    def test_positions_do_not_depend_on_file_order(self) -> None:
        values = {"a": 10, "b": 5, "c": 5, "d": 1}
        forward = value_source("s", "erwartung", "A", values)
        backward = value_source("s", "erwartung", "A", dict(reversed(list(values.items()))))
        self.assertEqual(ms.source_positions(forward), ms.source_positions(backward))

    def test_rank_source_is_scaled_to_its_full_universe_not_its_published_top(self) -> None:
        # 24 ESCO groups, top 10 published: rank 10 is mid-table, not the bottom.
        source = rank_source("r", "beobachtung", "B", {"T1": 1, "T2": 2, "T10": 10}, UNIVERSE, 10)
        positions = ms.source_positions(source)
        self.assertEqual(positions["T1"], 3.0)
        self.assertAlmostEqual(positions["T2"], 2.870, places=3)
        self.assertAlmostEqual(positions["T10"], 1.826, places=3)

    def test_a_source_that_cannot_be_ranked_has_no_position_not_the_top_one(self) -> None:
        # One share ("1.8 % of postings ask for AI skills") is rank 1 of 1.
        # That says nothing about how high the skill stands, so: no position.
        single_value = value_source("s", "beobachtung", "P", {"ai": 1.8})
        self.assertEqual(ms.source_positions(single_value), {"ai": None})
        single_rank = rank_source("r", "beobachtung", "B", {"T1": 1}, ["T1"], 1)
        self.assertEqual(ms.source_positions(single_rank), {"T1": None})


class CorridorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.expectation = value_source("wef", "erwartung", "WEF", {"x": 60, "y": 40, "z": 10})
        self.observation = rank_source("adecco", "beobachtung", "Adecco", {"T1": 1, "T5": 5}, UNIVERSE, 10)

    def test_two_signal_types_from_two_publishers_make_a_corridor(self) -> None:
        mappings = [crosswalk("skill-a", "tax-a", "y"), crosswalk("skill-a", "tax-b", "T5", "teilweise")]
        result = ms.skill_signal("skill-a", [self.expectation, self.observation], mappings)
        self.assertEqual(result["status"], "korridor")
        self.assertEqual(result["low"], 1.5)
        self.assertAlmostEqual(result["high"], 2.478, places=3)

    def test_two_sources_of_the_same_signal_type_make_no_corridor(self) -> None:
        other = value_source("oecd", "erwartung", "OECD", {"y": 80, "q": 1}, taxonomy="tax-c")
        mappings = [crosswalk("skill-a", "tax-a", "y"), crosswalk("skill-a", "tax-c", "y")]
        result = ms.skill_signal("skill-a", [self.expectation, other], mappings)
        self.assertEqual(result["status"], "eine_quelle")
        self.assertIsNone(result["low"])

    def test_two_signal_types_from_one_publisher_make_no_corridor(self) -> None:
        same_house = copy.deepcopy(self.observation)
        same_house["publisher"] = "WEF"
        mappings = [crosswalk("skill-a", "tax-a", "y"), crosswalk("skill-a", "tax-b", "T5")]
        result = ms.skill_signal("skill-a", [self.expectation, same_house], mappings)
        self.assertEqual(result["status"], "eine_quelle")

    def test_proxy_mappings_never_count_for_the_corridor(self) -> None:
        one_proxy = [crosswalk("skill-a", "tax-a", "y"), crosswalk("skill-a", "tax-b", "T5", "proxy")]
        result = ms.skill_signal("skill-a", [self.expectation, self.observation], one_proxy)
        self.assertEqual(result["status"], "eine_quelle")
        both_proxy = [crosswalk("skill-a", "tax-a", "y", "proxy"), crosswalk("skill-a", "tax-b", "T5", "proxy")]
        result = ms.skill_signal("skill-a", [self.expectation, self.observation], both_proxy)
        self.assertEqual(result["status"], "nur_proxy")
        self.assertTrue(all(not entry["in_corridor"] for entry in result["entries"]))

    def test_rank_below_the_published_top_is_unknown_not_zero(self) -> None:
        # T20 exists in the taxonomy but is not among the published top 10.
        mappings = [crosswalk("skill-a", "tax-a", "y"), crosswalk("skill-a", "tax-b", "T20")]
        result = ms.skill_signal("skill-a", [self.expectation, self.observation], mappings)
        self.assertEqual(result["status"], "eine_quelle")
        unranked = next(entry for entry in result["entries"] if entry["item_code"] == "T20")
        self.assertIsNone(unranked["position"])
        self.assertIsNone(unranked["rank"])
        self.assertFalse(unranked["in_corridor"])
        self.assertIn("nicht unter den Top 10 (von 24)", unranked["raw_label"])

    def test_a_source_that_cannot_be_ranked_never_completes_a_corridor(self) -> None:
        # The case found while checking the PwC AI Jobs Barometer: a single
        # share next to the WEF rank 1 used to draw a corridor 3.0-3.0, i.e.
        # "the observation confirms rank 1" although the share was 1.8 %.
        share = value_source("pwc", "beobachtung", "PwC", {"ai": 1.8}, taxonomy="tax-p", horizon=(2025, 2025))
        share["scale"]["unit"] = "% der Inserate"
        mappings = [crosswalk("skill-a", "tax-a", "x"), crosswalk("skill-a", "tax-p", "ai", "teilweise")]
        result = ms.skill_signal("skill-a", [self.expectation, share], mappings)
        self.assertEqual(result["status"], "eine_quelle")
        self.assertIsNone(result["low"])
        unrankable = next(entry for entry in result["entries"] if entry["source_id"] == "pwc")
        self.assertIsNone(unrankable["position"])
        self.assertIsNone(unrankable["rank"])
        self.assertFalse(unrankable["in_corridor"])
        self.assertIn("nicht rangierbar", unrankable["raw_label"])
        self.assertIn("1.8 % der Inserate", unrankable["raw_label"])

    def test_skill_without_mapping_has_no_source(self) -> None:
        result = ms.skill_signal("skill-b", [self.expectation, self.observation], [])
        self.assertEqual(result, {"status": "keine_quelle", "low": None, "high": None, "entries": []})


class CycleReachTests(unittest.TestCase):
    def test_cycle_one_lies_beyond_every_expectation_horizon(self) -> None:
        sources = [value_source("wef", "erwartung", "WEF", {"x": 1}, horizon=(2027, 2032))]
        reach = ms.cycle_reach(sources, reference_year=2026)
        self.assertFalse(reach["Zyklus 1"]["reached"])
        self.assertEqual(reach["Zyklus 1"]["entry_year"], 2033)
        self.assertTrue(reach["Zyklus 2"]["reached"])
        self.assertTrue(reach["Zyklus 3"]["reached"])

    def test_observations_do_not_extend_the_horizon(self) -> None:
        sources = [rank_source("adecco", "beobachtung", "Adecco", {"T1": 1}, UNIVERSE, 10, horizon=(2015, 2040))]
        reach = ms.cycle_reach(sources, reference_year=2026)
        self.assertTrue(all(not cycle["reached"] for cycle in reach.values()))

    def test_cycle_ages_match_the_dashboard_cycle_filter(self) -> None:
        select = re.search(r'<select id="lp21CycleFilter">(.*?)</select>', INDEX_HTML, re.DOTALL)
        self.assertIsNotNone(select)
        options = re.findall(r'<option value="(Zyklus \d)">[^(]*\((\d+)–(\d+) J\.\)</option>', select.group(1))
        self.assertEqual({cycle: int(high) for cycle, _low, high in options}, ms.CYCLE_MAX_AGE)


def _patched_records(signals=None, crosswalks=None):
    real = load_records

    def fake(kind):
        if kind == "signals" and signals is not None:
            return signals
        if kind == "signal_crosswalks" and crosswalks is not None:
            return crosswalks
        return real(kind)

    return fake


class ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.signals = load_records("signals")
        cls.crosswalks = load_records("signal_crosswalks")

    def signal_errors(self, signals=None, crosswalks=None) -> list[str]:
        with mock.patch.object(validate_data, "load_records", _patched_records(signals, crosswalks)):
            errors = validate_data.validate_repository()
        return [error for error in errors if error.startswith(("signals", "signal_crosswalks"))]

    def source(self, signal_type: str) -> dict:
        return copy.deepcopy(next(s for s in self.signals if s["signal_type"] == signal_type))

    def test_repository_signals_validate(self) -> None:
        self.assertEqual(self.signal_errors(), [])

    def test_a_single_source_violates_the_two_source_rule(self) -> None:
        only_wef = [self.source("erwartung")]
        crosswalks = [m for m in self.crosswalks if m["taxonomy"] == only_wef[0]["taxonomy"]]
        errors = self.signal_errors(only_wef, crosswalks)
        self.assertTrue(any("Zwei-Quellen-Regel" in error for error in errors), errors)

    def test_two_sources_of_one_signal_type_violate_the_two_source_rule(self) -> None:
        observation = self.source("beobachtung")
        observation["signal_type"] = "erwartung"
        errors = self.signal_errors([self.source("erwartung"), observation])
        self.assertTrue(any("Zwei-Quellen-Regel" in error for error in errors), errors)

    def test_rank_sources_cannot_claim_more_than_they_publish(self) -> None:
        observation = self.source("beobachtung")
        observation["items"][0]["rank"] = 11
        errors = self.signal_errors([self.source("erwartung"), observation])
        self.assertTrue(any("Rang 11 > 10" in error for error in errors), errors)

    def test_duplicate_ranks_are_rejected(self) -> None:
        observation = self.source("beobachtung")
        observation["items"][1]["rank"] = observation["items"][0]["rank"]
        errors = self.signal_errors([self.source("erwartung"), observation])
        self.assertTrue(any("2-mal vergeben" in error for error in errors), errors)

    def test_ranked_item_must_belong_to_the_universe(self) -> None:
        observation = self.source("beobachtung")
        observation["scale"]["universe_codes"].remove(observation["items"][0]["code"])
        errors = self.signal_errors([self.source("erwartung"), observation])
        self.assertTrue(any("fehlt in universe_codes" in error for error in errors), errors)

    def test_value_items_need_a_value(self) -> None:
        expectation = self.source("erwartung")
        del expectation["items"][0]["value"]
        errors = self.signal_errors([expectation, self.source("beobachtung")])
        self.assertTrue(any("braucht value" in error for error in errors), errors)

    def test_value_source_with_a_single_item_is_rejected(self) -> None:
        expectation = self.source("erwartung")
        expectation["items"] = expectation["items"][:1]
        errors = self.signal_errors([expectation, self.source("beobachtung")])
        self.assertTrue(any("laesst sich nicht ranken" in error for error in errors), errors)

    def test_rank_source_with_a_single_code_universe_is_rejected(self) -> None:
        observation = self.source("beobachtung")
        first = observation["items"][0]
        first["rank"] = 1
        observation["items"] = [first]
        observation["scale"]["universe_codes"] = [first["code"]]
        observation["scale"]["published_ranks"] = 1
        errors = self.signal_errors([self.source("erwartung"), observation])
        self.assertTrue(any("laesst sich nicht ranken" in error for error in errors), errors)

    def test_crosswalk_to_an_unknown_code_is_rejected(self) -> None:
        crosswalks = copy.deepcopy(self.crosswalks)
        crosswalks[0]["item_code"] = "gibt-es-nicht"
        errors = self.signal_errors(crosswalks=crosswalks)
        self.assertTrue(any("Code gibt-es-nicht fehlt" in error for error in errors), errors)

    def test_crosswalk_must_point_at_a_learner_skill(self) -> None:
        crosswalks = copy.deepcopy(self.crosswalks)
        crosswalks[0]["skill_id"] = "skill-educator-ai-pedagogy"
        errors = self.signal_errors(crosswalks=crosswalks)
        self.assertTrue(any("keinen Lernenden-Skill" in error for error in errors), errors)


class RepositoryDataTests(unittest.TestCase):
    def test_rank_universe_is_the_recorded_esco_level_two(self) -> None:
        fixture = json.loads(ESCO_FIXTURE.read_text(encoding="utf-8"))
        self.assertRegex(fixture["_recorded_at"], r"^\d{4}-\d{2}-\d{2}$")
        recorded = [item["code"] for group in fixture["groups"] for item in group["narrower"]]
        self.assertEqual(len(recorded), 24)
        rank_sources = [s for s in load_records("signals") if s["scale"]["kind"] == "rang"]
        self.assertTrue(rank_sources)
        for source in rank_sources:
            with self.subTest(source["id"]):
                self.assertEqual(sorted(source["scale"]["universe_codes"]), sorted(recorded))

    def test_every_corridor_in_the_repository_obeys_the_rules(self) -> None:
        layer = ms.signal_layer(
            load_records("signals"), load_records("signal_crosswalks"), load_records("skills"), 2026
        )
        self.assertTrue(any(signal["status"] == "korridor" for signal in layer["skills"].values()))
        for skill_id, signal in layer["skills"].items():
            with self.subTest(skill_id):
                for entry in signal["entries"]:
                    if entry["position"] is not None:
                        self.assertTrue(0 <= entry["position"] <= ms.MAX_POSITION)
                    if entry["in_corridor"]:
                        self.assertIn(entry["match"], ms.CORRIDOR_MATCHES)
                if signal["status"] == "korridor":
                    used = [entry for entry in signal["entries"] if entry["in_corridor"]]
                    self.assertGreaterEqual(len({entry["signal_type"] for entry in used}), 2)
                    self.assertLessEqual(signal["low"], signal["high"])


class BuildTests(unittest.TestCase):
    def test_the_layer_never_touches_the_skills_or_their_scores(self) -> None:
        def without_signals(kind):
            return [] if kind in ("signals", "signal_crosswalks") else load_records(kind)

        with_layer = build_site.build_index()
        with mock.patch.object(build_site, "load_records", without_signals):
            without_layer = build_site.build_index()
        self.assertEqual(with_layer["skills"], without_layer["skills"])
        self.assertTrue(with_layer["market_signals"]["sources"])
        self.assertEqual(without_layer["market_signals"]["sources"], [])


class DashboardWiringTests(unittest.TestCase):
    def function_body(self, name: str) -> str:
        match = re.search(r"function " + name + r"\([^)]*\) \{(.*?)\n\}", APP_JS, re.DOTALL)
        self.assertIsNotNone(match, f"{name} not found in app.js")
        return match.group(1)

    def test_layer_is_off_by_default(self) -> None:
        toggle = re.search(r'<button[^>]*id="signalLayerToggle"[^>]*>', INDEX_HTML, re.DOTALL)
        self.assertIsNotNone(toggle)
        self.assertIn('aria-pressed="false"', toggle.group(0))
        self.assertRegex(APP_JS, r"signalLayer: false,")
        legends = re.findall(r'<span class="signal-legend"([^>]*)>', INDEX_HTML)
        self.assertEqual(len(legends), 2)
        self.assertTrue(all("hidden" in attributes for attributes in legends))

    def test_corridor_is_drawn_per_spoke_never_as_a_polygon(self) -> None:
        body = self.function_body("paintSignalLayer")
        self.assertIn("colors.signal", body)
        self.assertNotIn("closePath", body)
        self.assertNotIn("fillRadarPolygon", body)

    def test_unreached_cycle_suppresses_the_layer(self) -> None:
        body = self.function_body("signalLayerState")
        self.assertRegex(body, r"if \(reach && !reach\.reached\) \{\s*return \{\s*visible: false,")

    def test_dashboard_reads_the_layer_from_the_index(self) -> None:
        self.assertIn("state.marketSignals = payload.market_signals || null;", APP_JS)


if __name__ == "__main__":
    unittest.main()
