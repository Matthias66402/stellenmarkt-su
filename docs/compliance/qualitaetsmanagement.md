# Qualitätsmanagementsystem (Art. 17, 18 KI-Verordnung)

Stand: 04.12.2026 · Phase 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Art. 17 verlangt vom Anbieter eines Hochrisiko-KI-Systems ein
dokumentiertes Qualitätsmanagementsystem. Seine Ausgestaltung richtet sich
nach der Größe des Anbieters (Abs. 2). Kleinstunternehmen dürfen einzelne
Teile vereinfacht umsetzen (Art. 63 Abs. 1). Die Leitlinien der Kommission
dazu stehen noch aus.

Der Anbieter ist hier eine einzelne Person (`LEGAL_OPERATOR`). Sie
entwickelt, betreibt und administriert die Plattform. Das System ist
deshalb schlank gehalten. Es verweist auf die übrigen Dokumente in
`docs/compliance/`, statt deren Inhalt zu wiederholen.

## 1. Rollen und Verantwortung (Abs. 1 m)

| Rolle | Aufgaben | Besetzung |
|---|---|---|
| Anbieter (Leitung) | Freigabe von Releases, Annahme von Restrisiken, Meldungen an Behörden, jährliche Überprüfung | `LEGAL_OPERATOR` |
| Entwicklung | Änderungen, Pflichtprüfungen, Pflege der Testdaten und der Dokumentation | `LEGAL_OPERATOR`, unterstützt durch einen KI-Programmierassistenten (Claude Code) |
| Administration | Betrieb, Anträge auf menschliche Prüfung (`/reviews`), KI-Protokoll, monatlicher Bericht | `LEGAL_OPERATOR` |
| Datenschutz | DSFA, Betroffenenrechte, Meldungen nach DSGVO Art. 33 | offen: Datenschutzbeauftragte:r bzw. Beratung |
| Externe Prüfung | rechtliche Prüfung der Compliance-Dokumente vor dem Betrieb | offen: Rechtsberatung |

**Folge der Einzelbesetzung:** Ein Vier-Augen-Prinzip ist intern nicht
möglich. Ausgleich:
- Jede Änderung prüft der Anbieter selbst, bevor sie committet wird. Das gilt
  auch für Code des KI-Programmierassistenten. Commits mit dessen Beteiligung
  tragen die Zeile `Co-Authored-By`.
- Automatische Prüfungen (Abschnitt 4) laufen unabhängig von der Person.
- Rechtlich relevante Dokumente prüft vor dem Betrieb eine externe Stelle.
- Kommt eine zweite Person hinzu, übernimmt sie die zweite Einordnung der
  Testdaten (`daten-governance.md` D2) und das Review vor dem Merge.

## 2. Elemente nach Art. 17 Abs. 1

| Abs. 1 | Anforderung | Umsetzung | Stand |
|---|---|---|---|
| a) | Strategie zur Einhaltung der Vorschriften, Konformitätsbewertung, Änderungen | Einstufung und Pflichtenliste in `ki-risikoeinstufung.md`; vorab festgelegte und wesentliche Änderungen in `technische-dokumentation.md` 2f; Konformitätsbewertung in `konformitaet.md` | Konformität offen |
| b) | Entwurf, Entwurfskontrolle, Entwurfsprüfung | Abschnitt 3: Änderungsablauf. Prompts und Schwelle sind versioniert (`PROFILE_VERSION`, `EXPLANATION_VERSION`, `INSTRUCTIONS_VERSION`, `MIN_MATCH_SIMILARITY`). | umgesetzt |
| c) | Entwicklung, Qualitätskontrolle, Qualitätssicherung | Git, ein Branch je Vorhaben, Unit-Tests, CI auf jedem Branch, Review vor jedem Commit | umgesetzt |
| d) | Prüfungen vor, während und nach der Entwicklung, mit Häufigkeit | Abschnitt 4 | umgesetzt |
| e) | Technische Spezifikationen und Normen | Abschnitt 6 | keine harmonisierten Normen verfügbar |
| f) | Datenmanagement | `daten-governance.md` (Testdaten, Eingabedaten), `loeschkonzept.md`, `verarbeitungsverzeichnis.md` | umgesetzt |
| g) | Risikomanagement (Art. 9) | `risikomanagement.md`, `dsfa.md` | Entwurf |
| h) | Beobachtung nach dem Inverkehrbringen (Art. 72) | `post-market-monitoring.md`, `monitoring_report.py` | Entwurf |
| i) | Meldung schwerwiegender Vorfälle (Art. 73) | `vorfallmeldung.md` | Behörden offen |
| j) | Kommunikation mit Behörden, Betreibern, Kunden und anderen Beteiligten | Abschnitt 7 | teilweise |
| k) | Dokumentation und Aufzeichnungen | Abschnitt 5 | Lücke Q3; erstes Release offen (Q2) |
| l) | Ressourcen, auch Versorgungssicherheit | Abschnitt 8 | teilweise |
| m) | Verantwortlichkeiten | Abschnitt 1 | umgesetzt |

## 3. Änderungsablauf

1. **Einordnen:** Ist die Änderung eine vorab festgelegte Änderung, eine
   wesentliche Änderung (neue Konformitätsbewertung nach Art. 43 Abs. 4) oder
   betrifft sie das Matching nicht? Maßstab ist
   `technische-dokumentation.md` 2f. Bei Zweifeln gilt sie als wesentlich,
   bis das Gegenteil begründet ist.
2. **Risiko prüfen:** Register in `risikomanagement.md` ergänzen, wenn ein
   neues Risiko entsteht.
3. **Umsetzen** auf einem eigenen Branch. Eine Prompt-Änderung erhöht die
   passende Versionsnummer.
4. **Prüfen** nach Abschnitt 4.
5. **Dokumentieren:** technische Dokumentation (Änderungsliste in
   Abschnitt 6), betroffene Compliance-Dokumente, README. Ändert sich eine
   Aussage der Gebrauchsanweisung, wird `INSTRUCTIONS_VERSION` erhöht. Dann
   bestätigen alle Stellenanbieter neu.
6. **Freigeben:** Der Anbieter gibt frei, wenn alle Pflichtprüfungen bestanden
   sind und die CI für den letzten Commit des Branches grün ist (Push des
   Branches auf GitHub, dann CI und Sicherheitsprüfungen abwarten). Danach
   wird der Branch in `main` übernommen und das Release archiviert
   (Abschnitt 5) mit `release.ps1`:
   - `.elease.ps1` prüft Branch, Arbeitsstand und die CI für den Commit,
     führt Unit-Tests, Matching-Auswertung, Fairness und Red-Team im
     App-Container aus und legt die Ergebnisse in
     `docs/compliance/nachweise/release-JJJJ-MM-TT/` ab.
   - Der Anbieter bewertet die Matching-Auswertung, trägt die Zeile im
     Prüfprotokoll ein (`risikomanagement.md` Abschnitt 4), committet die
     Nachweise und setzt den Tag. Dieser Commit ändert nur Nachweise und
     Prüfprotokoll und darf direkt auf `main`.
   - `.elease.ps1 -Archive` legt die verschlüsselte Archivkopie an.
   - `.elease.ps1 -Probe` führt dieselben Prüfungen als Probelauf aus,
     ohne Bedingungen an Git und CI und ohne Ablage in `docs/`.

## 4. Prüfungen

| Prüfung | Was | Wann | Bestehen |
|---|---|---|---|
| Unit-Tests | `python -m unittest discover tests` | vor jedem Commit, in der CI | alle grün |
| CI | Syntax, Tests, App-Start gegen Postgres, Docker-Build, Frontend-Build mit `npm ci` (`.github/workflows/main.yml`) | jeder Push auf jeden Branch, Pull Request auf `main` | grün, vor der Übernahme in `main` |
| Sicherheitsprüfungen | `pip-audit` (auch `requirements.lock`), `npm audit` ab „high“, Bandit (`.github/workflows/security.yml`); Dependabot | jeder Push auf jeden Branch, Pull Request auf `main`, wöchentlich | grün, vor der Übernahme in `main` |
| Matching-Auswertung | `eval_matching.py`, nur in der Auswertungs-DB (`daten-governance.md` 2a) | vor jedem Release mit Änderung am Matching | alle passenden Paare bis auf begründete Ausnahmen über der Schwelle; unpassende darüber dokumentiert |
| Fairness | `eval_matching.py --fairness` | vor jedem Release mit Änderung an Prompt, Modell oder Vergleich; bei neuem Modellstand | höchstens 0,02, keine geschützten Merkmale im Profil |
| Red-Team | `eval/run_red_team.py` | vor jedem Release | alle Fälle `held` |
| Modellstand | `release_check()` in Fairness und Red-Team; `monitoring_report.py --check-model` | vor jedem Release, monatlich | Stand wie geprüft (`services/model_versions.py`) |
| Betrieb | `monitoring_report.py` | monatlich | keine Warnung, sonst Reaktion nach `post-market-monitoring.md` |

Ergebnisse mit Datum, Commit und Modellstand stehen im Prüfprotokoll
(`risikomanagement.md` Abschnitt 4).

## 5. Dokumentation und Aufbewahrung (Art. 17 Abs. 1 k, Art. 18)

Art. 18 verlangt, folgende Unterlagen 10 Jahre nach dem Inverkehrbringen für
die Behörden bereitzuhalten:
- technische Dokumentation
- Dokumentation dieses Qualitätsmanagementsystems
- EU-Konformitätserklärung

Eine notifizierte Stelle ist bei interner Kontrolle nicht beteiligt.

| Was | Wo | Aufbewahrung |
|---|---|---|
| Compliance-Dokumente, Code, Testdaten, Änderungsgeschichte | Git-Repository (lokal und GitHub) | mindestens 10 Jahre nach dem letzten Inverkehrbringen |
| Stand je Release | Git-Tag `release-JJJJ-MM-TT` (annotiert), auf dem Commit mit den Nachweisen | wie oben |
| Nachweise je Release | `docs/compliance/nachweise/<release>/` (von `release.ps1`): `README.md` mit Commit, CI-Läufen, Image und Ergebnis; `tests.txt`, `matching.txt`, `fairness.txt`, `red_team.txt` und `red_team.json` (ohne Modellantworten), `summary.json` mit Versionen und Modellständen. Enthält nur Zahlen, IDs und Kurztexte der synthetischen Auswertungs-DB. | wie oben |
| Archivkopie je Release | `release.ps1 -Archive`: `git bundle` des ganzen Repositorys, mit `age` verschlüsselt wie die Datensicherungen, nach `backups/releases/<release>.bundle.age`; danach an einen zweiten Ort (Q3) | wie oben |
| EU-Konformitätserklärung | `konformitaet.md` bzw. unterschriebene Fassung im Archiv | wie oben |
| Protokolle des Systems (Art. 19) | `ai_decision_log`, `access_log` | 183 Tage (`loeschkonzept.md`) |
| Vorfallregister | außerhalb des Repositorys, weil es Personendaten enthalten kann (`vorfallmeldung.md` Abschnitt 5) | Ort und Frist offen |

GitHub allein reicht nicht: Ein gelöschtes Konto oder Repository würde die
Nachweise mitnehmen. Deshalb gibt es die verschlüsselte Archivkopie.

## 6. Normen und Spezifikationen (Abs. 1 e)

Harmonisierte Normen zur KI-Verordnung gibt es noch nicht. CEN-CENELEC
JTC 21 arbeitet daran, auch an einer Norm zum Qualitätsmanagement für die
KI-Verordnung. Bis dahin werden die Anforderungen direkt aus der Verordnung
umgesetzt. Diese Dokumente dienen als Orientierung, ohne Zertifizierung:
- ISO/IEC 42001 (Managementsystem für KI)
- ISO/IEC 23894 (Risikomanagement für KI)

Bei Veröffentlichung harmonisierter Normen im Amtsblatt prüft der Anbieter,
ob er sie anwendet (Vermutungswirkung nach Art. 40). Er hält die
Entscheidung hier fest.

## 7. Kommunikation (Abs. 1 j)

| Mit wem | Wie | Stand |
|---|---|---|
| Marktüberwachungsbehörde | Meldungen nach `vorfallmeldung.md`; Unterlagen auf Anfrage (Art. 16 k, Art. 21) | Behörde noch nicht bestimmt |
| Stellenanbieter (Betreiber) | Gebrauchsanweisung `/ki-anleitung` mit Bestätigung je Version; Hinweis auf der Stellenseite beim Anhalten; Kontakt laut Anleitung | umgesetzt; Benachrichtigung per E-Mail erst mit SMTP |
| Bewerber:innen (Betroffene) | Datenschutzerklärung, „Wer hat dich gesehen?“, Antrag auf menschliche Prüfung | umgesetzt |
| Modellanbieter (OpenAI) | Vertrag, Dokumentation nach Art. 53, Änderungen der Modelle | offen (`auftragsverarbeiter.md`) |

## 8. Ressourcen und Versorgungssicherheit (Abs. 1 l)

| Abhängigkeit | Risiko | Vorsorge |
|---|---|---|
| OpenAI-Modelle | Modell wird abgekündigt oder geändert, Dienst fällt aus | Geprüfte Modellstände in `services/model_versions.py`. Abweichungen werden erkannt. Bei Ausfall oder neuem Modell: Matching anhalten (`MATCHING_PAUSED=1`), neu prüfen. Ein Anbieterwechsel ist eine wesentliche Änderung. |
| Python- und Frontend-Pakete | Lücken, inkompatible Updates | `requirements.lock`, `package-lock.json`, Dependabot, Sicherheitsprüfungen |
| Hosting | Ausfall, Datenverlust | offen (`toms.md`); verschlüsselte Datensicherungen, zweiter Ort offen |
| Person des Anbieters | Ausfall der einzigen zuständigen Person | Dokumentation in diesem Repository. Anleitung zum Anhalten in `menschliche-aufsicht.md`. Vertretung offen (Q4). |

## 9. Pflichten des Anbieters nach Art. 16

| Art. 16 | Pflicht | Wo geregelt |
|---|---|---|
| a) | Anforderungen aus Kapitel III Abschnitt 2 | `ki-risikoeinstufung.md`, Pflichtenliste |
| b) | Name, Handelsname und Anschrift am System oder in den Unterlagen | Gebrauchsanweisung Abschnitt „Anbieter“, Impressum (`LEGAL_*`) |
| c) | Qualitätsmanagementsystem | dieses Dokument |
| d) | Dokumentation aufbewahren | Abschnitt 5 |
| e) | Protokolle aufbewahren | Art. 19: `ai_decision_log`, `access_log` |
| f) | Konformitätsbewertung | `konformitaet.md` (offen) |
| g) | EU-Konformitätserklärung | `konformitaet.md` (offen) |
| h) | CE-Kennzeichnung | `konformitaet.md` (offen) |
| i) | Registrierung | `konformitaet.md` (offen) |
| j) | Korrekturmaßnahmen, Informationen | `vorfallmeldung.md` |
| k) | Nachweis auf Anfrage | Abschnitt 5, 7 |
| l) | Barrierefreiheit nach den Richtlinien (EU) 2016/2102 und 2019/882 | offen (Q5) |

## 10. Lücken und Maßnahmen

| # | Lücke | Maßnahme | Stand |
|---|---|---|---|
| Q1 | Die CI läuft nur für `main`. Die Branches der Phasen werden ohne CI-Lauf übernommen. Fehler zeigen sich erst danach. | CI und Sicherheitsprüfungen laufen bei jedem Push auf jeden Branch (Dependabot-Branches über ihren Pull Request). Übernahme in `main` erst nach grünem Lauf (Abschnitt 3, Schritt 6). | umgesetzt 04.12.2026 |
| Q2 | Es gibt noch keine Release-Tags und keine abgelegten Nachweise je Release. | `release.ps1` legt Nachweise, Tag und Archivkopie an (Abschnitt 3, Schritt 6; Abschnitt 5). Probelauf am 04.12.2026 bestanden. Das erste Release mit Tag folgt beim Übergang in den Betrieb (`konformitaet.md` B5). | Werkzeug umgesetzt 04.12.2026; erstes Release offen |
| Q3 | Die Archivkopie und die Datensicherungen liegen nicht an einem zweiten Ort. | zusammen mit `toms.md` (Ablageort der Datensicherungen) lösen | offen |
| Q4 | Keine Vertretung für den Anbieter | Vertretung benennen, die das Matching anhalten und Behörden informieren kann | offen |
| Q5 | Barrierefreiheit der Oberfläche nicht geprüft (Art. 16 l) | Prüfung nach WCAG 2.1 AA bzw. EN 301 549, Ergebnis hier eintragen | offen |

## 11. Überprüfung

Der Anbieter überprüft dieses System jährlich zusammen mit dem
Risikomanagement. Zusätzlich nach jedem schwerwiegenden Vorfall und bei
jeder wesentlichen Änderung. Ergebnis und Datum stehen in der
Änderungstabelle.

| Datum | Änderung |
|---|---|
| 04.12.2026 | Erste Fassung |
