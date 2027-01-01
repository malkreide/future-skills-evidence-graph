from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
from datetime import UTC, datetime
from pathlib import Path

from common import ROOT, load_records, write_json
from market_signals import signal_layer
from review_funnel import review_funnel
from score_context import (
    effect_summary,
    is_effect_claim,
    quality_vs_breadth_note,
    rank_spans,
    score_contexts,
)
from score_evidence import is_context_claim, reviewed_claim_scores
from validate_data import validate_repository

# Matches local CSS/JS references in the HTML, e.g. src="./assets/app.js".
# External URLs and data: URIs never match because they lack an assets/ segment.
_ASSET_REF = re.compile(r'(src|href)="((?:\.?/)?assets/[^"?]+\.(?:css|js))"')


def _fingerprint_assets(output: Path) -> None:
    """Append a content hash query to local asset links so browsers refetch them
    after a change. Without this, the unversioned styles.css / app.js can stay
    cached and mix with freshly deployed HTML, breaking the layout."""

    def replace(match: re.Match[str]) -> str:
        attribute, ref = match.group(1), match.group(2)
        asset = output / "assets" / ref.split("assets/", 1)[1]
        try:
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:10]
        except OSError:
            return match.group(0)
        return f'{attribute}="{ref}?v={digest}"'

    for page in output.glob("*.html"):
        page.write_text(_ASSET_REF.sub(replace, page.read_text(encoding="utf-8")), encoding="utf-8")


# Fields the dashboard never renders, stripped from the shipped index. The
# abstracts dominate the payload (the client downloads and parses the WHOLE
# index on every visit), and the assist blocks are reviewer-only provenance.
# The versioned files in data/ keep every field — this trims the transport,
# not the record. site/assets/app.js reads: sources(title, url, publisher,
# year, source_type), claims(statement, evidence_*, text_anchor, *_skill_ids),
# skills(everything), frameworks(everything).
_DROPPED_SOURCE_FIELDS = ("abstract", "assist")
_DROPPED_CLAIM_FIELDS = ("assist",)


def _slim(records: list[dict], dropped: tuple[str, ...]) -> list[dict]:
    return [
        {key: value for key, value in record.items() if key not in dropped}
        for record in records
    ]


def build_index() -> dict[str, object]:
    claims = load_records("claims")
    skills = load_records("skills")
    sources = load_records("sources")
    # Derived at build time rather than stored in data/skills/*.json: a second
    # persisted value computed from the same formula would be a second thing
    # that can drift from it. The dashboard needs it, the record does not.
    sources_by_id = {source["id"]: source for source in sources}
    claim_scores = reviewed_claim_scores(claims, sources_by_id)
    spans = rank_spans(skills, claims, sources_by_id)
    contexts = score_contexts(skills, claim_scores)
    claims_by_id = {claim["id"]: claim for claim in claims}
    for skill in skills:
        context = dict(contexts[skill["id"]])
        context["rank_span"] = spans.get(skill["id"])
        context["note"] = quality_vs_breadth_note(context)
        context.update(effect_summary(skill, claims_by_id, claim_scores))
        skill["score_context"] = context
    # The dashboard lists context claims next to the evidence. Without a mark
    # a reader would count more claims than the score says it rests on.
    for claim in claims:
        if is_context_claim(claim):
            claim["context_only"] = True
        elif is_effect_claim(claim):
            claim["effect_claim"] = True
    now = datetime.now(UTC).replace(microsecond=0)
    return {
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "sources": _slim(sources, _DROPPED_SOURCE_FIELDS),
        "claims": _slim(claims, _DROPPED_CLAIM_FIELDS),
        "skills": skills,
        "frameworks": load_records("frameworks"),
        # Derived like score_context: the dashboard's review funnel needs the
        # stage counts, the records only carry their own status.
        "review_funnel": review_funnel(sources, claims, skills),
        # Arbeitsmarkt-Signale fuer den zuschaltbaren Korridor im Netzdiagramm.
        # Ein eigener Block, damit nichts davon in skills/score_context landet:
        # Signale sind Kontext, keine Evidenz (docs/arbeitsmarkt-signale-methodik.md).
        "market_signals": signal_layer(
            load_records("signals"), load_records("signal_crosswalks"), skills, now.year
        ),
    }


def _make_writable_and_retry(function, path, _exc_info) -> None:
    os.chmod(path, stat.S_IWRITE)
    function(path)


def build_site(output: Path) -> None:
    output = output.resolve()
    root = ROOT.resolve()
    if root not in output.parents and output != root:
        raise ValueError(f"Refusing to build outside repository: {output}")

    errors = validate_repository()
    if errors:
        raise SystemExit("Validation failed. Run scripts/validate_data.py for details.")

    if output.exists():
        shutil.rmtree(output, onerror=_make_writable_and_retry)
    output.mkdir(parents=True)

    site_dir = ROOT / "site"
    for item in site_dir.iterdir():
        target = output / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)
    _fingerprint_assets(output)
    index = build_index()
    write_json(output / "data" / "index.json", index)
    # Winzige Meta-Datei nur mit generated_at, damit das Status-Panel den
    # Datenstand anzeigen kann, ohne die ganze (~324 KB) index.json erneut zu
    # laden. [PERF-004]
    write_json(output / "data" / "meta.json", {"generated_at": index["generated_at"]})


def main() -> int:
    parser = argparse.ArgumentParser(description="Build static dashboard output.")
    parser.add_argument("--output", default="public", help="Output directory.")
    args = parser.parse_args()
    build_site(ROOT / args.output)
    print(f"Built {args.output}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
