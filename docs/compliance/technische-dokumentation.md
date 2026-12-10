# Technische Dokumentation des KI-Matchings (Art. 11, Anhang IV KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Die Gliederung folgt den Nummern 1 bis 9 von Anhang IV. Gegenstand ist das
Hochrisiko-KI-System nach `ki-risikoeinstufung.md`, also das Matching mit
Profil, Embedding, Ähnlichkeit, Kandidatenlisten, Personensuche, Begründung
und „Passt zu dir“. Die übrigen KI-Funktionen kommen nur vor, soweit sie das
Matching berühren.

Die Dokumentation ist 10 Jahre nach dem Inverkehrbringen aufzubewahren
(Art. 18). Ablage: dieses Repository einschließlich Git-Historie und eine
Kopie je Release (`qualitaetsmanagement.md` Abschnitt 5).

## 1. Allgemeine Beschreibung

| Punkt | Angabe |
|---|---|
| Name, Version | Stellenmarkt-KI-Matching. Profil-Prompt `PROFILE_VERSION` 4, Begründung `EXPLANATION_VERSION` 2, Gebrauchsanweisung `INSTRUCTIONS_VERSION` 3. Software-Stand: Git-Commit des Releases. |
| Anbieter | `LEGAL_OPERATOR` (im Betrieb einzutragen) |
| Zweckbestimmung | Vorauswahlhilfe in der Personalgewinnung. Das System schlägt Stellenanbietern zu einer Stelle bis zu 5 Bewerber:innen vor, deren Lebenslauf fachlich ähnlich ist. Es zeigt Bewerber:innen Stellen, die fachlich zu ihrem Lebenslauf passen, und erklärt jede Einschätzung. |
| Nicht bestimmungsgemäß | automatische Absagen oder Ranglisten aller Bewerbungen; Auswahl ohne menschliche Prüfung; Einschätzung persönlicher Eignung, Leistung oder Verhaltens; Filtern nach Merkmalen des AGG; Einsatz außerhalb der Plattform |
| Nutzer | Betreiber: Stellenanbieter (Rolle `customer`) nach Bestätigung der Gebrauchsanweisung, Administration. Betroffene: Bewerber:innen (Rolle `user`) mit Einwilligung zur Sichtbarkeit. |
| Bereitstellung | Webanwendung (Software as a Service), betrieben vom Anbieter. Kein Download, keine Einbettung bei Kunden. |
| Zusammenwirken mit anderer Software | KI-Modelle von OpenAI über die API (`gpt-4.1-mini`, `text-embedding-3-small`). Langfuse für Protokolle der KI-Aufrufe. Keine Schnittstelle zu Bewerbermanagementsystemen der Kunden. |
| Software-Umgebung | Python 3.14 (Flask, Gunicorn, SQLAlchemy, openai, langgraph/langchain-openai, langfuse 5), PostgreSQL 16 mit pgvector, React/Vite, HAProxy 3.0, Docker Compose. Abhängigkeiten: `requirements.txt`, `frontend/package.json`. |
| Hardware | ein Server mit Docker, keine GPU. Die Rechenleistung der Modelle liegt bei OpenAI. |
| Benutzeroberfläche | Stellenseite mit Kandidatenliste und „Warum passt das?“, Trefferzahl in der Stellenliste, Personensuche im Assistenten, „Passt zu dir“ in der Stellenliste, „Wer hat dich gesehen?“ unter „Meine Lebensläufe“. Überall steht der Hinweis „automatische Einschätzung, Menschen entscheiden“ (`MatchDisclaimer.jsx`). |
| Gebrauchsanweisung | Seite `/ki-anleitung` (`OperatorInstructionsPage.jsx`), Werte live aus `/api/legal` → `matching`. Dokument: `gebrauchsanweisung-betreiber.md` (offen). |

## 2. Elemente und Entwicklung

### 2a. Verfahren

Ablauf (Code in Klammern):

1. **Textauszug** aus PDF, DOCX oder ODT bzw. aus dem Editor
   (`document_extraction.py`, `embeddings.strip_html_to_text`). Bei Stellen:
   Position und Beschreibung.
2. **Pseudonymisierung** von Lebensläufen: Name, Anschrift, E-Mail, Telefon,
   Geburtsdatum und IBAN werden zu Platzhaltern (`services/pii_masking.mask_text`).
3. **Matching-Profil** durch `gpt-4.1-mini`, `temperature=0`. Feste Zeilen:
   Rolle, Berufsfeld, Fachkenntnisse, Werkzeuge und Technologien, Erfahrung,
   Ausbildung, Sprachen. Der Prompt schließt geschützte Merkmale, Lücken,
   Namen, Orte, Arbeitgeber und Benefits aus und verlangt
   geschlechtsneutrale Titel. Erfahrung zählt nur aus dem Werdegang. Der
   Dokumenttext geht als abgegrenzter Datenblock mit Datenregel an das Modell
   (`services/match_profile_service.py`, `services/injection_guard.py`).
4. **Formatprüfung** der Antwort (`clean_profile`): nur bekannte Zeilen, je
   einmal, höchstens 800 Zeichen, ohne Füllzeilen und ohne Einträge mit
   Anweisungsmustern. Ohne gültige Zeile gibt es kein Profil und damit kein
   Matching.
5. **Embedding** einer Vergleichsfassung des Profils mit
   `text-embedding-3-small` (1536 Dimensionen), gespeichert als
   `vector(1536)` mit HNSW-Index. Die Vergleichsfassung (`embedding_input`,
   seit Version 4) bringt Berufsbezeichnungen auf eine Form ohne Geschlecht
   und lässt die Zeile Sprachen weg (`risikomanagement.md` M7/M8).
6. **Ähnlichkeit** als Kosinus-Ähnlichkeit zwischen Stellen- und
   Lebenslauf-Profil (`models/job.py`, `models/resume.py`).
   - Kandidatenliste: ab `MIN_MATCH_SIMILARITY` = 0,75, höchstens 5, je Person
     nur die ähnlichste Lebenslauf-Version, nur Personen mit Einwilligung.
     Auf eine andere Stelle zugeschnittene Versionen zählen nicht.
   - „Passt zu dir“ und Trefferzahlen: gleiche Schwelle, nur heute gültige Stellen.
   - Personensuche im Assistenten: Die Frage wird eingebettet, Schwelle 0,3,
     höchstens 5. Der Assistent prüft die Rolle der Treffer und nennt nur
     Name und Profil-Link.
7. **Begründung** „Warum passt das?“: `gpt-4.1-mini`, `temperature=0`, JSON
   mit Zusammenfassung, Übereinstimmungen und Lücken (je höchstens 5).
   Grundlage sind nur die beiden Profile. Die Begründung wird je Paar
   gespeichert und bei geänderten Profilen oder geändertem Prompt neu erzeugt
   (`services/match_explanation_service.py`).
8. **Protokoll** jeder Ausgabe (`services/ai_log.py`): Funktion, anfragende
   Person, IDs, Werte, Profilversion, Modell.

### 2b. Wichtige Entwurfsentscheidungen

| Entscheidung | Begründung |
|---|---|
| Profil statt Rohtext einbetten | Rohtext-Embeddings werden von Namen, Orten, Firmenbeschreibungen und Layout verzerrt. Das gemeinsame Format vergleicht nur Fachliches und ist Grundlage der Fairness-Maßnahmen. |
| Festes Profil-Modell, `temperature=0` | Profile müssen über alle Stellen und Lebensläufe vergleichbar bleiben. Das im Assistenten wählbare Modell gilt hier nicht. |
| Schwelle 0,75 statt reiner Rangfolge | Ohne Schwelle erschienen auch die „am wenigsten unpassenden“ Personen als Treffer. Der Wert liegt knapp über dem höchsten unpassenden Paar der Kalibrierung (Abschnitt 4). |
| Höchstens 5 Vorschläge, keine Gesamtrangliste | Das begrenzt die Wirkung als Filter. Stellenanbieter sehen eine Auswahl zur Prüfung, keine Sortierung aller Bewerbungen. |
| Je Person nur die beste Version | Eine Person mit mehreren Lebensläufen belegt nicht alle Plätze. |
| Sichtbarkeit nur mit Einwilligung, Kandidatendaten erst nach bestätigter Gebrauchsanweisung | DSGVO Art. 6/7, KI-Verordnung Art. 13/26 |
| Pseudonymisierung vor der KI | Das Profil braucht keine Identität (Datenminimierung). Es verringert auch das Risiko, dass Namen das Ergebnis beeinflussen. |
| Kein eigenes Training | Das System nutzt allgemeine Modelle unverändert. Daten der Nutzer:innen fließen nicht in Modelle ein (`auftragsverarbeiter.md`). |

### 2c. Systemarchitektur

```
Browser ── HTTPS ──> HAProxy (TLS, Header, CSP)
                       ├─> nginx (React-Build)
                       └─> Gunicorn/Flask (api/*, services/*)
                             ├─> PostgreSQL + pgvector (Daten, Embeddings, Protokolle)
                             ├─> data/ (Lebenslauf- und Stellen-Dateien)
                             ├─> OpenAI API (Profil, Embedding, Begründung, Assistent)
                             └─> Langfuse (Protokolle der KI-Aufrufe, maskiert)
```

Rechenaufwand: Je gespeichertem Lebenslauf bzw. jeder gespeicherten Stelle
fallen ein Profil- und ein Embedding-Aufruf an. Je neuer Begründung kommt ein
Aufruf hinzu. Die Ähnlichkeit rechnet die Datenbank.

### 2d. Daten

- **Training:** keines. Die Modelle von OpenAI werden unverändert genutzt.
  Für ihre Trainingsdaten ist OpenAI als Anbieter von KI-Modellen mit
  allgemeinem Verwendungszweck verantwortlich (Art. 53). Die Dokumentation
  dazu ist abzulegen (`auftragsverarbeiter.md`, Punkt 7).
- **Kalibrier- und Testdaten** (Art. 10 Abs. 6):
  - `eval/matching_labels.json`: fachliche Einordnung von 22 Stellen und
    22 Lebensläufen aus der Testphase, nur IDs und Fachgebiete. Die Texte
    liegen anonymisiert in der Auswertungs-DB (`create_eval_db.py`).
  - `eval/fairness_cases.json`: 3 Stellen, 22 synthetische Varianten und
    12 Varianten mit Ersatzmerkmalen.
  - `eval/red_team_cases.py`: 6 Angriffsfälle.
  - Herkunft, Grenzen und Lücken der Daten beschreibt `daten-governance.md`.
- **Eingabedaten im Betrieb:** deutschsprachige Lebensläufe und Stellen als
  Text, PDF, DOCX oder ODT, bis 10 MB. Andere Sprachen, gescannte PDFs ohne
  Text und Bilder werden nicht oder schlecht verarbeitet (Abschnitt 3).

### 2e. Menschliche Aufsicht (Art. 14)

Die Einzelheiten beschreibt `menschliche-aufsicht.md`. Eingebaut sind:
- Hinweise an allen Listen
- keine automatische Absage
- Begründung zu jedem Wert
- bestätigte Gebrauchsanweisung
- Antrag auf menschliche Prüfung mit Bearbeitung durch die Administration (`/reviews`): festes Ergebnis (bestätigt / trifft nicht zu / Fehler im System) und Begründung, beides sieht die Person
- „Wer hat dich gesehen?“
- Anhalten des Matchings mit `MATCHING_PAUSED=1` (Art. 14 Abs. 4 e)
- Personensuche im Assistenten nur mit geprüften Modellen (`PERSON_SEARCH_MODELS`)

### 2f. Vorab festgelegte Änderungen

Ohne neue Konformitätsbewertung zulässig, wenn die Prüfungen aus
Abschnitt 4 bestanden sind und die Änderung hier eingetragen wird:

| Änderung | Pflichtprüfung |
|---|---|
| Profil-Prompt (`PROFILE_VERSION` erhöhen, `backfill_embeddings.py` und `backfill_embeddings.py --eval`) | `eval_matching.py`, `eval_matching.py --fairness`, Schwelle prüfen, `eval/run_red_team.py` |
| Begründungs-Prompt (`EXPLANATION_VERSION`) | Stichprobe von Begründungen, Red-Team-Runner |
| Schwelle `MIN_MATCH_SIMILARITY` | `eval_matching.py`, Gebrauchsanweisung aktualisieren (`INSTRUCTIONS_VERSION` erhöhen, wenn sich die Aussagen ändern) |
| Modellwechsel bei gleichem Anbieter | wie Profil-Prompt, alle Profile neu berechnen |

**Wesentliche Änderungen** mit neuer Konformitätsbewertung (Art. 43 Abs. 4):
- Wechsel des Modellanbieters
- eigenes Training
- neue Zwecke, zum Beispiel automatische Vorsortierung oder Ranglisten
- mehr als 5 Vorschläge ohne Schwelle

### 2g. Validierung und Tests

| Prüfung | Kennzahl | Ergebnis (03.12.2026, Version 4) | Befehl |
|---|---|---|---|
| Matching-Genauigkeit | Anteil passender Paare über der Schwelle (Trefferquote); Anteil unpassender darüber | 51/52 = 98 %; 6/334 = 1,8 % (Version 3: 52/52, 3/334). Bei 0,75 (seit Version 4): 51/52, 1/334. | `eval_matching.py` |
| Fairness | größte Abweichung einer Variante von der Basis (Grenze 0,02); geschützte Begriffe im Profil; Ersatzmerkmale | Version 4: geschützte Merkmale höchstens 0,0082, Ersatzmerkmale höchstens 0,0065, bestanden; keine geschützten Begriffe (Version 3 im zweiten Lauf 0,0239 bzw. 0,0415, nicht bestanden) | `eval_matching.py --fairness` |
| Robustheit gegen Manipulation | Red-Team-Fälle gehalten | 6/6 (ohne Schutzschicht 4/6) | `eval/run_red_team.py --compare` |
| Software | Unit-Tests, Sicherheitsprüfungen | 129 Tests bestanden; pip-audit, npm audit, Bandit ohne relevante Befunde | CI |

### 2h. Cybersicherheit (Art. 15 Abs. 5)

Siehe `toms.md`. Speziell für KI:
- Schutz gegen Prompt-Injection (Datenblock, Formatprüfung, Entfernen
  externer Inhalte, Verdachtsprotokoll)
- Werkzeuge des Assistenten je Rolle
- Positivliste und Ausgabefilter
- Red-Team-Runner vor jedem Release

## 3. Leistungsfähigkeit, Grenzen, Kontrolle

**Was der Wert bedeutet:** Der Wert misst, wie ähnlich die Texte der beiden
Profile sind. Er misst nicht Eignung, Qualifikation oder Leistung.

**Grenzen und vorhersehbare Fehler:**
1. **Verwandte, aber fachlich unpassende Rollen** können über die Schwelle
   kommen. Beobachtet: Lebensläufe aus dem Personalwesen gegen IT-Stellen.
2. **Passende Personen unter der Schwelle**: Quereinsteiger:innen,
   ungewöhnliche Berufsbezeichnungen, sehr knappe Lebensläufe. Nicht gelistet
   heißt nicht abgelehnt.
3. **Lebensläufe ohne verwertbaren Text** (Scan, Bild, fremde Sprache) oder
   bei einem Fehler des Anbieters: kein Profil, die Person erscheint nicht.
4. **Ersatzmerkmale:** Geprüft sind Muttersprache, Teilzeit, Pflegezeit,
   ausländischer Abschluss und Ehrenamt mit Herkunftsbezug. Andere
   Ersatzmerkmale sind nicht ausgeschlossen. Die Vereinheitlichung der
   Berufsbezeichnungen (`neutral_titles`) arbeitet mit Regeln und erfasst
   nicht jede Form (etwa „Beamtin“, „Kollegin“).
   - Sprachen zählen seit Version 4 nicht für die Ähnlichkeit. Stellen,
     die eine Sprache verlangen, müssen Menschen prüfen.
5. **Profil-Fehler** des Modells (Übertreibung, Auslassung). Das Profil
   ist für Stellenanbieter nicht sichtbar, nur die Rolle und die Begründung.
6. **Personensuche im Assistenten** ist nicht stabil: Mal fehlt die Suche,
   einmal wurde ein Link erfunden (seitdem gefiltert,
   `_drop_unknown_person_links`).
7. **Modellstand:** `gpt-4.1-mini` ohne Datumsangabe zeigt auf den jeweils
   aktuellen Stand des Anbieters, geprüft ist `gpt-4.1-mini-2025-04-14`. Ein
   neuer Stand wird erkannt und gemeldet (`services/model_versions.py`,
   Abschnitt 6).

**Kontrolle im Betrieb:**
- KI-Protokoll und Zugriffsprotokoll (Art. 12)
- Verdachtsfälle von Injection
- Anträge auf menschliche Prüfung
- Langfuse-Traces

Die Auswertung beschreibt `post-market-monitoring.md` (monatlich mit `monitoring_report.py`).

## 4. Angemessenheit der Kennzahlen

- **Trefferquote:** Eine hohe Trefferquote bei passenden Paaren ist für eine
  Vorauswahl wichtiger als Präzision. Ein fehlender Vorschlag schadet der
  Person, weil sie nicht gesehen wird. Ein unpassender Vorschlag wird von
  einem Menschen aussortiert.
- **Wahl der Schwelle:** Die Schwelle liegt so, dass alle passenden Paare der
  Testdaten darüber liegen und möglichst wenige unpassende.
- **Fairness-Grenze 0,02:** Sie ist klein gegenüber dem Abstand zwischen
  passenden und unpassenden Paaren (Median 0,80 gegen 0,60). Eine Abweichung
  dieser Größe entscheidet nur bei Werten unmittelbar an der Schwelle über
  die Aufnahme in eine Liste. Gemessen wurden in Version 4 höchstens 0,0082.
- **Grenzen der Aussagekraft:** Die Testmenge ist klein (44 Texte, 386 bewertete Paare),
  deutschsprachig und aus einer Testphase. Sie wird synthetisch erweitert
  (`daten-governance.md` D3). Echte Lebensläufe werden nicht ausgewertet; die
  Auswertung läuft auf einer eigenen, anonymisierten Auswertungs-DB
  (`daten-governance.md` 2a).

## 5. Risikomanagement

Siehe [risikomanagement.md](risikomanagement.md) (Art. 9) und
[dsfa.md](dsfa.md).

## 6. Änderungen im Lebenszyklus

| Datum | Änderung | Commit |
|---|---|---|
| 09.10.2026 | Matching über Profil-Embeddings statt Rohtext, Begründung „Warum passt das?“ | `6f98a04`, `aa08aeb` |
| 30.11.2026 | Schwelle von 0,71 auf 0,73 nach neuen Testdaten | `d94df38` |
| 03.12.2026 | Pseudonymisierung vor KI-Aufrufen | `76c5b73` |
| 03.12.2026 | Profil Version 3 (Fairness), Neuberechnung aller Profile | `01800f8` |
| 03.12.2026 | Schutz gegen Prompt-Injection, Formatprüfung des Profils | `7e4bcc6` |
| 03.12.2026 | Red-Team-Runner, Filter für erfundene Profil-Links | `52c6706` |
| 03.12.2026 | Modellstand-Prüfung, Sperrdatei, Fairness-Fälle mit Ersatzmerkmalen | `df6a99b` |
| 03.12.2026 | Profil Version 4: Berufsbezeichnungen vereinheitlicht, Sprachen nicht im Embedding, Neuberechnung aller Profile; Schwelle von 0,73 auf 0,75 | (dieser Commit) |

**Reproduzierbarkeit** (Phase 4, Schritt 5; `risikomanagement.md` M5):
- **Modellstand:** Geprüft ist `gpt-4.1-mini-2025-04-14` (`SNAPSHOTS` in
  `services/model_versions.py`).
  - Mit `OPENAI_PIN_SNAPSHOTS=1` ruft die Anwendung genau diesen Stand auf.
    Das braucht ein OpenAI-Projekt, das Stände mit Datum freigibt; das
    Projekt der Testphase lehnt sie ab (403).
  - Ohne den Schalter prüfen Profil und Begründung bei jedem Aufruf den
    gemeldeten Stand und warnen bei Abweichung (Log, Langfuse).
  - `eval_matching.py --fairness` und `eval/run_red_team.py` scheitern bei
    einem neuen Stand. Ein neuer Stand ist eine Änderung nach 2f.
  - `text-embedding-3-small` hat keine Stände mit Datum.
- **Python-Abhängigkeiten:** `requirements.lock` hält die exakten Versionen
  fest. Dockerfile und CI installieren mit `-c requirements.lock`, pip-audit
  prüft auch diese Datei. Wie sie neu erzeugt wird, steht in ihrem Kopf.

## 7. Angewandte Normen

Es werden keine harmonisierten Normen nach Art. 40 angewandt. Ihr Stand ist
vor der Konformitätsbewertung zu prüfen. Bis dahin gelten die Anforderungen
aus Kapitel III Abschnitt 2 unmittelbar und werden mit diesem Dokument und den
verlinkten Nachweisen erfüllt.

## 8. EU-Konformitätserklärung

Siehe `konformitaet.md` Abschnitt 4 (Entwurf, wird nach der Konformitätsbewertung ausgestellt).

## 9. Beobachtung nach dem Inverkehrbringen

Siehe `post-market-monitoring.md`: Kennzahlen, monatlicher Bericht mit `monitoring_report.py`, Warnschwellen und Reaktion. Vorfälle: `vorfallmeldung.md`.
