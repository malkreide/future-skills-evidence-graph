"""Arbeitsmarkt-Signale: Korridor-Layer fuer das Netzdiagramm.

Signale sind Kontext, keine Evidenz. Nichts in diesem Modul fliesst in einen
Evidenz-Score oder in die LP21-Abdeckung; build_site.py haengt das Ergebnis
als eigenen Block an data/index.json.

Regeln (Methodik: docs/arbeitsmarkt-signale-methodik.md):

- Jede Quelle wird nur in sich selbst gerankt (Position 0-3 aus dem Rang).
  Werte verschiedener Quellen messen Verschiedenes; ein Mittelwert ueber
  Quellen hinweg waere ein Score, den es nicht gibt.
- Der Korridor einer Achse ist min-max ueber die Positionen der Quellen.
  Er entsteht nur, wenn mindestens zwei Quellen verschiedener Signalart
  (Erwartung, Beobachtung) UND verschiedener Herausgeber die Achse direkt
  oder teilweise abdecken. Sonst: "eine_quelle", "nur_proxy" oder
  "keine_quelle" - nie ein Wert 0.
- Eine Rangquelle, die nur die ersten N Raenge publiziert, liefert fuer
  alles darunter "nicht unter den Top N", keinen Rangwert.
- Eine Quelle, die sich nicht ranken laesst (weniger als MIN_UNIVERSE
  Eintraege in ihrer Taxonomie), liefert keine Position - nie die hoechste.
  Ein einzelner Anteil ("1,8 % der Inserate") ist Rang 1 von 1, sagt aber
  nichts darueber, wie weit oben der Skill steht.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

MAX_POSITION = 3.0
# Ein Rang braucht etwas, womit verglichen wird. Mit weniger Eintraegen im
# Universum einer Quelle gibt es keine Position (Formel: N - 1 im Nenner).
MIN_UNIVERSE = 2
SIGNAL_TYPES = ("erwartung", "beobachtung")
CORRIDOR_MATCHES = ("direkt", "teilweise")

# Eintritt in den Arbeitsmarkt frühestens nach der obligatorischen Schule
# (Lehrbeginn). Die Altersobergrenzen der Zyklen stehen gleich lautend in den
# Optionen von #lp21CycleFilter (site/index.html); ein Test prueft das.
LABOR_MARKET_ENTRY_AGE = 15
CYCLE_MAX_AGE = {"Zyklus 1": 8, "Zyklus 2": 12, "Zyklus 3": 15}


def _universe(source: dict[str, Any]) -> int:
    scale = source["scale"]
    if scale["kind"] == "rang":
        return len(scale["universe_codes"])
    return len(source["items"])


def _position(rank: float, universe: int) -> float | None:
    if universe < MIN_UNIVERSE:
        return None
    return round(MAX_POSITION * (1 - (rank - 1) / (universe - 1)), 3)


def source_ranks(source: dict[str, Any]) -> dict[str, float]:
    """Rang je Eintrag einer Quelle (1 = staerkstes Signal).

    Wertquellen werden absteigend gerankt; Gleichstaende erhalten den mittleren
    Rang (fractional ranking), damit die Reihenfolge der Datei keine Rolle
    spielt. Rangquellen liefern ihre publizierten Raenge unveraendert.
    """
    items = source["items"]
    if source["scale"]["kind"] == "rang":
        return {item["code"]: float(item["rank"]) for item in items}
    ordered = sorted(items, key=lambda item: -float(item["value"]))
    ranks: dict[str, float] = {}
    index = 0
    while index < len(ordered):
        tied = [item for item in ordered if item["value"] == ordered[index]["value"]]
        mean_rank = index + (len(tied) + 1) / 2
        for item in tied:
            ranks[item["code"]] = mean_rank
        index += len(tied)
    return ranks


def source_positions(source: dict[str, Any]) -> dict[str, float | None]:
    """Position 0-3 je Eintrag: 3 = Rang 1, 0 = letzter Rang der Quelle.

    None, wenn sich die Quelle nicht ranken laesst (siehe MIN_UNIVERSE).
    """
    universe = _universe(source)
    return {code: _position(rank, universe) for code, rank in source_ranks(source).items()}


def _value_text(source: dict[str, Any], item: dict[str, Any]) -> str:
    value = item["value"]
    sign = "+" if value > 0 else ""
    return f"{sign}{value:g} {source['scale']['unit']}"


def _raw_label(source: dict[str, Any], item: dict[str, Any] | None, rank: float | None) -> str:
    universe = _universe(source)
    if universe < MIN_UNIVERSE:
        text = f"nicht rangierbar: {universe} Eintrag in der Quelle, ein Rang braucht mindestens {MIN_UNIVERSE}"
        if item is not None and source["scale"]["kind"] == "wert":
            text += f" ({_value_text(source, item)})"
        return text
    if item is None:
        published = source["scale"].get("published_ranks", universe)
        return f"nicht unter den Top {published} (von {universe})"
    rank_text = f"{rank:g}"
    if source["scale"]["kind"] == "rang":
        return f"Rang {rank_text} von {universe}"
    return f"Rang {rank_text} von {universe} ({_value_text(source, item)})"


def _corridor_pair(entries: list[dict[str, Any]]) -> bool:
    for first, second in combinations(entries, 2):
        if first["signal_type"] != second["signal_type"] and first["publisher"] != second["publisher"]:
            return True
    return False


def skill_signal(
    skill_id: str,
    sources: list[dict[str, Any]],
    crosswalks: list[dict[str, Any]],
) -> dict[str, Any]:
    """Alle Signal-Eintraege einer Achse samt Korridor-Status."""
    entries: list[dict[str, Any]] = []
    for source in sources:
        ranks = source_ranks(source)
        universe = _universe(source)
        items = {item["code"]: item for item in source["items"]}
        for mapping in crosswalks:
            if mapping["skill_id"] != skill_id or mapping["taxonomy"] != source["taxonomy"]:
                continue
            item = items.get(mapping["item_code"])
            rank = ranks.get(mapping["item_code"])
            position = _position(rank, universe) if item is not None and rank is not None else None
            ranked = position is not None
            entries.append(
                {
                    "source_id": source["id"],
                    "source_label": source["short_label"],
                    "publisher": source["publisher"],
                    "signal_type": source["signal_type"],
                    "item_code": mapping["item_code"],
                    "item_label": item["label"] if item else mapping["item_label"],
                    "match": mapping["match"],
                    "rank": rank if ranked else None,
                    "position": position,
                    "raw_label": _raw_label(source, item, rank),
                    "page": item["page"] if item else None,
                    "in_corridor": ranked and mapping["match"] in CORRIDOR_MATCHES,
                }
            )
    corridor = [entry for entry in entries if entry["in_corridor"]]
    if _corridor_pair(corridor):
        positions = [entry["position"] for entry in corridor]
        return {"status": "korridor", "low": min(positions), "high": max(positions), "entries": entries}
    if corridor:
        status = "eine_quelle"
    elif entries:
        status = "nur_proxy"
    else:
        status = "keine_quelle"
    return {"status": status, "low": None, "high": None, "entries": entries}


def cycle_reach(sources: list[dict[str, Any]], reference_year: int) -> dict[str, dict[str, Any]]:
    """Reicht ein Erwartungssignal bis zum Arbeitsmarkteintritt eines Zyklus?

    Beobachtungen beschreiben die Gegenwart und verlaengern keinen Horizont.
    """
    horizon_end = max(
        (source["horizon"]["to"] for source in sources if source["signal_type"] == "erwartung"),
        default=None,
    )
    reach: dict[str, dict[str, Any]] = {}
    for cycle, max_age in CYCLE_MAX_AGE.items():
        entry_year = reference_year + max(0, LABOR_MARKET_ENTRY_AGE - max_age)
        reach[cycle] = {
            "entry_year": entry_year,
            "horizon_end": horizon_end,
            "reached": horizon_end is not None and entry_year <= horizon_end,
        }
    return reach


def signal_layer(
    sources: list[dict[str, Any]],
    crosswalks: list[dict[str, Any]],
    skills: list[dict[str, Any]],
    reference_year: int,
) -> dict[str, Any]:
    """Der Block market_signals in data/index.json."""
    return {
        "reference_year": reference_year,
        "sources": [
            {
                key: source[key]
                for key in (
                    "id",
                    "title",
                    "short_label",
                    "publisher",
                    "published",
                    "url",
                    "signal_type",
                    "measure",
                    "horizon",
                    "region",
                    "sample",
                    "licence",
                    "taxonomy_label",
                )
            }
            for source in sources
        ],
        "skills": {
            skill["id"]: skill_signal(skill["id"], sources, crosswalks)
            for skill in skills
            if skill.get("audience", "learner") == "learner"
        },
        "cycles": cycle_reach(sources, reference_year),
    }


def two_source_problems(sources: list[dict[str, Any]]) -> list[str]:
    """Zwei-Quellen-Regel fuer den Datenbestand als Ganzes.

    Ein Layer aus nur einer Quelle (oder nur einer Signalart, oder nur einem
    Herausgeber) waere genau die Ein-Quellen-Sicht, die er verhindern soll.
    """
    if not sources:
        return []
    if _corridor_pair(sources):
        return []
    labels = ", ".join(f"{source.get('id')} ({source.get('signal_type')})" for source in sources)
    return [
        "signals: Zwei-Quellen-Regel verletzt - es braucht mindestens zwei Quellen "
        f"verschiedener Signalart und verschiedener Herausgeber, vorhanden: {labels}"
    ]


def source_problems(source: dict[str, Any]) -> list[str]:
    """Pruefungen, die das JSON-Schema nicht ausdruecken kann."""
    problems: list[str] = []
    source_id = source.get("id", "<missing id>")
    horizon = source.get("horizon", {})
    if horizon.get("from", 0) > horizon.get("to", 0):
        problems.append(f"signals:{source_id} horizon.from liegt nach horizon.to")
    items = source.get("items", [])
    for code, count in Counter(item.get("code") for item in items).items():
        if count > 1:
            problems.append(f"signals:{source_id} item {code} kommt {count}-mal vor")
    scale = source.get("scale", {})
    countable = items if scale.get("kind") == "wert" else scale.get("universe_codes", [])
    if scale.get("kind") in ("wert", "rang") and len(countable) < MIN_UNIVERSE:
        problems.append(
            f"signals:{source_id} laesst sich nicht ranken: {len(countable)} Eintrag/Eintraege "
            f"in der Taxonomie, mindestens {MIN_UNIVERSE} noetig"
        )
    if scale.get("kind") == "wert":
        for item in items:
            if "value" not in item or "rank" in item:
                problems.append(f"signals:{source_id} item {item.get('code')} braucht value und keinen rank")
    elif scale.get("kind") == "rang":
        universe = scale.get("universe_codes", [])
        published = scale.get("published_ranks", 0)
        if published > len(universe):
            problems.append(f"signals:{source_id} published_ranks {published} > Anzahl universe_codes {len(universe)}")
        if len(items) > published:
            problems.append(f"signals:{source_id} hat {len(items)} Raenge, publiziert sind nur {published}")
        for item in items:
            if "rank" not in item or "value" in item:
                problems.append(f"signals:{source_id} item {item.get('code')} braucht rank und keinen value")
            elif item["rank"] > published:
                problems.append(f"signals:{source_id} item {item.get('code')} Rang {item['rank']} > {published}")
            if item.get("code") not in universe:
                problems.append(f"signals:{source_id} item {item.get('code')} fehlt in universe_codes")
        for rank, count in Counter(item.get("rank") for item in items).items():
            if count > 1:
                problems.append(f"signals:{source_id} Rang {rank} ist {count}-mal vergeben")
    return problems


def crosswalk_problems(
    sources: list[dict[str, Any]],
    crosswalks: list[dict[str, Any]],
    skills: list[dict[str, Any]],
) -> list[str]:
    problems: list[str] = []
    learner_ids = {skill["id"] for skill in skills if skill.get("audience", "learner") == "learner"}
    known: dict[str, set[str]] = {}
    for source in sources:
        codes = known.setdefault(source["taxonomy"], set())
        codes.update(item["code"] for item in source["items"])
        codes.update(source["scale"].get("universe_codes", []))
    pairs = Counter((m.get("taxonomy"), m.get("skill_id"), m.get("item_code")) for m in crosswalks)
    reported: set[tuple[Any, ...]] = set()
    for mapping in crosswalks:
        mapping_id = mapping.get("id", "<missing id>")
        if mapping.get("skill_id") not in learner_ids:
            problems.append(f"signal_crosswalks:{mapping_id} verweist auf keinen Lernenden-Skill: {mapping.get('skill_id')}")
        taxonomy = mapping.get("taxonomy")
        if taxonomy not in known:
            problems.append(f"signal_crosswalks:{mapping_id} Taxonomie {taxonomy} hat keine Signalquelle")
        elif mapping.get("item_code") not in known[taxonomy]:
            problems.append(f"signal_crosswalks:{mapping_id} Code {mapping.get('item_code')} fehlt in {taxonomy}")
        key = (taxonomy, mapping.get("skill_id"), mapping.get("item_code"))
        if pairs[key] > 1 and key not in reported:
            reported.add(key)
            problems.append(f"signal_crosswalks:{mapping_id} Zuordnung {key} ist doppelt")
    return problems
