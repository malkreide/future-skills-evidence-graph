# Remediation-Plan: Future Skills Evidence Graph — Stand 2026-12-31

**Basis:** [Audit-Report 2026-12-31](reports/2026-12-31-audit.md) · Score: 79/100 (25/26 verifiziert) · Ziel: ≥ 90, null critical/high

Der abgeschlossene Plan vom Juli liegt unter [remediation-plan-2026-07-18.md](remediation-plan-2026-07-18.md).

## Spielregeln

- Ein Finding = ein Commit, Message-Format: `fix(<kategorie>): <beschreibung> [<CHECK-ID>]`
- Nach jedem Fix: Checkbox abhaken, Finding-Status auf `in-remediation`
- `accepted-risk` nur mit Begründung im Finding

## Welle 1 — high und schnelle Korrekturen

USE-007 und USE-010 sind low, aber klein und verfälschen Aussagen. USE-008 kommt zuletzt, weil es das Layout umbaut.

- [x] **USE-006** Evidenzpfad: Aussagen nennen ihre Quelle nicht (high, S) — [Finding](findings/2026-12-31-USE-006.md)
      Erster Schritt: Unter jeder Aussage die Quelle(n) aus `claim.source_ids` mit Herausgeber, Jahr und Link anzeigen. `sourceLink()` besteht bereits und kann wiederverwendet werden.
- [x] **A11Y-001** Tastaturfokus geht nach der Auswahl verloren (high, S) — [Finding](findings/2026-12-31-A11Y-001.md)
      Erster Schritt: In `selectSkill()` den Fokus nach dem Neuaufbau setzen: bei der Liste auf die gewählte Karte, beim Sprung aus der Matrix auf die Überschrift des Details (`tabindex="-1"`).
- [x] **A11Y-005** Zu schwacher Kontrast, vor allem beim Absenden im dunklen Modus (high, S) — [Finding](findings/2026-12-31-A11Y-005.md)
      Erster Schritt: `.submit-btn`: `color: var(--surface)` statt `#fff`.
- [x] **USE-007** Fünf Filter fehlen im geteilten Link (low, S) — [Finding](findings/2026-12-31-USE-007.md)
      Erster Schritt: `syncStateToUrl()` über `URL_PARAM_MAP` laufen lassen, damit Lesen und Schreiben dieselbe Liste verwenden. Test ergänzen, der jeden Filter hin und zurück prüft.
- [x] **USE-010** Lehrenden-Sicht meldet «0 Zukunftslücken» (low, S) — [Finding](findings/2026-12-31-USE-010.md)
      Erster Schritt: Kacheln auf «–» setzen und mit «gilt nur für Lernende» beschriften, oder den ganzen Bereich ausblenden.
- [x] **USE-008** Suche und Ergebnis liegen mehrere Bildschirme auseinander (high, M) — [Finding](findings/2026-12-31-USE-008.md)
      Erster Schritt: Skill-Liste und Detail direkt unter «Filter & Suche» stellen.

## Welle 2 — medium

- [x] **USE-009** Ladefehler ist versteckt und für Entwickler formuliert (medium, S) — [Finding](findings/2026-12-31-USE-009.md)
      Erster Schritt: Meldung oben auf der Seite anzeigen («Der Katalog konnte nicht geladen werden. Bitte Seite neu laden.») mit Knopf «Erneut versuchen». Trichter und Kacheln in einen Fehlerzustand setzen, den Entwicklerhinweis nur in die Konsole schreiben.
- [x] **USE-003** Zurück-Taste verlässt die Seite (medium, S) — [Finding](findings/2026-12-31-USE-003.md)
      Erster Schritt: Skill-Auswahl mit `history.pushState` speichern und `popstate` behandeln. Filter bei `replaceState` belassen. Im Detail zusätzlich «Zurück zur Übersicht» anbieten.
- [x] **A11Y-007** Englische Texte ohne Sprachauszeichnung (medium, S) — [Finding](findings/2026-12-31-A11Y-007.md)
      Erster Schritt: `lang = "en"` auf den betroffenen Elementen setzen. Mit deutscher Fassung (USE-002) nur noch auf dem Original.
- [x] **A11Y-010** Kleine Klickziele am Handy (medium, S) — [Finding](findings/2026-12-31-A11Y-010.md)
      Erster Schritt: `min-height: 44px` für die beiden Aufklapper, 24 px für Matrix-Links und Regler. Architektur-Diagramm auf schmalen Bildschirmen grösser zeichnen und scrollbar machen.
- [x] **USE-004** Zwei Filter für denselben Zyklus mit verschiedenen Ergebnissen (medium, M) — [Finding](findings/2026-12-31-USE-004.md)
      Erster Schritt: Einen einzigen Zyklus-Filter führen, der auf Liste und Vergleich wirkt. Falls beide Sichten bleiben, den Unterschied benennen: «Altersband» gegenüber «im Lehrplan 21 zugeordnet».
- [x] **USE-002** Belege und Fachbegriffe bleiben für Laien unverständlich (medium, L) — [Finding](findings/2026-12-31-USE-002.md)
      Erster Schritt: Sofort: Trendwerte und Tabellenköpfe übersetzen, Änderungsprotokoll zuklappen (Aufwand S).

Stand USE-002: Begriffe übersetzt, Protokoll zugeklappt, Anzeige für `statement_de` und
`uncertainty_de` vorbereitet. Die deutschen Fassungen (59 Aussagen inkl. Gegenbeleg,
16 Unsicherheitstexte) sind von Claude entworfen, am 2026-12-31 von einem Menschen freigegeben und
eingetragen.

⚠ A11Y-007 vor USE-002 umsetzen: Die Sprachauszeichnung hilft sofort, die Übersetzung braucht menschliche Prüfung.

## Welle 3 — Reste aus dem Re-Audit und Vorsorge

[Re-Audit 2026-12-31](reports/2026-12-31-re-audit.md): Score 99/100, 11 von 12 Findings geschlossen.

- [x] **USE-008** Am Handy nach der Suche nichts sichtbar (medium, S) — [Finding](findings/2026-12-31-USE-008.md)
- [x] **USE-008** Namenstreffer stehen nicht zuerst (medium, S) — [Finding](findings/2026-12-31-USE-008-reihenfolge.md)
- [ ] Ungeprüfte Aussagen aus `index.json` in eine eigene Datei auslagern (Warnung zu PERF-004)

## Nicht angegangen (accepted-risk)

| Check | Begründung | Entschieden von | Datum |
|---|---|---|---|
| | | | |

---

**Prognose nach Welle 1:** 90 Punkte, null offene high-Findings. Danach Re-Audit (Phase C im ux-audit-Skill).
