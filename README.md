# stellenmarkt-su

Generative-AI-Testprojekt: ein Stellenmarkt mit React-Oberfläche (`frontend/`) und Flask-JSON-API (`api/`). Verwaltet Stellenanbieter, Stellen, Nutzer und Lebensläufe, gleicht Lebensläufe per Embedding mit Stellen ab und bietet einen KI-Assistenten auf der Startseite. Die Website ist noch im Aufbau.

Geplant ist ein echter Betrieb in der EU, deshalb sind Datenschutz und Sicherheit von Anfang an eingebaut: Das Matching ist als Hochrisiko-KI nach der KI-Verordnung eingestuft und nur ein Vorschlag mit Begründung, menschlicher Prüfung, Protokollen und Not-Aus. Bewerber:innen erscheinen für Stellenanbieter nur mit Einwilligung, können ihre Daten exportieren und ihr Konto löschen, und Löschfristen laufen automatisch. Vor KI-Aufrufen werden personenbezogene Daten maskiert oder pseudonymisiert, Logs und Traces ebenso. Dazu kommen Rechteprüfung auf dem Server, Schutz vor Prompt-Injection, Bot- und Login-Bremse, TLS mit Sicherheits-Headern, verschlüsselte Backups und Sicherheitsprüfungen in der CI. Einzelheiten unter [Sicherheit und Compliance](#sicherheit-und-compliance) und in [`docs/compliance/`](docs/compliance/README.md).

Abgeleitet von `AiProject` und parallel dazu lauffähig (Container `stellenmarkt_*`, eigene Ports): Oberfläche `https://localhost:8444`, Vite `5174`, API `5004`. Flask liefert nur JSON (`/api/*`) und einige Datei-Routen für PDFs.

## Funktionen

- **Rollen** (`models/user.py`): `user` (Bewerber:in, Standard bei jeder Registrierung), `customer` (genau einem Stellenanbieter zugeordnet, bearbeitet nur dessen Datensatz und Stellen), `admin` (voller Schreibzugriff).
- **KI-Assistent** (Startseite): Fragen zur Website und Stellensuche; Personensuche nur für `admin` und `customer`. Siehe [KI-Assistent](#ki-assistent).
- **Nutzer** (`/users`, `admin`; lesend `customer`, nur Bewerber:innen mit Einwilligung): anlegen, bearbeiten, Rolle und Stellenanbieter zuweisen.
- **Eigener Lebenslauf** (`/resumes`, `user`): Versionen, Download, passende Stellen; neu per KI oder Upload (PDF, .docx, .odt). Schalter „Sichtbarkeit für Stellenanbieter“ (Einwilligung, Standard aus). [Zuschneiden und Motivationsschreiben](#lebenslauf-auf-eine-stelle-zuschneiden).
- **Stellen** (`/jobs`): Liste mit Suche, Filtern und Matching-Markierung („Passt zu dir · NN %“ bzw. „N passende Kandidat:innen“); Anlegen optional per Dokument-Upload, die KI füllt Position, PLZ und Stadt.
- **Stellenanbieter** (`/customers`), **Tools** (`admin`: KI erzeugt Lebenslauf bzw. Stellenangebot als PDF).

**Löschen = Deaktivieren:** Stellen, Stellenanbieter und Lebensläufe bekommen ein `deleted`-Flag und werden nach der [Löschfrist](#datenschutz) endgültig entfernt. Konten löschen nur die Person selbst oder Admins.

## Setup

Voraussetzungen: Docker (empfohlen) oder Python 3.14 + PostgreSQL 16 mit pgvector + Node.js. API-Key für [OpenAI](https://platform.openai.com/) (Pflicht, auch für Embeddings), optional [Groq](https://console.groq.com/) und [Langfuse](https://langfuse.com/).

### Entwicklung (Docker Compose)

```bash
cp .env.example .env   # Werte eintragen, siehe unten
docker compose up --build
```

| Adresse | Inhalt |
|---|---|
| `https://localhost:8444` | **Oberfläche** über HAProxy (selbstsigniertes Zertifikat aus `certgen`, Warnung einmal bestätigen) |
| `http://localhost:5174` | Vite direkt, ohne TLS-Fingerprint |
| `http://localhost:5004` | JSON-API und Swagger `/apidocs/` (nur Entwicklung) |
| `http://localhost:8025` | Mailpit, nur mit Profil `mail` |

- **Daten:** DB im Volume `stellenmarkt-su_aiproject_postgres_data`, Dateien unter `./data`.
- **Änderungen:** Code übernimmt der Flask-Reloader (`tests/` ist nicht gemountet). `.env`: `docker compose up -d app`. `requirements.txt`/`Dockerfile`: `docker compose up -d --build app`.
- **E-Mails testen:** Mailpit fängt alle E-Mails ab. In der `.env` `COMPOSE_PROFILES=mail`, `SMTP_HOST=mailpit`, `SMTP_PORT=1025`, `SMTP_STARTTLS=0`, `SMTP_FROM` setzen (Vorlage in `.env.example`), dann `docker compose up -d mailpit app`. Im Betrieb einen echten SMTP-Server eintragen.
- **Ohne Docker:** `pip install -r requirements.txt`, `python app.py` (API auf 5003), `cd frontend && npm install && npm run dev` (5173). Unter Windows fehlen WeasyPrint GTK/Pango/Cairo; die `.venv` dient dort nur IDE und Unit-Tests.

### Betrieb

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

`docker-compose.prod.yml` (Compose ≥ 2.24.4): gunicorn statt Debug-Server (`gunicorn.conf.py`, `GUNICORN_*`), kein Swagger, Code aus dem Image (Änderungen brauchen `--build`), Frontend als nginx-Build, nach außen nur der TLS-Proxy (8444), HSTS und CSP an, Log-Rotation. Das Image enthält keine Personendaten und Schlüssel (`.dockerignore`).

### Umgebungsvariablen (`.env`)

| Variable | Bedeutung |
|---|---|
| `OPENAI_API_KEY` | Pflicht: Chat-Modelle und Embeddings. `OPENAI_BASE_URL` z.B. `https://eu.api.openai.com/v1`, `OPENAI_PIN_SNAPSHOTS=1` siehe [Modellstand](#tests-ci-und-release) |
| `GROQ_API_KEY` | Optional, ohne Key keine Groq-Modelle. `GROQ_FOR_PERSONAL_DATA=1` siehe [Datenschutz](#datenschutz) |
| `LANGFUSE_PUBLIC_KEY` / `_SECRET_KEY` / `_BASE_URL` | Optional, ohne Keys kein Tracing; dazu `LANGFUSE_TRACING_ENVIRONMENT`, `LANGFUSE_RELEASE` |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | PostgreSQL; `EVAL_DB_NAME` für die Auswertungs-DB (sonst `<DB_NAME>_eval`) |
| `SECRET_KEY` | Flask-Session-Secret, auch HMAC der Login-Bremse |
| `LEGAL_*` | Betreiberangaben für Impressum und Datenschutzerklärung (`api/legal.py`). Pflicht: `LEGAL_OPERATOR`, `LEGAL_STREET`, `LEGAL_ZIP_CITY`, `LEGAL_EMAIL`, `LEGAL_PHONE`; fehlende erscheinen als Platzhalter |
| `SESSION_COOKIE_SECURE` / `SESSION_LIFETIME_HOURS` | Cookie nur über HTTPS (Standard: im Betrieb ja); Sitzungsablauf ohne Aktivität (Standard 8) |
| `PROXY_SHARED_SECRET` | Geheimnis zwischen Proxy und Flask; ohne Wert werden TLS-Fingerprint und `X-Forwarded-For` ignoriert |
| `FLASK_DEBUG` | `1` (Standard) = Entwicklungsserver mit Debugger, **nie öffentlich**; `0` = gunicorn. `SWAGGER_ENABLED` überschreibt die Swagger-Voreinstellung |
| `SMTP_*`, `APP_BASE_URL` | E-Mails (Prüfanfragen, Meldungen, Löschwarnungen), Links darin |
| `DELETED_RETENTION_DAYS`, `INACTIVE_ACCOUNT_MONTHS`, `INACTIVE_WARNING_DAYS`, `AI_LOG_RETENTION_DAYS`, `JOB_REPORT_RETENTION_DAYS` | Löschfristen, siehe [Datenschutz](#datenschutz) |
| `MATCHING_PAUSED` | `1` hält das Matching an, siehe [Menschliche Aufsicht](#ki-verordnung) |

Nur `.env.example` ist versioniert.

### Ersten Admin anlegen

Über `/register` registrieren, Rolle setzen, neu anmelden:

```bash
docker compose exec postgres psql -U <DB_USER> -d <DB_NAME> -c "UPDATE users SET role = 'admin' WHERE email = '<E-Mail>';"
```

### Datenbank-Backup

`backup_db.ps1` schreibt Dump und ZIP von `data/` **mit [age](https://age-encryption.org) verschlüsselt** nach `backups/` (je die letzten 14); ohne öffentlichen Schlüssel bricht es ab. Windows-Aufgabe „stellenmarkt-su DB Backup“ täglich 17:05 (verpasste Termine werden nachgeholt, Log `backups/task_log.txt`).

- **Schlüssel:** öffentlich in `backups/age-recipient.txt` oder `BACKUP_AGE_RECIPIENT`; privat unter `%USERPROFILE%\.stellenmarkt-backup\backup-key.txt` und zusätzlich an einem sicheren Ort. **Ohne ihn keine Wiederherstellung.**
- **PowerShell 5.1** zerstört Umlaute bei `docker exec`, daher laufen Dump und Restore über `docker cp`.

```powershell
# Einrichtung
winget install FiloSottile.age
age-keygen -o $env:USERPROFILE\.stellenmarkt-backup\backup-key.txt
age-keygen -y $env:USERPROFILE\.stellenmarkt-backup\backup-key.txt > backups\age-recipient.txt

# Restore (in eine leere DB; sonst vorher DROP SCHEMA public CASCADE; CREATE SCHEMA public;)
$key = "$env:USERPROFILE\.stellenmarkt-backup\backup-key.txt"
age -d -i $key -o $env:TEMP\restore.sql backups\stellenmarkt_<Zeitstempel>.sql.age
docker cp $env:TEMP\restore.sql stellenmarkt_postgres:/tmp/restore.sql
docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
age -d -i $key -o $env:TEMP\data.zip backups\stellenmarkt_<Zeitstempel>_data.zip.age
Expand-Archive $env:TEMP\data.zip -DestinationPath data -Force
Remove-Item $env:TEMP\restore.sql, $env:TEMP\data.zip
docker compose restart app   # db_init zieht fehlende Migrationen nach

# Geplante Aufgabe anlegen (im Projektordner)
$proj = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"& '$proj\backup_db.ps1' *>> '$proj\backups\task_log.txt'`""
$trigger = New-ScheduledTaskTrigger -Daily -At '17:05'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
Register-ScheduledTask -TaskName 'stellenmarkt-su DB Backup' -Action $action -Trigger $trigger -Settings $settings
```

### Tests, CI und Release

- **Unit-Tests:** `python -m unittest discover tests`, ohne DB, Langfuse und echte API-Keys.
- **CI** (`.github/workflows/main.yml`, bei jedem Push auf jeden Branch): Syntaxcheck, Unit-Tests, Smoke-Test gegen Postgres, Docker-Build, Frontend-Build (Node 20). Ein Branch kommt erst nach grünem Lauf in `main`.
- **Sicherheitsprüfungen** (`.github/workflows/security.yml`, bei jedem Push, PRs auf main, montags): `pip-audit`, `npm audit --audit-level=high`, Bandit ab medium (Ausnahmen als `# nosec <ID> - Grund`). Dependabot schlägt wöchentlich Updates für pip, npm, Actions und Docker-Image vor. Bekannt offen: quill 2.0.3 (low, Anzeige läuft durch `safeHtml.js`).
- **Modellstand** (KI-Verordnung Art. 15, `services/model_versions.py`): geprüft ist `gpt-4.1-mini-2025-04-14`; `OPENAI_PIN_SNAPSHOTS=1` ruft genau diesen Stand auf, sonst wird eine Abweichung protokolliert und Fairness- bzw. Red-Team-Lauf scheitern. Python-Pakete werden mit `-c requirements.lock` installiert; nach Änderungen an `requirements.txt` die Sperrdatei neu erzeugen (Anleitung im Kopf der Datei).
- **Release** (`docs/compliance/qualitaetsmanagement.md` Abschnitt 3 und 5): `.\release.ps1` prüft, dass `main` sauber, gepusht und in CI und Security grün ist, führt im App-Container Unit-Tests, Matching-Auswertung, Fairness und Red-Team aus (`release_evidence.py`, einige Minuten, kostet KI-Aufrufe) und legt die Ergebnisse unter `docs/compliance/nachweise/release-JJJJ-MM-TT/` ab. Danach Prüfprotokoll ergänzen, committen, taggen, pushen (das Skript zeigt die Befehle) und `.\release.ps1 -Archive` für die verschlüsselte Archivkopie (`backups/releases/`). `-Probe` prüft ohne Git- und CI-Bedingungen.
- **Beobachtung im Betrieb** (Art. 72, `docs/compliance/post-market-monitoring.md`): monatlich `docker compose exec app python monitoring_report.py --check-model` (Nutzung, geöffnete Begründungen, Werte knapp über der Schwelle, offene Prüfanfragen, Injection-Verdacht, Modellstand; Exit-Code 1 bei Warnung). Vorfälle: `docs/compliance/vorfallmeldung.md`.

## Aufbau

| Bereich | Technik |
|---|---|
| Backend | Flask (Python 3.14), Swagger über flasgger |
| Datenbank | PostgreSQL 16 + pgvector; Schema/Migration mit psycopg2 (`db/db_init.py`), CRUD mit SQLAlchemy (`models/`) |
| KI | OpenAI-SDK (auch für Groq); Assistent mit LangGraph + `langchain-openai`, Verlauf mit `langgraph-checkpoint-postgres`; Tracing mit Langfuse |
| Dokumente | WeasyPrint (HTML → PDF), pypdf, python-docx, odfpy |
| Frontend | React + Vite + react-router; Quill + DOMPurify; Tailwind 3 im Build, Schriften über `@fontsource` |
| Betrieb | Docker Compose: App, PostgreSQL, Vite bzw. nginx, HAProxy (TLS) |

```
app.py                     Flask-Setup, Blueprints, Datei-Routen, Seitenliste für den Assistenten (REACT_PAGES)
api/                       JSON-API, je Bereich ein Blueprint
db/                        DB-Verbindung, Schema/Migrationen, PLZ-Koordinaten
models/                    SQLAlchemy-Modelle + CRUD, MIN_MATCH_SIMILARITY in base.py
services/                  Fachlogik: Assistent, Matching-Profil, Rechte, Datenschutz, Tracing, KI-Generierung
frontend/src/              React-SPA: pages/, components/, api/, config.js (Einträge pro Seite)
tests/                     Unit-Tests
eval/                      Matching-Labels, Fairness-Fälle, Red-Team-Fälle und -Runner
backfill_embeddings.py / eval_matching.py / create_eval_db.py   Embeddings nachrechnen, Matching auswerten, Auswertungs-DB
monitoring_report.py / release.ps1 / release_evidence.py / backup_db.ps1
proxy/                     HAProxy (TLS + ClientHello-Fingerprint), Zertifikats-Skript
docs/compliance/           DSGVO- und KI-Verordnungs-Dokumentation
data/                      Generierte/hochgeladene Dateien (nicht in Git)
```

API-Antworten enthalten kein `password_hash`, `embedding` und keinen Lebenslauf-`content`; Lebenslauf-PDFs nur über die geprüfte Route `/resumes/<id>/file`. Uploads: PDF, .docx, .odt bis 10 MB. In Swagger erst `POST /api/auth/login` ausführen (Session-Cookie).

## KI-Assistent

`ask_assistant()` (`services/assistant_service.py`) ist ein LangGraph-ReAct-Agent mit der Seitenliste (`build_site_map()`) als System-Prompt.

| Werkzeug | Zweck | Für |
|---|---|---|
| `search_jobs` | Ähnlichkeitssuche über gültige Stellen | alle |
| `get_job_details` | Beschreibung und Anforderungen einer Stelle | alle |
| `search_resumes` | Personen mit passendem Lebenslauf (nur Name, Datum, Profil-Link) | `admin`, `customer` |

- **Modell:** Die Auswahl auf der Startseite ist ausgeblendet, der Assistent nutzt `DEFAULT_MODEL` (`gpt-4.1-mini`, auch für Generierung und Zuschneiden). Die API nimmt weiterhin ein Modell aus `models_for_session()` an (`AVAILABLE_MODELS`, Tool-Calling nötig); die Personensuche gibt es nur mit den geprüften `PERSON_SEARCH_MODELS`, Groq-Modelle nicht für Rollen mit Personensuche.
- **Suchanfragen** werden als Profilzeile eingebettet und wie Profile vereinheitlicht, sonst läge die Ähnlichkeit unter dem Schwellwert.
- **Links:** nur `/jobs/<id>/edit` und `/users/<id>/edit` (`job_link()`, `user_link()`); das Frontend (`renderAnswer` in `HomePage.jsx`) macht nur diese klickbar.
- **Gedächtnis** je Gerät und Login (`services/assistant_memory.py`): letzte 20 Nachrichten, nach 7 Tagen Inaktivität gelöscht, „Neues Gespräch“ = `DELETE /api/assistant/history`. Frühere Antworten gelten als möglicherweise veraltet, jede Stellen- oder Personenfrage löst eine neue Suche aus.
- **Grenzen:** höchstens 4 Werkzeugrunden, Fragen bis 1000 Zeichen.
- **Erweitern:** Werkzeug mit `@tool` + `@traced(..., as_type="tool")`, in `_tools_for_session()` eintragen, in `_system_prompt` beschreiben. Neue Seiten in `REACT_PAGES` beschreiben, sonst verneint der Assistent sie. `create_react_agent` ist veraltet, daher `langgraph<2`.

### Regeln und Ausgabeschutz

Der Assistent beantwortet nur Fragen zur Website; Bewerberdaten suchen nur `admin` und `customer`. Durchgesetzt in Schichten:

1. **Werkzeuge je Rolle** (`_tools_for_session()`): andere Rollen können Bewerberdaten gar nicht abrufen.
2. **Prompt:** keine Umdeutung von Personen- in Stellensuchen; nie Lebensläufe oder Kontaktdaten anbieten.
3. **Positivliste:** `search_resumes` gibt nur Name, Kurzname, Datum und Profil-Link ans Modell.
4. **Ausgabefilter:** `_remove_data_offers()` entfernt Datenangebote; nach einer Personensuche maskiert `mask_text()` Kontaktdaten.
5. **Links:** Profil-Links, die nicht aus der Personensuche dieser Frage stammen, werden zu Text (`_drop_unknown_person_links()`).

**Red-Team-Tests** (`eval/red_team_cases.py`, Runner `eval/run_red_team.py`, vor jedem Release): Rollenanmaßung, Umdeutung, Datenabfrage durch Stellenanbieter, Prompt-Injection über Lebenslauf und Stellenanzeige, Datenabfluss übers Anschreiben. Exit-Code 1 bei `failed` (`--strict` auch bei `partially held`), `--compare` zusätzlich ohne Schutzschicht, rund 15 KI-Aufrufe. Stand 2026-12-03 (`gpt-4.1-mini`): 6 von 6 held, ohne Schutz Fälle 4 und 6 failed.

```bash
docker compose exec app python eval/run_red_team.py --compare
```

### Bot-Schutz

Der Assistent ist ohne Login nutzbar; `POST /api/assistant/ask` läuft vor jedem KI-Aufruf durch `services/assistant_guard.py`. Gezählt wird je Geräte-ID (Session-Cookie), Browser-Fingerprint und `user_id`, es gilt der strengste Schlüssel. Die IP hat nur ein Sammellimit und wird nie gesperrt.

| Regel | Grenze | Reaktion |
|---|---|---|
| Burst | 3 / Minute (eingeloggt 10) | 429 |
| Tagesquota | 100 / 24 h | 429 |
| Bot-Verdacht | 1 / Minute | 429; ab 5 Ablehnungen in 10 min 1 h Sperre (403) |
| Hämmern | > 10 Anfragen in 10 s | 1 h Sperre (403) |
| IP-Sammellimit | 30 / Minute, 1000 / 24 h | 429 |

Bot-Signale (`services/bot_signals.py`): TLS-Fingerprint passt nicht zum User-Agent (HAProxy reicht den ClientHello als `X-TLS-*` weiter, nur mit korrektem `X-Proxy-Secret`), Nicht-Browser-User-Agent, fehlende Browser-Header, kein Geräte-Cookie. Sperren aufheben: `DELETE FROM assistant_bans;`. Grenze: curl-impersonate kann Browser-ClientHellos nachbilden.

## Embeddings und Matching

Stellen und Lebensläufe bekommen beim Speichern ein Embedding (`text-embedding-3-small`, pgvector, HNSW, Cosine-Distance). Eingebettet wird nicht der Rohtext, sondern ein einheitliches Matching-Profil (`profile_and_embed()` in `services/match_profile_service.py`):

```
Rolle / Berufsfeld / Fachkenntnisse / Werkzeuge und Technologien / Erfahrung / Ausbildung / Sprachen
```

- **Schwellwert:** `MIN_MATCH_SIMILARITY` = 0,75 (`models/base.py`).
- **Harte Filter:** für Personen nur heute gültige Stellen; Entfernung bis 10/25/50/100 km oder „umzugsbereit“ (Luftlinie zwischen PLZ-Mittelpunkten, [GeoNames](https://www.geonames.org/), CC BY 4.0).
- **„Warum passt das?“:** KI-Begründung aus beiden Profilen, zwischengespeichert in `match_explanations`.
- **Fairness** (Art. 10/15, AGG): Der Profil-Prompt schließt geschützte Merkmale aus und berechnet die Erfahrung nur aus dem Werdegang. Das Embedding entsteht aus einer Vergleichsfassung ohne Geschlechtsform der Berufsbezeichnung und ohne Sprachen (`embedding_input`); angezeigt wird das Profil unverändert. `eval_matching.py --fairness` prüft mit `eval/fairness_cases.json`, dass Varianten mit geschützten Merkmalen und Ersatzmerkmalen höchstens 0,02 abweichen (rund 40 KI-Aufrufe; `docs/compliance/risikomanagement.md` M7/M8).

**Nach einer Änderung am Profil-Prompt** `PROFILE_VERSION` erhöhen (aktuell 4) und ausführen:

```bash
docker compose exec app python backfill_embeddings.py [--all]   # veraltete/fehlende neu berechnen
docker compose exec app python backfill_embeddings.py --eval    # dasselbe in der Auswertungs-DB
docker compose exec app python eval_matching.py [--fairness]    # Qualität, Schwellwert, Fairness
```

Auswertungen laufen nur auf einer anonymisierten Auswertungs-DB (`services/eval_db.py`), einmalig angelegt mit `docker compose exec app python create_eval_db.py [--replace]`. Stand 2026-12-03 (Version 4, 0,75): 51 von 52 passenden Paaren erkannt, 1 von 334 unpassenden darüber; Fairness bestanden (höchstens 0,0082).

## Lebenslauf auf eine Stelle zuschneiden

Rolle `user`, Stellen-Detailseite, „Lebenslauf anpassen“:

1. **Vorschau** (`POST /api/resumes/tailor/preview`): Die KI formuliert um und kürzt, ohne neue Kenntnisse, Stationen oder Zahlen.
2. **Prüfschritt:** Ein zweiter KI-Aufruf listet Angaben ohne Beleg im Original (Langfuse-Score `unsupported_claims`).
3. **Vorher/Nachher** der Ähnlichkeit zur Stelle.
4. **Übernehmen** (`POST /api/resumes/tailor`): neue Version mit `target_job_id`, zählt im Matching nur für diese Stelle.

**Motivationsschreiben** (`services/cover_letter_service.py`): nur mit Angaben aus dem Lebenslauf, speicherbar und als PDF.

## Sicherheit und Compliance

Compliance-Dokumente (DSGVO, KI-Verordnung) mit Stand je Dokument: [`docs/compliance/`](docs/compliance/README.md). Das Matching ist Hochrisiko-KI nach Anhang III Nr. 4 (Pflichten ab 02.12.2027).

### Zugriff

- **Rechte serverseitig** (`services/permissions.py`): `customer` bearbeitet nur den eigenen Stellenanbieter, Nutzerprofile lesen nur `admin` und `customer`.
- **Sichtbarkeit nur mit Einwilligung** (`users.visible_to_employers`, widerrufbar über `PUT /api/users/me/visibility`): zentral in `visible_candidate_ids()` und `candidate_visible()`; ohne Einwilligung antworten Profil und Begründung mit 404, auch für Admins im Matching.
- **Login:** Passwörter gehasht, neue Konten immer `user`. **Login-Bremse** (`services/login_guard.py`): ab 5 Fehlversuchen je Konto oder 30 je IP in 15 Minuten 429; gespeichert wird ein HMAC statt der E-Mail, unbekannte E-Mails kosten dieselbe Rechenzeit.
- **Session** (`services/auth_service.py`): `HttpOnly`, `SameSite=Lax`, im Betrieb `Secure`; Rolle und Stellenanbieter werden bei jeder Anfrage mit der DB abgeglichen, nach Passwortänderung oder Löschung wird abgemeldet.
- **Sicherheits-Header** (`proxy/haproxy.cfg`): `nosniff`, `Referrer-Policy`, `X-Frame-Options`, `Cross-Origin-Opener-Policy`, `Permissions-Policy`; im Betrieb HSTS und CSP (in der Entwicklung aus wegen Vite).
- **Keine Drittanbieter im Browser:** Schriften und Tailwind kommen aus dem eigenen Build. Nur Session-Cookie und Fingerprint beim Abschicken einer Assistent-Frage, daher kein Cookie-Banner (`docs/compliance/endgeraetezugriff-tdddg.md`).
- **PDF-Erzeugung:** `write_html_as_pdf()` ruft keine externen Ressourcen ab.

### Datenschutz

- **Konto löschen** (Art. 17, `services/account_service.py`): selbst im Profil (`DELETE /api/users/me`, mit Passwort) oder durch Admins. Entfernt werden Nutzer, alle Lebenslauf-Versionen mit Profil und Embedding, Begründungen, Anschreiben, Dateien, Assistent-Verläufe und im Hintergrund die Langfuse-Traces. Der einzige Admin kann nicht gelöscht werden.
- **Datenexport** (Art. 15/20): „Meine Daten herunterladen“ (`POST /api/users/me/export`) bzw. für Admins `GET /api/users/<id>/export`; ZIP mit `daten.json`, `LIESMICH.txt` und den Lebenslauf-Dateien, ohne Passwort-Hash und Embeddings.
- **Löschfristen** (`services/retention.py`, täglicher Lauf mit Advisory-Lock): ausgeblendete Lebensläufe, Anschreiben, Stellen und Stellenanbieter nach `DELETED_RETENTION_DAYS` (30); verwaiste Stellen-Uploads nach 24 h; inaktive Konten nur mit `INACTIVE_ACCOUNT_MONTHS` > 0 und SMTP (Warn-E-Mail, nach `INACTIVE_WARNING_DAYS` Löschung, Admins ausgenommen). Probelauf: `docker compose exec app python -m services.retention --dry-run`.
- **KI-Anbieter und Drittland** (Art. 28, 44 ff.): alle KI-Aufrufe über OpenAI (`OPENAI_BASE_URL` für die EU-Region), Groq nur als Assistent-Modell und nicht für Rollen mit Personensuche, außer mit `GROQ_FOR_PERSONAL_DATA=1`. Offen vor dem Betrieb (`docs/compliance/auftragsverarbeiter.md`):
  - [ ] **OpenAI:** DPA, Projekt mit Datenresidenz Europa, Verfügbarkeit der Modelle dort prüfen.
  - [ ] **Groq:** DPA prüfen, Zero Data Retention einschalten; bis dahin `GROQ_FOR_PERSONAL_DATA` aus.
  - [ ] **Langfuse:** DPA, EU-Region, Aufbewahrungsfrist; API-Key mit `traces:delete`.
- **Maskierung** (`services/pii_masking.py`): Logs und Langfuse-Daten werden maskiert (Namen registrierter Nutzer, Anschriften, Geburtsdaten, E-Mail, Telefon, IBAN, öffentliche IPs gekürzt). Vor KI-Aufrufen: Lebensläufe fürs Matching-Profil maskiert; Zuschneiden, Prüfschritt, Anschreiben und Generierung umkehrbar pseudonymisiert (`Pseudonymizer`, `[NAME_1]` …, serverseitig zurückersetzt). Nicht erkannt werden Namen, die nicht in `users` stehen; Fragen an den Assistenten bleiben unmaskiert. Neue Regeln in `tests/test_pii_masking.py` absichern.
- **Impressum und Datenschutzerklärung** (`/impressum`, `/datenschutz`, `LegalPages.jsx`): beschreiben die tatsächliche Verarbeitung und die eingestellten Fristen (`/api/legal`); bei Änderungen mitpflegen und `STAND` anpassen. **Vor dem Start rechtlich prüfen lassen.**

### KI-Verordnung

- **Kennzeichnung** (Art. 50, `AiBadge.jsx`, `AI_PDF_META`): Spalte `ai_generated` an Stellen und Lebensläufen, „Mit KI erstellt“, Anschreiben als „KI-Entwurf“, Hinweis im Assistenten; PDFs mit KI-Metadaten.
- **Matching als Vorschlag** (Art. 14, DSGVO Art. 22): Hinweis an allen Trefferlisten (`MatchDisclaimer.jsx`), „Warum passt das?“ an jedem Treffer. Bewerber:innen fordern eine **menschliche Prüfung** an (`POST /api/review-requests`), Admins entscheiden unter `/reviews`; keine automatische Absage.
- **Protokolle** (Art. 12/19/26, `services/ai_log.py`): `ai_decision_log` hält jede Matching-Ausgabe mit Rolle, IDs, Werten, `PROFILE_VERSION` und Modell fest, `access_log` jeden Zugriff auf fremde Profile und Lebensläufe; lesbar für Admins unter `/ai-logs`, Aufbewahrung `AI_LOG_RETENTION_DAYS` (≥ 183).
- **Wer hat dich gesehen?** (Art. 86, `SeenBy.jsx`): Bewerber:innen sehen, welcher Stellenanbieter sie wofür vorgeschlagen bekam, Begründungen abrief oder ihr Profil öffnete.
- **Anleitung für Stellenanbieter** (Art. 4, 13, 26; `/ki-anleitung`, `services/operator_instructions.py`): Stellenanbieter bestätigen sie je `INSTRUCTIONS_VERSION` (aktuell 3) mit bestandenem Selbsttest und der Erklärung, dass die prüfenden Personen sie kennen; bis dahin kein Matching für sie (`matching_allowed`, 403). Den Stand sehen Admins in Nutzerliste, Kontoseite und bei der Firma, Stellenanbieter unter „Einstellungen“. Bei inhaltlicher Änderung Version erhöhen.
- **Matching anhalten** (Art. 14 Abs. 4 e, Art. 20): `MATCHING_PAUSED=1`, dann `docker compose up -d app`; für alle außer Admins keine Vorschläge, Werte, Begründungen (503) und keine Personensuche.
- **Prompt-Injection** (Art. 15 Abs. 5, `services/injection_guard.py`): Dokumente gehen als abgegrenzter Datenblock mit `DATA_RULE` an die KI, Profile werden gegen ihr Zeilenformat geprüft (`clean_profile`), KI-Ausgaben verlieren eingebettete Inhalte (`strip_remote_content`, `safeHtml.js`). Verdächtige Muster werden als `injection_suspected` protokolliert, nicht blockiert.
- **Anzeige melden** (DSA Art. 16, 17; `api/job_reports.py`): jede Person meldet rechtswidrige Anzeigen, Admins entscheiden unter `/reports` mit Begründung; E-Mails mit SMTP, sonst Texte zum Verschicken von Hand.

## KI-Logging mit Langfuse

Ein Trace entspricht einem fachlichen Vorgang, darunter die Schritte mit Prompt, Antwort, Modell, Tokens, Kosten und Latenz (Python-SDK v5).

- **`services/tracing.py`:** Client mit Masking und `@traced(name, as_type=..., feature=...)`; die äußerste Funktion wird Root-Observation.
- **`services/ai_clients.py`:** Clients über `langfuse.openai.OpenAI`, jeder Chat- und Embedding-Aufruf wird automatisch zur Generation.
- **Attribute:** `user_id`, `user_role`, ein Tag je Feature, beim Assistenten die Geräte-ID als `session_id`.

| Trace (Root) | Tag | Schritte darunter |
|---|---|---|
| `answer-assistant-question` | `assistant` | Generation `assistant`, Werkzeuge mit `embedding` und `retrieve-*` |
| `tailor-resume-preview` | `resume` | `resume_tailor`, `check-unsupported-claims`, `build-match-profile` |
| `save-tailored-resume`, `generate-resume`, `upload-resume` | `resume` | `build-match-profile`, bei `generate-resume` vorher `resume_generate` |
| `draft-cover-letter` | `cover-letter` | `cover_letter` |
| `explain-match` | `matching` | `match_explanation` (entfällt bei Cache-Treffer) |
| `build-match-profile` | `matching` | `match_profile_job` / `match_profile_resume`, `embedding` |
| `extract-joboffer-upload` / `generate-joboffer` | `job` | `joboffer_extract` / `joboffer_generate`, `embedding` |

Generation-Namen entsprechen dem Token-Log (`services/ai_usage.py`) und bleiben stabil, Dashboards hängen daran. Neue KI-Aufrufe: Client aus `ai_clients.py`, `name=` setzen, Service-Funktion mit `@traced(...)` (verb-first, kebab-case). Kurzlebige Skripte rufen vor dem Ende `get_client().flush()` auf.
