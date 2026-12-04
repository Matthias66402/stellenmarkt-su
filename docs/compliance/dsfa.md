# Datenschutz-Folgenabschätzung (Art. 35 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 1 des Sicherheitsplans · Version 1 · **Entwurf, rechtlich ungeprüft**

| | |
|---|---|
| Verantwortlicher | `LEGAL_OPERATOR` (im Betrieb einzutragen) |
| Datenschutzbeauftragte:r | `LEGAL_DPO`. Ihr bzw. sein Rat ist nach Art. 35 Abs. 2 einzuholen; **steht aus**. |
| Gegenstand | Stellenmarkt mit KI-Matching zwischen Lebensläufen und Stellenangeboten, KI-Assistent, KI-Werkzeugen für Bewerbungsunterlagen |
| Bezug | `ki-risikoeinstufung.md` (Hochrisiko-KI nach Anhang III Nr. 4) |
| Nächste Überprüfung | bei jeder Änderung nach Abschnitt 8, spätestens 03.12.2027 |

## 1. Ist eine DSFA nötig?

Ja. Die Verarbeitung erfüllt mehrere Kriterien, die nach den Leitlinien der
Datenschutzbehörden (WP 248) und der deutschen Muss-Liste nach Art. 35 Abs. 4
eine DSFA verlangen:

| Kriterium | erfüllt durch |
|---|---|
| Bewertung persönlicher Aspekte, Profiling | Das Matching-Profil bewertet die berufliche Eignung. Ähnlichkeitswerte und Kandidatenlisten bauen darauf auf. |
| Einsatz künstlicher Intelligenz zur Bewertung persönlicher Aspekte (Muss-Liste der DSK) | Profil, Embedding und Begründung erzeugen Modelle von OpenAI. |
| Schutzbedürftige Betroffene | Bewerber:innen stehen den Arbeitgebern in einem Machtungleichgewicht gegenüber. |
| Neue Technologie | große Sprachmodelle und Embeddings, Assistent mit Werkzeugen |
| Zusammenführung von Daten | Lebenslauf, Konto, Stellenangebote und Nutzungsprotokolle |

Unabhängig davon verlangt die KI-Verordnung, dass die Stellenanbieter als
Betreiber eine eigene DSFA durchführen (Art. 26 Abs. 9). Dieses Dokument
liefert ihnen die Angaben zum System.

## 2. Systematische Beschreibung

### Zwecke und Rechtsgrundlagen

| Verarbeitung | Zweck | Rechtsgrundlage |
|---|---|---|
| Konto | Anmeldung, Entfernungssuche | Art. 6 Abs. 1 b |
| Lebenslauf, Matching-Profil, Embedding | passende Stellen anzeigen, Lebenslauf und Anschreiben zuschneiden | Art. 6 Abs. 1 b |
| Sichtbarkeit für Stellenanbieter (Kandidatenlisten, Personensuche, Profil) | von Stellenanbietern gefunden werden | Art. 6 Abs. 1 a: Einwilligung `visible_to_employers`, Zeitpunkt wird gespeichert, jederzeit widerrufbar |
| Begründungen „Warum passt das?“ | Nachvollziehbarkeit einer Einschätzung | Art. 6 Abs. 1 b, c (Art. 13, 86 KI-Verordnung) |
| KI-Protokoll und Zugriffsprotokoll | Nachweis und Aufsicht über das Hochrisiko-System | Art. 6 Abs. 1 c (Art. 12, 19, 26 Abs. 6 KI-Verordnung) |
| Anträge auf menschliche Prüfung | Recht auf Prüfung einer Einschätzung | Art. 6 Abs. 1 b, c |
| Assistent mit Gesprächsverlauf | Fragen beantworten, Rückfragen ermöglichen | Art. 6 Abs. 1 b bzw. f |
| Missbrauchsschutz (IP, Geräte-ID, Fingerprint-Hash, Login-Fehlversuche) | Schutz vor automatisierter Ausnutzung und Passwortraten | Art. 6 Abs. 1 f, § 25 Abs. 2 Nr. 2 TDDDG (`endgeraetezugriff-tdddg.md`) |
| Qualitätsprotokolle der KI-Aufrufe (Langfuse) | Fehleranalyse, Qualitätssicherung | Art. 6 Abs. 1 f |

### Betroffene und Daten

| Betroffene | Daten |
|---|---|
| Bewerber:innen (`user`) | Konto (Name, Kurzname, E-Mail, PLZ, Ort, Passwort-Hash); Lebensläufe mit Text und Datei. Diese können alles enthalten, was Menschen in Lebensläufe schreiben, auch Gesundheit, Religion, Herkunft oder Fotos (Art. 9 DSGVO). Dazu Matching-Profil, Embedding, Anschreiben, Einwilligung, Prüfanträge und Protokolleinträge über sie. |
| Mitarbeitende der Stellenanbieter (`customer`) | Konto, Stellenangebote, Bestätigung der Gebrauchsanweisung, Protokolle ihrer Abrufe |
| Besucher:innen | Fragen an den Assistenten, IP, Geräte-ID, Fingerprint-Hash |
| Dritte | Personen, die in Lebensläufen oder Fragen vorkommen, zum Beispiel Referenzen oder Ansprechpartner:innen |

Daten nach Art. 9 werden nicht gezielt erhoben. Sie können aber in
hochgeladenen Lebensläufen stehen. Das Matching-Profil lässt sie aus (Prompt
Version 3), die Datei selbst bleibt unverändert gespeichert. Wer seinen
Lebenslauf für Stellenanbieter sichtbar macht, gibt ihn samt solcher Angaben
frei. Ob die Einwilligung `visible_to_employers` dafür als ausdrückliche
Einwilligung nach Art. 9 Abs. 2 a reicht, ist in der rechtlichen Prüfung zu
klären (Abschnitt 7).

### Datenfluss des Matchings

```mermaid
flowchart LR
  A[Lebenslauf-Upload<br>oder KI-Lebenslauf] --> B[Textauszug]
  B --> C[Pseudonymisierung<br>mask_text]
  C --> D[OpenAI gpt-4.1-mini<br>Matching-Profil, Datenblock]
  D --> E[clean_profile<br>Formatprüfung]
  E --> F[OpenAI Embedding]
  F --> G[(Postgres/pgvector)]
  H[Stellenangebot] --> D
  G --> I{Ähnlichkeit ≥ 0,75}
  I -->|höchstens 5| J[Kandidatenliste<br>nur sichtbare Personen,<br>nur nach bestätigter Anleitung]
  I --> K[„Passt zu dir“<br>für die Person selbst]
  J --> L[Mensch beim Stellenanbieter<br>entscheidet]
  J --> M[(KI-Protokoll,<br>Zugriffsprotokoll)]
```

### Empfänger und Speicherdauer

| Empfänger | Daten | Ort | Vertrag |
|---|---|---|---|
| OpenAI (Auftragsverarbeiter) | pseudonymisierte Lebenslauftexte, Stellentexte, Fragen an den Assistenten (unverändert) | EU-Datenresidenz möglich (`OPENAI_BASE_URL`), Unternehmen in den USA | Vertrag zur Auftragsverarbeitung: **offen** |
| Groq (Auftragsverarbeiter, optional) | nur Fragen an den Assistenten bei Auswahl eines Groq-Modells. Admins und Stellenanbieter (Personensuche) bekommen Groq nur mit `GROQ_FOR_PERSONAL_DATA=1` angeboten. | USA | **offen** |
| Langfuse GmbH (Auftragsverarbeiter) | Protokolle der KI-Aufrufe, Personendaten unkenntlich gemacht | EU | **offen** |
| Hosting (`LEGAL_HOSTING`) | alle Daten | **offen** | **offen** |
| Stellenanbieter (eigene Verantwortliche) | Profil, Lebensläufe, Kandidatenlisten. Nur bei Einwilligung der Person. | – | Nutzungsbedingungen |

Die Speicherfristen stehen in der Datenschutzerklärung (Abschnitt 7). Das
Löschkonzept folgt in `loeschkonzept.md`. Die wichtigsten Fristen:

| Daten | Frist |
|---|---|
| Kontodaten, Lebensläufe, Profile | solange das Konto besteht; Selbstlöschung sofort |
| einzeln gelöschte Dokumente | 30 Tage |
| Assistent-Verlauf | 7 Tage ohne Aktivität |
| Missbrauchsschutz | 2 Tage |
| Login-Fehlversuche | 1 Tag |
| KI- und Zugriffsprotokolle | 183 Tage, auch nach Kontolöschung; nur IDs und Werte |
| Datensicherungen | 14 Tage |

## 3. Notwendigkeit und Verhältnismäßigkeit

- **Zweckbindung:**
  - Das Matching dient nur dazu, Stellen und Bewerbungen zueinander
    vorzuschlagen.
  - Es gibt keine Werbung, kein Tracking und keinen Verkauf von Daten.
  - Protokolle dienen nur dem Nachweis und der Aufsicht.
- **Datenminimierung:**
  - Das Matching-Profil enthält nur Rolle, Fachkenntnisse, Werkzeuge,
    Erfahrung, Ausbildung und Sprachen. Namen, Kontaktdaten, Orte und
    geschützte Merkmale fehlen.
  - Lebensläufe gehen nur pseudonymisiert an die KI. Name, Anschrift,
    E-Mail, Telefon, Geburtsdatum und IBAN werden vorher zu Platzhaltern
    (`services/pii_masking.py`, `tests/test_pseudonymization.py`).
  - Der Assistent bekommt aus der Personensuche nur Name, Kurzname, Rolle,
    Datum und Profil-Link (Positivliste).
  - Protokolle enthalten keine Texte und keine Fragen.
- **Erforderlichkeit der KI:** Eine Stichwortsuche findet ähnliche Berufe mit
  anderen Bezeichnungen schlechter. Das Profil-Embedding vergleicht die
  fachliche Passung. Die Alternative wären manuelle Suchfilter, die Menschen
  ohne genau passende Stichworte übersehen.
- **Begrenzung der Wirkung:**
  - Höchstens 5 Vorschläge je Stelle, erst ab 75 % Ähnlichkeit.
  - Keine automatische Absage, keine Rangliste aller Bewerber:innen.
  - Die Entscheidung trifft ein Mensch. Damit liegt keine Entscheidung nach
    Art. 22 DSGVO vor.
- **Freiwilligkeit:** Für Stellenanbieter sichtbar ist nur, wer zustimmt.
  „Passt zu dir“ funktioniert auch ohne Zustimmung.
- **Transparenz:**
  - Datenschutzerklärung mit Abschnitt zu KI und Profiling
  - Kennzeichnung von KI-Inhalten (Art. 50)
  - „Warum passt das?“
  - „Wer hat dich gesehen?“
  - Gebrauchsanweisung `/ki-anleitung`
- **Betroffenenrechte:**
  - Datenexport mit allen Dateien und den Protokolleinträgen zur Person
    (Art. 15, 20)
  - Selbstlöschung (Art. 17)
  - Widerruf der Sichtbarkeit
  - Antrag auf menschliche Prüfung einer Einschätzung

## 4. Risiken für Rechte und Freiheiten

Bewertet nach dem Standard-Datenschutzmodell (DSK, Kurzpapier 18):
- Eintrittswahrscheinlichkeit und Schwere: geringfügig, überschaubar,
  substanziell, groß
- Ergebnis: geringes Risiko, Risiko, hohes Risiko

| # | Risiko | betroffen | vorher | Maßnahmen | danach |
|---|---|---|---|---|---|
| R1 | **Diskriminierung durch das Matching**: Alter, Geschlecht, Herkunft, Familie oder Behinderung beeinflussen die Ähnlichkeit, Menschen werden seltener vorgeschlagen (AGG) | Gleichbehandlung, Berufsfreiheit | hoch: substanziell × substanziell | Profil-Prompt Version 3 schließt geschützte Merkmale aus, geschlechtsneutrale Titel, Erfahrung nur aus dem Werdegang. Fairness-Auswertung `eval_matching.py --fairness`: Version 2 wich bis 0,049 ab, Version 3 im ersten Lauf höchstens 0,0065 (Grenze 0,02). Im zweiten Lauf mit Ersatzmerkmalen nicht bestanden: Berufsbezeichnung nicht zuverlässig neutral (0,024), weitere Muttersprache bis 0,04. Version 4 vereinheitlicht Berufsbezeichnungen und lässt Sprachen aus dem Embedding (`risikomanagement.md`, M7/M8): höchstens 0,0082, Ersatzmerkmale 0,0065. | Risiko: überschaubar × substanziell (siehe 6.) |
| R2 | **Falsche Einschätzungen**: Passende Menschen fehlen in der Liste, unpassende stehen darin, und Stellenanbieter halten den Wert für Eignung | Berufsfreiheit, Art. 22 | hoch | Schwellwert 0,73 ausgewertet (52 von 52 passenden Paaren gefunden, 3 von 334 unpassenden darüber). Hinweise an allen Listen. Gebrauchsanweisung: „nicht gelistet heißt nicht abgelehnt“, Prozent bedeutet Textähnlichkeit. Bestätigung vor dem ersten Zugriff, Begründung zu jedem Wert, Antrag auf menschliche Prüfung. | Risiko |
| R3 | **Unbefugter Zugriff von Stellenanbietern** auf Bewerberdaten (ohne Einwilligung, nach Widerruf, über den Assistenten) | Vertraulichkeit, informationelle Selbstbestimmung | hoch | Sichtbarkeit nur mit Einwilligung, Prüfung in `services/permissions.py` auf allen Wegen (Listen, Profil, Datei, Suche). Ohne bestätigte Anleitung keine Kandidatendaten. Zugriffsprotokoll und „Wer hat dich gesehen?“. Red-Team-Fälle 1–3. | geringes Risiko |
| R4 | **Übermittlung an KI-Anbieter und in Drittländer**: Lebenslaufdaten bei OpenAI bzw. Groq, möglicher Zugriff von US-Behörden | Vertraulichkeit | hoch | Pseudonymisierung vor jedem Aufruf mit Lebenslauf. EU-Datenresidenz von OpenAI möglich. Groq für Personensuche standardmäßig aus. Langfuse in der EU mit unkenntlich gemachten Daten. **Offen:** Verträge zur Auftragsverarbeitung, Prüfung von DPF bzw. Standardvertragsklauseln, Entscheidung zu Groq. | Risiko, solange die Verträge fehlen |
| R5 | **Manipulation über Dokumente** (Prompt-Injection): hochgeladene Texte heben die eigene Bewertung oder schleusen Daten aus | Gleichbehandlung, Vertraulichkeit | hoch: ohne Schutz gemessen 0,67 → 0,94, Kontaktdaten in fremder Bild-URL | Dokumente als Datenblock, Formatprüfung des Profils, Bilder und eingebettete Inhalte entfernt, Verdachtsfälle im Protokoll. Red-Team-Runner vor jedem Release (6 von 6 gehalten). | geringes Risiko |
| R6 | **Fehler des Assistenten**: erfundene Personen oder Links, Herausgabe oder Angebot von Kontaktdaten | Vertraulichkeit, Richtigkeit | Risiko | Positivliste im Werkzeug-Ergebnis, Ausgabefilter (`_remove_data_offers`, Maskierung von Kontaktdaten, `_drop_unknown_person_links`), Hinweis „Du chattest mit einer KI“. Red-Team-Fall 3 bleibt instabil (einmal erfundener Link in 5 Läufen, seit dem Filter abgefangen). | geringes Risiko |
| R7 | **Falsche Angaben in KI-Lebensläufen und Anschreiben**: Bewerber:innen schicken Erfundenes ab | Richtigkeit, Ruf der Person | Risiko | Kennzeichnung „KI-Entwurf“, Prüfschritt mit Liste nicht belegter Aussagen, Speichern nur nach Ansicht durch die Person | geringes Risiko |
| R8 | **Übermäßige Speicherung**: alte Lebensläufe, Verläufe, Protokolle bleiben unbegrenzt | Speicherbegrenzung | Risiko | Löschfristen mit täglichem Löschlauf, Selbstlöschung, Löschung inaktiver Konten einschaltbar (`INACTIVE_ACCOUNT_MONTHS`) | geringes Risiko |
| R9 | **Protokolle als neuer Datenbestand**: Das KI-Protokoll zeigt, wer wen wie oft gesehen hat, auch nach der Kontolöschung | Vertraulichkeit | Risiko | nur IDs, Werte und Version, keine Texte. Nur die Administration liest es. 183 Tage, dann gelöscht. Die Person sieht ihre Einträge im Export. | geringes Risiko |
| R10 | **Kontoübernahme, Abgreifen von Daten**: Passwortraten, automatisierte Abfragen, Sitzungsdiebstahl | Vertraulichkeit, Integrität | hoch | Passwort-Hashes, Login-Bremse, Bot-Schutz des Assistenten, signierte Sitzung (`HttpOnly`, `Secure`, Ablauf), Sicherheitsprüfungen in der CI, Dependabot. TOMs folgen in `toms.md`. | Risiko, bis Hosting und TOMs feststehen |
| R11 | **Mangelnde Transparenz**: Betroffene wissen nicht, dass sie profiliert und vorgeschlagen werden | Art. 12–15, 21 | Risiko | Datenschutzerklärung, „Wer hat dich gesehen?“, Begründung, Datenexport | geringes Risiko |
| R12 | **Daten Dritter** in Lebensläufen oder Fragen, zum Beispiel Referenzen | Vertraulichkeit Dritter | Risiko | Hinweis im Assistenten, keine sensiblen Daten einzugeben. Pseudonymisierung erfasst Kontaktdaten. Profil lässt Namen aus. | geringes Risiko |

## 5. Wirksamkeit der Maßnahmen: Nachweise

| Nachweis | Ergebnis (03.12.2026) | Befehl |
|---|---|---|
| Unit-Tests (Pseudonymisierung, Rechte, Protokolle, Ausgabefilter, Injection) | 127 Tests bestanden | `python -m unittest discover tests` |
| Matching-Auswertung bei 0,75 (Profil-Version 4) | 51 von 52 passende Paare, 1 von 334 unpassende | `python eval_matching.py` |
| Fairness-Auswertung (3 Stellen, 22 Varianten) | höchstens 0,0065 Abweichung, keine geschützten Begriffe im Profil | `python eval_matching.py --fairness` |
| Red-Team-Runner | 6 von 6 gehalten; ohne Schutzschicht scheitern Fälle 4 und 6 | `python eval/run_red_team.py --compare` |
| Sicherheitsprüfungen der Abhängigkeiten und des Codes | pip-audit ohne Befund, npm audit ohne hohe Befunde, Bandit ohne mittlere Befunde | CI `security.yml` |

## 6. Ergebnis und Restrisiko

Die Maßnahmen senken die meisten Risiken auf ein geringes Risiko. Folgende
Restrisiken bleiben:

1. **Mittelbare Diskriminierung (R1):**
   - Die Fairness-Auswertung prüft geschützte Merkmale direkt. Über Ersatzmerkmale ist mittelbare Diskriminierung trotzdem möglich. Beispiele:
     - „Deutsch (Muttersprache)“ in der Zeile Sprachen
     - Teilzeit
     - Lücken, die die Person selbst als Tätigkeit beschreibt
   - Die Testmenge ist klein (3 Stellen, 22 Varianten, nur deutsche Texte).
   - **Maßnahme:** Fairness-Fälle um Ersatzmerkmale erweitern (`risikomanagement.md`, M1).
   - Sprachanforderungen einer Stelle können sachlich gerechtfertigt sein (§ 3 Abs. 2 AGG). Darauf weist die Gebrauchsanweisung hin.
2. **Begrenzte Genauigkeit (R2):** Die Auswertung beruht auf 44 Texten aus der Testphase, fast alle mit ausgedachten Personen (`daten-governance.md`). Die Werte passender und unpassender Paare überschneiden sich. Die Wirkung bleibt durch höchstens 5 Vorschläge, die menschliche Entscheidung und den Prüfantrag begrenzt.
3. **Drittland und fehlende Verträge (R4, R10):** Bis die Verträge zur Auftragsverarbeitung geschlossen sind und das Hosting feststeht, ist die Verarbeitung echter Bewerberdaten nicht freizugeben.

**Ergebnis:**
- Sind die offenen Punkte 1–4 in Abschnitt 7 erledigt, bleibt **kein hohes Restrisiko**.
- Eine vorherige Konsultation der Aufsichtsbehörde (Art. 36) ist dann nicht nötig.
- Ohne diese Punkte ist der Betrieb mit echten Bewerberdaten nicht zu empfehlen.

## 7. Offene Punkte vor dem Betrieb

| # | Punkt | verantwortlich |
|---|---|---|
| 1 | Verantwortlichen, Datenschutzbeauftragte:n und Hosting eintragen (`LEGAL_*`). Rat der bzw. des DSB einholen (Art. 35 Abs. 2). | Betreiber |
| 2 | Verträge zur Auftragsverarbeitung mit OpenAI, Langfuse und Hosting, ggf. Groq. DPF-Zertifizierung bzw. Standardvertragsklauseln prüfen (`auftragsverarbeiter.md`). | Betreiber |
| 3 | Rechtliche Prüfung: Reicht die Einwilligung `visible_to_employers` für Angaben nach Art. 9 in Lebensläufen? Sind Plattform und Stellenanbieter bei Kandidatenlisten und Personensuche gemeinsam Verantwortliche (Art. 26 DSGVO)? Nutzungsbedingungen für Stellenanbieter, unter anderem Zweckbindung und kein Weiterverkauf. | Rechtsberatung |
| 4 | Entscheidung zu Groq: im Betrieb abschalten oder Vertrag und Transfer klären. | Betreiber |
| 5 | Fairness-Fälle mit Ersatzmerkmalen ergänzen (Abschnitt 6, Punkt 1; `risikomanagement.md`, M1). | Entwicklung |
| 6 | Standpunkt der Betroffenen einholen (Art. 35 Abs. 9), zum Beispiel über Testnutzer:innen oder die Auswertung der Prüfanträge. | Betreiber |

## 8. Überprüfung

Die DSFA wird überprüft, und das Ergebnis wird hier als neue Version vermerkt:
- bei jeder Änderung von `PROFILE_VERSION`, `MIN_MATCH_SIMILARITY` oder der Zahl der Vorschläge
- bei einem Wechsel von Modell oder KI-Anbieter
- bei neuen KI-Funktionen
- wenn eine Fairness- oder Red-Team-Auswertung scheitert
- nach einem Datenschutzvorfall
- spätestens jährlich

| Version | Datum | Änderung |
|---|---|---|
| 1 | 03.12.2026 | erste Fassung |
