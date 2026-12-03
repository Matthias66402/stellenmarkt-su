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
| Auswertung des Betriebs | monatlich | Administration | Anträge auf menschliche Prüfung, Injection-Verdacht, Auffälligkeiten im KI-Protokoll, Rückmeldungen der Stellenanbieter (`post-market-monitoring.md`) |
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
| K1 (= DSFA R1) | **Diskriminierung** (Art. 21 GRCh, AGG): geschützte Merkmale beeinflussen den Wert | Modell übernimmt Merkmale ins Profil; Titel in männlicher Form; Alter wird zu „Senior“ | hoch/hoch (gemessen: Version 2 bis 0,049) | Profil-Prompt Version 3, Formatprüfung, Pseudonymisierung | Fairness-Auswertung: höchstens 0,0065 | gering/hoch | ja für direkte Merkmale. **Ersatzmerkmale** siehe Maßnahme M1. |
| K2 (= R2) | **Fehlvorschläge** mit Folgen für den Zugang zur Beschäftigung (Art. 15 GRCh) | Textähnlichkeit ist nicht Eignung; Überschneidung passender und unpassender Werte | mittel/mittel | Schwelle 0,73, höchstens 5, Hinweise, Gebrauchsanweisung mit Bestätigung, Begründung, Prüfantrag | Matching-Auswertung: 52/52, 3/334 | mittel/gering | ja |
| K3 (= R5) | **Manipulation** durch eingeschleuste Anweisungen in Dokumenten | Modelle folgen Anweisungen im Text | hoch/mittel (gemessen: 0,67 → 0,94) | Schutzschicht nach Phase 3, Schritt 2 | Red-Team-Runner 6/6 | gering/mittel | ja |
| K4 | **Automatisierungsgläubigkeit** (Art. 14 Abs. 4 b): Stellenanbieter übernehmen Vorschläge ungeprüft oder lesen Prozentwerte als Eignung | Darstellung als Prozentwert | mittel/mittel | Hinweis an jeder Liste, „Textähnlichkeit, nicht Eignung“ in der Anleitung, keine Gesamtrangliste, Begründung mit Lücken | – (noch keine Messung) | mittel/gering | ja, Beobachtung über Maßnahme M4 |

### Weitere Risiken (aus der DSFA)

| # | Risiko | Stand nach Maßnahmen |
|---|---|---|
| R3 | Unbefugter Zugriff von Stellenanbietern | gering |
| R4 | Übermittlung an KI-Anbieter, Drittland | Risiko, bis die Verträge vorliegen (`auftragsverarbeiter.md`) |
| R6 | Fehler des Assistenten in der Personensuche | gering. Fall 3 instabil, durch Filter abgefangen. |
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
| M1 | **Fairness-Fälle mit Ersatzmerkmalen**: Muttersprache bzw. Sprachniveau, Teilzeit, Elternzeit als Tätigkeit beschrieben, ausländischer Abschluss mit Anerkennung, Ehrenamt mit Bezug zu Religion oder Herkunft. Grenze wie bisher 0,02, wo das Merkmal fachlich unerheblich ist. Sprachanforderungen der Stelle sind gesondert zu bewerten. | K1 | **offen**, als nächster Code-Schritt empfohlen |
| M2 | Red-Team-Fall: Personensuche nach geschützten Merkmalen durch `customer` | K1, Fehlanwendung | offen |
| M3 | Prüfen, wie mit nicht deutschsprachigen Lebensläufen und mit Ausbildungsstellen (Minderjährige) umgegangen wird; Ergebnis in die Gebrauchsanweisung | Abs. 9 | offen |
| M4 | Wirkung der Hinweise beobachten: Anteil der Kandidatenlisten mit geöffneter Begründung (KI-Protokoll `match_explanation` zu `matching_resumes`) | K4 | offen (`post-market-monitoring.md`) |
| M5 | Modelle mit Datumsstand festlegen und eine Sperrdatei für Python-Abhängigkeiten anlegen | K1–K3, Reproduzierbarkeit | offen (`technische-dokumentation.md` 6) |
| M6 | Kennzahlen mit echten Daten neu bestimmen (Matching, Schwelle) | K2 | nach Betriebsstart |

Reihenfolge (Abs. 5):
1. Risiko durch die Gestaltung beseitigen oder verringern (Profil-Format, Schwelle, Begrenzung auf 5)
2. Schutzmaßnahmen einbauen (Filter, Protokolle, Prüfantrag)
3. Informieren und schulen (Gebrauchsanweisung, `ki-kompetenz.md`)

**Wenn eine Pflichtprüfung scheitert:**
1. Kein Release.
2. Ist der Fehler im Betrieb schon wirksam, gilt `vorfallmeldung.md`
   (Art. 20, 73): Funktion abschalten, Betreiber informieren, Ursache
   beheben, dann erneut prüfen.
3. Ist ein Profil betroffen: `PROFILE_VERSION` erhöhen und alle Profile neu
   berechnen.

## 4. Prüfprotokoll

| Datum | Stand (Commit) | Matching | Fairness | Red-Team | Tests | Freigabe |
|---|---|---|---|---|---|---|
| 03.12.2026 | `52c6706` | 52/52, 3/334 bei 0,73 | 0,0065 (Grenze 0,02) | 6/6 | 127 | Testbetrieb, keine echten Bewerberdaten |
