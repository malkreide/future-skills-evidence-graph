# Methodik: Arbeitsmarkt-Signale im Netzdiagramm

Der Layer «Arbeitsmarkt-Signale» legt neben die Evidenz und die
Lehrplan-21-Abdeckung eine dritte Sicht: Wie stark gewichten unabhängige
Arbeitsmarktquellen eine Kompetenz? Die Kinder von heute wechseln irgendwann
in den Beruf; der Layer macht sichtbar, ob der Arbeitsmarkt die Skills des
Katalogs ähnlich priorisiert. Er ist **Kontext, keine Evidenz**: Nichts davon
fliesst in einen Evidenz-Score, in die LP21-Abdeckung oder in einen Filter.
Ein Test (`tests/test_market_signals.py`, `BuildTests`) prüft, dass die
Skills im Index mit und ohne Signale identisch sind. Dieselbe Regel gilt
seit Scoring-Methode 1.3.0 für Claims vom Typ `labor_market_forecast`
([Bewertungsanker](evidenz-bewertung-anker.md#kontext-ist-keine-evidenz)).

Der Layer ist im Netzdiagramm **standardmässig aus** und wird über die
Schaltfläche «Arbeitsmarkt-Signale» zugeschaltet (URL-Parameter `signale=1`).

## Warum mindestens zwei Quellen

Eine einzelne Quelle, etwa der WEF Future of Jobs Report, ist eine
Arbeitgeberbefragung grosser Firmen über ihre Erwartungen. Sie ist
interessengeleitet, global gemittelt und misst eine Erwartung, keine
Nachfrage. Als alleinige Grundlage würde der Layer genau die
Ein-Quellen-Sicht in die Schulplanung tragen, die das Projekt sonst vermeidet.

Deshalb gilt die **Zwei-Quellen-Regel** auf zwei Ebenen:

1. **Datenbestand** (`scripts/validate_data.py`): Sobald es Signalquellen
   gibt, braucht es mindestens zwei Quellen mit *verschiedener Signalart* und
   *verschiedenem Herausgeber*. Sonst schlägt die Validierung fehl und die
   Seite wird nicht gebaut.
2. **Achse** (`scripts/market_signals.py`): Ein Korridor entsteht nur, wenn
   zwei solche Quellen dieselbe Achse direkt oder teilweise abdecken.

Die Signalarten:

| Signalart | Bedeutung | Beispiel |
| --- | --- | --- |
| `erwartung` | Prognose oder Befragung über die Zukunft | WEF-Arbeitgeberbefragung 2027–2032 |
| `beobachtung` | Gemessene Nachfrage in der Gegenwart | Schweizer Stelleninserate 2015–2026 |

Verschiedene Herausgeber verlangt die Regel, weil zwei Datenreihen aus
demselben Haus (etwa Befragung und Plattformdaten im selben Bericht) nicht
unabhängig sind.

## Quellen (Stand Dezember 2026)

| Quelle | Art | Horizont | Region | Grundlage | Was übernommen ist |
| --- | --- | --- | --- | --- | --- |
| WEF Future of Jobs Report 2027, Fig. 3.7, Spalte Europa | Erwartung | 2027–2032 | Europa | 1568 Arbeitgeber ab 500 Mitarbeitenden, 55 Volkswirtschaften | Nettoanteil «steigend minus sinkend» für 34 Fähigkeiten, S. 45 |
| Adecco Group Swiss Job Market Index, Studie Q1 2026, Tab. A3 (mit Stellenmarkt-Monitor Schweiz, UZH) | Beobachtung | 2015–2026 | Schweiz | über 1 Mio. Stelleninserate, Anforderungen nach ESCO klassiert | Rangfolge der Top 10 von 24 überfachlichen ESCO-Gruppen, S. 11 |

Warum die Europa-Spalte und nicht das Schweizer WEF-Profil: Für die Schweiz
weist der Bericht nur rund 34 antwortende Firmen aus. Für eine Rangfolge über
34 Fähigkeiten ist das zu dünn; die Europa-Spalte beruht auf deutlich mehr
Antworten und deckt den Schweizer Kontext immer noch besser ab als der
globale Durchschnitt.

Warum nicht OECD Skills for Jobs: Die Datenbank wäre die naheliegende zweite
Quelle (beobachtete Engpässe, Schweiz enthalten). Aus der Arbeitsumgebung
dieses Repositorys war sie beim Aufbau nicht erreichbar. Sie ist der erste
Kandidat für eine dritte Quelle.

**Urheberrecht.** Beide Berichte sind urheberrechtlich geschützt (der
WEF-Bericht mit «All rights reserved»). Im Repository liegen nur einzelne
Kennzahlen mit Seitenangabe, keine Berichte und keine Textpassagen.

## Von der Quelle zur Position 0–3

Die Quellen messen Verschiedenes: Prozentpunkte einer Erwartung hier,
Nennungen pro Inserat dort. Ein gemeinsamer Wert über beide hinweg wäre ein
Score, den es nicht gibt. Deshalb wird **jede Quelle nur in sich selbst
gerankt**:

- **Wertquellen** (WEF): absteigend nach Wert; Gleichstände erhalten den
  mittleren Rang, damit die Reihenfolge in der Datei keine Rolle spielt.
- **Rangquellen** (Adecco/UZH): der publizierte Rang.

Daraus wird die Position: `3 × (1 − (Rang − 1) / (N − 1))`. Rang 1 ergibt 3,
der letzte Rang 0. `N` ist die ganze Taxonomie der Quelle, nicht nur der
publizierte Ausschnitt: 34 WEF-Fähigkeiten beziehungsweise 24
ESCO-Gruppen. Dass ESCO v1.2.1 auf Ebene 2 genau diese 24 überfachlichen
Gruppen führt, belegt eine aufgezeichnete API-Antwort mit Aufnahmedatum
(`tests/fixtures/esco/transversal_level2_v1_2_1.json`).

Die Position heisst also «wie weit oben steht der Skill in *dieser* Quelle».
Sie ist auf derselben Achse wie Evidenz und LP21-Abdeckung gezeichnet, aber
**nicht mit ihnen vergleichbar**. Im Tooltip steht deshalb immer der
Rohwert: Rang, Wert, Einheit, Seite.

**Unbekannt ist nicht schwach.** Adecco/UZH publizieren nur die ersten 10
von 24 Gruppen. Eine Gruppe ausserhalb der Top 10 hat keinen Rangwert; sie
erscheint als «nicht unter den Top 10 (von 24)» und zählt nicht für den
Korridor. Sie wird nie als 0 gezeichnet.

**Nicht rangierbar ist nicht stark.** Ein Rang braucht etwas, womit
verglichen wird. Eine Quelle mit nur einem Eintrag in ihrer Taxonomie,
etwa ein einzelner Anteil wie «1,8 % der Schweizer Inserate verlangen einen
KI-Skill» (PwC AI Jobs Barometer 2026), ist Rang 1 von 1. Das sagt nichts
darüber, wie weit oben der Skill steht. Die Formel oben hätte für `N = 1`
keinen Nenner; früher setzte der Code solche Einträge auf die Höchstposition
3 und hätte zusammen mit dem WEF-Rang 1 einen Korridor 3–3 gezeichnet,
also eine Bestätigung, die die Quelle nicht hergibt. Deshalb gilt doppelt:
`validate_data.py` lehnt Quellen mit weniger als zwei Einträgen
(Wertquellen) beziehungsweise weniger als zwei Codes im Universum
(Rangquellen) ab, und die Berechnung gibt ihnen keine Position, auch dann,
wenn sie ohne Validierung gebaut wird. Im Tooltip steht «nicht rangierbar».
Ein solcher Anteil kann Kontext sein, aber kein Korridor.

## Zuordnung: Crosswalks

Jede Quelle hat ihre eigene Taxonomie. Die Brücke zu den Future Skills
liegt in `data/signal_crosswalks/`, eine Datei pro Taxonomie. Jede
Zuordnung trägt eine Stärke und eine Begründung:

| Stärke | Bedeutung | Zählt für den Korridor |
| --- | --- | --- |
| `direkt` | Gleicher Gegenstand | ja |
| `teilweise` | Die Kategorie deckt einen Teil des Skills ab | ja |
| `proxy` | Nur eine Näherung | nein, nur im Tooltip |

Strittige Zuordnungen bleiben sichtbar statt entschieden: Datenkompetenz ist
beim WEF sowohl «AI, automation and data application» als auch «Mathematical
and statistical thinking» zugeordnet. Beide Lesarten stehen im Tooltip; käme
ein Korridor zustande, würden beide ihn verbreitern.

## Korridor statt Linie

Der Korridor einer Achse reicht vom tiefsten bis zum höchsten Wert der
Quellen, die ihn bilden (min–max). Gezeichnet wird er **pro Speiche**, als
Balken entlang der Achse, nie als geschlossenes Polygon: Ein Polygon müsste
zwischen Achsen ohne Korridor interpolieren und dort Werte erfinden.

Achsen mit Signal, aber ohne Korridor, erhalten einen offenen, gepunkteten
Ring am Achsenende. Er steht auf jeder Achse an derselben Stelle und
markiert damit einen Status, keinen Wert. Unter dem Diagramm listet eine
Zusammenfassung, welche Achsen einen Korridor haben, welche nur eine
Quellenart, welche nur Näherungen und welche keine Quelle.

Der Stand bei Einführung: Ein Korridor entsteht auf 4 von 14 Achsen
(Kollaboratives Problemlösen, Resilienz, Selbstreguliertes Lernen,
Kritisches Denken). Die KI-Achsen haben keinen: Der WEF setzt AI literacy auf
Rang 1, in den überfachlichen ESCO-Gruppen der Stelleninserate hat KI aber
keine Entsprechung. Das ist ein Befund, kein Fehler: Die stärkste
Arbeitsmarktaussage zu KI beruht derzeit auf Erwartungen, nicht auf
beobachteter Nachfrage.

## Kopplung an die Zyklen

Ein Signal hat einen Horizont. Wer heute im Zyklus 1 ist, tritt frühestens
nach der obligatorischen Schule in den Arbeitsmarkt ein:

`Eintrittsjahr = Bezugsjahr + max(0, 15 − höchstes Alter im Zyklus)`

Bezugsjahr ist das Jahr des Builds. Liegt das Eintrittsjahr nach dem Ende
aller *Erwartungs*-Horizonte, zeigt der Layer für diesen Zyklus nichts,
sondern den Hinweis «Kein Arbeitsmarktsignal reicht so weit». Beobachtungen
verlängern keinen Horizont: Sie beschreiben die Gegenwart. Bei Einführung
(Bezugsjahr 2026, WEF bis 2032) gilt: Zyklus 3 ab 2026 und Zyklus 2 ab 2029
liegen im Horizont, Zyklus 1 ab 2033 nicht. Die Altersgrenzen stehen
gleich lautend im Zyklus-Filter des Dashboards; ein Test prüft das.

## Eine Quelle hinzufügen

1. Datensatz nach `schemas/signal_source.schema.json` in `data/signals/`
   anlegen: Signalart, Horizont, Region, Stichprobe, Lizenz, Taxonomie,
   Skala (`wert` oder `rang` mit dem ganzen Universum der Codes), Einträge
   mit Seitenangabe.
2. Für eine neue Taxonomie die Zuordnungen nach
   `schemas/signal_crosswalk.schema.json` in `data/signal_crosswalks/`
   anlegen, jede mit Stärke und Begründung.
3. `python scripts/validate_data.py` prüft Schema, Ränge, Codes, Lernenden-Skills,
   die Rangierbarkeit (mindestens zwei Einträge im Universum) und die
   Zwei-Quellen-Regel.

## Grenzen

- **Verschiedene Konstrukte.** Erwartetes Wachstum und heutige Häufigkeit sind
  nicht dasselbe. Der Korridor zeigt, ob zwei so verschiedene Blickwinkel
  einen Skill ähnlich weit oben einordnen, nicht «wie wichtig» er ist.
- **Ränge statt Abstände.** Rangpositionen verwerfen, wie weit zwei Werte
  auseinanderliegen. Das ist gewollt, weil die Werte zwischen Quellen nicht
  vergleichbar sind, kostet aber Information innerhalb einer Quelle.
- **Crosswalks sind redaktionelle Urteile**, wie die LP21-Abdeckung. Sie
  sind begründet und laufen über Pull Requests, aber ohne Inter-Rater-Verfahren.
- **Region.** Die Erwartungsquelle ist europäisch, die Beobachtung schweizerisch.
- **Überfachlich statt beruflich.** Die ESCO-Gruppen der Ebene 2 sind grob;
  berufsspezifische Fähigkeiten (z. B. digitale Fachkompetenzen) fehlen.

## Geplante Ausbaustufe: Berufsdaten-Brücke

Viele belastbare Arbeitsmarktdaten liegen nicht auf Skill-, sondern auf
Berufsebene vor: der Cedefop Skills Forecast (bis 2035, Schweiz enthalten),
der Adecco/UZH Fachkräftemangel-Index und das SECO-Indikatorensystem zum
Fachkräftebedarf. Über die ESCO-Verknüpfung von Berufen und Fähigkeiten
liessen sie sich in Skill-Signale übersetzen. Das ist als eigenes Vorhaben
geplant und nicht Teil dieses Layers, weil die Übersetzung Beruf → Skill
eine zusätzliche, eigene Annahmenschicht ist, die eigene Prüfungen braucht.
