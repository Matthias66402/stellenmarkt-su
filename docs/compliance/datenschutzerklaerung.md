# Datenschutzerklärung: Prüfung und Pflege (Art. 12–14, 21 DSGVO)

Stand: 04.12.2026 · Phase 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

## 1. Maßgebliche Fassung

Maßgeblich ist die Seite `/datenschutz`
(`frontend/src/pages/LegalPages.jsx`, `PrivacyPage`). Die Seite holt
veränderliche Angaben aus der Konfiguration (`GET /api/legal`,
`api/legal.py`). Dadurch stimmen Text und Betrieb überein. Dieses Dokument
wiederholt den Text nicht. Es hält fest:
- welche Pflichtangabe wo steht (Abschnitt 2)
- welche Werte live kommen (Abschnitt 3)
- was beim Abgleich mit den übrigen Compliance-Dokumenten aufgefallen ist
  (Abschnitt 4)
- wann die Seite geändert werden muss (Abschnitt 5)

Seitenstand: `STAND = '04.12.2026'` in `LegalPages.jsx`.

## 2. Pflichtangaben und Fundstelle

| Pflicht | Inhalt | Abschnitt der Seite | Stand |
|---|---|---|---|
| Art. 13 Abs. 1 a | Verantwortlicher, Kontakt | 1 (`LEGAL_*`) | Werte fehlen (Blocker B1, `konformitaet.md`) |
| Art. 13 Abs. 1 b | Datenschutzbeauftragte:r | 1 (`LEGAL_DPO`, nur wenn gesetzt) | offen, ob eine Benennung nötig ist |
| Art. 13 Abs. 1 c | Zwecke und Rechtsgrundlagen | 3, 6 | erfüllt, siehe P8 |
| Art. 13 Abs. 1 d | berechtigte Interessen | 3 (Missbrauchsschutz) | erfüllt |
| Art. 13 Abs. 1 e | Empfänger | 4 | erfüllt, siehe P6 |
| Art. 13 Abs. 1 f | Drittland, Garantien | 5 | erfüllt; abhängig von den Verträgen (B2) |
| Art. 13 Abs. 2 a | Speicherdauer | 3, 6, 7 | **siehe P1** |
| Art. 13 Abs. 2 b | Rechte der betroffenen Person | 8 | erfüllt, siehe P2 |
| Art. 13 Abs. 2 c | Widerruf der Einwilligung | 3 (Sichtbarkeit), 8 | erfüllt |
| Art. 13 Abs. 2 d | Beschwerde bei einer Aufsichtsbehörde | 8 | erfüllt, siehe P7 |
| Art. 13 Abs. 2 e | Pflicht zur Bereitstellung, Folgen bei Nichtbereitstellung | 3 (Konto) | erfüllt (P3) |
| Art. 13 Abs. 2 f | Automatisierte Entscheidungen, Profiling: Logik, Tragweite, Folgen | 3, 6 | erfüllt (P4) |
| Art. 13 Abs. 3 | Weiterverarbeitung zu anderem Zweck | 3 (Prüfung des Matchings) | entfällt: keine Auswertung mit Daten des Betriebs (P5) |
| Art. 14 | Daten, die nicht bei der Person erhoben werden | 9 | erfüllt (P6) |
| Art. 21 Abs. 4 | Ausdrücklicher, getrennter Hinweis auf das Widerspruchsrecht | 8, eigener Kasten | erfüllt (P2) |
| § 25 TDDDG | Cookies, Fingerprint | 3 | erfüllt (`endgeraetezugriff-tdddg.md`) |
| KI-VO Art. 26 Abs. 11, Art. 50, Art. 86 | Hinweis auf Hochrisiko-KI, KI-Kennzeichnung, Erklärung | 2, 6 | erfüllt |

## 3. Werte, die live aus der Konfiguration kommen

| Angabe auf der Seite | Quelle |
|---|---|
| Verantwortlicher, Kontakt, DSB, Hosting | `LEGAL_*` |
| Verarbeitungsort OpenAI (EU oder USA), Groq ja/nein und für wen | `OPENAI_BASE_URL`, `GROQ_API_KEY`, `GROQ_FOR_PERSONAL_DATA` |
| Frist für gelöschte Einträge, Löschung inaktiver Konten, Meldungen von Stellenanzeigen | `services/retention.py` (`DELETED_RETENTION_DAYS`, `INACTIVE_ACCOUNT_MONTHS`, `JOB_REPORT_RETENTION_DAYS`, …) |
| Ablauf der Sitzung | `SESSION_LIFETIME_HOURS` |
| Aufbewahrung der KI- und Zugriffsprotokolle | `services/ai_log.py` (183 Tage) |

Fest im Text stehen dagegen: 7 Tage für den Assistent-Verlauf, 2 Tage für den
Missbrauchsschutz, 1 Tag für Login-Fehlversuche und 14 Tage für
Datensicherungen. Ändert sich einer dieser Werte im Code, muss auch der Text
geändert werden.

## 4. Abgleich mit den übrigen Dokumenten (04.12.2026)

| # | Befund | Vorschlag | Stand |
|---|---|---|---|
| P1 | **Langfuse:** Die Seite sagt in Abschnitt 7, dass die Traces mit dem Konto gelöscht werden. Dem API-Key der Testphase fehlt aber `traces:delete`. Die Löschung scheitert mit 403 und wird nur gewarnt. Eine Aufbewahrungsfrist im Langfuse-Projekt ist nicht gesetzt (`loeschkonzept.md` Nr. 10). | Vor dem Betrieb einen Key mit `traces:delete` nutzen und eine Frist (Vorschlag 30 Tage) setzen. Dann die Frist in Abschnitt 7 nennen. Bis dahin ist der Satz für die Testphase nicht richtig. | offen |
| P2 | Das Widerspruchsrecht steht mitten in der Aufzählung. Art. 21 Abs. 4 verlangt einen ausdrücklichen Hinweis, getrennt von anderen Informationen. | Eigener, hervorgehobener Absatz „Widerspruchsrecht“ in Abschnitt 8, bezogen auf Missbrauchsschutz und Assistent (Art. 6 Abs. 1 f) | umgesetzt 04.12.2026: eigener Kasten „Widerspruchsrecht“ in Abschnitt 8 |
| P3 | Es fehlt, welche Angaben nötig sind und was ohne sie passiert. | Satz in Abschnitt 3: Name, E-Mail und Passwort sind für das Konto nötig, PLZ und Ort für die Entfernungssuche. Ein Lebenslauf ist freiwillig; ohne ihn gibt es kein „Passt zu dir“. Die Sichtbarkeit für Stellenanbieter ist freiwillig. | umgesetzt 04.12.2026 (Abschnitt 3, Konto) |
| P4 | Die Logik des Matchings ist nur grob beschrieben. Es fehlen die Tragweite und die Schutzmaßnahmen der Profil-Version 4. | In Abschnitt 6 ergänzen: höchstens 5 Vorschläge ab einer Ähnlichkeit von 75 % (`/api/legal` → `matching`); Sprachen zählen nicht; das Profil enthält keine geschützten Merkmale; Berufsbezeichnungen werden ohne Geschlecht verglichen; vor jeder Änderung gibt es eine Fairness-Prüfung. Folge: Wer nicht vorgeschlagen wird, ist nicht abgelehnt. Link auf `/ki-anleitung`. | umgesetzt 04.12.2026 (Abschnitt 6, Werte live aus `/api/legal` → `matching`) |
| P5 | **Auswertungen mit Daten der Plattform:** `eval_matching.py` liest alle Lebensläufe und Stellen der Datenbank. Im Betrieb wären das echte Lebensläufe (`risikomanagement.md` M6, `daten-governance.md` D5). Die Seite nennt diesen Zweck nicht. | Entscheidung nötig: (a) Zweck „Qualitätssicherung des Matchings“ nennen, Rechtsgrundlage Art. 6 Abs. 1 f bzw. Art. 6 Abs. 4, nur Zahlen und IDs als Ergebnis; oder (b) Auswertungen nur mit synthetischen Daten in einer eigenen Datenbank. | **entschieden (b), umgesetzt 04.12.2026:** Auswertungs-DB (`daten-governance.md` 2a); Abschnitt 3 „Prüfung des Matchings“ |
| P6 | **Stellenanbieter** werden nicht informiert: Kontodaten, Bestätigung der Anleitung, Protokoll ihrer Abrufe (Art. 12 KI-VO, Zugriffsprotokoll). Bewerber:innen sehen ihren Namen unter „Wer hat dich gesehen?“. Auch Ansprechpersonen, die in Stellenanzeigen genannt sind, gehen an die KI (Art. 14). | Eigener Abschnitt „Für Stellenanbieter“ mit diesen Angaben. Ansprechpersonen in Anzeigen werden dort erwähnt; Stellenanbieter informieren sie selbst. | umgesetzt 04.12.2026 (neuer Abschnitt 9). Anzeigen gehen unmaskiert an die KI, nur Lebensläufe werden maskiert; die Seite bittet deshalb um eine allgemeine Kontaktadresse. |
| P7 | Die zuständige Aufsichtsbehörde ist nicht genannt. Das ist zulässig, aber hilfreich. | Behörde am Sitz des Verantwortlichen nennen, sobald `LEGAL_*` gesetzt ist. | offen |
| P8 | Für den Assistenten steht „Art. 6 Abs. 1 lit. b bzw. f“. Das ist nicht eindeutig. | Für angemeldete Personen lit. b, für Besucher:innen ohne Konto lit. f. Das gehört dann auch ins `verarbeitungsverzeichnis.md`. | umgesetzt 04.12.2026 (Abschnitt 3, `verarbeitungsverzeichnis.md` V6) |
| P9 | Abschnitt 4 sagt, Verträge „bestehen bzw. werden geschlossen“. In der Testphase gibt es keinen eigenen Vertrag mit OpenAI und keinen mit Langfuse (`auftragsverarbeiter.md`). | Vor dem Betrieb Verträge schließen (B2), dann „bestehen“. | offen, vor dem Betrieb |
| P10 | Die KI-Protokolle dienen auch der Beobachtung im Betrieb (`monitoring_report.py`). Die Seite nennt nur Art. 12, 19, 26. | In Abschnitt 6 ergänzen: „und zur Überwachung des Matchings (Art. 72 KI-Verordnung)“. | umgesetzt 04.12.2026 (Abschnitt 6) |

## 5. Wann die Seite geändert wird

- bei jeder neuen Verarbeitung, jedem neuen Empfänger oder Dienstleister
  (dann auch `verarbeitungsverzeichnis.md`, `auftragsverarbeiter.md`)
- wenn sich eine fest im Text stehende Frist ändert (Abschnitt 3)
- wenn sich Zweck oder Logik des Matchings ändern, also mit einer neuen
  `INSTRUCTIONS_VERSION`
- nach der rechtlichen Prüfung (B4)

Jede inhaltliche Änderung setzt `STAND` in `LegalPages.jsx` neu und wird hier
in der Tabelle eingetragen. Bei wesentlichen Änderungen sollten die
Nutzer:innen beim nächsten Login einen Hinweis sehen. Das ist noch nicht
eingebaut.

| Seitenstand | Änderung |
|---|---|
| 02.12.2026 | Erste Fassung (Phase 0, Schritt 7); Kontolöschung (Phase 1, Schritt 1) |
| 03.12.2026 | Löschfristen und Export, Pseudonymisierung, KI-Anbieter, § 25 TDDDG, KI-Protokolle, Prüfantrag, KI-Kennzeichnung (Phasen 1 und 2) |
| 04.12.2026 | Befunde P2–P6, P8, P10: Pflichtangaben, Logik und Tragweite des Matchings, Prüfung nur mit Testdaten, Widerspruchsrecht getrennt, Abschnitt 9 für Stellenanbieter; Meldungen von Stellenanzeigen (DSA, Abschnitt 3) |
