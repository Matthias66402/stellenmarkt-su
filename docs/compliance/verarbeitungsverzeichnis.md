# Verzeichnis der Verarbeitungstätigkeiten (Art. 30 Abs. 1 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 2 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

| | |
|---|---|
| Verantwortlicher | `LEGAL_OPERATOR`, `LEGAL_STREET`, `LEGAL_ZIP_CITY`, `LEGAL_EMAIL` (im Betrieb einzutragen) |
| Vertretung | `LEGAL_REPRESENTATIVE` |
| Datenschutzbeauftragte:r | `LEGAL_DPO` |
| Technische und organisatorische Maßnahmen | [toms.md](toms.md) |
| Löschfristen | [loeschkonzept.md](loeschkonzept.md) |
| Auftragsverarbeiter, Drittland | [auftragsverarbeiter.md](auftragsverarbeiter.md) |
| Risikobewertung | [dsfa.md](dsfa.md) |

## Abkürzungen

- **Rollen:** `user` = Bewerber:in, `customer` = Mitarbeitende eines
  Stellenanbieters, `admin` = Administration der Plattform.
- **Empfänger:**
  - OpenAI, Groq und Langfuse siehe `auftragsverarbeiter.md`.
  - „Hosting“ ist der Betreiber der Server (`LEGAL_HOSTING`, offen).
- **Drittland:** Bei jedem Empfänger ist „Drittland“ angegeben, Grundlage und
  Prüfstand stehen in `auftragsverarbeiter.md`.

## V1 Nutzerkonten

- **Zweck:** Registrierung, Anmeldung, Rollen und Rechte, Entfernungssuche.
- **Rechtsgrundlage:** Art. 6 Abs. 1 b.
- **Betroffene:** alle registrierten Personen.
- **Daten:**
  - Vorname, Nachname, Kurzname, E-Mail, PLZ, Ort
  - Passwort-Hash (Werkzeug, gesalzen)
  - Rolle, zugeordneter Stellenanbieter
  - Zeitpunkt der letzten Aktivität (`user_activity`)
  - Einwilligung zur Sichtbarkeit (V3), Bestätigung der Gebrauchsanweisung (V4)
- **Empfänger:**
  - Hosting
  - Stellenanbieter nur bei Einwilligung (V3)
- **Drittland:** nein.
- **Frist:**
  - solange das Konto besteht
  - inaktive Konten nach `INACTIVE_ACCOUNT_MONTHS` mit Vorwarnung, wenn eingeschaltet
- **Code:** `models/user.py`, `api/auth.py`, `api/users.py`

## V2 Lebensläufe und Matching (Profiling)

- **Zweck:**
  - Lebensläufe speichern
  - Matching-Profil und Embedding erzeugen
  - passende Stellen anzeigen („Passt zu dir“)
- **Rechtsgrundlage:** Art. 6 Abs. 1 b.
- **Betroffene:**
  - Bewerber:innen
  - Dritte, die in Lebensläufen genannt sind (Referenzen)
- **Daten:**
  - Lebenslauftext und Datei (PDF, DOCX, ODT). Kann Daten nach Art. 9 enthalten, die nicht gezielt erhoben werden.
  - Matching-Profil ohne Namen, Kontaktdaten und geschützte Merkmale
  - Embedding, Profilversion
  - Ähnlichkeitswerte, KI-Begründungen (`match_explanations`)
- **Empfänger:**
  - OpenAI: pseudonymisierter Text für Profil und Begründung, Profiltext für das Embedding
  - Langfuse: unkenntlich gemacht
  - Hosting
- **Drittland:** OpenAI: ja, sofern ohne EU-Datenresidenz.
- **Frist:**
  - solange das Konto besteht
  - einzeln gelöscht: ausgeblendet, nach 30 Tagen endgültig gelöscht
- **Code:** `models/resume.py`, `services/match_profile_service.py`, `services/match_explanation_service.py`, `services/pii_masking.py`

## V3 Sichtbarkeit für Stellenanbieter, Kandidatenvorschläge

- **Zweck:** Bewerber:innen werden Stellenanbietern vorgeschlagen und von ihnen
  gefunden. Das umfasst:
  - Kandidatenliste je Stelle, höchstens 5, ab 75 %
  - Trefferzahlen und Einzelwerte
  - Personensuche im Assistenten
  - Profil und Lebenslauf ansehen
- **Rechtsgrundlage:**
  - Art. 6 Abs. 1 a: Einwilligung `visible_to_employers`, Zeitpunkt in `visible_consent_at`, jederzeit widerrufbar
  - Zu Daten nach Art. 9 in Lebensläufen siehe `dsfa.md`, Abschnitt 7.
- **Betroffene:** Bewerber:innen mit Einwilligung.
- **Daten:**
  - Name, Kurzname, Rolle aus dem Profil
  - Ähnlichkeitswert, Begründung
  - Profil und Lebensläufe samt Dateien
- **Empfänger:**
  - Stellenanbieter, nur nach bestätigter Gebrauchsanweisung. Sie sind eigene Verantwortliche; gemeinsame Verantwortung ist zu prüfen.
  - OpenAI: Begründung, Assistent
- **Drittland:** wie V2.
- **Frist:**
  - Bei Widerruf endet die Sichtbarkeit sofort.
  - Was Stellenanbieter selbst speichern, verantworten sie.
- **Code:** `services/permissions.py`, `models/user.py` (`visible_candidate_ids`), `services/operator_instructions.py`

## V4 Stellenanbieter und Stellenangebote

- **Zweck:**
  - Stellen veröffentlichen
  - Konten der Mitarbeitenden von Stellenanbietern
  - Bestätigung der Gebrauchsanweisung
- **Rechtsgrundlage:** Art. 6 Abs. 1 b, f (Ansprechpersonen der Firmen).
- **Betroffene:**
  - Mitarbeitende der Stellenanbieter
  - in Stellentexten genannte Ansprechpartner:innen
- **Daten:**
  - Firmenname, Anschrift
  - Stellentexte und Dateien
  - `instructions_ack_version`, `instructions_ack_at`
- **Empfänger:**
  - öffentlich (Stellenliste)
  - OpenAI (Profil, Zusammenfassung hochgeladener Anzeigen)
  - Hosting
- **Drittland:** OpenAI: wie V2.
- **Frist:**
  - solange Stelle bzw. Konto bestehen
  - gelöschte Stellen und Stellenanbieter: 30 Tage nach dem Löschen endgültig, Uploads ohne Stelle nach 24 Stunden (`loeschkonzept.md`, Klasse 13)
- **Code:** `models/job.py`, `models/customer.py`, `services/joboffer_service.py`

## V5 KI-Werkzeuge für Bewerbungsunterlagen

- **Zweck:**
  - Lebenslauf erstellen
  - Lebenslauf auf eine Stelle zuschneiden
  - Anschreiben entwerfen
- **Rechtsgrundlage:** Art. 6 Abs. 1 b.
- **Betroffene:** Bewerber:innen.
- **Daten:**
  - Lebenslauftext
  - Name und Wohnort aus dem Konto sowie Kontaktdaten aus dem Lebenslauf: gehen als Platzhalter an die KI und werden erst danach eingesetzt
  - Stellentext
  - Entwürfe, Anschreiben (`cover_letters`)
- **Empfänger:**
  - OpenAI, pseudonymisiert
  - Langfuse
  - Hosting
- **Drittland:** wie V2.
- **Frist:**
  - solange das Konto besteht
  - einzeln gelöschte Anschreiben nach 30 Tagen
- **Code:** `services/resume_service.py`, `services/resume_tailoring_service.py`, `services/cover_letter_service.py`

## V6 KI-Assistent

- **Zweck:** Fragen zur Website und zu Stellen beantworten, Personensuche für
  Stellenanbieter, Gesprächsverlauf für Rückfragen.
- **Rechtsgrundlage:** mit Konto Art. 6 Abs. 1 b, ohne Konto Art. 6 Abs. 1 f.
- **Betroffene:** Besucher:innen, alle Rollen, in Antworten genannte Bewerber:innen (V3).
- **Daten:**
  - Fragen und Antworten (letzte 20 Nachrichten)
  - Geräte-ID bzw. Nutzer-ID als Schlüssel des Verlaufs
- **Empfänger:**
  - OpenAI: Fragen unverändert
  - Groq: nur bei Auswahl eines Groq-Modells; für `admin`/`customer` nur mit `GROQ_FOR_PERSONAL_DATA=1`
  - Langfuse
  - Hosting
- **Drittland:** OpenAI: wie V2. Groq: ja, USA.
- **Frist:**
  - 7 Tage ohne Aktivität
  - „Neues Gespräch“ löscht sofort
- **Code:** `services/assistant_service.py`, `services/assistant_memory.py`

## V7 KI- und Zugriffsprotokolle

- **Zweck:** Nachweis und Aufsicht über das Hochrisiko-KI-System.
  Ausgewertet werden die Protokolle für:
  - „Wer hat dich gesehen?“ (Art. 86 KI-Verordnung)
  - Verdachtsfälle von Prompt-Injection
- **Rechtsgrundlage:** Art. 6 Abs. 1 c in Verbindung mit Art. 12, 19, 26 Abs. 6 KI-Verordnung.
- **Betroffene:** abrufende Personen (`customer`, `admin`, `user`) und betroffene Bewerber:innen.
- **Daten:**
  - Zeit, Funktion
  - anfragende Person mit Rolle und Stellenanbieter
  - Job- und Resume-IDs, Werte, Profilversion, Modell
  - Zugriffe auf Profile und Dateien
  - keine Texte, keine Fragen
- **Empfänger:**
  - nur die Administration
  - die betroffene Person (Export, „Wer hat dich gesehen?“)
  - Hosting
- **Drittland:** nein.
- **Frist:** 183 Tage (`AI_LOG_RETENTION_DAYS`, Minimum), auch nach Kontolöschung.
- **Code:** `services/ai_log.py`, `models/ai_log.py`

## V8 Menschliche Prüfung einer Einschätzung

- **Zweck:** Bewerber:innen können verlangen, dass ein Mensch eine Matching-Einschätzung prüft.
- **Rechtsgrundlage:** Art. 6 Abs. 1 b, c (Art. 14, 86 KI-Verordnung).
- **Betroffene:** Bewerber:innen.
- **Daten:**
  - Nachricht, Stelle, Lebenslauf
  - damaliger Wert
  - Status, Ergebnis (bestätigt / trifft nicht zu / Fehler im System) mit Begründung, bearbeitende Person
- **Empfänger:** Administration, Hosting.
- **Drittland:** nein.
- **Frist:** bis zur Kontolöschung.
- **Code:** `models/review_request.py`, `api/review_requests.py`

## V9 Missbrauchsschutz und Login-Bremse

- **Zweck:** Schutz vor automatisierter Ausnutzung des Assistenten und vor Passwortraten.
- **Rechtsgrundlage:** Art. 6 Abs. 1 f; § 25 Abs. 2 Nr. 2 TDDDG (`endgeraetezugriff-tdddg.md`).
- **Betroffene:** Besucher:innen, Nutzer:innen.
- **Daten:**
  - IP-Adresse, Geräte-ID, Fingerprint-Hash
  - Verbindungsmerkmale, Ergebnis der Prüfung (`assistant_requests`, `assistant_bans`)
  - HMAC der E-Mail und IP bei Fehlversuchen (`login_failures`)
- **Empfänger:** Hosting.
- **Drittland:** nein.
- **Frist:**
  - Anfragen 2 Tage
  - Sperren bis zum Ablauf, 1 Stunde
  - Fehlversuche 1 Tag
- **Code:** `services/assistant_guard.py`, `services/bot_signals.py`, `services/login_guard.py`

## V10 Betroffenenrechte

- **Zweck:** Auskunft und Datenübertragbarkeit (Export), Löschung des Kontos,
  Widerruf der Einwilligung, Anfragen per E-Mail.
- **Rechtsgrundlage:** Art. 6 Abs. 1 c in Verbindung mit Art. 12–21.
- **Betroffene:** alle.
- **Daten:**
  - Export-ZIP: wird nicht gespeichert, nur ausgeliefert
  - E-Mail-Verkehr zu Anfragen: offen, wo er abgelegt wird
- **Empfänger:** die betroffene Person.
- **Drittland:** nein.
- **Frist:**
  - Export: keine Speicherung
  - Anfragen: offen, Vorschlag 3 Jahre (Verjährung)
- **Code:** `services/account_service.py`, `models/account.py`

## V11 Qualitätsprotokolle der KI-Aufrufe

- **Zweck:** Fehleranalyse, Kosten, Qualität der KI-Funktionen.
- **Rechtsgrundlage:** Art. 6 Abs. 1 f.
- **Betroffene:** alle, deren Texte an die KI gehen.
- **Daten:**
  - Ein- und Ausgaben der KI-Aufrufe, Personendaten maskiert (`mask_otel_spans`)
  - Nutzer-ID am Trace
- **Empfänger:** Langfuse (EU).
- **Drittland:** nein (Unterauftragsverarbeiter prüfen).
- **Frist:**
  - Aufbewahrung im Langfuse-Projekt: offen
  - bei Kontolöschung gelöscht
- **Code:** `services/tracing.py`

## V12 Server-Protokolle

- **Zweck:** Betrieb, Fehlersuche, Sicherheit.
- **Rechtsgrundlage:** Art. 6 Abs. 1 f.
- **Betroffene:** alle Besucher:innen.
- **Daten:** Zeit, Pfad, Statuscode. IP, E-Mail und Namen werden vor dem
  Schreiben maskiert (`install_log_masking`).
- **Empfänger:** Hosting.
- **Drittland:** nein.
- **Frist:** Rotation höchstens 5 × 10 MB je Dienst (`loeschkonzept.md`, Klasse 12).
- **Code:** `services/pii_masking.py`, `gunicorn.conf.py`

## V13 Datensicherung

- **Zweck:** Wiederherstellung nach Datenverlust.
- **Rechtsgrundlage:** Art. 6 Abs. 1 f, Art. 32 Abs. 1 c.
- **Betroffene:** alle.
- **Daten:** Datenbank-Dump und `data/` (Dateien), mit age verschlüsselt.
- **Empfänger:** Ablageort der Sicherungen (offen, siehe `toms.md`).
- **Drittland:** nein.
- **Frist:** die letzten 14 täglichen Sicherungen.
- **Code:** `backup_db.ps1`

## V14 Benachrichtigung inaktiver Konten

- **Zweck:** Vorwarnung vor der Löschung inaktiver Konten.
- **Rechtsgrundlage:** Art. 6 Abs. 1 b, Art. 5 Abs. 1 e.
- **Betroffene:** Nutzer:innen.
- **Daten:** E-Mail, Name, Zeitpunkt der Warnung.
- **Empfänger:** E-Mail-Dienst (SMTP, offen).
- **Drittland:** offen.
- **Frist:** Warnung wird mit der nächsten Nutzung bzw. der Löschung entfernt.
- **Code:** `services/retention.py`, `services/mailer.py`
- **Hinweis:** Erst aktiv, wenn `INACTIVE_ACCOUNT_MONTHS` > 0 und SMTP konfiguriert ist.

## V15 Meldungen rechtswidriger Stellenanzeigen

- **Zweck:** Melde- und Abhilfeverfahren nach dem Digital Services Act (Art. 16, 17): Meldungen entgegennehmen, prüfen, entscheiden, Beteiligte informieren.
- **Rechtsgrundlage:** Art. 6 Abs. 1 c in Verbindung mit Art. 16, 17 Verordnung (EU) 2022/2065.
- **Betroffene:** meldende Personen (auch ohne Konto), Stellenanbieter und ihre Konten.
- **Daten:**
  - Name und E-Mail der meldenden Person, ihr Konto, wenn sie angemeldet war
  - Stelle (Nummer, Titel, Stellenanbieter als Kopie), Grund, Begründung
  - Entscheidung, Begründung, bearbeitende Person, ob per E-Mail informiert wurde
- **Empfänger:** Administration, Hosting, E-Mail-Versand (SMTP, wenn eingerichtet). Der Stellenanbieter erhält bei einer Entfernung die Begründung, aber nicht Name und E-Mail der meldenden Person.
- **Drittland:** nein.
- **Frist:** offene Meldungen bis zur Entscheidung, danach 365 Tage (`JOB_REPORT_RETENTION_DAYS`). Bei Kontolöschung wird nur der Bezug zum Konto entfernt.
- **Code:** `api/job_reports.py`, `models/job_report.py`
