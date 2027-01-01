# Methodik: Wie verlässlich sind unsere Eval-Labels?

Jedes CI-Gate des Projekts misst eine Pipeline gegen `gold` und behandelt
`gold` als Wahrheit. Keines misst, wie reproduzierbar `gold` selbst ist.
Dieses Dokument schliesst diese Lücke — oder genauer: es macht sie
messbar, benennt, was heute darüber bekannt ist (wenig), und legt fest,
wie ein gemessener Wert die bestehenden Schwellen einordnen wird.

## Warum das zählt

[kurate.org](https://kurate.org/) validiert seine KI-Bewertungen an 62
ICLR-Papers mit 262 Expertenreviews. Die berichtete Übereinstimmung
zwischen KI und Experte beträgt 76,1 % — und daneben steht die
Übereinstimmung **zwischen zwei Experten**: 79,5 %. Erst das zweite
Paar Zahlen macht das erste lesbar. 76,1 % ist nicht „24 % falsch",
sondern „fast an der Decke dessen, was Menschen untereinander schaffen".

Ohne diese Decke ist jede Schwelle blind gesetzt. Zwei Fehler werden
möglich, und man kann nicht unterscheiden, welcher vorliegt:

- Eine Schwelle liegt **über** der Decke. Sie verlangt eine Konsistenz,
  die die Bewertenden selbst nicht erreichen — die Pipeline kann sie nur
  zufällig halten.
- Ein gemessener Wert liegt **auf** der Decke. Weiteres Anziehen misst
  dann nur noch Label-Rauschen, nicht Modellqualität.

## Wo unsere Schwellen heute verankert sind

Zur Klarstellung, weil es leicht falsch dargestellt wird: Die Floors in
`.github/workflows/validate.yml` sind **keine willkürlich gewählten
runden Zahlen**. [OPERATIONS.md](../OPERATIONS.md) leitet sie systematisch
her — gemessener Wert minus explizit begründeter Spielraum, mit einer
Sensitivitätsrechnung dazu, wie stark ein einzelner Umschlag die Metrik
bewegt:

| Metrik | gemessen | Floor | Spielraum |
| --- | --- | --- | --- |
| `age_range`-Precision | 0,91 | 0,80 | 0,11 |
| `outcome`-Precision | 0,87 | 0,75 | 0,12 |
| `context`-Precision | 0,96 | 0,85 | 0,11 |
| `evidence_strength`-Precision | 0,80 | 0,70 | 0,10 |
| GATED-Precision (age + strength) | 0,85 | 0,80 | 0,05 |
| Abstention (Skill-Links) | 0,93 | 0,85 | 0,08 |

(Gemessene Werte aus dem Lauf der beiden Eval-Skripte am 2026-08-09.
OPERATIONS.md nennt an zwei Stellen leicht ältere Zahlen aus früheren
Aufnahmegenerationen — massgeblich ist die Ausgabe der Skripte.)

OPERATIONS.md begründet dort auch, **warum** manche Metrik kein Gate
trägt: Bei der Skill-Link-Precision bewegt ein einziger Umschlag den Wert
um 0,071, bei der Abstention nur um 0,025 — deshalb ist die eine ein
Gate und die andere ausdrücklich nur eine Stolperdrahtschwelle.

Diese Herleitung ist sauber. Sie verankert die Floors aber an der
**gemessenen Leistung der Pipeline**, nicht an der Decke, unter der diese
Messung stattfindet. Genau das ist die offene Flanke: `evidence_strength`
misst 0,80 gegen ein Gate von 0,70. Wenn zwei Bewertende bei
`evidence_strength` nur zu etwa 80 % übereinstimmen, ist 0,80 bereits die
Decke — der Spielraum von 0,10 fängt dann Label-Rauschen ab statt
Modell-Regression, und das Gate kann eine echte Verschlechterung nicht
mehr von Bewertungsstreuung trennen. Ob das so ist, weiss heute niemand.

## Was heute gemessen ist: fast nichts, und warum

Im Repository gibt es genau zwei Label-Quellen, die **dieselben** Objekte
beurteilen:

- `eval/relevance_labeled.json` — kuratierte redaktionelle Labels.
- `eval/relevance_harvested.json` — Labels, die
  `scripts/promote_candidate.py` bei jeder Review-Entscheidung automatisch
  mitschreibt.

Sie überschneiden sich in **16 Titeln**, und die Labels stimmen in
16 von 16 Fällen überein. Das sieht nach einer geschenkten Baseline aus.
Es ist keine.

`scripts/eval_agreement.py` meldet diesen Vergleich deshalb als
**PROVENANCE UNVERIFIED**. Die Gründe:

- Alle 16 überlappenden Fälle wurden zwischen dem 2026-06-20 und dem
  2026-06-29 geerntet — sämtlich **vor dem ersten Commit des
  Repositories** (2026-07-12). Die Versionsgeschichte kann also nicht
  belegen, welches Urteil zuerst da war.
- 12 der 16 kuratierten Einträge tragen `origin: "live_run"`, laut dem
  README des Sets „real candidates from the live pipeline runs" — also
  aus denselben Läufen, deren Review-Entscheidungen geerntet wurden.
- Ihre `note`-Felder lesen sich wie Review-Begründungen („WASH
  public-health review; 'education' is incidental"). Das schreibt jemand
  **beim Entscheiden**, nicht beim blinden Nachbewerten.

Die wahrscheinlichste Geschichte ist eine einzige Review-Sitzung, die
sowohl die Entscheidung traf (und automatisch geerntet wurde) als auch
den kuratierten Eintrag von Hand anlegte. Dann sind die 16/16 keine
Übereinstimmung, sondern **dasselbe Urteil zweimal notiert**. Es misst
per Konstruktion 100 %, ganz gleich wie konsistent die Bewertung
tatsächlich ist.

Auch das Gegenteil ist nicht bewiesen — vielleicht war es doch eine
zweite Runde. Aber eine Baseline, deren Unabhängigkeit man nicht zeigen
kann, ist keine Baseline. Sie wird deshalb nicht als solche verwendet.

### Nebenwirkung auf `--include-harvested`

`scripts/eval_relevance.py --include-harvested` faltet die geernteten
Labels für eine „grössere Stichprobe" in den Bericht. Wenn ein Teil der
Überlappung tatsächlich dasselbe Urteil doppelt ist, vergrössert dieser
Modus die Stichprobe weniger als es aussieht: 16 der 105 geernteten
Beispiele (15 %) haben ein Gegenstück im kuratierten Set. Der Modus
dedupliziert bereits nach Titel, die gemeldete Fallzahl ist also korrekt
— die *Unabhängigkeit* der verbleibenden Beispiele bleibt aber die
gleiche offene Frage.

## Wie eine echte Baseline entsteht

`scripts/eval_agreement.py` erzeugt einen **blinden Bewertungsbogen** und
wertet ihn aus.

**Drei Bögen liegen leer im Repository und warten auf einen Durchgang.**
Welcher der richtige ist, hängt an der Frage:

| Bogen | Fälle | Beantwortet |
| --- | --- | --- |
| [`eval/claim_prefill_calibration.json`](../eval/claim_prefill_calibration.json) | 10 Eval-Fälle, je eine Regel | **Zuerst ausfüllen.** Verstehen zwei Menschen die Rubrik gleich? Zählt nie als Baseline |
| [`eval/catalog_second_rater.json`](../eval/catalog_second_rater.json) | 59 begutachtete Katalog-Claims | Ist die Evidenzbewertung **im Dashboard** reproduzierbar? |
| [`eval/claim_prefill_second_rater.json`](../eval/claim_prefill_second_rater.json) | 50 synthetische Eval-Fälle | Lassen sich die **CI-Schwellen** lesen? |

Die Reihenfolge ist nicht beliebig: Der Kalibrier-Bogen kommt vor jedem
Messdurchgang. Sein Fehlen ist die erste Einschränkung, die unter der
bisher einzigen gemessenen Baseline steht.

Der Katalog-Bogen misst die Urteile, die live die Skill-Scores treiben,
und ist deshalb der dringlichere. Er bewertet zusätzlich das alte
`evidence_strength` — damit beantwortet ein Durchgang eine Frage, die der
Eval-Bogen nicht stellen kann: **Ist die neue Skala reproduzierbarer als
die, die sie ersetzt hat?**, an derselben Lektüre desselben Claims. Das
alte `age_range` wird dort nicht bewertet: vier geprüfte Claims tragen
darin die Zeichenkette `"Lehrende"`, und wer einen Defekt reproduziert,
misst nichts.

Ausfüllen, `protocol.rater` und `protocol.labeled_at` setzen, auswerten:

```powershell
python scripts/eval_agreement.py --second-rater eval/catalog_second_rater.json
```

Alle Bögen neu erzeugen (überschreibt begonnene): `make agreement-worksheet`.

### Weniger Felder bewerten

Sechs Urteilsfelder × 59 Fälle ist ein halber Arbeitstag. `--fields`
verkleinert den Auftrag:

```powershell
python scripts/eval_agreement.py --worksheet catalog \
  --fields evidence_certainty,claim_type --out bogen.json
```

Der gewählte Satz steht in `protocol.rated_fields`, und die Auswertung
hält sich daran. **Das ist keine Bequemlichkeit, sondern eine
Korrektheitsfrage:** Wer vorher zwei Felder ausfüllte und sechs leer
liess, bekam für die sechs eine Übereinstimmung von 0,000 ausgewiesen —
Arbeit, um die niemand gebeten hatte, gezählt als Widerspruch. Die
Rubrik im Bogen schrumpft mit; ein unbekannter Feldname wird mit der
Liste der verfügbaren abgelehnt.

### Was im Bogen steht

Pro Fall: `statement`, `abstract`, `source_type` — und die zu bewertenden
Felder. Kein `gold`, kein `gold_appraisal`, kein `_recorded`, keine `note`.

**Bewertet werden sechs Urteilsfelder** und zusätzlich die beiden alten,
in dieser Reihenfolge:

| Feld | Warum bewertet |
| --- | --- |
| `claim_type` | entscheidet, welcher Herleitungspfad gilt; wer hier abweicht, bewertet eine andere Frage |
| `study_design` | nominal, und der Eingang, auf den die Herleitung am stärksten reagiert |
| `claim_supported_by_source` | der Abgleich Aussage↔Quelle, für den kein Metadatenfeld einspringen kann |
| `evidence_certainty` | die zentrale Variable; ordinal |
| `effect_direction` | nominal; getrennt erhoben, damit eine Person, die Richtung und Sicherheit vermischt, sichtbar wird statt unsichtbar |
| `age_range_explicit` | nur gemeldete Alter — das Feld, dessen Vorgänger Gemeldetes und Geschätztes vermischte |
| `evidence_strength`, `age_range` | die alten Felder, mitgeführt, damit sich beide Skalen an derselben Lektüre vergleichen lassen |

Die Reihenfolge ist die der Spalten und folgt der Herleitung: Die
gespeicherte `evidence_certainty` ergibt sich aus den drei Feldern davor.
Bis 1.4.0 stand sie an erster Stelle.

**Nicht bewertet** werden bibliografische Felder (`authors`, `year`, `doi`,
…). Das ist Abschrift, kein Urteil: Wer denselben Titel liest, schreibt
denselben Titel, und eine Abweichung dort ist ein Tippfehler, keine
Bewertungsdifferenz.

Dazu die **Rubrik im Bogen selbst**: die fünf
`evidence_certainty`-Ankerdefinitionen werden beim Erzeugen aus
[docs/evidenz-bewertung-anker.md](evidenz-bewertung-anker.md)
ausgelesen, nicht im Code wiederholt. Ließe sich die Tabelle nicht lesen,
bricht die Erzeugung ab, statt einen Bogen ohne Rubrik auszuliefern.

Seit 1.5.0 steht vor den Ankern das **Vorgehen in fünf Schritten**, nach dem
die gespeicherte `evidence_certainty` entsteht: Startstufe nach Design oder
nach dem, was die Quelle bezeugt, dann die Abwertungen, die eine Aufwertung
und die Grenzen. Die Startstufen werden aus den Tabellen der Herleitung
erzeugt. Ohne das Vorgehen musste eine bewertende Person das Verfahren aus
fünf Prosatexten erraten.

Die Reihenfolge bleibt die des Goldsets. Sie wurde geprüft: 30
Kategorienwechsel bei 50 Fällen (unter Zufall ~31 erwartet), längster
gleichartiger Block 4 — es gibt kein Muster, gegen das ein Mischen
schützen müsste.

### Was `null` im Bogen bedeutet

`null` trägt zwei Bedeutungen, und sie auseinanderzuhalten entscheidet
über die Aussagekraft:

- **„Ich habe diesen Fall nicht bewertet."**
- **„Ich habe ihn bewertet, und die Antwort ist nichts."** — kein Alter
  genannt, Design nicht berichtet, Abstract gibt zu wenig her.

Entschieden wird deshalb **fallweise, nicht feldweise**: Ein Fall, in dem
gar kein Feld ausgefüllt ist, gilt als übersprungen; in jedem Fall, an dem
gearbeitet wurde, ist ein `null` eine Antwort.

Feldweise zu entscheiden hätte die zweite Bedeutung verschluckt — bei
`age_range_explicit` betrifft sie 48 von 50 Fällen, die Stichprobe wäre auf
zwei zusammengeschrumpft. Umgekehrt darf `null` nicht überall als Antwort
gelten: Ein Bogen, den niemand ausgefüllt hat, stimmte dann mit jedem
`null`-Primärlabel überein und meldete sich selbst als Baseline. Genau das
prüft `test_an_untouched_worksheet_measures_nothing`.

Übersprungene Fälle werden **gezählt und ausgewiesen**, nicht stillschweigend
weggelassen.

### Welche Kennzahlen berichtet werden

Für jedes Feld:

- **Anzahl bewerteter und übersprungener Fälle**
- **rohe Übereinstimmung** mit 95-%-Wilson-Intervall
- **Cohens Kappa** — zufallskorrigiert; `undefined`, wenn nur eine
  Kategorie vorkam (dann ist die erwartete Übereinstimmung 1,0 und die
  Zahl wäre eine Division durch null, kein perfektes Ergebnis)
- **linear gewichtetes Kappa** für ordinale Felder (derzeit nur
  `evidence_certainty`)
- **Konfusionsmatrix**; bei mehr als sechs Kategorien stattdessen die
  besetzten Zellen als Liste, weil ein Raster aus achtzehn fast leeren
  Spalten weniger zeigt als sechs Zeilen, die benennen, wer was verwechselt
  hat

**Ordinal ist nur `evidence_certainty`** (`very_low` < `low` < `moderate` <
`strong`). Alle anderen bewerteten Felder sind nominal und bekommen kein
gewichtetes Kappa.

**Gewichtung: linear, nicht quadratisch.** Quadratische Gewichte machen
eine Zwei-Stufen-Abweichung viermal so nachsichtig wie eine
Ein-Stufen-Abweichung — das ist eine präzise Behauptung darüber, wie viel
schlimmer der grössere Fehler ist, und nichts hier misst das. Lineare
Gewichte sagen nur „weiter auseinander ist schlechter", und mehr behauptet
die Ordinalskala nicht.

**`unverifiable` ist kein fehlender Wert.** Es zählt in die rohe
Übereinstimmung und in Cohens Kappa wie jede andere Kategorie. Es liegt
aber nicht auf der Ordinalskala — es sagt etwas über Auffindbarkeit, nicht
über Stärke —, deshalb fällt ein Paar, das es enthält, aus dem gewichteten
Kappa heraus. Die Anzahl der so entfernten Paare wird ausgewiesen.

**Nicht-blinde Bewertungen** werden weiterhin als `PROVENANCE UNVERIFIED`
gemeldet und nie als Baseline gezählt, unabhängig davon, wie hoch die
Übereinstimmung ausfällt.

### Wer den Prefill-Bogen bewerten darf — und wer nicht mehr

**18 der 50 Eval-Fälle sind namentlich in der Dokumentation verbrannt.**
Aus zwei Quellen, mit derselben Folge:

| Quelle | Fälle | Mechanismus |
| --- | --- | --- |
| [docs/evidenz-bewertung-anker.md](evidenz-bewertung-anker.md) | 17 | Grenzfälle 1 bis 17 stehen dort **mit ihrer Bewertung**, im Abschnitt, der die Rubrik erklärt |
| dieses Dokument, Kalibrieranleitung | 10 | die Kalibrierfälle werden nach der Runde durchgesprochen — das ist ihr Zweck |
| **zusammen** | **18** | 9 der 10 Kalibrierfälle sind auch Anker-Beispiele |

Das ist kein Fehler der Dokumente: Eine Rubrik ohne Beispiele lehrt
nichts, und eine Kalibrierrunde ohne Aussprache kalibriert nichts. Es
heisst aber, dass für den Prefill-Bogen zwei Sorten von Bewertenden zu
unterscheiden sind:

| | blind für |
| --- | --- |
| Hat **nur den Bogen** benutzt (die Rubrik reist darin mit) | alle 50 Fälle |
| Hat die **Methodendokumente** gelesen oder kalibriert | 32 Fälle — und 32 liegt **unter** den 40, die eine Schwelle tragen |

Der Bogen enthält die vollständige Rubrik, gerade damit die erste Variante
möglich ist. Wer die Baseline für die CI-Schwellen messen will, sollte
deshalb jemanden fragen, der mit den Methodendokumenten noch nichts zu tun
hatte.

`eval_agreement.py` weist die Aufteilung selbst aus — erkannt aus den
Dokumenten, nicht aus einer gepflegten Liste, damit sie nicht veraltet:

```
worked examples: 18/50 of these items are named in
docs/evidenz-bewertung-anker.md, docs/eval-baseline.md today -- as an
anchor with its rating, or as a case the calibration round works
through. They cannot serve as blind items in a FUTURE pass. Whether
THIS rater had read them, and whether the mention even predates the
rating, is what the provenance note says -- the detector reads the
documents as they stand now, not as they stood on the rating date
  agreement on the named items:   18/18
  agreement on the rest:          21/32 = 0.656 -- below 40, so the
                                  unexposed part alone cannot carry a floor
```

Das Beispiel oben ist simuliert und zeigt, warum die Trennung nötig ist:
Die Gesamtzahl sähe mit rund 0,78 brauchbar aus.

Der Detektor liest die Dokumente **im heutigen Stand**, nicht im Stand
des Bewertungsdatums. Für einen künftigen Durchgang ist das die richtige
Frage; für einen bereits gemessenen kann es anachronistisch sein — die
zwei Katalog-Nennungen unten sind genau so ein Fall, sie entstanden erst
*aus* der Auswertung. Was die bewertende Person tatsächlich gelesen hat,
steht deshalb weiterhin im Protokoll des Durchgangs und nicht in dieser
Zahl.

**Bis August 2026 zählte der Detektor nur das Anker-Dokument** und meldete
deshalb 33 statt 32. Der Fehler war klein, weil 9 der 10 Kalibrierfälle
ohnehin Anker-Beispiele sind — er sah aus wie ein Abzählfehler und war
eine ganze ungelesene Quelle.

#### Der Katalog: 57 von 59

Keiner der 59 Katalogfälle steht im Anker-Dokument. **Zwei** sind
inzwischen hier verbrannt: die beiden Claims, deren `effect_direction`
1.3.0 korrigiert hat, stehen weiter oben mit ihrem neuen Wert. Bleiben
**57 saubere Fälle**, und das ist die grössere unbelastete Stichprobe von
beiden.

Seit dem 31.12.2026 sind es vier mehr: Vier Aussagen nannten nur Studienziel
oder Einleitung, an ihrer Stelle stützt nun je der Befund aus demselben
Abstract als neuer Claim den Skill. Die alten Claims bleiben ohne Skill im
Bestand, sonst würde der gemessene Durchgang gegen Sätze gerechnet, die
niemand bewertet hat. Am 1.1.2027 kam das Feldexperiment von Bastani et al.
dazu. Ein neu erzeugter Bogen umfasst damit 64 Fälle, 62 davon sauber.

Die Teil-Exposition des ersten Durchgangs (rund neun Fälle aus gelesenen
PR-Beschreibungen) betrifft nur die Person, die ihn gemacht hat, und steht
von Hand in `protocol.notes` — automatisch erkennen lässt sie sich nicht.

### Die Kalibrierrunde, Schritt für Schritt

**Kalibriert wird auf dem Eval-Set, gemessen wird auf dem Katalog.** So
geht kein Katalogfall für die Messung verloren, und die Kalibrierfälle
decken die Design-Leiter breiter ab, als der Katalog es könnte (dort
behaupten nur 14 von 59 Aussagen überhaupt eine Wirkung).

**Schritt 1 — Bogen holen.** Er liegt fertig als
**[`eval/claim_prefill_calibration.json`](../eval/claim_prefill_calibration.json)**
(erzeugt unter 1.5.0; ältere Bögen zeigen das Vorgehen für
`evidence_certainty` noch nicht und sind nicht mehr auszugeben). Diese zehn
Fälle stellen je eine andere Regel auf
die Probe; zusammen decken sie alle vier Certainty-Stufen, neun
Studiendesigns und drei `claim_type`-Werte ab:

```powershell
python scripts/eval_agreement.py --worksheet claim_prefill --only calibration `
  --out eval/claim_prefill_calibration.json
```

Die Fallliste steht **nur hier**, in der Tabelle unten. `--only
calibration` liest sie aus diesem Abschnitt zurück, damit Anleitung,
Makefile und abgelegter Bogen nicht drei verschiedene Zehnersets nennen —
und damit dieselbe Liste, die als verbrannt gezählt wird, auch die ist,
die im Bogen landet. Ein hier ausgetauschter Fall erreicht den Bogen ohne
zweite Bearbeitung; ein vergessener Neuaufbau fällt im Test auf.

| Fall | prüft |
| --- | --- |
| `prefill-handwriting-tablet` | Ein Nullbefund senkt die Sicherheit **nicht**. |
| `prefill-worked-examples-math` | Ein gutes RCT bleibt `moderate` — ohne Replikation kein `strong`. |
| `prefill-phonics-reception` | 28 Trials, konsistent — und trotzdem nicht `strong`, weil keine Bias-Prüfung berichtet ist. |
| `prefill-self-regulation-elementary` | Hohe Heterogenität wertet eine Meta-Analyse ab. |
| `prefill-financial-literacy-secondary` | Pre-Post ohne Kontrollgruppe. |
| `prefill-adhd-selfmonitor` | Single-Case. |
| `prefill-physics-simulations` | „11th grade" ergibt **keine** Altersspanne. |
| `prefill-adult-mooc` | `association` statt `causal_effect`, und „aged 22 to 55" ist eine echte Altersangabe. |
| `prefill-policy-ai-ethics` | Normative Aussage → Eignungspfad statt Design-Leiter. |
| `prefill-collaboration-middle` | Design nicht berichtet → `null` ist die richtige Antwort. |

Der Bogen trägt `protocol.calibration_subset: true`. Die Auswertung
weigert sich damit, ihn als Baseline zu zählen, egal wie gut die
Übereinstimmung ausfällt.

**Schritt 2 — blind ausfüllen.** Die bewertende Person füllt die Felder
aus, ohne dieses Dokument über die Rubrik hinaus zu lesen und ohne in den
Katalog zu schauen. `protocol.rater` und `protocol.labeled_at` setzen.

**Schritt 3 — Zahlen ansehen.**

```powershell
python scripts/eval_agreement.py --second-rater kalibrierung.json
```

Die Konfusionsmatrix ist hier wichtiger als die Prozentzahl: Ein
durchgehender Versatz um eine Stufe ist etwas anderes als Streuung.

**Schritt 4 — das Gespräch führen.**

```powershell
python scripts/eval_agreement.py --explain kalibrierung.json
```

Das zeigt pro Fall beide Antworten **und die Begründung** des
gespeicherten Urteils („baseline moderate for study_design meta_analysis;
high heterogeneity between pooled studies (-1)"). Das ist nötig, weil die
primäre Bewertung von niemandem stammt, der mit im Raum sitzt — die
Begründungskette ist die Gesprächspartnerin.

**Schritt 5 — jede Abweichung einsortieren.** Genau drei Sorten:

| Sorte | Woran erkennbar | Was zu tun ist |
| --- | --- | --- |
| **Rubrik war mehrdeutig** | Beide Lesarten sind mit dem Ankertext vereinbar | Ankertext schärfen — das ist ein Defekt und die einzige Sorte, die eine Änderung verlangt |
| **Jemand hat den Abstract falsch gelesen** | Eine Seite räumt es beim Nachlesen ein | Nichts. Ein Lesefehler ist kein Methodenproblem |
| **Echte Urteilsdifferenz** | Beide bleiben nach dem Gespräch bei ihrer Lesart | Notieren, stehenlassen. Nicht wegverhandeln — diese Streuung ist das, was die Baseline später messen soll |

Die Versuchung ist Sorte drei: sich auf eine „richtige" Antwort zu
einigen und dann zu messen. Das erzeugt eine hohe Übereinstimmung, die
nichts bedeutet.

**Schritt 6 — messen.** Erst jetzt der volle Durchgang, auf einem
frischen Bogen, über den ganzen Katalog:

```powershell
python scripts/eval_agreement.py --second-rater eval/catalog_second_rater.json
```

Die zehn Kalibrierfälle stammen aus dem Eval-Set und tauchen dort nicht
auf; alle 59 Katalogfälle bleiben messbar.

### Nach der ersten Runde: neue Fälle, unbelastete Personen

Die zehn Fälle oben sind für alle verbraucht, die sie bewertet und
besprochen haben. Eine zweite Kalibrierrunde, die prüft, ob eine geschärfte
Rubrik trägt, braucht deshalb zweierlei:

- **Neue Fälle.** Dieselben zehn noch einmal vorzulegen, misst Erinnerung.
  Offen ist, wie die neue Fallliste neben der alten geführt wird: Die
  Auswertung zählt als verbraucht, was in diesem Dokument genannt ist, und
  die ersten zehn dürfen nicht wieder als unverbraucht gelten, nur weil
  die Tabelle oben ersetzt wurde.
- **Mindestens eine Person, die die erste Runde nicht kennt.** Wer die
  Aussprache miterlebt hat, liest die Rubrik mit dem, was dort gesagt
  wurde. Das prüft «Rubrik plus Gespräch», nicht die Rubrik.

Was die ersten zwei Durchgänge an der Rubrik geändert haben und was offen
bleibt, steht in
[evidenz-bewertung-anker.md](evidenz-bewertung-anker.md) unter «Warum der
Bogen seit 1.5.0 die Herleitung zeigt».

### Mehrere Bewertende: untereinander vergleichen

`--second-rater` vergleicht jede Person mit der gespeicherten Bewertung.
Bei einer Person ist das alles, was es gibt. Bei mehreren fehlt damit der
Vergleich, der zwei sehr verschiedene Befunde auseinanderhält:

| Muster | Bedeutung | Was zu tun ist |
| --- | --- | --- |
| Die Zweitbewertenden sind sich einig, weichen aber alle von der gespeicherten Bewertung ab | Die gespeicherte Lesart ist der Ausreisser | Die gespeicherte Bewertung prüfen, nicht die Rubrik |
| Die Zweitbewertenden sind sich auch untereinander uneinig | Die Rubrik entscheidet den Fall nicht | Ankertext schärfen |

Solange jede Person nur mit der gespeicherten Bewertung verglichen wird,
sehen beide Fälle gleich aus.

```powershell
python scripts/eval_agreement.py --between renato.json simon.json esen.json
```

Der Bericht nimmt die gespeicherte Bewertung als eine Stimme unter
mehreren auf und weist pro Feld aus:

- **Fleiss' κ** für alle Bewertenden zusammen und noch einmal nur für die
  Zweitbewertenden. Liegt der zweite Wert deutlich über dem ersten,
  stimmen die Leute untereinander besser überein als mit der
  gespeicherten Bewertung.
- **Paarweise Übereinstimmung** mit Cohens κ für jedes Paar,
  einschliesslich der gespeicherten Bewertung; für `evidence_certainty`
  zusätzlich gewichtet.
- **Jeden nicht einstimmigen Fall**, einsortiert in eine der beiden Sorten
  oben, mit allen Antworten nebeneinander.

Als „uneinig" zählt ein Fall, sobald die Zweitbewertenden nicht alle
dasselbe sagen. Das gilt auch dann, wenn zwei von dreien
übereinstimmen und die dritte Person der gespeicherten Bewertung folgt.
Einen solchen Fall der gespeicherten Lesart anzulasten, hiesse, ihr eine
Frage vorzuwerfen, die die Rubrik offenlässt.

Zum Ablauf:

- **Erst ausführen, wenn alle abgegeben haben.** Der Bericht zeigt jede
  Antwort, auch die gespeicherte. Wer ihn sieht, bevor er selbst bewertet
  hat, ist nicht mehr blind.
- **Ein Fall, den eine Person ganz unberührt gelassen hat, fällt für alle
  heraus** und wird gezählt. Fleiss' κ braucht pro Fall gleich viele
  Antworten.
- **Durchgänge mit echten und mit undurchsichtigen Fall-IDs** lassen sich
  mischen; beide werden auf denselben Fall zurückgeführt.
- **Excel-Rückgaben** zuerst mit `worksheet_xlsx.py import` ins JSON
  übersetzen, dann vergleichen.
- **Gewarnt** wird bei `blind: false`, bei verschiedenen Regelversionen und
  bei zweimal demselben Namen: Dann misst der Vergleich die
  Selbstkonsistenz einer Person, nicht die Übereinstimmung zwischen
  Personen. Abgelehnt werden eine einzelne Datei, zweimal dieselbe Datei
  und Durchgänge aus verschiedenen Sets.

Für die Kalibrierrunde ersetzt das Schritt 4 nicht, sondern bereitet ihn
vor: `--between` zeigt, *welche* Fälle besprochen werden müssen,
`--explain` liefert für jeden die Begründung der gespeicherten Bewertung.

### Kein Bogen zeigt die echte Fall-ID

Jeder Fall trägt im Bogen eine undurchsichtige ID (`case-3f9c2e1a5b`), nicht
seine echte. Einige echte IDs wurden mit der Antwort im Kopf vergeben: eine
endet auf `-rct` und nennt so das Design, eine beginnt mit dem
Dokumenttyp, und zwei enden auf `-null`, obwohl ihre richtige
`effect_direction` `not_applicable` ist. Diese beiden Hinweise zeigen also
sogar in die falsche Richtung.

Die IDs stehen hier absichtlich nicht ausgeschrieben. Dieses Dokument zählt
zu denen, die einen Fall verbrennen, wenn sie ihn mit seiner Antwort
nennen, und „endet auf `-rct`" ist eine Antwort.

Die Bogen-ID ist ein Hash aus Datensatz und echter ID. Die Auswertung
rechnet ihn nach und braucht deshalb keine Zuordnungstabelle im Bogen, die
die echten IDs wieder in genau die Datei schreiben würde, die bewertet
wird. Durchgänge mit echten IDs, wie der gemessene vom 2026-08-14, werten
unverändert aus. `--explain` läuft bewusst erst nach der Bewertung und
zeigt beide IDs nebeneinander, weil das Gespräch über den Fall geführt
wird, nicht über seinen Hash.

### Excel statt JSON

Wer nicht im Texteditor arbeiten will, bekommt denselben Bogen als Excel:
eine Auswahlliste pro Feld, die Rubrik als eigenes Blatt, Name und Datum
auf dem ersten Blatt.

```powershell
python scripts/worksheet_xlsx.py export eval/claim_prefill_calibration.json --out Kalibrierbogen.xlsx
# ... ausfüllen lassen, zurückbekommen ...
python scripts/worksheet_xlsx.py import Kalibrierbogen_ausgefuellt.xlsx `
  --out eval/claim_prefill_calibration_completed.json
python scripts/eval_agreement.py --second-rater eval/claim_prefill_calibration_completed.json
```

Für die bewertende Person gibt es eine Schritt-für-Schritt-Anleitung:
[anleitung-bewertungsbogen.md](anleitung-bewertungsbogen.md). Sie erklärt
nur die Bedienung, nichts zum Inhalt, und geht als PDF oder Ausdruck mit,
nicht als Link ins Repository: In diesem Ordner liegen Dokumente, die
Fälle mit ihrer Bewertung nennen, dieses eingeschlossen. Alle Bewertenden
einer Runde bekommen dieselbe Fassung. Fragen zum Inhalt beantwortet sie
bewusst nicht; die Person notiert sie für die Aussprache (Schritt 4).

Das PDF entsteht aus derselben Markdown-Datei:

```powershell
python scripts/build_rater_guide.py --worksheet eval/claim_prefill_calibration.json
```

Das Ergebnis liegt in `build/rater-handout/` (von git ignoriert):
`Anleitung_Bewertungsbogen.pdf` für die Bewertenden, daneben die Seite,
aus der es gedruckt wird, und eine Fassung für den Bildschirm. Der Bogen,
der mitgegeben wird, gehört als `--worksheet` dazu: Die Abbildung des
Blatts «Bewertung» wird aus ihm gezeichnet, mit seinen Spalten in seiner
Reihenfolge. Als die Spalten für die Regeln 1.5.0 umgestellt wurden, hätte
ein von Hand gezeichnetes Bild weiter die alte Reihenfolge gezeigt. Bogen
und Anleitung deshalb immer zusammen neu erzeugen (`make rater-handout`
macht beides).

Gedruckt wird mit einem Chromium oder Chrome ohne Fenster: `--browser PFAD`,
sonst die Umgebungsvariable `CHROME`, sonst der Suchpfad. Fehlt ein Browser,
schreibt das Skript die beiden Seiten, löscht ein älteres PDF im Zielordner
und endet mit einem Fehler, damit kein PDF von gestern neben den Seiten von
heute liegen bleibt. `--html-only` verlangt genau das ohne Fehler; die Seite
lässt sich dann in jedem Browser als PDF drucken. Die Notiz für die
Projektleitung am Anfang der Markdown-Datei wird dabei abgeschnitten. Jeder
andere Kommentar, der keine bekannte Abbildung markiert, hält den Bau an.

Die Anleitung erlaubt, die Spalten mit «ALT:» leer zu lassen, weil die
Rubrik es erlaubt. Die Auswertung zählt eine leere Zelle in einem
bearbeiteten Fall aber als Antwort `null` und weist dann für
`evidence_strength` eine Übereinstimmung von 0,000 aus. Bleiben die
ALT-Spalten leer, vor dem Auswerten `evidence_strength` und `age_range`
aus `protocol.rated_fields` der importierten Datei streichen;
`--second-rater` hält sich daran.

Drei Eigenschaften, die die Messung schützen, nicht den Komfort:

- **Exportiert wird nur ein leerer Bogen.** Ein Bogen mit auch nur einer
  Antwort, ein abgeschlossener Durchgang oder das gelabelte Eval-Set wird
  abgelehnt — sonst sähe die bewertende Person Antworten.
- **Verändern lassen sich nur die Antworten.** Der Bogen, aus dem die
  Excel-Datei entstand, reist unsichtbar und mit Prüfsumme darin mit. Der
  Import füllt die Antworten in *dieses* Original, statt es aus dem Blatt
  nachzubauen: eine gelöschte Zeile, ein verändertes Abstract, verschobene
  Spalten oder ein anderer Regelstand sind ein Fehler, keine stille
  Änderung des Instruments. Zugeordnet wird über die Fall-ID, nicht über
  die Zeile. Die ID-Spalte ist ausgeblendet, nicht entfernt: wer bewertet,
  spricht über die laufende Nummer.
- **Excels eigene Umwandlungen werden abgewiesen, nicht zurückgeraten.**
  Ein getipptes `10-12` wird in vielen Spracheinstellungen zum 10.
  Dezember. Die Altersspalten sind deshalb als Text formatiert, und der
  Import weist ein Datum oder eine Zahl an dieser Stelle mit Zeilenangabe
  zurück.

Seit Format 2 erklärt das erste Blatt die Aufgabe Schritt für Schritt, und
die Textspalten im Blatt «Bewertung» sind schmaler, damit auf einem Laptop
mindestens drei Antwortspalten neben dem Text Platz haben. Das Protokoll
steht deshalb weiter unten. Ein Bogen im Format 1, der schon verschickt
wurde, wird trotzdem eingelesen: Der Import liest das Format aus dem
versteckten Blatt und sucht das Protokoll dort, wo dieses Format es
hingelegt hat.

Der Import meldet alle Probleme auf einmal, damit ein fehlerhafter Bogen
eine Rückfrage kostet und nicht eine pro Fehler. Leere Zellen werden zu
`null`; der Wert `null` in `effect_direction` (Nullbefund) bleibt davon
unterschieden.

### Wer bewerten kann

**Keine Fachexpertise in KI oder Bildungsforschung nötig.** Die Person
muss ein Abstract lesen und eine geschriebene Rubrik anwenden können —
die Rubrik liegt im Bogen. Genau dafür wurden die Anker aufgeschrieben.

Das ist ein Anspruch, kein Befund. Die ersten zwei Durchgänge der
Kalibrierrunde haben ihn für `evidence_certainty` widerlegt, solange der
Bogen nur die Anker zeigte. Seit 1.5.0 zeigt er das Vorgehen. Ob der
Anspruch damit hält, belegt erst eine weitere Runde.

Wenn niemand verfügbar ist: derselbe Mensch zeitversetzt. Das misst
Selbstkonsistenz (Test-Retest) und ist eine **Obergrenze** für die
Übereinstimmung zwischen Personen — verwertbar, aber es muss in
`protocol.rater` so stehen.

### Protokoll

1. **Blind.** Die bewertende Person sieht Titel/Abstract bzw.
   Statement/Abstract/`source_type` — nicht das primäre Label, nicht die
   `note`, nicht die Pipeline-Ausgabe. Der erzeugte Bogen enthält diese
   Felder gar nicht erst.
2. **Ohne KI-Werkzeuge,** auch nicht zum Übersetzen oder Erklären. Eine
   Bewertung mit KI-Hilfe misst nicht, ob Menschen die Rubrik gleich
   lesen, und eine übersetzte Fassung ist ein anderes Instrument als das
   der übrigen Bewertenden. Ist es trotzdem geschehen, gehört es in
   `protocol.notes`, mit `protocol.blind: false`, und der Durchgang zählt
   nicht für die Kalibrierung. Die Regel steht ausdrücklich da, weil
   «nichts nachschlagen» KI-Werkzeuge nicht nennt: Mit einer KI lässt sich
   ein Bogen übersetzen und ausfüllen, ohne irgendwo nachzuschlagen.
3. **Nach den geschriebenen Ankern.** Für `evidence_certainty` gelten die
   Definitionen aus
   [docs/evidenz-bewertung-anker.md](evidenz-bewertung-anker.md). Das
   misst zugleich, ob diese Anker tragen: Wenn zwei Personen mit
   demselben Regeltext auseinanderlaufen, ist der Regeltext das Problem,
   nicht die Person.
4. **Zweite Person, wenn möglich.** Eine zeitversetzte zweite Runde
   derselben Person misst nur die *Selbst*konsistenz (Test-Retest) und
   ist eine Obergrenze für die Übereinstimmung zwischen Personen. Sie ist
   besser als nichts, muss aber in `protocol.rater` als solche kenntlich
   sein.
5. **Ehrlich deklarieren.** War das primäre Label sichtbar, gehört
   `protocol.blind: false` in die Datei. Das Werkzeug meldet den
   Vergleich dann als nicht unabhängig, statt ihn stillschweigend als
   Baseline zu zählen.
6. Einzelne Felder dürfen `null` bleiben; übersprungene Positionen werden
   nicht verglichen.

### Wie `protocol.notes` zu formulieren ist

Die Notiz landet im Bericht als **eine Zeile** unter jeder Vergleichszeile
(`note: …`). Also ein Absatz, keine Zeilenumbrüche. Vier Angaben, in dieser
Reihenfolge:

```
Von Hand bewertet, [welche Unterlagen benutzt wurden]. EINSCHRAENKUNG:
[entweder "keine bekannt" oder die Einschraenkung, beziffert und mit
Quelle]. [Kalibrierrunde ja/nein, mit Datum].
```

Die Regelversion gehört **nicht** hinein — dafür trägt der Bogen
`protocol.appraisal_method_at_rating`, und zwei Quellen für dieselbe
Angabe laufen auseinander.

**Sauberer Durchgang:**

> Von Hand bewertet, nur mit der im Bogen mitgelieferten Rubrik. Kein
> Zugriff auf `data/claims/`, die Methodendokumente oder
> PR-Beschreibungen vor oder während der Bewertung. EINSCHRAENKUNG: keine
> bekannt. Kalibrierrunde am 2026-09-06 durchgefuehrt, Aussprache
> abgeschlossen.

**Mit einer Einschränkung:**

> Von Hand bewertet, nur mit der im Bogen mitgelieferten Rubrik.
> EINSCHRAENKUNG: die bewertende Person hatte im August das Dashboard
> benutzt und dort fuer geschaetzt 6 der 59 Claims die angezeigte Stufe
> gesehen;
> welche genau, ist nicht rekonstruierbar. Kalibrierrunde am 2026-09-06.

**Ohne Kalibrierrunde** — dann ausdrücklich, weil es die Abweichungen
uninterpretierbar macht:

> … Ohne vorherige Kalibrierrunde; Abweichungen vermischen deshalb
> „Rubrik war unklar" mit echter Urteilsdifferenz.

Drei Regeln, an denen der Wert der Notiz hängt:

1. **Vor dem Blick auf die Zahlen schreiben.** Danach formuliert ist sie
   keine Einschränkung mehr, sondern eine Erklärung für ein Ergebnis, das
   nicht gefällt. Die Notiz gehört in dieselbe Sitzung wie die letzte
   bewertete Position.
2. **Beziffern, auch grob.** „War teilweise nicht blind" ist wertlos.
   „Geschätzt 6 von 59, welche genau nicht rekonstruierbar" ist brauchbar
   — die Unsicherheit über die Zahl gehört mit hinein, sie ersetzt die
   Zahl nicht.
3. **Betroffene Fälle getrennt nachrechnen, wenn sie benennbar sind.** Der
   Durchgang von 2026-08-14 tut das: die neun exponierten Fälle stimmen zu
   5/9 überein, die übrigen 50 zu 41/50. Damit ist *gezeigt*, dass die
   Einschränkung nicht nach oben verzerrt hat — ungleich stärker, als sie
   nur zu erwähnen. Sind die Fälle nicht benennbar, gehört genau das in
   die Notiz statt einer Schätzung.

Nicht in `protocol.rater` schreiben. Dort steht nur der Name; ein Satz
darin macht jede Berichtszeile unlesbar.

### Wie viele Fälle es braucht

Nach demselben Massstab, den OPERATIONS.md an die eigenen Schwellen legt
(ein Umschlag darf eine gattende Metrik um höchstens 0,025 bewegen):
**mindestens 40 doppelt beurteilte Fälle pro Feld**. Darunter meldet das
Werkzeug „independent but underpowered" und nennt die fehlende Anzahl.

Roh sind alle Sets gross genug — `claim_prefill` hat 50 Beispiele,
`catalog` 59, `relevance` 122. Für eine Person, die die Methodendokumente
gelesen hat, zählt aber nur der unbelastete Teil, und dann bleibt von
`claim_prefill` **32** übrig, also zu wenig (siehe „Wer den Prefill-Bogen
bewerten darf"). Der Katalog steht bei **57** und trägt damit als
einziges Set eine Schwelle. Es fehlt also keine Datenerhebung — aber die
Wahl des Sets ist keine Geschmacksfrage mehr.

## Die erste gemessene Baseline (2026-08-14)

Ein blinder Durchgang über alle 59 begutachteten Katalog-Claims liegt vor:
[`eval/catalog_second_rater_completed.json`](../eval/catalog_second_rater_completed.json).
Auswertung mit `python scripts/eval_agreement.py --second-rater
eval/catalog_second_rater_completed.json`.

| Feld | Übereinstimmung | Cohens κ | gewichtetes κ |
| --- | --- | --- | --- |
| `evidence_certainty` | 0,780 | 0,503 | **0,649** |
| `claim_type` | 0,797 | 0,714 | — |
| `study_design` | 0,780 | 0,750 | — |
| `effect_direction` | 0,746 | 0,514 | — |
| `claim_supported_by_source` | 0,644 | **0,039** | — |
| `age_range_explicit` | 0,966 | 0,489 | — |
| `evidence_strength` (Legacy) | **0,407** | **0,070** | — |

n = 59, ein Umschlag bewegt 0,017 — über der Schwelle, ab der eine Zahl
ein Gate tragen könnte.

### Die neue Skala ist reproduzierbarer als die alte — aber der Vergleich ist schief

`evidence_certainty` erreicht κ = 0,50, die abgelöste `evidence_strength`
κ = 0,07 — praktisch Zufallsniveau. Das ist die Frage, für die der
Katalog-Bogen gebaut wurde, und die Richtung ist eindeutig.

**Der Faktor ist trotzdem überzeichnet.** Die 59 Certainty-Urteile stammen
von einer Bewerterin, in einer Sitzung, nach einem Regelwerk. Die alten
`evidence_strength`-Werte sind über Monate in verschiedenen
Review-Sitzungen entstanden. Ein Teil des Abstands misst „ein konsistenter
Bewerter gegen viele", nicht „bessere Skala gegen schlechtere".

### Der eigentliche Befund: `claim_supported_by_source` trägt nicht

κ = 0,039 bei 21 Abweichungen — und sie sind **systematisch**. Bei
Rahmenwerken und Policy-Berichten vergab die Zweitbewertung
`partially_supported` (12×) oder `cannot_determine` (8×), wo die primäre
`supported` sagte.

Die beiden Lesarten sind beide mit dem Ankertext vereinbar:

- „Paraphrasiert die Aussage korrekt, was die Quelle sagt?" → `supported`
- „Lässt sich das am Vorliegenden nachprüfen?" → bei einem
  Einzeiler-Abstract eher `cannot_determine`

Das ist ein **Rubrikdefekt**, keine Bewertungsstreuung — die einzige Sorte
Abweichung, die eine Änderung verlangt.

**Behoben in `APPRAISAL_VERSION` 1.2.0.** Der Anker sagt jetzt, dass die
Frage auf den *Inhalt* zielt, und schliesst Kürze als Grund für
`cannot_determine` ausdrücklich aus — die Prüfbarkeit des Auszugs
beantworten `source_verified` und `directness`, und sie hier noch einmal
zu bewerten zählt sie doppelt. Kein gespeicherter Wert ändert sich.

**Die Zahlen oben messen die Regeln der Version 1.1.0.** Der Datensatz
hält das in `protocol.appraisal_method_at_rating` fest, und der Bericht
schreibt es zu jeder Vergleichszeile — sonst läse sich κ = 0,039 später
als Aussage über den geschärften Anker. Ob die Schärfung wirkt, zeigt
erst ein neuer Durchgang.

### Zwei kleinere Muster derselben Art — behoben in 1.3.0

**`effect_direction`, 8× `not_applicable` → `positive`.** Die acht Fälle
zerfallen beim Nachlesen in zwei ungleiche Hälften, und nur eine davon
ist ein Rubrikdefekt:

- **6× hatte die primäre Bewertung recht.** Die Abstracts beschreiben
  positiv klingende Befunde („positive attitudes toward the tool",
  „growing interest"), messen aber keine Wirkung. Ohne Vergleich oder
  Vorher-Nachher gibt es keine Richtung. Der Anker sagte das nicht
  ausdrücklich, also las die Zweitbewertung den Tonfall.
- **2× hatte die Zweitbewertung recht.** Diese Quellen berichten
  tatsächlich Ergebnisse, nur ist die Aussage beschreibend formuliert.

Der geschärfte Anker nennt **beide** Hälften. Hätte er nur die erste
benannt, wäre der Spiegelbildfehler entstanden: alles Beschreibende auf
`not_applicable` zu ziehen. Die zwei zweiten Fälle wurden in den Daten
korrigiert
(`claim-artificial-intelligence-literacy-education-in-primary-schools-a-review-a`
und `claim-interactive-tools-for-middle-school-students-ai-literacy-abstract-s4`,
beide `not_applicable` → `positive`). Das ist zulässig, weil
`effect_direction` die Herleitung nicht erreicht: kein
`evidence_certainty` und kein Skill-Score bewegt sich dadurch — beides
ist als Test hinterlegt, und `score_evidence.py --write` meldet danach
„Updated 0 skill score(s)". Die gemessene Baseline oben bleibt
unverändert stehen; korrigiert ist der Katalog, nicht die Messung.

**`study_design`, 5× `descriptive` → `policy_report`.** Ursache ist ein
Fehler im Vokabular, nicht in der Bewertung: `policy_report`,
`systematic_review` und `working_paper` stehen in **beiden** Vokabularen —
`source_type` und `study_design` — und bedeuten dort Verschiedenes. Wer
den Bogen von oben nach unten ausfüllt, schreibt den Wert ab. Der
Rubriktext warnt jetzt namentlich vor genau diesen drei Werten (die
Konstante `appraisal.OVERLAPPING_VOCABULARY`, gegen die tatsächlichen
Quelldaten geprüft, damit die Warnung nicht veraltet) und sagt, was
`policy_report` als *Design* heisst: das Dokument berichtet **keine
eigene Methode**. Beschreibt ein Policy-Bericht eine Literaturrecherche,
eine Befragung und Fallstudien, ist das sein Design. Hier ändert sich
kein gespeicherter Wert — die fünf Fälle tragen bereits das Design, nicht
den Publikationstyp.

### Grenzen dieser Zahl

- **Keine Kalibrierrunde vorab.** Der Durchgang ging direkt über alle 59.
  Die Abweichungen vermischen deshalb „Rubrik war unklar" mit „echte
  Urteilsdifferenz"; sie lassen sich nur nachträglich mit `--explain`
  sortieren, was für diese Messung folgenlos ist (sie ist bereits gebucht),
  für die nächste aber nicht mehr geht.
- **Teilweise nicht streng blind.** Dieselbe Person hatte im Verlauf der
  Arbeit PR-Beschreibungen gelesen, die für rund neun der 59 Claims die
  vergebene Stufe nannten. Nachgerechnet: diese neun stimmen zu **5/9**
  überein, die übrigen 50 zu **41/50 = 0,820**. Die Einschränkung hat das
  Ergebnis also nicht nach oben verzerrt.
- **Ein formal ungültiger Wert** blieb stehen: `age_range_explicit: "4"`
  statt einer Spanne (die Quelle nennt „average age of 4 years", einen
  Mittelwert). Er wurde **nicht** korrigiert — eine Bewertung
  nachträglich zu ändern wäre genau das Wegverhandeln, das die Messung
  wertlos macht. Er zählt als Abweichung und gehört in die Aussprache.
- **Gemessen sind die Katalog-Labels, nicht die des Eval-Sets.** Die
  CI-Schwellen messen gegen `eval/claim_prefill_labeled.json`. Diese Zahl
  darf **nicht** auf sie übertragen werden: das dortige Gold stammt aus
  einer konsistenten Kuratierung, die Katalog-Legacy-Werte nicht. Wer die
  Gates einordnen will, braucht den Prefill-Bogen — der liegt **blank**
  bereit und wartet auf eine Person, die die Methodendokumente nicht
  gelesen hat.

### Der nächste Durchgang: Katalog, andere Person

Ob die Schärfungen 1.2.0 und 1.3.0 wirken, zeigt keine Codeänderung,
sondern nur eine zweite Messung. Sie geht wieder über den **Katalog** —
dasselbe Instrument wie die Zahlen oben, also der einzige Vergleich, bei
dem eine Veränderung nicht auch mit „andere Fälle" erklärbar ist.

Was gebraucht wird:

1. **Eine Person, die nicht `malkreide` ist** und die PR-Beschreibungen zu
   den Claims nicht gelesen hat. Für sie sind 57 der 59 Fälle sauber (die
   zwei Ausnahmen oben); der erste Durchgang existiert bereits und ist für
   dieselbe Person nicht wiederholbar.
2. **Erst eine Kalibrierrunde, diesmal wirklich vorher.** Ihr Fehlen ist
   die erste Einschränkung der Zahlen oben. Kalibriert wird auf dem
   Eval-Set (siehe unten), nicht auf dem Katalog — sonst kostet sie zehn
   Messfälle. Nach der Kalibrierrunde bleiben die 57 vollständig erhalten.
3. **Der blanke Bogen** liegt als `eval/catalog_second_rater.json`, erzeugt
   unter 1.5.0. Er trägt die geschärften Rubriken für
   `claim_supported_by_source`, `effect_direction` und `study_design` —
   genau die drei Felder, deren Reproduzierbarkeit gemessen werden soll —
   und das Vorgehen für `evidence_certainty`.
4. **Unter neuem Namen ablegen**, etwa
   `eval/catalog_second_rater_2_completed.json`. Der bestehende Durchgang
   darf nicht überschrieben werden: er ist die 1.1.0-Messung, gegen die
   verglichen wird. `--second-rater` nimmt beide, und
   `protocol.appraisal_method_at_rating` hält auseinander, welche Regeln
   welcher Durchgang gemessen hat.

Erwartung, damit sie nachher nicht nachträglich gebogen wird: steigt
`claim_supported_by_source` von κ = 0,039 nicht deutlich, war die
Diagnose „Rubrikdefekt" falsch und das Feld selbst ist das Problem.

## Was mit dem Ergebnis geschieht

Sei **C** die gemessene Label-Übereinstimmung für ein Feld (die Decke) und
**V** der gemessene Pipeline-Wert. Dann gilt:

- **V ≥ C:** Die Pipeline arbeitet auf Höhe des Label-Rauschens. Eine
  Verschärfung des Floors misst ab hier nichts mehr; die richtige Antwort
  ist ein präziserer Anker, nicht ein höheres Gate.
- **Floor > C:** Das Gate verlangt mehr Konsistenz, als die Bewertung
  hergibt. Es muss gesenkt oder die Labelqualität verbessert werden.
- **Floor ≤ C − Spielraum:** Der bestehende Spielraum fängt echte
  Regression ab. Die Herleitung in OPERATIONS.md bleibt gültig und
  bekommt zusätzlich eine Obergrenze, gegen die sie lesbar ist.

Der Bericht wird als **`C = …` neben `V = …`** in OPERATIONS.md
festgehalten, so wie kurate.org 76,1 % neben 79,5 % stellt.

## Was dieses Dokument heute **nicht** tut

Es ändert **keine einzige Schwelle**. `eval_agreement.py` ist kein
CI-Gate: Der einzige heute berechenbare Vergleich ist nicht unabhängig,
und ein Wert, der nichts misst, darf nichts blockieren. Die Floors in
`validate.yml` bleiben exakt dort, wo OPERATIONS.md sie hergeleitet hat.

Was neu ist, ist die Fähigkeit, die Frage überhaupt zu stellen — und ein
Werkzeug, das eine unabhängige Antwort von einer bequemen unterscheidet.

## Grenzen

- Die Übereinstimmung misst **Konsistenz, nicht Richtigkeit**. Zwei
  Bewertende können zuverlässig dasselbe Falsche urteilen; ein hohes
  Kappa schliesst einen geteilten blinden Fleck nicht aus.
- Cohens Kappa ist undefiniert, wenn beide Seiten nur eine Kategorie
  benutzt haben. Das Werkzeug meldet das ausdrücklich, statt eine 1,0
  auszugeben, die wie ein perfektes Ergebnis aussieht.
- Die Auswahl ist verzerrt: Was im kuratierten Set steht, hat jemand für
  bewertungswürdig gehalten; was im geernteten Set steht, hat den
  Relevanzfilter bereits passiert (siehe
  [docs/relevanz-entscheidung.md](relevanz-entscheidung.md)). Eine
  Baseline aus diesen Sets gilt für ihre Region des Eingaberaums, nicht
  für den ganzen.
