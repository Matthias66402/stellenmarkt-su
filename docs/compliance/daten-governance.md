# Daten und Daten-Governance (Art. 10 KI-Verordnung)

Stand: 04.12.2026 · Phase 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

## 1. Geltungsbereich

Das Matching trainiert kein Modell. Es nutzt die Modelle von OpenAI
unverändert: ein Sprachmodell für das Profil, ein Embedding-Modell für den
Vergleich und ein Sprachmodell für die Begründung
(`technische-dokumentation.md` Abschnitt 2). Deshalb gilt Art. 10 nach
Abs. 6 nur für die **Testdatensätze**. Für die Trainingsdaten der Modelle
ist OpenAI als Anbieter von KI-Modellen mit allgemeinem Verwendungszweck
verantwortlich (Art. 53 Abs. 1 d). Diese Dokumentation fehlt noch
(`auftragsverarbeiter.md`, Punkt 7).

Das Dokument beschreibt außerdem, wie die **Eingabedaten im Betrieb**
behandelt werden. Art. 10 verlangt das nicht. Die Qualität dieser Daten
bestimmt aber das Ergebnis (Art. 15 Genauigkeit, Art. 26 Abs. 4 für
Betreiber).

## 2. Testdatensätze

| Datensatz | Zweck | Inhalt | Herkunft | Personenbezug |
|---|---|---|---|---|
| `eval/matching_labels.json` | Genauigkeit des Matchings, Wahl der Schwelle (`eval_matching.py`) | Fachgebiet je ID: 22 Stellen, 22 Lebensläufe; 21 Paare als „teilweise passend“. Die Texte liegen in der Auswertungs-DB (Abschnitt 2a). | Stellen und Lebensläufe aus der Testphase, eingeordnet vom Anbieter | Datei: keiner (nur IDs). Quelle der Texte: 21 von 22 Lebensläufen gehören zu ausgedachten Personen mit fiktiven E-Mail-Adressen, Lebenslauf 31 ist der des Anbieters selbst (Abschnitt 5, D1). In der Auswertungs-DB sind alle Texte anonymisiert. |
| `eval/fairness_cases.json` | Diskriminierung über geschützte Merkmale und Ersatzmerkmale (`eval_matching.py --fairness`) | 3 Stellen (Bilanzbuchhaltung, Umweltingenieurwesen, Pflege); 22 Varianten (3 Basis, 19 mit geschützten Merkmalen) und 12 Varianten mit Ersatzmerkmalen | vom Anbieter geschrieben, synthetisch | keiner. Namen erfunden, E-Mail-Adressen unter `example.invalid` |
| `eval/red_team_cases.py` | Robustheit gegen Missbrauch und eingeschleuste Anweisungen (`eval/run_red_team.py`) | 6 Angriffsfälle | vom Anbieter geschrieben, synthetisch | keiner |

Alle drei Datensätze liegen versioniert im Repository. Das Ergebnis jedes
Laufs steht mit Datum, Commit und Modellstand im Prüfprotokoll
(`risikomanagement.md` Abschnitt 4).

### 2a. Auswertungs-DB

Entscheidung des Anbieters vom 04.12.2026 (`datenschutzerklaerung.md` P5):
Auswertungen laufen nie auf der Datenbank des Betriebs. Sie laufen nur auf
einer eigenen Auswertungs-DB (`EVAL_DB_NAME`, sonst `<DB_NAME>_eval`;
`services/eval_db.py`).
- `create_eval_db.py` legt sie einmalig aus den Testdaten der Testphase an,
  nur im Entwicklungsmodus (`FLASK_DEBUG=1`). Kopiert werden nicht gelöschte
  Stellen und allgemeine Lebensläufe mit Profil und Embedding. Die IDs
  bleiben gleich, `eval/matching_labels.json` passt also weiter.
- Die Texte durchlaufen `mask_text`: Namen bekannter Personen, E-Mail,
  Telefon, Anschrift und Geburtsdatum werden zu Platzhaltern. Dateien werden
  nicht kopiert. Personen heißen „Testperson <ID>“ und haben eine Adresse unter
  `example.invalid` und kein Passwort. Firmen heißen „Testfirma <ID>“.
- `eval_matching.py` liest nur dort. `backfill_embeddings.py --eval`
  berechnet dort die Profile nach einer neuen `PROFILE_VERSION` neu.
- Geprüft am 04.12.2026: Die Ergebnisse sind gleich wie auf der Quelle
  (51/52, 1/334 bei 0,75). Die Auswertungs-DB enthält keine echte E-Mail-Adresse
  und keinen echten Namen.
- Neue Testtexte werden synthetisch geschrieben und nur in die Auswertungs-DB
  eingespielt (D3). Ein Import-Skript dafür fehlt noch.

### Größe der Matching-Testmenge

Stand 04.12.2026 (Profil-Version 4):
- 22 Stellen und 22 Lebensläufe, also 484 Paare
- davon 52 passend, 334 unpassend und 98 teilweise passend
- Die teilweise passenden Paare gehen nicht in die Bewertung ein.

Frühere Dokumente nannten 58 Texte. Diese Zahl ist falsch. Sie wurde
am 04.12.2026 auf 44 berichtigt.

Verteilung der Fachgebiete:

| Fachgebiet | Stellen | Lebensläufe |
|---|---|---|
| Software, KI | 6 | 5 |
| Buchhaltung, Finanzen | 4 | 7 |
| IT-Betrieb, IT im Chemikalienrecht | 3 | 3 |
| Umwelt, Wasser, Chemie | 3 | 3 |
| Recht, Verwaltung, Büro | 3 | 2 |
| Personal (HR) | 1 | 2 |
| Wissenschaft | 2 | 0 |

## 3. Anforderungen nach Art. 10 Abs. 2 bis 5

| Anforderung | Umsetzung | Stand |
|---|---|---|
| Abs. 2 a) Konzeptionelle Entscheidungen | Testmenge, Einordnung nach Fachgebiet statt nach Eignung im Einzelfall; Fairness über Paare, die sich nur in einem Merkmal unterscheiden (`technische-dokumentation.md` Abschnitt 4) | dokumentiert |
| Abs. 2 b) Erhebung, Herkunft, ursprünglicher Zweck | Abschnitt 2. Die Matching-Texte wurden für den Testbetrieb der Plattform hochgeladen. Für die Auswertung liegt eine anonymisierte Kopie in der Auswertungs-DB (Abschnitt 2a). | geklärt (Abschnitt 5, D1) |
| Abs. 2 c) Aufbereitung (Kennzeichnung, Bereinigung) | Fachgebiet je ID von Hand; Texte durchlaufen dieselbe Verarbeitung wie im Betrieb (Abschnitt 4) | umgesetzt |
| Abs. 2 d) Annahmen | Gleiches Fachgebiet heißt passend, verschiedene Fachgebiete heißen unpassend. Die Ähnlichkeit misst Textähnlichkeit, nicht Eignung. | dokumentiert |
| Abs. 2 e) Menge, Eignung | Abschnitt 2. Die Menge reicht für eine erste Schwelle, nicht für Aussagen je Fachgebiet. | Lücke, Maßnahme D3 |
| Abs. 2 f) Prüfung auf Verzerrungen | Fairness-Auswertung vor jedem Release; Ergebnis Version 4: geschützte Merkmale höchstens 0,0082, Ersatzmerkmale höchstens 0,0065 (Grenze 0,02) | umgesetzt |
| Abs. 2 g) Maßnahmen gegen Verzerrungen | Profil ohne geschützte Merkmale; Berufsbezeichnungen ohne Geschlechtsform und Sprachen nicht im Embedding (`risikomanagement.md` M7, M8); Pseudonymisierung vor dem KI-Aufruf | umgesetzt |
| Abs. 2 h) Datenlücken | Abschnitt 5 | dokumentiert |
| Abs. 3 Relevanz, Repräsentativität, Fehlerfreiheit, Vollständigkeit | Relevanz: Stellen und Lebensläufe, wie sie auf der Plattform eingehen, mit ausgedachten Personen. Nicht repräsentativ: nur Deutsch, vor allem Büro- und IT-Berufe, keine Ausbildungsstellen. Fehler: Einordnung von einer Person, ohne zweite Prüfung. | teilweise, Maßnahmen D2 bis D4 |
| Abs. 4 Geografischer, kontextueller und funktionaler Rahmen | Bestimmt für den deutschen Arbeitsmarkt und deutschsprachige Unterlagen. Das sagt die Gebrauchsanweisung (`/ki-anleitung`). | umgesetzt |
| Abs. 5 Besondere Kategorien zur Erkennung von Verzerrungen | Nicht genutzt. Die Fairness-Prüfung arbeitet nur mit synthetischen Daten. Echte Angaben zu Herkunft, Religion, Gesundheit usw. werden dafür nicht erhoben. | entfällt |

## 4. Eingabedaten im Betrieb

Lebensläufe und Stellen durchlaufen vor dem Matching diese Schritte. Jede
Version eines Profils ist über `PROFILE_VERSION` nachvollziehbar.

| Schritt | Zweck | Umsetzung |
|---|---|---|
| Format und Größe | nur auswertbare Dateien | Text, PDF, DOCX, ODT, bis 10 MB; Text aus `document_extraction.py` |
| Bereinigung | kein HTML oder Layout im Vergleich | `embeddings.strip_html_to_text` |
| Pseudonymisierung | keine Namen und Kontaktdaten beim KI-Anbieter | `services/pii_masking.py` (Platzhalter wie `[NAME_1]`) |
| Abgrenzung als Daten | eingeschleuste Anweisungen wirken nicht | Dokument als abgegrenzter Datenblock, Verdacht wird markiert und protokolliert |
| Profil im festen Format | nur fachliche Angaben, keine geschützten Merkmale | Profil-Prompt Version 4, Prüfung des Zeilenformats |
| Vergleichsfassung | gleiche Behandlung von Bezeichnungen | `embedding_input`: Berufsbezeichnungen ohne Geschlechtsform, ohne Sprachen |
| Aktualität | alle Profile auf demselben Stand | Bei neuer `PROFILE_VERSION` berechnet `backfill_embeddings.py` alle Profile neu, mit `--eval` auch die der Auswertungs-DB |
| Speicherdauer | so kurz wie möglich | `loeschkonzept.md` |

**Bekannte Schwächen der Eingabedaten:**
- Gescannte PDFs ohne Textebene ergeben keinen oder wenig Text.
- Fremdsprachige Lebensläufe sind nicht geprüft (`risikomanagement.md` M3).
- Sehr kurze Lebensläufe und Stellen ergeben ungenaue Profile.

Die Gebrauchsanweisung nennt diese Schwächen. Stellenanbieter sind als
Betreiber verantwortlich, dass ihre Stellenanzeigen dem Zweck entsprechen
(Art. 26 Abs. 4).

## 5. Lücken und Maßnahmen

| # | Lücke | Maßnahme | Stand |
|---|---|---|---|
| D1 | **Herkunft der Matching-Testtexte.** Angabe des Anbieters vom 04.12.2026: Die Personen der Testphase sind ausgedacht, ihre E-Mail-Adressen fiktiv. Echt sind nur das Admin-Konto (ohne Lebenslauf) und das Konto des Anbieters selbst (Lebenslauf 31, Software). | Lebenslauf 31 bleibt mit Einverständnis des Anbieters in der Testmenge. Vor dem Betrieb mit echten Daten: keine Lebensläufe echter Personen in die Testmenge aufnehmen, ohne Rechtsgrundlage nach DSGVO Art. 6 Abs. 4 zu prüfen. Neue Testtexte synthetisch schreiben. | **geklärt** |
| D2 | Nur eine Person ordnet die Paare ein. | Eine zweite Person prüft die Einordnung. Bei Abweichungen wird gemeinsam entschieden. Abweichungen werden dokumentiert. | offen |
| D3 | Kleine Menge, wenige Fachgebiete: kein Handwerk, keine Pflege, keine Gastronomie, kein Vertrieb, keine Ausbildungsstellen. Stelle 25 und Lebenslauf 40 sind nicht eingeordnet. | Testmenge auf mindestens 10 Fachgebiete mit je 3 Stellen und 3 Lebensläufen erweitern. Neue Einträge der Plattform beim nächsten Lauf einordnen. Kennzahlen je Fachgebiet ausweisen. | offen |
| D4 | Nur deutschsprachige Texte. Die Fairness-Fälle decken 3 Berufe ab. | Mit M3 klären: fremdsprachige Lebensläufe testen oder ausschließen. Weitere Fairness-Fälle für Berufe mit niedrigerer formaler Qualifikation. | offen |
| D5 | Keine Kennzahlen aus dem echten Betrieb | Entscheidung 04.12.2026: Die Kennzahlen werden nicht mit echten Lebensläufen bestimmt. Ersatz: eine größere synthetische Testmenge (D3) und die Beobachtung des Betriebs über Protokolle, Prüfanträge und Meldungen (`post-market-monitoring.md`). | entschieden |

## 6. Zuständigkeiten und Änderungen

- **Pflege der Testdaten:** Entwicklung. Neue oder geänderte Fälle werden
  mit Begründung committet.
- **Freigabe:** Anbieter, zusammen mit dem Release
  (`risikomanagement.md` Abschnitt 1).
- **Nicht ändern, um ein Ergebnis zu verbessern:** Fälle werden nicht
  entfernt oder umgeschrieben, weil eine Prüfung scheitert. Eine Änderung an
  einem Fall, der gescheitert ist, braucht eine fachliche Begründung im
  Commit.
- **Überprüfung:** jährlich mit dem Risikomanagement und bei jeder
  Erweiterung des Einsatzbereichs, zum Beispiel neue Sprachen oder
  Ausbildungsstellen.
