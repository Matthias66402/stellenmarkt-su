# Beobachtung nach dem Inverkehrbringen (Art. 72 KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 7 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Art. 72 verlangt einen Plan, nach dem der Anbieter Daten über die Leistung des
Hochrisiko-Systems im Betrieb sammelt und auswertet. So soll er bewerten
können, ob das System die Anforderungen weiter erfüllt. Der Plan ist Teil der
technischen Dokumentation (Anhang IV Nr. 9, `technische-dokumentation.md`
Abschnitt 9).

Die Kommission soll für den Plan eine Vorlage festlegen (Art. 72 Abs. 3). Vor
dem Inverkehrbringen ist zu prüfen, ob sie vorliegt, und dieser Plan
anzupassen.

## 1. Was beobachtet wird

| Bereich | Frage | Quelle | Kennzahl |
|---|---|---|---|
| Nutzung | Wer nutzt welche Funktion des Matchings wie oft? | `ai_decision_log` | Einträge je Funktion und Rolle, Zahl der Stellenanbieter mit Kandidatenlisten |
| Menschliche Prüfung (M4, K4) | Sehen sich Stellenanbieter die Vorschläge an, bevor sie handeln? | `ai_decision_log` (`matching_resumes`, `match_explanation`), `access_log` | Anteil der gezeigten Personen, zu denen der Stellenanbieter die Begründung oder Profil bzw. Lebenslauf geöffnet hat |
| Genauigkeit (K2) | Verschiebt sich die Verteilung der Werte? | `ai_decision_log` | Median der gezeigten Werte, Anzahl knapp über der Schwelle |
| Diskriminierung, Fehlvorschläge (K1, K2) | Melden Betroffene falsche oder benachteiligende Einschätzungen? | `review_requests`, Meldungen von Stellenanbietern (Art. 26 Abs. 5) | neue, offene, überfällige Prüfanträge; Ergebnisse der erledigten (bestätigt / trifft nicht zu / Fehler im System); Inhalt der Anträge |
| Manipulation (K3) | Gibt es eingeschleuste Anweisungen in Uploads? | `ai_decision_log` (`injection_suspected`) | Zahl der Verdachtsfälle |
| Modellstand | Antwortet ein anderer Modellstand als der geprüfte? | `services/model_versions.py`, Log, Langfuse | Abweichung vom Stand in `SNAPSHOTS` |
| Betrieb | Fehler, Ausfälle, Kosten der KI-Aufrufe | Langfuse, Server-Logs, `ai_usage` | Fehlerrate, Antwortzeit, Token |
| Rückmeldungen | Was berichten Stellenanbieter und Bewerber:innen? | Kontaktadresse im Impressum, Prüfanträge | Zahl und Art der Meldungen |

**Nicht beobachtet wird die Fairness mit echten Daten.** Die Plattform kennt
geschützte Merkmale der Personen nicht und soll sie auch nicht erheben. Fairness
wird deshalb weiter mit synthetischen Fällen geprüft (`eval_matching.py
--fairness`). Hinweise aus dem Betrieb kommen über Prüfanträge und Meldungen.

## 2. Ablauf

| Wann | Was | Wer |
|---|---|---|
| monatlich | `docker compose exec app python monitoring_report.py --check-model` (30 Tage, ein KI-Aufruf für den Modellstand). Ergebnis und Maßnahmen in das Prüfprotokoll von `risikomanagement.md` Abschnitt 4 eintragen. | Administration |
| monatlich | Prüfanträge und Meldungen lesen: Hinweise auf Benachteiligung, wiederkehrende Fehler | Administration |
| laufend | Warnungen zum Modellstand im Log und in Langfuse; `injection_suspected` im KI-Protokoll | Administration |
| jährlich | Bericht über das Jahr: Kennzahlen, Maßnahmen, Wirksamkeit. Eingang in die Überprüfung des Systems (`risikomanagement.md` Abschnitt 1) | Anbieter |
| nach Betriebsstart, halbjährlich | Prüfen, ob Prüfanträge, Meldungen oder Werte knapp über der Schwelle auf eine falsche Schwelle hindeuten. Wenn ja: synthetische Testfälle dazu schreiben und die Matching-Auswertung in der Auswertungs-DB wiederholen (`risikomanagement.md` M6). Echte Lebensläufe werden dafür nicht ausgewertet. | Entwicklung |

`monitoring_report.py` gibt nur Zahlen und IDs aus, keine Namen. Mit `--json`
lässt sich das Ergebnis ablegen. Der Exit-Code ist 1, wenn eine Warnschwelle
überschritten ist.

## 3. Warnschwellen und Reaktion

| Warnung im Bericht | Schwelle | Reaktion |
|---|---|---|
| Wenig menschliche Prüfung (M4) | ab 20 gezeigten Personen weniger als 25 % mit Begründung oder geöffnetem Profil | bei den Stellenanbietern nachfragen; Hinweise und Anleitung prüfen; Schulung (`ki-kompetenz.md`) |
| Werte knapp über der Schwelle | mehr als die Hälfte der gezeigten Werte unter Schwelle + 0,03 | `eval_matching.py` laufen lassen, Schwelle prüfen (Änderung nach `technische-dokumentation.md` 2f) |
| Überfällige Prüfanträge | offen seit mehr als 30 Tagen | sofort bearbeiten; Frist nach DSGVO Art. 12 Abs. 3 |
| Prüfantrag mit „Fehler im System“ | mindestens einer im Zeitraum erledigt | Ursache klären; bei Verdacht auf Benachteiligung oder wiederkehrendem Fehler Matching anhalten (`menschliche-aufsicht.md` Abschnitt 3) |
| Injection-Verdacht | mindestens ein Fall | Eintrag ansehen; bei Treffer Upload prüfen, Muster ergänzen, Red-Team-Fall erwägen |
| Modellstand abweichend | jede Abweichung | Pflichtprüfungen mit dem neuen Stand; scheitern sie: Matching anhalten (`menschliche-aufsicht.md` Abschnitt 3) |
| Matching angehalten | – | daran erinnern, dass der Schalter noch gesetzt ist |

**Hinweis auf Benachteiligung oder schwerwiegenden Fehler** aus Anträgen,
Meldungen oder Kennzahlen:
1. Matching anhalten.
2. Prüfen, ob ein schwerwiegender Vorfall vorliegt (`vorfallmeldung.md`).
3. Korrekturmaßnahmen nach Art. 20 ergreifen.

Die Schwellen sind ohne Betriebsdaten festgelegt. Nach den ersten drei Monaten
sind sie zu überprüfen.

## 4. Grenzen

- **Entscheidungen der Stellenanbieter sieht die Plattform nicht**, also
  Kontakt, Einladung oder Absage. M4 misst nur, ob vor einer möglichen
  Entscheidung etwas geöffnet wurde.
- **Profilaufrufe ohne Stellenbezug** (`job_id` leer) zählen nicht zu einer
  Kandidatenliste.
- **Admins** nutzen das Matching in der Testphase vor allem zum Testen. Ihre
  Einträge erscheinen unter Nutzung, aber nicht in M4.
- **Ergebnis vom 03.12.2026** (Testbetrieb, 30 Tage): 2 Stellenanbieter mit
  Kandidatenlisten, 2 gezeigte Personen, beide mit Begründung, Median der Werte
  0,787, keine Prüfanträge, kein Injection-Verdacht, Modellstand
  `gpt-4.1-mini-2025-04-14`, keine Warnungen. Die Zahlen stammen aus Tests und
  sagen über den Betrieb nichts aus.
