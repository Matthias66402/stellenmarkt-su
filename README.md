# stellenmarkt-su

Generative-AI-Testprojekt: ein Stellenmarkt mit React-Oberfläche (`frontend/`) und Flask-JSON-API (`api/`). Verwaltet Stellenanbieter, Stellenangebote, Nutzer und Lebensläufe, gleicht Lebensläufe per Embedding mit Stellen ab und bietet einen KI-Assistenten auf der Startseite. Die Website ist noch im Aufbau.

Abgeleitet von `AiProject` und parallel dazu lauffähig: eigene Container-Namen (`stellenmarkt_*`) und Host-Ports. Oberfläche unter `https://localhost:8444`, Vite auf `5174`, API auf `5004`, Postgres laut `DB_PORT` in `.env`.

Flask liefert keine Seiten aus, nur JSON (`/api/*`) und einige Datei-Routen für PDFs (`/tools/resume/<datei>`, `/tools/joboffer/<datei>`, `/resumes/<id>/file`, `/jobs/extract-upload`).

## Funktionen

- **KI-Assistent** (Startseite `/`): beantwortet Fragen zur Website und sucht Stellen bzw. (für Admins und Stellenanbieter) Personen, mit Gesprächsverlauf und Links zu den gefundenen Stellen. Siehe [KI-Assistent](#ki-assistent).
- **Login/Registrierung** (`/login`, `/register`): Registrierung immer mit Rolle `user`, Passwörter gehasht, Session-Cookie-Auth. Ausgeloggt steht das Login-Formular auch auf der Startseite.
- **Rollen** (`models/user.py`, `ROLES`):
  - `user`: Standard, Bewerber:in.
  - `customer`: über `users.customer_id` genau einem Stellenanbieter zugeordnet, bearbeitet nur dessen Datensatz und Stellen.
  - `admin`: voller Schreibzugriff.
- **Nutzerverwaltung** (`/users`, `admin`, lesend auch `customer`): anlegen, bearbeiten, Rolle und Stellenanbieter zuweisen. Die Detailseite zeigt auch die Lebensläufe. Löschen gibt es nicht.
- **Eigener Lebenslauf** (`/resumes`, Rolle `user`):
  - Versionen ansehen, herunterladen und löschen, dazu die passenden Stellen zur gewählten Version.
  - Neuer Lebenslauf per KI (echter Name, Wohnort nur bei hinterlegter PLZ und Stadt) oder als Upload (PDF, .docx, .odt).
- **Lebenslauf auf eine Stelle zuschneiden** und **Motivationsschreiben** (Rolle `user`, Stellen-Detailseite): siehe [Lebenslauf zuschneiden](#lebenslauf-auf-eine-stelle-zuschneiden).
- **Stellenangebote** (`/jobs`):
  - **Liste:** Gültigkeitszeitraum, PLZ und Stadt, Status-Chips (Aktiv, Läuft bald ab, Abgelaufen, Geplant), Suche, Pager.
  - **Filter:** „Anzeigen“ je Rolle (`?scope=…`, z.B. „Passende Stellenangebote“) und für `user` die „Entfernung“ (`?distance=…`).
  - **Matching-Markierung:** „Passt zu dir · NN %“ für `user`, „N passende Kandidat:innen“ für `customer`.
  - **Anlegen:** optional mit Dokument-Upload. Die KI fasst den Text zusammen und befüllt Position, PLZ und Stadt.
  - **Detailseite** (`/jobs/<id>/edit`): links die Stellendaten (Formular oder Leseansicht), rechts „Passende Kandidat:innen“ (Admin, eigener Stellenanbieter) bzw. „Lebenslauf anpassen“ (`user`).
  - **Rechte:** `admin` bearbeitet alle Stellen, `customer` nur eigene (serverseitig erzwungen), alle anderen nur lesend.
- **Stellenanbieter** (`/customers`): Unternehmen mit Adresse. Die Detailseite zeigt rechts deren Stellen. `admin` darf alles, `customer` nur den eigenen Datensatz bearbeiten.
- **Tools** (nur `admin`, Konto-Menü): KI generiert einen Lebenslauf für einen gewählten Nutzer oder ein Stellenangebot für einen gewählten Stellenanbieter, als PDF über WeasyPrint.

**Löschen = Deaktivieren:** Bei Stellen, Stellenanbietern und Lebensläufen setzt „Löschen“ nur ein `deleted`-Flag, alle Abfragen blenden diese Zeilen aus. Das vermeidet Fremdschlüssel-Probleme. Eine Oberfläche zum Wiederherstellen gibt es nicht, dafür muss das Flag direkt in der DB zurückgesetzt werden. Vor dem Löschen fragt ein Modal nach (`ConfirmProvider.jsx`).

## Setup

Voraussetzungen: Docker (empfohlen) oder Python 3.14 + PostgreSQL 16 mit pgvector + Node.js. Außerdem ein API-Key für [OpenAI](https://platform.openai.com/) (Pflicht, auch für Embeddings), optional für [Groq](https://console.groq.com/) und [Langfuse](https://langfuse.com/).

### Mit Docker Compose

```bash
cp .env.example .env   # Werte eintragen, siehe unten
docker compose up --build
```

Startet App, PostgreSQL, React-Dev-Server und den TLS-Proxy (HAProxy).

| Adresse | Inhalt |
|---|---|
| `https://localhost:8444` | **Oberfläche**, same-origin über den Proxy. Selbstsigniertes Zertifikat (erzeugt vom Service `certgen` nach `proxy/certs/`), die Browser-Warnung einmal bestätigen |
| `http://localhost:5174` | Vite direkt (leitet Flask-Pfade per `VITE_DEV_API_PROXY` weiter), ohne TLS-Fingerprint |
| `http://localhost:5004` | nur JSON-API und Swagger |

- **Daten:** Die DB liegt im Volume `stellenmarkt-su_aiproject_postgres_data`, generierte und hochgeladene Dateien unter `./data`.
- **Python-Änderungen** übernimmt der Flask-Debug-Reloader automatisch.
- **`.env`-Änderungen** brauchen `docker compose up -d app`.
- **Betrieb mit gunicorn:** `FLASK_DEBUG=0` in der `.env`, dann `docker compose up -d --build app`. Statt des Flask-Servers startet gunicorn mit 2 Prozessen à 4 Threads und 120 s Timeout (`gunicorn.conf.py`, anpassbar über `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT`). Code-Änderungen werden dann erst nach `docker compose restart app` aktiv.
- **Änderungen an `requirements.txt` oder `Dockerfile`** brauchen `docker compose up -d --build app`.

### Lokal ohne Docker

```bash
pip install -r requirements.txt
cp .env.example .env
python app.py                       # API auf http://localhost:5003
cd frontend && npm install && npm run dev   # Oberfläche auf http://localhost:5173
```

Unter Windows lässt sich WeasyPrint nicht per `pip` allein betreiben (braucht GTK/Pango/Cairo). Da `services/pdf_service.py` es beim Import lädt, startet die App dort gar nicht. Unter Windows daher Docker verwenden.

### Umgebungsvariablen (`.env`)

| Variable | Bedeutung |
|---|---|
| `OPENAI_API_KEY` | Pflicht: Chat-Modelle und Embeddings |
| `GROQ_API_KEY` | Optional. Ohne Key werden die Groq-Modelle ausgeblendet |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_BASE_URL` | Optional. Ohne Keys kein Tracing. `LANGFUSE_TRACING_ENVIRONMENT` (Compose-Standard `development`) und `LANGFUSE_RELEASE` optional |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | PostgreSQL-Verbindung |
| `SECRET_KEY` | Flask-Session-Secret |
| `PROXY_SHARED_SECRET` | Geheimnis zwischen TLS-Proxy und Flask (z.B. `python -c "import secrets;print(secrets.token_hex(32))"`). Ohne Wert werden TLS-Fingerprint und `X-Forwarded-For` ignoriert |
| `FLASK_DEBUG` | `1` (Compose-Standard) = Flask-Entwicklungsserver mit Reloader + Debugger. **Nie öffentlich**, da der Debugger Codeausführung erlaubt. `0` = gunicorn im Container (siehe Betrieb) |

Nur `.env.example` ist versioniert.

### Ersten Admin anlegen

Jede Registrierung erhält die Rolle `user`. Den ersten Admin legst du in zwei Schritten an:
1. Über `/register` registrieren.
2. Die Rolle in der DB setzen:

```bash
docker compose exec postgres psql -U <DB_USER> -d <DB_NAME> -c "UPDATE users SET role = 'admin' WHERE email = '<E-Mail>';"
```

Die Rolle wird beim Login in die Session geschrieben, also danach einmal ab- und wieder anmelden.

### Datenbank-Backup

`backup_db.ps1` legt in `backups/` (von Git ausgeschlossen) zwei Dateien an, von beiden bleiben die letzten 14:
- **Dump:** `stellenmarkt_<yyyyMMdd_HHmmss>.sql`, per `pg_dump` aus dem Container `stellenmarkt_postgres`.
- **Dateien:** `stellenmarkt_<…>_data.zip` mit dem Ordner `data/`.

**Automatisch** läuft das Skript über die Windows-Aufgabe „stellenmarkt-su DB Backup“ (täglich 17:05, verpasste Termine werden nachgeholt, Log in `backups/task_log.txt`). Läuft der Container zu dem Zeitpunkt nicht, entsteht kein Backup.

Fallstricke unter Windows PowerShell 5.1:
- **Umlaute:** PowerShell dekodiert die Ausgabe von `docker exec` mit der Konsolen-Codepage und zerstört Umlaute. Der Dump wird deshalb im Container geschrieben und per `docker cp` geholt, der Restore läuft genauso über `docker cp`.
- **ZIP-Pfade:** `Compress-Archive` schreibt Backslashes in die Pfade. Das Skript legt die Einträge deshalb einzeln mit `/` an.
- **Anführungszeichen:** Verschachtelte Anführungszeichen in `docker exec` werden zerlegt. Solche Befehle in Git Bash ausführen.

```powershell
# Restore (in eine leere DB; sonst vorher DROP SCHEMA public CASCADE; CREATE SCHEMA public;)
docker cp backups\stellenmarkt_<Zeitstempel>.sql stellenmarkt_postgres:/tmp/restore.sql
docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
Expand-Archive backups\stellenmarkt_<Zeitstempel>_data.zip -DestinationPath data -Force
docker compose restart app   # db_init zieht fehlende Migrationen nach

# Geplante Aufgabe auf einem neuen Rechner anlegen (im Projektordner)
$proj = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"& '$proj\backup_db.ps1' *>> '$proj\backups\task_log.txt'`""
$trigger = New-ScheduledTaskTrigger -Daily -At '17:05'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
Register-ScheduledTask -TaskName 'stellenmarkt-su DB Backup' -Action $action -Trigger $trigger -Settings $settings
```

### Tests und CI

- **Unit-Tests:** `python -m unittest discover tests`, ohne DB und Langfuse.
- **CI** (`.github/workflows/main.yml`): Syntaxcheck, Unit-Tests, Smoke-Test (`import app` gegen einen Postgres-Service) und Docker-Build.

## Aufbau

### Tech-Stack

| Bereich | Technik |
|---|---|
| Backend | Flask (Python 3.14), JSON-API + Datei-Routen, Swagger über [flasgger](https://github.com/flasgger/flasgger) |
| Datenbank | PostgreSQL 16 + [pgvector](https://github.com/pgvector/pgvector) (`pgvector/pgvector:pg16`). Schema/Migration mit psycopg2 (`db/db_init.py`), CRUD mit SQLAlchemy (`models/`) |
| KI | OpenAI-SDK, auch für Groq (OpenAI-kompatibler Endpunkt); `groq`-SDK nur für Fehlerklassen. Assistent: [LangGraph](https://langchain-ai.github.io/langgraph/) + `langchain-openai`, Verlauf mit `langgraph-checkpoint-postgres` (psycopg 3) |
| KI-Logging | [Langfuse](https://langfuse.com/) (Drop-in-Wrapper fürs OpenAI-SDK) |
| Dokumente | WeasyPrint (HTML → PDF, braucht Pango/Cairo, im Dockerfile eingerichtet); pypdf, python-docx, odfpy |
| Frontend | React + Vite + react-router-dom; Quill + DOMPurify (Stellenbeschreibung); `static/style.css`, Font Awesome |
| Betrieb | Docker Compose: App (Flask-Server in der Entwicklung, gunicorn im Betrieb), PostgreSQL, Vite, HAProxy (TLS) |

### Projektstruktur

```
app.py                     Flask-Setup, Swagger-Config, Blueprints, Datei-Routen, Seitenliste für den Assistenten (REACT_PAGES, build_site_map())
gunicorn.conf.py           gunicorn-Einstellungen für den Betrieb (FLASK_DEBUG=0)
api/                       JSON-API (je Bereich ein Blueprint, Swagger als YAML-Docstrings): auth, jobs, customers, users, resumes, tools, assistant
db/                        DB-Verbindung, Schema/Migrationen (db_init.py), PLZ-Koordinaten (plz_geo_de.csv); genutzt per `import db`
models/                    SQLAlchemy-Modelle + CRUD je Tabelle, base.py mit Engine/Session und MIN_MATCH_SIMILARITY
services/                  Fachlogik für app.py und api/
  assistant_service.py        KI-Assistent: LangGraph-Agent, Werkzeuge, Links zu Stellen
  assistant_memory.py         Gesprächsverlauf (Postgres-Checkpointer, Aufbewahrung, "Neues Gespräch")
  assistant_guard.py          Limits und Sperren des Assistenten; bot_signals.py: Bot-Erkennung
  match_profile_service.py    Matching-Profil erzeugen + einbetten (Grundlage aller Embeddings)
  match_explanation_service.py  "Warum passt das?" (zwischengespeichert)
  resume_service.py / joboffer_service.py   KI-Generierung und Uploads
  resume_tailoring_service.py   Lebenslauf zuschneiden; cover_letter_service.py: Motivationsschreiben
  tracing.py / pii_masking.py   Langfuse-Setup + @traced; Maskierung personenbezogener Daten
  ai_clients.py / ai_usage.py / text_utils.py   KI-Clients, Token-Log, Antworten aufbereiten
  pdf_service.py / permissions.py / auth_service.py   PDF-Erzeugung, Berechtigungen, Login-Session
frontend/src/              React-SPA: pages/ (je Seite), components/, api/ (Client, Fingerprint), config.js (Einträge pro Seite)
tests/                     Unit-Tests
embeddings.py              Embedding-Erzeugung, HTML-Stripping
document_extraction.py     Text aus PDF/.docx/.odt
backfill_embeddings.py     Profile + Embeddings nachrechnen (fehlende/veraltete, --all)
eval_matching.py           Matching-Qualität gegen eval/matching_labels.json auswerten
backup_db.ps1              DB- und Datei-Backup
migrate_mysql_to_postgres.py  Einmalige Migration der früheren MySQL-Daten (Details im Docstring)
proxy/                     HAProxy-Konfiguration (TLS + ClientHello-Fingerprint), Zertifikats-Skript
static/                    style.css, Font Awesome, Logo
data/                      Generierte/hochgeladene Dateien (nicht in Git, Bind-Mount)
```

### API und Frontend

- **Swagger UI:** `http://localhost:5004/apidocs/` (lokal Port 5003), die Spec unter `/apispec.json`. Enthalten sind nur `/api/*`-Routen.
  - Auth läuft über das Session-Cookie: Zuerst `POST /api/auth/login` per „Try it out“ ausführen.
  - Parameter stehen als YAML-Docstrings an den Routen in `api/*.py`, die gemeinsamen Schemas in `app.py`.
- **Antworten werden verschlankt:** `/api/users` entfernt `password_hash`, `/api/jobs` entfernt `embedding`, `/api/resumes` entfernt `embedding` und `content`. Lebenslauf-PDFs liefert die besitzergeprüfte Route `/resumes/<id>/file` aus.
- **Einträge pro Seite:** `DEFAULT_PER_PAGE` und `SIDE_PANEL_PER_PAGE` in `frontend/src/config.js`. Das Backend akzeptiert `per_page` bis zur größten Option in `JOBS_PER_PAGE_OPTIONS` bzw. `CUSTOMERS_PER_PAGE_OPTIONS`.
- **Detailseiten** (Stelle, Stellenanbieter, Nutzer): Kopf über `DetailHeader.jsx`, links Daten, rechts Seitenspalte (`.detail-layout`). Unter ca. 940 px rutscht die Spalte nach unten.
- **Uploads:** PDF, .docx und .odt bis 10 MB, `.doc` bewusst nicht. Die Originale liegen unter `data/resumes/` bzw. `data/joboffers/` und bleiben auch nach dem Löschen des Eintrags erhalten.

## KI-Assistent

`ask_assistant()` in `services/assistant_service.py` ist ein LangGraph-ReAct-Agent (`create_react_agent`). Das gewählte Modell bekommt die Seitenliste (`build_site_map()`) als System-Prompt und entscheidet selbst, ob es ein Werkzeug nutzt.

| Werkzeug | Zweck | Verfügbar für |
|---|---|---|
| `search_jobs` | Ähnlichkeitssuche über gültige Stellen; abgelaufene nur als Hinweis, wenn sie besser passen als die beste gültige | alle |
| `get_job_details` | Beschreibung und Anforderungen einer gültigen Stelle | alle |
| `search_resumes` | Personen mit passendem Lebenslauf (mit Namen) | Admin, Stellenanbieter (`user_read_permission`) |

- **Suchanfragen:** Modelle übergeben meist nur Stichworte („Python“). Diese werden als Profilzeile eingebettet (`_query_embedding`), sonst liegt die Ähnlichkeit zu den Matching-Profilen unter dem Schwellwert von 0,3.
- **Links:** Jede genannte Stelle wird zum Link auf `/jobs/<id>/edit`.
  - Die Werkzeug-Ergebnisse liefern den Pfad (`job_link()`).
  - Was das Modell nicht selbst verlinkt, ergänzt `_link_job_mentions()`.
  - Das Frontend (`renderAnswer` in `HomePage.jsx`) macht nur Links dieses Musters klickbar, alles andere bleibt Text.
- **Gedächtnis:** ein Verlauf je Gerät und Login (`device_id:user_id`) in Postgres (`services/assistant_memory.py`).
  - Gespeichert bleiben die letzten 20 Nachrichten (`MAX_HISTORY_MESSAGES`), je Gespräch nur der letzte Checkpoint (`prune keep_latest`).
  - Gespräche ohne Aktivität seit 7 Tagen werden gelöscht.
  - „Neues Gespräch“ ruft `DELETE /api/assistant/history` auf. Der Button ist nur aktiv, wenn `GET /api/assistant` `has_history` meldet.
  - Ohne DB-Verbindung antwortet der Assistent ohne Verlauf.
- **Aktualität:** Werkzeugschritte früherer Fragen gehen nicht ans Modell (`_without_old_tool_steps`), und der Prompt verlangt bei jeder Frage nach Stellen oder Personen eine neue Suche. Sonst wiederholt das Modell alte Treffer.
- **Grenzen:** höchstens 4 Werkzeugrunden je Frage (`MAX_TOOL_ROUNDS`), darüber kommt ein Ersatztext. Fragen sind auf 1000 Zeichen begrenzt.
- **Modelle:**
  - Liste in `AVAILABLE_MODELS`, `AVAILABE_MODEL_NAMES` und `MODEL_CLIENTS`. Ohne `GROQ_API_KEY` werden Groq-Modelle ausgeblendet.
  - Die Modelle müssen Tool-Calling können. Getestet sind `gpt-4.1-mini`, `openai/gpt-oss-20b` und `qwen/qwen3.8-27b`.
- **Erweitern:**
  - **Neue Werkzeuge:** mit `@tool` und `@traced("<name>", as_type="tool")` versehen, in `_tools_for_session()` eintragen und im Prompt (`_system_prompt`) beschreiben.
  - **Neue Seiten oder Funktionen:** in `REACT_PAGES` (`app.py`) beschreiben. Was dort nicht steht, verneint der Assistent.
- **Hinweis:** LangGraph meldet `create_react_agent` als veraltet (Nachfolger `langchain.agents.create_agent`), entfernt wird es erst in LangGraph 2.0. `requirements.txt` ist deshalb auf `langgraph<2` begrenzt.

### Bot-Schutz

Der Assistent ist ohne Login nutzbar und kostet je Frage mindestens einen Chat-Call, dazu je Werkzeug ein Embedding und einen weiteren Chat-Call. `POST /api/assistant/ask` läuft deshalb vor jedem KI-Aufruf durch `services/assistant_guard.py`.

- **Gezählt wird je Gerät**, getrennt nach drei Schlüsseln: Geräte-ID (signiertes Session-Cookie, gesetzt von `GET /api/assistant`), Browser-Fingerprint (Header `X-Client-Fingerprint`) und eingeloggt zusätzlich die `user_id`. Es gilt der strengste Schlüssel.
- **Die IP ist kein Geräte-Schlüssel**, weil sich hinter NAT viele Nutzer eine IP teilen.
  - Sie hat nur ein großzügiges Sammellimit als Kostendeckel und wird nie gesperrt.
  - Clients ohne Geräte-ID und Fingerprint teilen sich je IP ein gedrosseltes Kontingent.

| Regel | Grenze | Reaktion |
|---|---|---|
| Burst | 3 / Minute (eingeloggt 10) | 429 |
| Tagesquota | 100 / rollierende 24 h | 429 |
| Bot-Verdacht | 1 / Minute | 429; ab 5 Ablehnungen in 10 min 1 h Sperre (403) |
| Hämmern | > 10 Anfragen in 10 s | 1 h Sperre (403) |
| IP-Sammellimit | 30 / Minute, 1000 / 24 h | 429 |

Ablehnungen liefern `{error, reason, retry_after}` plus `Retry-After`, die Startseite zeigt einen Countdown. Die Grenzwerte stehen als Konstanten in `assistant_guard.py`.

**Bot-Signale** (`services/bot_signals.py`):
- **TLS-Fingerprint passt nicht zum User-Agent.** HAProxy terminiert TLS und reicht den ClientHello als `X-TLS-*`-Header weiter. Chrome, Edge und Safari senden GREASE-Werte, Firefox `record_size_limit`. Fehlt das, ist der Browser vorgetäuscht.
- **Nicht-Browser-User-Agent** (curl, python-requests …).
- **Fehlende Browser-Header** (`Sec-Fetch-*`, `Accept-Language`, `Origin`, `Sec-CH-UA`).
- **Kein Geräte-Cookie** bzw. kein gültiger Fingerprint.

Die Proxy-Header (`X-TLS-*`, `X-Forwarded-For`) zählen nur mit korrektem `X-Proxy-Secret`. Das Protokoll liegt in `assistant_requests` (nach 2 Tagen gelöscht), die Sperren in `assistant_bans`. Aufheben lassen sich Sperren mit `DELETE FROM assistant_bans;`.

**Grenzen:**
- **Nachgebildete Browser:** curl-impersonate kann Browser-ClientHellos nachbilden.
- **Docker Desktop:** Alle lokalen Clients erscheinen mit derselben Gateway-IP.
- **Gleiche Geräte:** Baugleiche Geräte können sich einen Fingerprint teilen.
- **Ports:** Im Betrieb nur Port 8444 veröffentlichen, sonst umgehen Anfragen an 5004/5174 den TLS-Check.

## Embeddings und Matching

Jede Stelle und jeder Lebenslauf bekommt beim Speichern ein Embedding (`text-embedding-3-small`, pgvector `vector(1536)`, HNSW-Index, Cosine-Distance in SQL).

**Matching-Profil statt Rohtext:** `profile_and_embed()` (`services/match_profile_service.py`, `gpt-4.1-mini`) erzeugt erst ein einheitliches Profil, gespeichert in `match_profile`. Eingebettet wird dieses Profil:

```
Rolle / Berufsfeld / Fachkenntnisse / Werkzeuge und Technologien / Erfahrung / Ausbildung / Sprachen
```

- **Was wegfällt:** Namen, Kontaktdaten, Orte, Benefits u.ä. würden das Embedding verwässern. Leere Zeilen fallen ganz weg.
- **Fehlerfall:** Schlägt die Profil-Erzeugung fehl, bleibt der Eintrag ohne Embedding, bis `backfill_embeddings.py` es nachholt.
- **Schwellwert:** Passende Paare liegen meist bei 0,75 bis 0,88, unpassende bei 0,48 bis 0,72. `MIN_MATCH_SIMILARITY` (`models/base.py`) steht deshalb auf **0,73**.

**Harte Filter** prüft die Datenbank direkt:
- **Gültigkeit:** Für Personen zählen nur heute gültige Stellen (`valid_from`/`valid_until`). Stellenanbieter sehen die Kandidat:innen eigener Stellen auch nach Ablauf.
- **Entfernung** (Rolle `user`, Stellenliste):
  - Wählbar sind „Wohnortnähe (bis 10 km)“, bis 25, 50 oder 100 km und „umzugsbereit“ (Standard, kein Filter).
  - Gemessen wird die Luftlinie zwischen den PLZ-Mittelpunkten (`zip_distance_km()`, `within_match_radius()`, Tabelle `plz_geo` aus `db/plz_geo_de.csv`, Daten von [GeoNames](https://www.geonames.org/), CC BY 4.0).
  - Stellen ohne bekannte PLZ bleiben in der Liste. Ohne eigene PLZ ist der Filter gesperrt.

**Funktionen** (`models/job.py`, `models/resume.py`):
- `find_matching_jobs()` / `find_matching_resumes()`: Treffer ab Schwellwert, je Person die beste Version, ohne gelöschte Einträge.
- `count_active_matches()`: Zahlenkachel.
- `user_match_similarities()`: „Passt zu dir“.
- `job_match_counts()`: Kandidaten-Anzahl.
- `job_similarity()`: eine Stelle gegen ein Embedding.

**Prompt-Version und Auswertung:** Jedes Profil speichert seine Prompt-Version (`PROFILE_VERSION`, aktuell 2). Nach einer Änderung am Profil-Prompt die Version erhöhen und Folgendes ausführen:

```bash
docker compose exec app python backfill_embeddings.py [--all]   # veraltete/fehlende neu berechnen
docker compose exec app python eval_matching.py                 # Qualität prüfen, Schwellwert kontrollieren
```

`eval_matching.py` liest die fachliche Einordnung der Testdaten aus `eval/matching_labels.json` (Fachgebiet je ID, Teiltreffer). Es gibt die Ähnlichkeitsverteilung, eine Schwellentabelle und die Ausreißer aus. Neue Testdaten trägst du dort ein. Stand 2026-11-30 bei 0,73: 51 von 52 passenden Paaren erkannt, kein unpassendes darüber.

**„Warum passt das?“:** In allen Trefferlisten erzeugt ein Klick eine kurze KI-Begründung, mit „Passt“ und „Fehlt“ (je bis zu 5 Punkte).
- **Grundlage:** nur die beiden Profile, also günstig (ca. 500 Tokens).
- **Zwischenspeicher:** Die Begründung liegt in `match_explanations`, Schlüssel ist ein Hash der Profile plus `EXPLANATION_VERSION`.
- **Berechtigung:** wie bei den Trefferlisten.
- **Technik:** Endpoint `GET /api/jobs/<job_id>/match-explanation/<resume_id>`, Logik in `services/match_explanation_service.py`.

## Lebenslauf auf eine Stelle zuschneiden

Rolle `user`, Stellen-Detailseite, Feld „Lebenslauf anpassen“. Unter der gewählten Version steht deren Passung zur Stelle (`job_similarity` aus `GET /api/resumes?job_id=<id>`).

1. **Vorschau** (`POST /api/resumes/tailor/preview`): Die KI formuliert um, sortiert, gewichtet und kürzt. Neue Kenntnisse, Stationen, Zahlen oder Zeiträume verbietet der Prompt.
2. **Prüfschritt:** Ein zweiter KI-Aufruf listet Angaben ohne Beleg im Original. Sie erscheinen als Warnung und in Langfuse als Score `unsupported_claims`.
3. **Vorher/Nachher:** Ähnlichkeit von Original und Entwurf zur Stelle.
4. **Übernehmen** (`POST /api/resumes/tailor`): speichert eine neue Version (PDF + Embedding) mit `target_job_id`.

- **Matching-Regel:** Eine zugeschnittene Version zählt nur für ihre Zielstelle (`target_job_id IS NULL OR target_job_id = <Stelle>` in allen Matching-Abfragen). Die Personensuche des Assistenten ignoriert sie.
- **PDF-Sicherheit:** Das HTML kommt vom Client zurück. `write_html_as_pdf()` rendert deshalb mit einem `URLFetcher` ohne erlaubte Protokolle, externe Ressourcen werden nie abgerufen. Dafür ist WeasyPrint auf `~=70.0` festgelegt.
- **Motivationsschreiben:** Im Feld darunter schreibt die KI aus der gewählten Version ein Anschreiben, nur mit Angaben aus dem Lebenslauf (`services/cover_letter_service.py`). Jedes Schreiben wird gespeichert und lässt sich als PDF herunterladen.

## KI-Logging mit Langfuse

Ein Trace entspricht einem fachlichen Vorgang, darunter stehen die Schritte mit Prompt, Antwort, Modell, Tokens, Kosten und Latenz (Python-SDK v5).

- **`services/tracing.py`:** richtet den Client ein (inkl. Masking) und stellt `@traced(name, as_type=..., feature=...)` bereit. Die äußerste `@traced`-Funktion wird zur Root-Observation. Input und Output setzt die Funktion selbst per `update_observation()`, Argumente werden nicht automatisch erfasst.
- **`services/ai_clients.py`:** erzeugt die Clients über `langfuse.openai.OpenAI`. Jeder Chat- oder Embedding-Aufruf wird dadurch automatisch zur Generation. Der Wrapper patcht das SDK global und erfasst so auch die ChatOpenAI-Aufrufe des Assistenten. Ein zusätzlicher LangChain-Callback würde alles doppelt melden.
- **Trace-Attribute** aus der Session: `user_id`, `user_role`, ein Tag je Feature, beim Assistenten die Geräte-ID als `session_id`.

| Trace (Root) | Tag | Schritte darunter |
|---|---|---|
| `answer-assistant-question` (agent) | `assistant` | Generation `assistant` je Modellaufruf; Werkzeuge `search_jobs` / `get_job_details` / `search_resumes` (tool) mit `embedding` und `retrieve-jobs` / `retrieve-resumes` |
| `tailor-resume-preview` | `resume` | `resume_tailor`, `check-unsupported-claims` mit `resume_tailor_check`, `build-match-profile` |
| `save-tailored-resume`, `generate-resume`, `upload-resume` | `resume` | `build-match-profile`, bei `generate-resume` vorher `resume_generate` |
| `draft-cover-letter` | `cover-letter` | `cover_letter` |
| `explain-match` | `matching` | `match_explanation` (entfällt bei Cache-Treffer) |
| `build-match-profile` | `matching` | `match_profile_job` / `match_profile_resume`, `embedding` |
| `extract-joboffer-upload` / `generate-joboffer` | `job` | `joboffer_extract` / `joboffer_generate`, `embedding` |

- **Generation-Namen** entsprechen dem Token-Log (`services/ai_usage.py`) und sollten stabil bleiben, weil Filter und Dashboards daran hängen.
- **Versionen:** `build-match-profile` trägt `PROFILE_VERSION`, `explain-match` trägt `EXPLANATION_VERSION`.
- **Fehler** markieren die Observation als `ERROR` bzw. `WARNING`.
- **Kurzlebige Skripte** rufen vor dem Beenden `get_client().flush()` auf.
- **Neue KI-Aufrufe:** Client aus `ai_clients.py` verwenden, einen `name=` setzen, die Service-Funktion mit `@traced(...)` versehen (verb-first, kebab-case) und Input/Output knapp halten.

## Datenschutz: Maskierung personenbezogener Daten

`services/pii_masking.py` maskiert, was die App selbst protokolliert: Span-Attribute vor dem Export an Langfuse, Score-Kommentare und jede Log-Zeile (globale `LogRecordFactory`, `install_log_masking()` in `app.py`).

| Daten | Ersetzung | Erkennung |
|---|---|---|
| Namen registrierter Nutzer | `<NAME>` | Liste aus `users` („Vorname Nachname“, „Nachname, Vorname“, Nachname ab 3 Zeichen), Cache 5 min, nach Nutzeränderung sofort erneuert |
| Straße + Hausnummer (samt folgender PLZ/Ort) | `<ADRESSE>` | Regex |
| Geburtsdatum mit Kennzeichnung (`geb.`, `Geburtsdatum:` …) | `<GEBURTSDATUM>` | Regex |
| E-Mail, Telefon, IBAN | `<E-MAIL>`, `<TELEFON>`, `<IBAN>` | Regex |
| Öffentliche IP-Adressen | IPv4 letztes Oktett `0`, IPv6 `/48` | Regex + `ipaddress` |

Langfuse serialisiert JSON mit `ensure_ascii`, aus „Müller“ wird also `Müller`. Der Hook parst JSON-Werte deshalb vor dem Maskieren.

**Nicht maskiert:**
- **KI-Anbieter:** OpenAI und Groq bekommen weiterhin Klartext, denn Anschreiben und Lebenslauf brauchen Namen und Anschrift.
- **DB-Inhalte:** darunter die IPs in `assistant_requests` und der Gesprächsverlauf (Tabellen `checkpoints*`, nach 7 Tagen gelöscht).
- **Unkritische Angaben:** `short_name`, Firmennamen, Stellenorte ohne Straße, Daten im Werdegang und interne IPs.

**Grenze:** Namen, die nicht in `users` stehen (z.B. Ansprechpartner in Stellenanzeigen), werden nicht erkannt. Ältere Traces lassen sich nur in Langfuse selbst löschen. Neue Regeln mit Beispielen in `tests/test_pii_masking.py` absichern.
