"""Render the rater's step-by-step guide as the PDF that is handed out.

docs/anleitung-bewertungsbogen.md is the single source. It reaches a rater
as a PDF or a printout, never as a link into the repository: the folder it
lives in holds documents that name cases together with their rating. This
script makes that PDF, so that it does not depend on somebody's scratch
directory.

    python scripts/build_rater_guide.py
    python scripts/build_rater_guide.py --worksheet eval/catalog_second_rater.json --out build/katalog

It writes three files, into build/rater-handout unless told otherwise:

    Anleitung_Bewertungsbogen.pdf              what the rater gets
    Anleitung_Bewertungsbogen.html             the page that PDF is printed from
    Anleitung_Bewertungsbogen_Bildschirm.html  the same text for a screen or a phone

Beyond converting Markdown it does three things, and each guards the round
rather than the layout:

* **The operator note stays behind.** The guide opens with a comment for the
  project lead. It is cut, and any other comment left in the page stops the
  build: a comment is invisible in the PDF but readable in the HTML.
* **Every `<!-- bild:name -->` marker becomes a schematic figure.** A marker
  the script cannot draw stops the build instead of leaving a hole.
* **The picture of the rating sheet is drawn from the worksheet** the Excel
  file is exported from: its columns, in its order, with the first column's
  list open. The columns were reordered once (rules 1.5.0); a picture drawn
  by hand would have gone on showing the old order.

The PDF is printed by a headless Chromium or Chrome: --browser, then $CHROME,
then the usual names on PATH. Without one, the two HTML files are still
written and the run fails, so that an older PDF is never mistaken for this
one; --html-only is the way to ask for exactly that.

markdown is imported lazily, like openpyxl in worksheet_xlsx: the pipeline
stays standard-library only, and only building the guide needs it. The screen
version loads its two typefaces from Google Fonts and falls back to system
fonts without a network; the page the PDF is printed from loads nothing.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

import worksheet_xlsx

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / "docs" / "anleitung-bewertungsbogen.md"
WORKSHEET = ROOT / "eval" / "claim_prefill_calibration.json"
OUT = ROOT / "build" / "rater-handout"

PDF_NAME = "Anleitung_Bewertungsbogen.pdf"
PRINT_NAME = "Anleitung_Bewertungsbogen.html"
SCREEN_NAME = "Anleitung_Bewertungsbogen_Bildschirm.html"

TITLE = "Bewertungsbogen ausfüllen"
SUMMARY = (
    "Schritt-für-Schritt-Anleitung zum Ausfüllen des Excel-Bewertungsbogens. Erklärt das "
    "Öffnen der Datei, die drei Blätter, das Ausfüllen der gelben Zellen von links nach "
    "rechts, das Protokoll und das Zurückschicken. Eine Lesespalte mit nummerierten "
    "Schritten und schematischen Excel-Abbildungen."
)

# Tried in this order when neither --browser nor $CHROME names one.
BROWSER_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")

# Yellow columns the schematic has room for; an arrow stands for the rest.
SHOWN_COLUMNS = 3
# The open list hangs below its cell and is cut off at the table's edge, so
# the table needs enough rows under it. Measured in Chromium 158 on
# 2026-12-13: a value is 17px high, the list's frame 4px, a row 39px.
LIST_VALUE_PX = 17
LIST_FRAME_PX = 4
GRID_ROW_PX = 39

STATIC_FIGURES = {
    "geschuetzte-ansicht": """
<figure class="fig">
  <div class="xl-bar">
    <span class="xl-bar-icon">ⓘ</span>
    <strong>GESCHÜTZTE ANSICHT</strong>
    <span class="xl-bar-text">Vorsicht – Dateien aus dem Internet können Viren enthalten. Wenn Sie sie nicht bearbeiten müssen, ist es sicherer, in der geschützten Ansicht zu bleiben.</span>
    <span class="xl-btn ring">Bearbeitung aktivieren</span>
  </div>
  <figcaption>Hier klicken. Schematisch, je nach Excel-Version sieht der Balken etwas anders aus.</figcaption>
</figure>""",
    "register": f"""
<figure class="fig">
  <div class="xl-tabs">
    <span class="xl-nav">◀ ▶</span>
    <span class="xl-tab">{worksheet_xlsx.SHEET_INSTRUCTIONS}</span>
    <span class="xl-tab active">{worksheet_xlsx.SHEET_RATING}</span>
    <span class="xl-tab">{worksheet_xlsx.SHEET_RUBRIC}</span>
    <span class="xl-plus">+</span>
  </div>
  <figcaption>Die Register unten links im Excel-Fenster.</figcaption>
</figure>""",
    "protokoll": """
<figure class="fig">
  <div class="xl-proto">
    <div class="pl">Name</div><div class="pf yellow"></div>
    <div class="pl">Datum</div><div class="pf yellow"></div>
    <div class="pl">Blind bewertet?</div><div class="pf yellow">ja <span class="dd-arrow inline">▾</span></div>
    <div class="pl">Notizen</div><div class="pf yellow tall"></div>
    <div class="pl strong">Ausgefüllt</div><div class="pf plain"><b>0</b> <span class="muted">von … Zellen</span></div>
  </div>
  <figcaption>Blatt «Anleitung», Bereich «Protokoll», schematisch.</figcaption>
</figure>""",
}
RATING_FIGURE = "bewertung"

# The figures are pictures of Excel, which is light in both themes, so
# they set their own colours. Shared by the print and the screen stylesheet.
FIGURE_CSS = """
.fig{margin:10px 0 12px;break-inside:avoid;page-break-inside:avoid}
figcaption{color:var(--muted);font-size:8.5pt;margin-top:4px}
.legend{display:flex;flex-direction:column;gap:2px;font-size:8.5pt;margin-top:6px}
.xl-bar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;background:#fdf1c4;color:#333;border:1px solid #e6cf7a;padding:7px 10px;font-size:8.5pt;border-radius:3px}
.xl-bar-text{flex:1 1 260px;color:#444;min-width:0}
.xl-btn{border:1px solid #8a8a8a;background:#fff;color:#222;padding:3px 9px;font-size:8.5pt;white-space:nowrap}
.ring{outline:3px solid #d9480f;outline-offset:2px;border-radius:2px}
.xl-tabs{display:flex;align-items:flex-end;flex-wrap:wrap;background:#f1f1f1;color:#333;border-top:1px solid #c8c8c8;padding:0 8px;font-size:9pt}
.xl-nav{color:#888;padding:5px 10px 5px 2px}
.xl-tab{padding:4px 14px;border:1px solid #c8c8c8;border-top:none;background:#e4e4e4;color:#333;margin-right:-1px}
.xl-tab.active{background:#fff;font-weight:600;color:#1e6b33;border-bottom:3px solid #1e6b33}
.xl-plus{padding:4px 10px;color:#888}
.xl-grid-wrap{overflow-x:auto}
.xl-grid{table-layout:fixed;font-size:8pt;color:#222;background:#fff;min-width:540px;margin:0;border-collapse:collapse;width:100%}
.xl-grid th,.xl-grid td{border:1px solid #c9c9c9;padding:3px 4px;position:relative;height:38px;text-align:left;vertical-align:top}
.xl-grid .xl-head th{background:#d9e1f2;color:#222;font-weight:600;font-size:7.5pt;line-height:1.25;height:auto}
.c-nr{width:4%}.c-txt{width:17%}.c-abs{width:22%}.c-typ{width:13%}.c-in{width:13%}.c-more{width:5%;text-align:center;color:#888;background:#fafafa}
.xl-grid .yellow,.xl-proto .yellow{background:#fff2cc}
.xl-grid .split{border-left:3px solid #7a7a7a}
.active-cell{outline:2px solid #1e6b33;outline-offset:-2px}
.ph{display:block;height:6px;border-radius:3px;background:#cfd4dc;margin:4px 0}
.w95{width:95%}.w90{width:90%}.w80{width:80%}.w70{width:70%}.w60{width:60%}.w50{width:50%}
.dd-arrow{position:absolute;right:2px;top:2px;width:14px;height:15px;border:1px solid #9a9a9a;background:#f3f3f3;color:#333;font-size:9px;line-height:13px;text-align:center}
.dd-arrow.inline{position:static;display:inline-block;margin-left:8px}
.dd-list{position:absolute;left:-1px;top:100%;z-index:2;background:#fff;color:#222;border:1px solid #9a9a9a;box-shadow:0 2px 6px rgba(0,0,0,.18);min-width:100%;font-size:8pt}
.dd-list div{padding:1px 6px;line-height:1.4}
.xl-proto{display:grid;grid-template-columns:130px minmax(0,300px);gap:4px 10px;align-items:center;font-size:9pt;background:#fff;color:#222;border:1px solid #c9c9c9;padding:10px;max-width:460px}
.pl.strong{font-weight:700}
.pf{height:20px;border:1px solid #bfbfbf;padding:1px 6px;display:flex;align-items:center;min-width:0}
.pf.tall{height:46px}
.pf.plain{border:none;padding:0}
.muted{color:#777}
.keep{break-inside:avoid;page-break-inside:avoid}
"""

PRINT_CSS = """
:root{--ink:#1d2430;--muted:#5b6575;--line:#d5dae2;--accent:#1f4e79;--accent-soft:#e8eef6;--yellow:#fff2cc;--yellow-line:#e3c766;--bg:#ffffff}
@page{size:A4;margin:16mm 17mm}
*{box-sizing:border-box}
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,"Segoe UI",Arial,sans-serif;font-size:10pt;line-height:1.45}
h1{font-size:21pt;line-height:1.2;margin:0 0 4px;color:var(--accent)}
.sub{color:var(--muted);margin:0 0 18px;font-size:9.5pt}
h2{font-size:12.5pt;margin:16px 0 5px;color:var(--accent);break-after:avoid;page-break-after:avoid}
h2.step{display:flex;align-items:center;gap:10px}
h2.step .n{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:50%;background:var(--accent);color:#fff;font-size:10.5pt;flex:none}
p{margin:6px 0}
ul,ol{margin:6px 0;padding-left:22px}
li{margin:2px 0}
code{font-family:"DejaVu Sans Mono",Consolas,monospace;font-size:9.5pt;background:var(--yellow);border:1px solid var(--yellow-line);padding:0 4px;border-radius:3px;color:#000}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:9.5pt;break-inside:avoid;page-break-inside:avoid}
th,td{border:1px solid var(--line);padding:4px 7px;text-align:left;vertical-align:top}
th{background:var(--accent-soft)}
.intro{background:var(--accent-soft);border-radius:8px;padding:10px 14px;margin:6px 0 4px}
.intro h2{margin-top:2px}
.tip{border-left:3px solid var(--accent);padding:2px 0 2px 10px;color:var(--muted)}
""" + FIGURE_CSS

SCREEN_CSS = """
/* Layout: one reading column of about 68 characters; the steps are a real sequence, so they carry numbers. */
:root{
  --bg:#f5f7fa; --surface:#ffffff; --ink:#1b2330; --muted:#566173; --line:#d6dce4;
  --accent:#1d5c8c; --accent-soft:#e5edf6; --on-accent:#ffffff;
  --cell:#fff2cc; --cell-line:#dcc061; --cell-ink:#3a2f00;
  --font-body:"Atkinson Hyperlegible",system-ui,-apple-system,"Segoe UI",sans-serif;
  --font-mono:"IBM Plex Mono",ui-monospace,Consolas,monospace;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#11151b; --surface:#19202a; --ink:#e4e8ee; --muted:#9ba6b6; --line:#2d3644;
  --accent:#8fbde8; --accent-soft:#1b2a3b; --on-accent:#0d1824;
  --cell:#3b3418; --cell-line:#86722f; --cell-ink:#f3e3a3; color-scheme:dark;
}}
:root[data-theme="dark"]{
  --bg:#11151b; --surface:#19202a; --ink:#e4e8ee; --muted:#9ba6b6; --line:#2d3644;
  --accent:#8fbde8; --accent-soft:#1b2a3b; --on-accent:#0d1824;
  --cell:#3b3418; --cell-line:#86722f; --cell-ink:#f3e3a3; color-scheme:dark;
}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font-body);font-size:17px;line-height:1.55;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));
  padding-top:calc(32px + env(safe-area-inset-top,0px));padding-bottom:calc(72px + env(safe-area-inset-bottom,0px))}
main{max-width:46rem;margin:0 auto;display:flex;flex-direction:column}
main > *{min-width:0}
h1{font-size:clamp(1.7rem,4.5vw,2.3rem);line-height:1.15;margin:0;color:var(--ink);text-wrap:balance;font-weight:700}
.sub{color:var(--muted);margin:.35rem 0 1.4rem;font-size:.95rem;letter-spacing:.02em}
h2{font-size:1.2rem;line-height:1.3;margin:2rem 0 .5rem;color:var(--accent);text-wrap:balance}
h2.step{display:flex;align-items:center;gap:.65rem}
h2.step .n{display:inline-flex;align-items:center;justify-content:center;flex:none;width:1.75rem;height:1.75rem;border-radius:50%;
  background:var(--accent);color:var(--on-accent);font-size:.95rem;font-variant-numeric:tabular-nums}
p{margin:.45rem 0}
ul,ol{margin:.45rem 0;padding-left:1.4rem;display:flex;flex-direction:column;gap:.25rem}
code{font-family:var(--font-mono);font-size:.88em;background:var(--cell);color:var(--cell-ink);border:1px solid var(--cell-line);padding:0 .3em;border-radius:3px}
code.field{background:transparent;border:none;color:var(--ink);padding:0;font-size:.85em}
.table-wrap{overflow-x:auto;margin:.6rem 0}
table{border-collapse:collapse;width:100%;font-size:.93rem;background:var(--surface)}
th,td{border:1px solid var(--line);padding:.4rem .6rem;text-align:left;vertical-align:top}
th{background:var(--accent-soft);color:var(--ink);font-weight:700}
.intro{background:var(--accent-soft);border-radius:10px;padding:.4rem 1.1rem 1rem;margin:.2rem 0}
.intro h2{margin-top:.9rem}
.tip{border-left:3px solid var(--accent);padding:.1rem 0 .1rem .8rem;color:var(--muted)}
a{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
""" + FIGURE_CSS + """
@media (max-width:30rem){body{font-size:16px}.xl-proto{grid-template-columns:6.5rem minmax(0,1fr)}}
"""


def _markdown():
    try:
        import markdown  # noqa: PLC0415 -- deliberately lazy, see module docstring
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise SystemExit(
            "markdown is needed to build the rater's guide: "
            "pip install -r requirements-dev.txt"
        ) from exc
    return markdown


def strip_operator_note(guide: str) -> str:
    """The guide without the comment that opens it for the project lead."""
    return re.sub(r"\A\s*<!--.*?-->\s*", "", guide, count=1, flags=re.S)


def rating_figure(rated: list[str]) -> str:
    """The rating sheet as the rater meets it: first columns, first list open."""
    shown = rated[:SHOWN_COLUMNS]
    values = worksheet_xlsx.VOCABULARIES.get(shown[0]) if shown else None
    if not values:
        raise SystemExit(
            "Nicht gebaut: Die Abbildung des Blatts «Bewertung» zeigt die Auswahlliste der "
            f"ersten gelben Spalte, und {shown[0] if shown else 'dieser Bogen'} hat keine."
        )
    more = len(rated) > len(shown)
    heads = "".join(
        f'<th class="c-in{" split" if i == 0 else ""}">{field.replace("_", "_<wbr>")}</th>'
        for i, field in enumerate(shown))
    rest = '<td class="c-in yellow"></td>' * (len(shown) - 1) + ('<td class="c-more"></td>' if more else "")
    options = "".join(f"<div>{value}</div>" for value in values)
    below = max(2, math.ceil((len(values) * LIST_VALUE_PX + LIST_FRAME_PX) / GRID_ROW_PX))
    rows = "".join(f"""
    <tr>
      <td class="c-nr">{n}</td>
      <td class="c-txt"><span class="ph w80"></span><span class="ph w60"></span></td>
      <td class="c-abs"><span class="ph w90"></span><span class="ph w95"></span><span class="ph w50"></span></td>
      <td class="c-typ"><span class="ph w70"></span></td>
      <td class="c-in yellow split"></td>{rest}
    </tr>""" for n in range(2, 2 + below))
    arrow_head = '<th class="c-more">→</th>' if more else ""
    arrow_legend = "\n    <span><b>→</b> Weitere gelbe Spalten folgen rechts.</span>" if more else ""
    return f"""
<figure class="fig">
  <div class="xl-grid-wrap">
  <table class="xl-grid">
    <tr class="xl-head">
      <th class="c-nr">Nr</th><th class="c-txt">Aussage</th><th class="c-abs">Abstract</th><th class="c-typ">Publikations&shy;typ</th>
      {heads}{arrow_head}
    </tr>
    <tr>
      <td class="c-nr">1</td>
      <td class="c-txt"><span class="ph w90"></span><span class="ph w70"></span></td>
      <td class="c-abs"><span class="ph w95"></span><span class="ph w90"></span><span class="ph w60"></span></td>
      <td class="c-typ"><span class="ph w80"></span></td>
      <td class="c-in yellow split active-cell">
        <span class="dd-arrow">▾</span>
        <div class="dd-list">{options}</div>
      </td>{rest}
    </tr>{rows}
  </table>
  </div>
  <div class="legend">
    <span><b>Links:</b> der Text des Falls, nur lesen.</span>
    <span><b>Rechts, gelb:</b> deine Antworten, von links nach rechts. Zelle anklicken, Pfeil, Wert wählen.</span>{arrow_legend}
  </div>
  <figcaption>Blatt «Bewertung», schematisch. Die grauen Balken stehen für den Text.</figcaption>
</figure>"""


def _once(html: str, old: str, new: str) -> str:
    """Replace a heading the layout hangs on; a guide without it stops the build."""
    if html.count(old) != 1:
        raise SystemExit(
            f"Nicht gebaut: Die Anleitung enthält {old!r} nicht genau einmal. Das Layout "
            "hängt an dieser Überschrift; scripts/build_rater_guide.py anpassen."
        )
    return html.replace(old, new)


def body(guide: str, rated: list[str]) -> str:
    """The guide as HTML, shared by the print and the screen page."""
    html = _markdown().markdown(strip_operator_note(guide), extensions=["tables"])
    for name, figure in {**STATIC_FIGURES, RATING_FIGURE: rating_figure(rated)}.items():
        html = html.replace(f"<!-- bild:{name} -->", figure)
    left = re.findall(r"<!--.*?-->", html, flags=re.S)
    if left:
        raise SystemExit(
            "Nicht gebaut: In der Anleitung steht ein Kommentar, der weder die Notiz am "
            f"Anfang noch eine bekannte Abbildung ist: {left[0][:80]}"
        )
    html = re.sub(r"<h1>(.*?)</h1>", r'<h1>\1</h1><p class="sub">Für den Excel-Bewertungsbogen</p>', html, count=1)
    html = re.sub(r"<h2>Schritt (\d+): (.*?)</h2>", r'<h2 class="step"><span class="n">\1</span>\2</h2>', html)
    # The summary box: from «Worum es geht» up to «Was du brauchst».
    html = _once(html, "<h2>Worum es geht</h2>", '<section class="intro"><h2>Worum es geht</h2>')
    html = _once(html, "<h2>Was du brauchst</h2>", "</section><h2>Was du brauchst</h2>")
    # A sentence that introduces a table, figure or numbered list stays with it.
    html = re.sub(r"(<p>[^<]*(?:<strong>[^<]*</strong>[^<]*)*:</p>\s*)(<table>.*?</table>|<figure.*?</figure>|<ol>.*?</ol>)",
                  r'<div class="keep">\1\2</div>', html, flags=re.S)
    return html.replace("<p>Warum zuerst speichern?", '<p class="tip">Warum zuerst speichern?', 1)


def print_page(html: str) -> str:
    """The A4 page the PDF is printed from. Loads nothing from the network."""
    return ('<!doctype html>\n<html lang="de-CH"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{TITLE}</title><style>{PRINT_CSS}</style></head>"
            f"<body><main>{html}</main></body></html>\n")


def screen_page(html: str, rated: list[str]) -> str:
    """The same text for reading on a screen: light and dark, down to phone width."""
    html = re.sub(r"(<table>.*?</table>)", r'<div class="table-wrap">\1</div>', html, flags=re.S)
    for field in rated:
        html = html.replace(f"<td>{field}</td>", f'<td><code class="field">{field}</code></td>')
    # viewport-fit=cover only together with the env() paddings in SCREEN_CSS.
    # claude:search is the description once more, under the name the page
    # host this version has been published on reads it by.
    return ('<!DOCTYPE html>\n<html lang="de-CH">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'<title>{TITLE}</title>\n'
            f'<meta name="description" content="{SUMMARY}">\n'
            f'<meta name="claude:search" content="{SUMMARY}">\n'
            '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=IBM+Plex+Mono:wght@400;500&display=swap">\n'
            f'<style>{SCREEN_CSS}</style>\n</head>\n<body>\n<main>\n{html}\n</main>\n</body>\n</html>\n')


def find_browser(
    explicit: str | None,
    environ: Mapping[str, str] = os.environ,
    which: Callable[[str], str | None] = shutil.which,
) -> str | None:
    """--browser, then $CHROME, then the usual names on PATH.

    A named browser is taken at its word. If it is not there, the run should
    fail on it, not quietly print with a different one.
    """
    named = explicit or environ.get("CHROME")
    if named:
        return named
    for name in BROWSER_NAMES:
        found = which(name)
        if found:
            return found
    return None


def print_pdf(page: Path, pdf: Path, browser: str) -> None:
    """Print the page to a PDF, or stop: a run must not end without saying so."""
    # --no-sandbox: with its sandbox on, Chromium does not start as root,
    # nor on runners that restrict user namespaces. The page is the file
    # written a moment ago and loads nothing from the network.
    command = [browser, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
               "--force-color-profile=srgb", f"--print-to-pdf={pdf}", page.resolve().as_uri()]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Nicht gedruckt: {browser} liess sich nicht ausführen ({exc}).") from exc
    if result.returncode != 0 or not pdf.is_file() or pdf.stat().st_size == 0:
        raise SystemExit(
            f"Nicht gedruckt: {browser} hat kein PDF geschrieben "
            f"(Rückgabewert {result.returncode}).\n{result.stderr.strip()[-2000:]}"
        )


def main(
    argv: list[str] | None = None,
    find: Callable[[str | None], str | None] = find_browser,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--guide", default=str(GUIDE), help="the guide's Markdown source")
    parser.add_argument("--worksheet", default=str(WORKSHEET),
                        help="the blank worksheet the Excel file is exported from")
    parser.add_argument("--out", default=str(OUT), help="output directory")
    parser.add_argument("--browser", help="path to a Chromium or Chrome (else $CHROME, else PATH)")
    parser.add_argument("--html-only", action="store_true", help="write the two pages, print no PDF")
    args = parser.parse_args(argv)

    worksheet = json.loads(Path(args.worksheet).read_text(encoding="utf-8"))
    rated = list(worksheet["protocol"]["rated_fields"])
    html = body(Path(args.guide).read_text(encoding="utf-8"), rated)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pdf = out / PDF_NAME
    # Whatever this run ends with, a PDF from an earlier one must not sit
    # beside the new pages and pass for their print.
    pdf.unlink(missing_ok=True)
    page = out / PRINT_NAME
    page.write_text(print_page(html), encoding="utf-8")
    screen = out / SCREEN_NAME
    screen.write_text(screen_page(html, rated), encoding="utf-8")
    print(f"Wrote {page}")
    print(f"Wrote {screen}")
    if args.html_only:
        return 0

    browser = find(args.browser)
    if browser is None:
        print(
            "Nicht gedruckt: kein Chromium oder Chrome gefunden. Mit --browser PFAD einen "
            f"angeben, oder {page.name} im Browser öffnen und als PDF drucken "
            "(--html-only beendet den Lauf dann ohne Fehler).",
            file=sys.stderr,
        )
        return 1
    print_pdf(page, pdf, browser)
    print(f"Wrote {pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
