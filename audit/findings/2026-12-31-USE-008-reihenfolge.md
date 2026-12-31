## Finding: USE-008 — Suche nach einem Skill-Namen zeigt einen anderen Skill zuerst

| Feld | Wert |
|---|---|
| **Severity** | medium |
| **Status** | closed |
| **Lösung** | `future-skills-evidence-graph` |
| **Check-Reference** | `USE-008` (partial) |
| **WCAG/Heuristik-Ref** | Nielsen #8 |
| **Audit-Datum** | 2026-12-31 (Re-Audit) |
| **Auditor** | Claude (ux-audit Skill) |
| **Journey / Ort** | Suche → Skill-Detail |

### Observed Behavior

Wer «resilienz» sucht, sieht zuerst «KI-Kompetenz», in der Liste und im Detail daneben. «Resilienz und Anpassungsfähigkeit» steht an zweiter Stelle. Die Liste sortiert immer nach Score, auch wenn der Suchbegriff im Namen eines Skills steht.

### Expected Behavior

Ein Treffer im Namen steht vor Treffern in Belegen.

### Evidence

- «resilienz»: 3 Treffer, Namenstreffer auf Platz 2. Im Audit gab es dafür nur 1 Treffer.
- «datenkompetenz»: 2 Treffer, «Datenkompetenz» auf Platz 2
- Code: Die Suche durchsucht seit Welle 2 (`fc23165`) auch `statement_de`; mit den deutschen Fassungen (`acac770`) gibt es dadurch mehr Treffer aus Belegen. Die Sortierung in `skillComparator()` kennt den Suchbegriff nicht.

Rohdaten: `../evidence/2026-12-31-reaudit-search.json`

### Risk Description

Das Detail zeigt einen Skill, nach dem niemand gesucht hat. Der Grund für den Treffer ist nicht erkennbar.

### Remediation

Bei aktiver Suche Namenstreffer zuerst, danach die gewählte Sortierung.

### Effort Estimate

**S**

### Verification After Fix

«resilienz» und «datenkompetenz» zeigen den gleichnamigen Skill zuerst, in Liste und Detail.

---

### Welle 3, 2026-12-31

**Status: closed (im Browser nachgemessen).** Namenstreffer stehen zuerst, und eine neue Suche zeigt den besten Treffer im Detail. Geprüft mit «resilienz», «datenkompetenz», «lehrpersonen» und «selbst». Rohdaten: `../evidence/2026-12-31-wave3-verify.json`.
