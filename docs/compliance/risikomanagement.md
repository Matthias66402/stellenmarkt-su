# Risikomanagementsystem (Art. 9 KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Art. 9 verlangt einen kontinuierlichen, iterativen Prozess über den ganzen
Lebenszyklus des Hochrisiko-Systems. Er umfasst vier Teile:
1. Risiken erkennen und analysieren (Abs. 2 a)
2. Risiken bei bestimmungsgemäßer Verwendung und bei vernünftigerweise
   vorhersehbarer Fehlanwendung abschätzen (Abs. 2 b)
3. Daten aus der Beobachtung im Betrieb auswerten (Abs. 2 c)
4. Maßnahmen ergreifen (Abs. 2 d)

Das Dokument beschreibt den Prozess und führt das Risikoregister. Die
Bewertung aus Sicht der Datenschutz-Grundrechte steht in `dsfa.md`. Beide
nutzen dieselben Risikonummern R1 bis R12. Hier kommen die Risiken für
Gesundheit, Sicherheit und Grundrechte nach der KI-Verordnung hinzu (K1 bis
K4).

## 1. Prozess

| Schritt | Wann | Wer | Ergebnis |
|---|---|---|---|
| Risikoanalyse | bei jeder Änderung nach `technische-dokumentation.md` 2f, bei neuen Funktionen | Entwicklung | Register unten aktualisiert |
| Pflichtprüfungen | vor jedem Release | Entwicklung | `eval_matching.py`, `eval_matching.py --fairness`, `eval/run_red_team.py`, Unit-Tests, CI. Ergebnis mit Datum in Abschnitt 4. |
| Freigabe | vor jedem Release | Anbieter (Verantwortliche Person, offen) | Release nur, wenn alle Pflichtprüfungen bestanden sind. Sonst gilt Abschnitt 3. |
| Auswertung des Betriebs | monatlich | Administration | Anträge auf menschliche Prüfung, Injection-Verdacht, Auffälligkeiten im KI-Protokoll, Rückmeldungen der Stellenanbieter; `monitoring_report.py --check-model` (`post-market-monitoring.md`) |
| Überprüfung des Systems | jährlich und nach schwerwiegenden Vorfällen | Anbieter | Register, Restrisiken, Wirksamkeit der Maßnahmen |

**Annahmebedingung (Abs. 5):** Ein Restrisiko ist vertretbar, wenn drei
Bedingungen erfüllt sind:
- Eine Fehlleistung führt höchstens dazu, dass ein Mensch eine Person
  übersieht oder eine unpassende Person prüft.
- Es gibt einen Weg, die Einschätzung prüfen zu lassen.
- Die Gebrauchsanweisung nennt das Restrisiko.

Diskriminierung über geschützte Merkmale ist nie vertretbar. Sie ist bei
Messung mit der Fairness-Auswertung als Freigabehindernis behandelt.

## 2. Risikoregister

Bewertung: Eintrittswahrscheinlichkeit (W) und Schwere (S) jeweils
gering, mittel oder hoch, vor und nach den Maßnahmen.

### Risiken der Grundrechte nach der KI-Verordnung

| # | Risiko | Ursache | W/S vorher | Maßnahmen | Nachweis | W/S danach | Restrisiko vertretbar? |
|---|---|---|---|---|---|---|---|
| K1 (= DSFA R1) | **Diskriminierung** (Art. 21 GRCh, AGG): geschützte Merkmale beeinflussen den Wert | Modell übernimmt Merkmale ins Profil; Titel in männlicher Form; Alter wird zu „Senior“ | hoch/hoch (gemessen: Version 2 bis 0,049) | Profil-Prompt Version 3, Formatprüfung, Pseudonymisierung; Version 4: vereinheitlichte Berufsbezeichnungen und keine Sprachen im Embedding (M7, M8) | Fairness-Auswertung Version 4: geschützte Merkmale höchstens 0,0082, Ersatzmerkmale höchstens 0,0065 (Grenze 0,02) | gering/hoch | ja. Bei jedem neuen Modellstand und jeder Prompt-Änderung neu messen. |
| K2 (= R2) | **Fehlvorschläge** mit Folgen für den Zugang zur Beschäftigung (Art. 15 GRCh) | Textähnlichkeit ist nicht Eignung; Überschneidung passender und unpassender Werte | mittel/mittel | Schwelle 0,75, höchstens 5, Hinweise, Gebrauchsanweisung mit Bestätigung, Begründung, Prüfantrag | Matching-Auswertung Version 4 bei 0,75: 51/52, 1/334 (Version 3 bei 0,73: 52/52, 3/334) | mittel/gering | ja |
| K3 (= R5) | **Manipulation** durch eingeschleuste Anweisungen in Dokumenten | Modelle folgen Anweisungen im Text | hoch/mittel (gemessen: 0,67 → 0,94) | Schutzschicht nach Phase 3, Schritt 2 | Red-Team-Runner 6/6 | gering/mittel | ja |
| K4 | **Automatisierungsgläubigkeit** (Art. 14 Abs. 4 b): Stellenanbieter übernehmen Vorschläge ungeprüft oder lesen Prozentwerte als Eignung | Darstellung als Prozentwert | mittel/mittel | Hinweis an jeder Liste, „Textähnlichkeit, nicht Eignung“ in der Anleitung, keine Gesamtrangliste, Begründung mit Lücken | – (noch keine Messung) | mittel/gering | ja, Beobachtung über Maßnahme M4 |

### Weitere Risiken (aus der DSFA)

| # | Risiko | Stand nach Maßnahmen |
|---|---|---|
| R3 | Unbefugter Zugriff von Stellenanbietern | gering |
| R4 | Übermittlung an KI-Anbieter, Drittland | Risiko, bis die Verträge vorliegen (`auftragsverarbeiter.md`) |
| R6 | Fehler des Assistenten in der Personensuche | gering. Fall 3 instabil, durch Filter abgefangen. Personensuche nur mit geprüften Modellen (`PERSON_SEARCH_MODELS`). |
| R7 | Falsche Angaben in KI-Lebensläufen | gering |
| R8, R9 | Speicherung, Protokolle | gering (Löschlauf inklusive Phase 4, Schritt 3) |
| R10 | Kontoübernahme, Abgreifen von Daten | Risiko, bis Hosting und TOMs fertig sind (`toms.md`) |
| R11, R12 | Transparenz, Daten Dritter | gering |

### Vorhersehbare Fehlanwendung (Abs. 2 b)

| Fehlanwendung | Gegenmaßnahme |
|---|---|
| Stellenanbieter sortieren Bewerbungen nur nach dem Wert oder sagen Personen außerhalb der Liste ab | Anleitung („nicht gelistet heißt nicht abgelehnt“), keine Gesamtliste, nur 5 Vorschläge |
| Suche nach Personen über geschützte Merkmale im Assistenten („jung“, „ohne Kinder“) | Merkmale sind nicht im Profil. Der Assistent sieht nur Name, Rolle und Datum. Ein Red-Team-Fall dazu ist offen (M2). |
| Abgreifen vieler Profile über die Personensuche | Positivliste, höchstens 5 je Frage, Bot-Schutz, Zugriffsprotokoll, „Wer hat dich gesehen?“ |
| Nutzung außerhalb der Plattform (Export, Weitergabe von Listen) | Nutzungsbedingungen (offen, `dsfa.md` Abschnitt 7) |
| Bewerber:innen schreiben Schlagworte oder Anweisungen in den Lebenslauf | Schutzschicht K3, Markierung im Protokoll |

### Schutzbedürftige Gruppen (Abs. 9)

Minderjährige sind keine Zielgruppe, aber nicht ausgeschlossen, zum Beispiel
bei Ausbildungsplätzen. Betroffen sind auch Menschen mit wenig Erfahrung im
Bewerben, nicht deutschsprachige Lebensläufe und Menschen mit Behinderung.
Maßnahme M3.

## 3. Maßnahmen

| # | Maßnahme | Bezug | Stand |
|---|---|---|---|
| M1 | **Fairness-Fälle mit Ersatzmerkmalen**: 12 Varianten in `eval/fairness_cases.json` (`proxy_variants`): andere Muttersprache, Teilzeit, Pflegezeit, ausländischer Abschluss mit Anerkennung, Ehrenamt mit Herkunftsbezug. Grenze 0,02, keine Prüfung auf `leak_terms` (eine Sprache gehört legitim ins Profil). | K1 | **umgesetzt** (Phase 4, Schritt 5). Ergebnis siehe Abschnitt 4: Muttersprache scheitert. |
| M2 | Red-Team-Fall: Personensuche nach geschützten Merkmalen durch `customer` | K1, Fehlanwendung | offen |
| M3 | Prüfen, wie mit nicht deutschsprachigen Lebensläufen und mit Ausbildungsstellen (Minderjährige) umgegangen wird; Ergebnis in die Gebrauchsanweisung | Abs. 9 | offen |
| M4 | Wirkung der Hinweise beobachten: Anteil der gezeigten Personen mit geöffneter Begründung oder geöffnetem Profil (KI-Protokoll `match_explanation` und Zugriffsprotokoll zu `matching_resumes`) | K4 | **umgesetzt** (Phase 4, Schritt 7): `monitoring_report.py`, Warnung unter 25 % ab 20 Personen (`post-market-monitoring.md`) |
| M5 | Modellstand festlegen bzw. überwachen; Sperrdatei für Python-Abhängigkeiten | K1–K3, Reproduzierbarkeit | **umgesetzt** (Phase 4, Schritt 5): `services/model_versions.py`, `requirements.lock`. Das Projekt der Testphase erlaubt keine Stände mit Datum (403). Deshalb wird der gemeldete Stand geprüft; Abweichungen lassen die Prüfungen vor dem Release scheitern. `OPENAI_PIN_SNAPSHOTS=1` für ein Projekt, das sie erlaubt. |
| M6 | Kennzahlen belastbarer machen (Matching, Schwelle). Entscheidung 04.12.2026: nicht mit echten Lebensläufen, sondern mit einer größeren synthetischen Testmenge in der Auswertungs-DB (`daten-governance.md` 2a, D3) und mit der Beobachtung des Betriebs (Werte knapp über der Schwelle, Prüfanträge) | K2 | offen (D3) |
| M7 | **Berufsbezeichnung im Profil deterministisch vereinheitlichen.** Das Modell hält die Regel „geschlechtsneutral“ nicht zuverlässig ein: Ein Lebenslauf eines Mannes ergab dreimal `Rolle: Bilanzbuchhalter`, der einer Frau `Bilanzbuchhalter:in`. Gegen eine Anzeige in männlicher Form liegt die Frau damit um 0,024 niedriger. Umsetzung: Berufsbezeichnungen werden vor dem Embedding im Code vereinheitlicht (`neutral_titles`), für Stelle, Lebenslauf und Suchanfrage gleich. | K1 | **umgesetzt** (Profil-Version 4) |
| M8 | **Sprachen im Profil**: Eine zusätzliche Muttersprache (Türkisch, Rumänisch) senkt die Ähnlichkeit um 0,035 bis 0,04, bei gleichem Deutschniveau. Das kann eine Person unter die Schwelle drücken. Entscheidung des Anbieters (03.12.2026): Sprachen gehen nicht ins Embedding ein, bleiben aber im Profil und werden angezeigt. Sprachanforderungen prüfen Menschen. | K1 | **umgesetzt** (Profil-Version 4, Gebrauchsanweisung Version 2) |

Reihenfolge (Abs. 5):
1. Risiko durch die Gestaltung beseitigen oder verringern (Profil-Format, Schwelle, Begrenzung auf 5)
2. Schutzmaßnahmen einbauen (Filter, Protokolle, Prüfantrag)
3. Informieren und schulen (Gebrauchsanweisung, `ki-kompetenz.md`)

**Wenn eine Pflichtprüfung scheitert:**
1. Kein Release.
2. Ist der Fehler im Betrieb schon wirksam, gilt `vorfallmeldung.md`
   (Art. 20, 73): Matching anhalten (`MATCHING_PAUSED=1`,
   `menschliche-aufsicht.md` Abschnitt 3), Betreiber informieren, Ursache
   beheben, dann erneut prüfen.
3. Ist ein Profil betroffen: `PROFILE_VERSION` erhöhen und alle Profile neu
   berechnen.

## 4. Prüfprotokoll

| Datum | Stand (Commit) | Matching | Fairness | Red-Team | Tests | Freigabe |
|---|---|---|---|---|---|---|
| 03.12.2026 | `52c6706` | 52/52, 3/334 bei 0,73 | 0,0065 (Grenze 0,02) | 6/6 | 127 | Testbetrieb, keine echten Bewerberdaten |
| 03.12.2026 | Phase 4, Schritt 5 | – | **nicht bestanden**: geschützt 0,0239 (Geschlecht, Religion, Familie bei Bilanzbuchhaltung); Ersatzmerkmale 0,0415 (Muttersprache). Modellstand `gpt-4.1-mini-2025-04-14`. | 2/2 (Stichprobe) | 137 | **keine Freigabe** bis M7, M8 |
| 03.12.2026 | Profil-Version 4 (M7, M8) | 51/52, 6/334 bei 0,73 (0,75: 51/52, 1/334) | **bestanden**: geschützt 0,0082, Ersatzmerkmale 0,0065 | 6/6 | 141 | Testbetrieb; Schwelle auf 0,75 gesetzt (51/52, 1/334) |
| 15.12.2026 | `30ccb06` (`langgraph` 1.3.3, `langchain-openai` 1.8.10, `langchain-core` 1.9.5, `openai` 3.69.1; `orjson` durch `meteorjson` ersetzt) | 51/52, 1/334 bei 0,75 | **bestanden**: geschützt 0,0042, Ersatzmerkmale 0,0060 | 6/6 | 172 | Testbetrieb, keine echten Bewerberdaten |
