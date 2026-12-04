# KI-Risikoeinstufung (KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 1 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Dieses Dokument stuft die KI-Funktionen der Anwendung nach der Verordnung (EU)
2024/1689 (KI-Verordnung) ein. Es legt die Rollen fest (Anbieter, Betreiber)
und listet je Pflicht, was umgesetzt ist und was fehlt. Die übrigen Dokumente
in `docs/compliance/` bauen auf diesem Ergebnis auf.

**Ergebnis:**
- Das **Matching** ist ein **Hochrisiko-KI-System** nach Art. 6 Abs. 2 in
  Verbindung mit Anhang III Nr. 4 Buchst. a. Dazu gehören Matching-Profil,
  Embedding, Kandidatenlisten, Trefferzahlen, Einzelwerte, Begründungen, die
  Personensuche im Assistenten und „Passt zu dir“.
- Die Ausnahme nach Art. 6 Abs. 3 greift nicht, weil das System natürliche
  Personen profiliert.
- Der Betreiber der Plattform ist **Anbieter** des Systems. Die
  Stellenanbieter (Rolle `customer`) sind **Betreiber** im Sinne der
  KI-Verordnung.
- Alle übrigen KI-Funktionen haben ein begrenztes Risiko. Für sie gelten nur
  die Transparenzpflichten nach Art. 50.

## Fristen

| Pflichten | gelten ab | Stand hier |
|---|---|---|
| Verbotene Praktiken (Art. 5), KI-Kompetenz (Art. 4) | 02.02.2025 | Art. 5: keine verbotene Praktik (siehe unten). Art. 4: Schulungsunterlage und Nachweis in `ki-kompetenz.md` (Entwurf 04.12.2026). |
| Transparenz (Art. 50) | 02.08.2026 | umgesetzt (Phase 2, Schritt 1) |
| Hochrisiko-Pflichten für Anhang-III-Systeme (Art. 8–27, 43, 47–49) | **02.12.2027** (vorher 02.08.2026) | teilweise umgesetzt, siehe Tabelle unten |
| Beobachtung nach dem Inverkehrbringen, Meldung schwerwiegender Vorfälle (Art. 72, 73) | mit den Hochrisiko-Pflichten | offen |

Der neue Stichtag 02.12.2027 stammt aus dem „Digital Omnibus“ zur
KI-Verordnung (laut Sekundärquellen Verordnung (EU) 2026/1744, in Kraft seit
27.07.2026). **Vor der Konformitätsbewertung im Amtsblatt prüfen.** Das gilt
auch für weitere Änderungen des Omnibus, etwa an Art. 4 oder an den
Registrierungspflichten.

## Bestandsaufnahme der KI-Funktionen

Alle Funktionen nutzen Modelle von OpenAI: `gpt-4.1-mini` für Text und
`text-embedding-3-small` für Embeddings. Im Assistenten kann man optional ein
Groq-Modell wählen. Eigene Modelle werden nicht trainiert.

| # | Funktion | genutzt von | Code | Einstufung |
|---|---|---|---|---|
| 1 | Matching-Profil und Embedding aus Lebenslauf bzw. Stelle | automatisch beim Speichern | `services/match_profile_service.py`, `embeddings.py` | **Hochrisiko** (Kernbestandteil von 2–5) |
| 2 | Kandidatenliste je Stelle (höchstens 5, ab 75 %), Trefferzahl, Einzelwert | `customer`, `admin` | `api/jobs.py`, `api/users.py`, `models/resume.py` | **Hochrisiko**: Anhang III Nr. 4 a, Bewerbungen analysieren und filtern, Bewerber bewerten |
| 3 | Personensuche im Assistenten (`search_resumes`) | `customer`, `admin` | `services/assistant_service.py` | **Hochrisiko**: wie 2 |
| 4 | Begründung „Warum passt das?“ | alle Seiten des Matchings | `services/match_explanation_service.py` | **Hochrisiko** (Bestandteil, dient Art. 13/14/86) |
| 5 | „Passt zu dir“: passende Stellen für Bewerber:innen | `user` | `api/resumes.py`, `models/job.py` | **Hochrisiko** (vorsorglich): Anhang III Nr. 4 a nennt das gezielte Schalten von Stellenanzeigen. Gleiches System wie 2. |
| 6 | Assistent: Stellensuche, Fragen zur Website | alle | `services/assistant_service.py` | begrenztes Risiko: Art. 50 Abs. 1 (Hinweis „Du chattest mit einer KI“) |
| 7 | Lebenslauf erstellen, auf eine Stelle zuschneiden, Anschreiben | `user` | `services/resume_service.py`, `resume_tailoring_service.py`, `cover_letter_service.py` | begrenztes Risiko: Werkzeug der Bewerber:innen, kein Zweck nach Anhang III. Art. 50 Abs. 2 (Kennzeichnung „KI-generiert“) |
| 8 | Stellenanzeige aus hochgeladenem Dokument zusammenfassen | `customer`, `admin` | `services/joboffer_service.py` | begrenztes Risiko: Art. 50 Abs. 2 |
| 9 | Bot-Schutz, Login-Schutz, Injection-Erkennung | – | `services/assistant_guard.py`, `bot_signals.py`, `login_guard.py`, `injection_guard.py` | kein KI-System (feste Regeln und Grenzwerte) |

**Warum nicht Art. 6 Abs. 3?** Ein System nach Anhang III ist dort
ausnahmsweise nicht hochriskant, wenn es nur eine eng begrenzte Hilfsaufgabe
erfüllt. Das gilt nach Art. 6 Abs. 3 Unterabs. 3 aber **nie**, wenn es
Profiling natürlicher Personen durchführt. Das Matching-Profil bewertet
berufliche Merkmale eines Menschen, um seine Eignung für eine Stelle
einzuschätzen. Das ist Profiling nach Art. 4 Nr. 4 DSGVO, und so steht es auch
in der Datenschutzerklärung (Abschnitt 3).

**Warum Nr. 5 vorsorglich?** „Passt zu dir“ zeigt Bewerber:innen Stellen, die
nach ihrem Profil ausgewählt sind. Man kann das als Hilfe für die Suchenden
sehen und nicht als Auswahl durch Arbeitgeber. Es nutzt aber dasselbe Profil,
dieselbe Ähnlichkeit und denselben Schwellwert. Getrennt dokumentieren lässt
es sich nicht sinnvoll. Die Einstufung als Hochrisiko kostet keine
zusätzlichen Maßnahmen.

## Verbotene Praktiken (Art. 5)

Die Anwendung nutzt keine der verbotenen Praktiken:
- keine Emotionserkennung am Arbeitsplatz (Buchst. f)
- keine biometrische Kategorisierung (Buchst. g)
- kein Social Scoring (Buchst. c)
- keine unterschwellige oder manipulative Beeinflussung (Buchst. a, b)

Hochgeladene Lebensläufe werden nur als Text ausgewertet. Fotos darin
analysiert das System nicht, und das Profil schließt Fotos ausdrücklich aus
(`PROFILE_VERSION` 3).

## Rollen

| Rolle | Wer | Begründung |
|---|---|---|
| **Anbieter** (Art. 3 Nr. 3) | Betreiber der Plattform (`LEGAL_OPERATOR`, im Betrieb einzutragen) | entwickelt das Matching und stellt es unter eigenem Namen Stellenanbietern bereit |
| **Betreiber** (Art. 3 Nr. 4) | Stellenanbieter (Rolle `customer`) | nutzen Kandidatenlisten, Werte und Personensuche in eigener Verantwortung für ihre Personalauswahl |
| Betreiber, für eigene Zwecke | Administration der Plattform | sieht Kandidatenlisten zur Prüfung, zum Beispiel bei Anträgen auf menschliche Prüfung |
| Anbieter von KI-Modellen mit allgemeinem Verwendungszweck (Art. 53) | OpenAI, Groq | Ihre Pflichten nach Art. 53 tragen sie selbst. Die Plattform ist nachgelagerter Anbieter und stützt sich auf deren Modelldokumentation. |
| Betroffene | Bewerber:innen (Rolle `user`) | erscheinen nur mit Einwilligung (`visible_to_employers`) in Listen und Suche |

Hinweise zu den Stellenanbietern:
- **Öffentliche Stellen** müssen vor dem ersten Einsatz eine
  Grundrechte-Folgenabschätzung durchführen (Art. 27). Das gilt auch für
  private Stellen, die öffentliche Dienste erbringen. Behörden registrieren
  ihre Nutzung zudem selbst (Art. 26 Abs. 8). Darauf sollte die
  Gebrauchsanweisung hinweisen, sobald es solche Kunden gibt.
- Wer das System unter eigenem Namen anbietet oder seinen Zweck wesentlich
  ändert, wird selbst Anbieter (Art. 25). Ein Beispiel wäre ein Weiterverkauf
  der Kandidatenliste als eigener Dienst. Die Nutzungsbedingungen sollten das
  ausschließen.

## Pflichten des Anbieters (Hochrisiko) und Stand

| Pflicht | Stand | Umsetzung bzw. Nachweis | offen |
|---|---|---|---|
| Art. 9 Risikomanagement | Entwurf | `risikomanagement.md` (Prozess, Register, Maßnahmen M1–M6, Prüfprotokoll), `dsfa.md` | Maßnahmen M1–M6 |
| Art. 10 Daten und Daten-Governance | teilweise | Es wird nicht trainiert, daher gelten nach Abs. 6 nur die Anforderungen an Testdaten. Vorhanden: `eval/matching_labels.json` (22 Stellen, 22 Lebensläufe), `eval/fairness_cases.json` (22 synthetische Varianten, 12 mit Ersatzmerkmalen), `daten-governance.md`. | Zweite Einordnung (D2), mehr Fachgebiete (D3), andere Sprachen (D4) |
| Art. 11, Anhang IV Technische Dokumentation | Entwurf | `technische-dokumentation.md` | Modelle mit Datumsstand, Sperrdatei der Abhängigkeiten |
| Art. 12, 19 Protokollierung | umgesetzt | `ai_decision_log`, `access_log`, 183 Tage, nur für die Administration (Phase 2, Schritt 3) | – |
| Art. 13 Transparenz, Gebrauchsanweisung | umgesetzt | Seite `/ki-anleitung`, Bestätigung je `INSTRUCTIONS_VERSION`, Version 3 mit Selbsttest (Phase 2, Schritt 5; Phase 4, Schritt 6), Abgleich mit Abs. 3 in `gebrauchsanweisung-betreiber.md` | Robustheit, Anforderungen an Stellenanzeigen, Lebensdauer ergänzen |
| Art. 14 Menschliche Aufsicht | umgesetzt | Hinweise an allen Listen, keine automatische Absage, Begründung, Antrag auf menschliche Prüfung (Phase 2, Schritt 2), Anhalten mit `MATCHING_PAUSED`, Personensuche nur mit geprüften Modellen (Phase 4, Schritt 6), `menschliche-aufsicht.md` | Schalter je Stellenanbieter |
| Art. 15 Genauigkeit, Robustheit, Cybersicherheit | teilweise | Matching-Auswertung bei 0,75 (Profil-Version 4): 51 von 52 passenden Paaren gefunden, 1 von 334 unpassenden darüber. Fairness-Auswertung mit Ersatzmerkmalen bestanden, Modellstand überwacht, Sperrdatei (Phase 4, Schritt 5). Schutz gegen Prompt-Injection, Red-Team-Runner, Sicherheitsprüfungen in der CI (Phase 3). | Genauigkeitsangaben in die Gebrauchsanweisung (Abs. 3) |
| Art. 16, 17 Qualitätsmanagement | Entwurf | `qualitaetsmanagement.md`: Rollen, Elemente a–m, Änderungsablauf, Prüfungen, Pflichten nach Art. 16 | CI auch vor dem Merge (Q1), Vertretung (Q4), Barrierefreiheit (Q5) |
| Art. 18 Aufbewahrung der Dokumentation (10 Jahre) | geregelt | Git-Historie, Tag und Nachweise je Release, verschlüsselte Archivkopie (`qualitaetsmanagement.md` Abschnitt 5) | erstes Release mit Tag und Nachweisen (Q2), zweiter Ablageort (Q3) |
| Art. 20 Korrekturmaßnahmen, Art. 73 Vorfälle | Entwurf | `vorfallmeldung.md`: Ablauf, Fristen, Anhalten mit `MATCHING_PAUSED` (Phase 4, Schritt 7) | Behörden, Ansprechperson, Speicherort des Registers |
| Art. 43, Anhang VI Konformitätsbewertung (interne Kontrolle) | vorbereitet | Ablauf, Prüftabelle und Protokoll in `konformitaet.md` | Blocker B1–B8 (`konformitaet.md` Abschnitt 3), dann Bewertung |
| Art. 47, 48 Konformitätserklärung, CE-Kennzeichnung | vorbereitet | Entwurf der Erklärung nach Anhang V, digitale CE-Kennzeichnung auf `/ki-anleitung` vorgesehen (`konformitaet.md`) | erst nach der Bewertung |
| Art. 49 Registrierung in der EU-Datenbank | vorbereitet | Angaben nach Anhang VIII Abschnitt A in `konformitaet.md` Abschnitt 6 | vor dem Inverkehrbringen |
| Art. 72 Beobachtung nach dem Inverkehrbringen | Entwurf | `post-market-monitoring.md`, monatlich `monitoring_report.py` (Phase 4, Schritt 7) | Vorlage der Kommission prüfen, Schwellen nach 3 Monaten Betrieb prüfen |
| Art. 86 Erklärung für Betroffene | umgesetzt | „Wer hat dich gesehen?“ mit Begründung (Phase 2, Schritt 4) | – |

## Was die Plattform für die Betreiber bereitstellt (Art. 26)

| Pflicht der Stellenanbieter | Unterstützung durch die Plattform |
|---|---|
| Nutzung gemäß Gebrauchsanweisung (Abs. 1) | `/ki-anleitung`. Ohne Bestätigung gibt es keine Kandidatendaten. |
| Menschliche Aufsicht durch kompetente Personen (Abs. 2) | Pflicht wird in der Anleitung genannt. Lernziele, Beispiele und Selbsttest in `ki-kompetenz.md` Abschnitt 3. Der Selbsttest steht auf `/ki-anleitung`; bestätigen können Stellenanbieter erst, wenn er bestanden ist und sie erklären, dass die prüfenden Personen die Anleitung kennen (Version 3). |
| Protokolle mindestens 6 Monate aufbewahren (Abs. 6) | Die Plattform führt die Protokolle für alle Betreiber, 183 Tage. |
| Beschäftigtenvertretung informieren (Abs. 7) | Pflicht wird in der Anleitung genannt. |
| Datenschutz-Folgenabschätzung (Abs. 9) | Gebrauchsanweisung und `dsfa.md` liefern die Angaben zum System. |
| Betroffene informieren (Abs. 11) | Datenschutzerklärung Abschnitt 6, „Wer hat dich gesehen?“ |

## Überprüfung

Diese Einstufung wird neu geprüft:
- wenn eine KI-Funktion hinzukommt oder ihren Zweck ändert, etwa eine
  automatische Vorsortierung oder ein Ranking aller Bewerber
- wenn sich das Modell oder der Anbieter ändert
- wenn Leitlinien der Kommission zu Art. 6 erscheinen
- spätestens vor der Konformitätsbewertung
