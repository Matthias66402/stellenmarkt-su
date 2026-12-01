# stellenmarkt-su

Abgeleitet von `AiProject`. Läuft parallel dazu mit eigenen Container-Namen (`stellenmarkt_*`) und Host-Ports: Oberfläche `https://localhost:8444`, Vite `5174`, API `5004`, Postgres laut `DB_PORT` in `.env`.

Generative-AI-Testprojekt: eine React-SPA (`frontend/`) zur Verwaltung von Stellenanbietern (Kunden), Stellenangeboten und Nutzern, mit einem integrierten KI-Assistenten, der Fragen zur Website, Stellenbewerbung und Stellenveröffentlichung beantwortet. Das Backend ist eine Flask-JSON-API (`api/`) inkl. interaktiver [Swagger/OpenAPI-Dokumentation](#api-dokumentation-swagger--openapi). Die Website ist noch im Aufbau, Struktur und Funktionsumfang können sich häufig ändern.

Flask liefert **keine eigenen Seiten** mehr aus — nur noch JSON (`/api/*`) sowie einige Datei-Auslieferungsrouten für hochgeladene/generierte PDFs (`/tools/resume/<datei>`, `/tools/joboffer/<datei>`, `/resumes/<id>/file`, `/jobs/extract-upload`). Die komplette Oberfläche läuft über React.

## Funktionen

- **KI-Assistent** (React-Startseite `/`): beantwortet Fragen zur Website über wählbare KI-Modelle, als [LangGraph](https://langchain-ai.github.io/langgraph/)-Agent mit Werkzeugen (Stellen suchen, Stellendetails, Personensuche nur für Admins/Stellenanbieter) und Gesprächsverlauf - siehe [KI-Assistent: Werkzeuge und Gedächtnis](#ki-assistent-werkzeuge-und-gedächtnis). Der System-Prompt bekommt bei jeder Anfrage automatisch die aktuelle React-Seitenliste mitgegeben (`build_site_map()` in `app.py`), damit der Assistent nichts über nicht existierende Funktionen erfindet. Modell-Logik zentral in `services/assistant_service.py` (`ask_assistant()`).
  - Modelle über [Groq](https://groq.com/) — **optional**: ohne `GROQ_API_KEY` werden diese Modelle automatisch ausgeblendet.
  - Modelle über [OpenAI](https://platform.openai.com/) — `OPENAI_API_KEY` ist Pflicht, da auch die Embeddings darüber laufen.
- **Login/Registrierung** (`/login`, `/register`): Nutzer registrieren sich (immer mit Rolle `user`), melden sich an/ab; Passwörter gehasht (Werkzeug), Session-Cookie-Auth. Nicht eingeloggte Besucher sehen das Login-Formular auch auf der Startseite. Passwortfelder lassen sich per Augen-Button einblenden (`frontend/src/components/PasswordInput.jsx`).
- **Rollen**: `user` (Standard), `customer`, `admin` (`models/user.py`, `ROLES`). `admin` hat vollen Schreibzugriff. `customer`-Nutzer sind über `users.customer_id` genau einem Stellenanbieter zugeordnet und dürfen dadurch **nur ihre eigenen** Stellenangebote und ihren eigenen Stellenanbieter-Datensatz bearbeiten.
- **Nutzerverwaltung** (`/users`, nur `admin`, lesend auch `customer`): anlegen, bearbeiten, Rolle zuweisen, Stellenanbieter-Zuordnung bei Rolle `customer`. Die Detailseite zeigt links die Nutzerdaten, rechts die Lebensläufe (zugeschnittene Versionen mit „Angepasst für …“). Kein Löschen — dafür gibt es keine Funktion.
- **Eigener Lebenslauf** (`/resumes`, Rolle `user`): aktuellster Lebenslauf eingebettet (PDF) bzw. als Download; Selectbox für ältere Versionen (zugeschnittene als „… · angepasst für {Position}“); Löschen; passende Stellenangebote zur gewählten Version. Neuen Lebenslauf per KI **generieren** (echter Name, Wohnort nur bei hinterlegter PLZ+Stadt) oder eigene Datei **hochladen** (Dropzone, PDF/.docx/.odt, Text via `document_extraction.py` ausgelesen und vektorisiert).
- **Lebenslauf auf eine Stelle zuschneiden** (Rolle `user`, Stellen-Detailseite): siehe [eigener Abschnitt](#lebenslauf-auf-eine-stelle-zuschneiden).
- **Stellenangebote** (`/jobs`): Stellenanzeigen mit Gültigkeitszeitraum, PLZ/Stadt, Stellenanbieter-Zuordnung; paginierte Liste mit Suche und Status-Chips (Aktiv, Läuft bald ab, Abgelaufen, Geplant).
  - `admin`: anlegen/bearbeiten/löschen für jeden Stellenanbieter. `customer`-Nutzer: nur für den eigenen (serverseitig erzwungen). Alle anderen: nur Lesemodus.
  - **Such-Filter** über der Liste: Suche (Position), „Anzeigen“ je Rolle (`?scope=…`, z.B. „Passende Stellenangebote“ für `user`, „Eigene Stellenangebote“ für `customer`) und für Rolle `user` zusätzlich „Entfernung“ um die eigene PLZ (`?distance=…`, siehe [Harte Filter](#harte-filter-gültigkeit-und-entfernung)). Bei drei Feldern stehen sie ab 900 px Breite in einer Zeile (`.form-grid.cols-3`).
  - Optionaler Dokumenten-Upload (PDF/.docx/.odt) beim Anlegen (`/jobs/extract-upload`): KI fasst Inhalt zusammen und befüllt Position/PLZ/Stadt.
  - **Matching-Markierung in der Liste**: Für Rolle `user` sind Stellen hervorgehoben und mit „Passt zu dir · NN %“ markiert, wenn ein eigener Lebenslauf ab `MIN_MATCH_SIMILARITY` passt und die Stelle heute gültig ist (`my_match` in `/api/jobs`, `db.user_match_similarities()`). Für Rolle `customer` zeigen die eigenen Stellen „N passende Kandidat:innen“ (`match_count`, `db.job_match_counts()`) — auch in der Stellenliste auf der eigenen Stellenanbieter-Seite.
  - **Detailseite** (`/jobs/<id>/edit`): Kopf mit Position, Stellenanbieter, Ort, Status und Aktionen; links die Stellendaten (Formular oder Leseansicht), rechts „Passende Kandidat:innen“ (Admins und eigener Stellenanbieter, zugeschnittene Versionen mit Chip „angepasst“) bzw. für Rolle `user` das Feld „Lebenslauf anpassen“.
- **Stellenanbieter** (`/customers`): Kunden (Unternehmen) mit Adresse, paginierte Liste mit Suche. Die Detailseite zeigt links die Unternehmensdaten und rechts alle Stellenangebote des Anbieters mit Suchfeld und Pager.
  - `admin`: anlegen/bearbeiten/löschen. `customer`-Nutzer: nur der eigene Datensatz bearbeiten. Alle anderen: nur Lesemodus.
- **Tools** (nur `admin`, im Konto-Menü oben rechts): lässt die KI Inhalte als HTML formulieren und rendert sie per WeasyPrint zu PDF.
  - **Lebenslauf generieren** (`/tools/resume`): Nutzer per Selectbox wählen, PDF wird unter `resumes` gespeichert.
  - **Stellenangebot generieren** (`/tools/joboffer`): Stellenanbieter per Selectbox wählen, legt automatisch einen passenden Eintrag unter `/jobs` an.
  - ⚠️ Läuft nur, wo WeasyPrints native Abhängigkeiten (Pango/Cairo) vorhanden sind — siehe [WeasyPrint unter Windows](#weasyprint-unter-windows). Im Docker-Image bereits eingerichtet.

### Löschen = Deaktivieren

„Löschen" bei Stellenangeboten, Stellenanbietern und Lebensläufen entfernt die Datenbankzeile **nicht** wirklich, sondern setzt nur ein `deleted`-Flag (`jobs`, `customers`, `resumes`, Migration in `db/db_init.py`). Alle Listen-/Detail-Abfragen (`models/job.py`, `models/customer.py`, `models/resume.py`) blenden `deleted = true`-Zeilen konsequent aus — für Nutzer:innen unterscheidet sich das nicht von einem echten Löschen, verhindert aber z.B. Fremdschlüssel-Probleme (ein Stellenanbieter mit bestehenden Stellenangeboten lässt sich so problemlos "löschen"). Es gibt aktuell **keine** Oberfläche zum Wiederherstellen — dafür müsste das Flag direkt in der Datenbank zurückgesetzt werden. Im React-Frontend fragt vor dem Löschen ein Modal-Dialog nach (`frontend/src/components/ConfirmProvider.jsx`) statt des Browser-`confirm()`.

### Detailseiten-Layout

Die Detailseiten von Stelle, Stellenanbieter und Nutzer folgen einem gemeinsamen Aufbau: Kopf mit Zurück-Link, Titel, Meta-Zeile und Aktionen (`frontend/src/components/DetailHeader.jsx`), darunter links eine Daten-Karte und rechts eine Seitenspalte (`.detail-layout`/`.detail-main`/`.detail-aside` in `static/style.css`). Unter ca. 940 px Breite rutscht die Seitenspalte unter die Daten. Listen unter den Detailansichten gibt es nicht mehr.

### Einträge pro Seite

Zentral in `frontend/src/config.js`:

| Konstante | Wirkung |
|---|---|
| `DEFAULT_PER_PAGE` | Startwert der großen Listen (Stellenangebote, Stellenanbieter); dort per „Einträge pro Seite“ änderbar. Sollte eine der Backend-Optionen sein, sonst zeigt das Auswahlfeld keinen passenden Eintrag |
| `SIDE_PANEL_PER_PAGE` | Einträge pro Seite in Seitenspalten (z.B. Stellen eines Stellenanbieters), ohne Auswahl |

Das Backend akzeptiert `per_page` von 1 bis zur größten Option aus `JOBS_PER_PAGE_OPTIONS` (`api/jobs.py`, 100) bzw. `CUSTOMERS_PER_PAGE_OPTIONS` (`api/customers.py`, 50) und ersetzt alles andere durch seinen Standardwert. Die Optionslisten bestimmen nur noch die Auswahl im Pager. `/api/jobs` liefert zusätzlich `total` (Anzahl der Treffer).

## Bot-Schutz des KI-Assistenten

Der Assistent auf der Startseite ist ohne Login nutzbar und kostet pro Frage mindestens einen Chat-Call, je genutztem Werkzeug ein Embedding und einen weiteren Chat-Call (höchstens `MAX_TOOL_ROUNDS` Werkzeugrunden). `POST /api/assistant/ask` läuft deshalb vor jedem KI-Aufruf durch `services/assistant_guard.py` (`check()`).

**Gezählt wird pro Nutzergerät**, getrennt je Schlüssel: Geräte-ID (im signierten Flask-Session-Cookie, gesetzt von `GET /api/assistant` beim Laden der Startseite, überlebt das Abmelden), Browser-Fingerprint (Header `X-Client-Fingerprint`, SHA-256 aus `frontend/src/api/fingerprint.js`) und eingeloggt zusätzlich die `user_id`. Es gilt der strengste Schlüssel — wer Cookies löscht, hängt weiter am Fingerprint.

**Die IP ist bewusst kein Geräte-Schlüssel**: Hinter NAT (Firmennetz, Mobilfunk, Docker-Desktop-Gateway) teilen sich viele Nutzer eine IP. Erreicht ein Gerät sein Limit oder wird gesperrt, betrifft das nur dieses Gerät, nicht alle Nutzer derselben IP. Die IP hat nur ein großzügiges Sammellimit als Kostendeckel gegen Bots, die Cookie und Fingerprint ständig wechseln, und wird nie gesperrt. Clients ganz ohne Geräte-ID und Fingerprint (praktisch nur Bots) teilen sich pro IP ein gemeinsames, gedrosseltes Kontingent, das echte Browser nicht berührt.

| Regel | Grenze | Reaktion |
|---|---|---|
| Burst | 3 / Minute (eingeloggt 10) | 429 „Limit erreicht, bitte später erneut versuchen“ |
| Tagesquota | 100 / rollierende 24 h | 429 |
| Bot-Verdacht (siehe unten) | 1 / Minute | 429; ab 5 Ablehnungen in 10 min → 1 h Sperre des Geräts (403) |
| Hämmern | > 10 Anfragen (auch abgelehnte) in 10 s je Gerät | 1 h Sperre des Geräts (403) |
| IP-Sammellimit (alle Geräte einer IP) | 30 / Minute, 1000 / 24 h | 429 |

Antworten bei Ablehnung: `{error, reason, retry_after}` plus `Retry-After`-Header; die Startseite zeigt eine Hinweis-Karte mit Countdown und sperrt bis dahin den Absenden-Button. Zusätzlich sind Fragen auf 1000 Zeichen begrenzt. Grenzwerte als Konstanten oben in `services/assistant_guard.py`.

**Bot-Signale** (`services/bot_signals.py`):
- **TLS-Fingerprint passt nicht zum User-Agent**: Flask sieht keinen TLS-Handshake, daher terminiert ein HAProxy-Container (`proxy/haproxy.cfg`) TLS unter `https://localhost:8444` und reicht den ClientHello als `X-TLS-*`-Header weiter. Chrome/Edge/Safari senden immer GREASE-Werte (Chrome zusätzlich ALPN `h2`), Firefox die Extension `record_size_limit` — fehlt das bei passendem User-Agent, ist der Browser vorgetäuscht (typisch: Python/curl/Go mit kopiertem Chrome-UA).
- Nicht-Browser-User-Agent (curl, python-requests, …).
- Fehlende Browser-Header (`Sec-Fetch-*`, `Accept-Language`, `Origin`, bei Chromium `Sec-CH-UA`) — greift auch ohne Proxy.
- Kein Geräte-Cookie (Seite nie geladen) bzw. kein gültiger Fingerprint.

Die X-TLS-*/X-Forwarded-For-Header wertet Flask nur aus, wenn `X-Proxy-Secret` dem `PROXY_SHARED_SECRET` aus `.env` entspricht — direkt an die App (Docker: Port 5004) gefälschte Header werden ignoriert.

Protokoll und Sperren liegen in den Tabellen `assistant_requests` (jede Anfrage inkl. Grund, nach 2 Tagen gelöscht) und `assistant_bans`. Sperre manuell aufheben: `DELETE FROM assistant_bans;`.

**Grenzen:** Werkzeuge wie curl-impersonate können echte Browser-ClientHellos nachbilden; der Fingerprint lässt sich mit Aufwand variieren. Unter Docker Desktop (Windows/macOS) sehen App und Proxy alle Clients mit derselben Gateway-IP (z.B. `172.19.0.1`) — das IP-Sammellimit gilt dort also für alle lokalen Clients gemeinsam. Baugleiche Geräte mit identischem Browser (z.B. einheitliche Firmenrechner) können denselben Fingerprint haben und teilen sich dann dessen Limit. Im Betrieb nur den Proxy-Port (8444) veröffentlichen, sonst umgehen Anfragen an 5004/5174 den TLS-Check (die übrigen Signale greifen dort weiterhin).

## Lebenslauf auf eine Stelle zuschneiden

Nutzer mit Rolle `user` können auf der Stellen-Detailseite (rechte Spalte „Lebenslauf anpassen“) eine eigene Lebenslauf-Version per KI auf genau diese Stelle zuschneiden lassen — ohne etwas zu erfinden. Unter der gewählten Ausgangsversion zeigt das Panel deren Passung zur Stelle (Prozent, Balken) samt „Warum passt das?“; die Werte liefert `GET /api/resumes?job_id=<id>` als `job_similarity` je Version.

1. **Vorschau** (`POST /api/resumes/tailor/preview`, `{resume_id, job_id}`): `services/resume_tailoring_service.py` (`draft_tailored_resume()`) lässt die KI den Lebenslauf umformulieren, umsortieren, gewichten und kürzen. Der Prompt verbietet neue Kenntnisse, Stationen, Abschlüsse, Zertifikate, Zahlen und Zeiträume.
2. **Prüfschritt**: Ein zweiter KI-Aufruf (JSON-Antwort) vergleicht Entwurf und Original und listet Angaben ohne Beleg im Original. Sie erscheinen in der Vorschau als Warnung.
3. **Vorher/Nachher**: Ähnlichkeit von Original und Entwurf zur Stelle (`db.job_similarity()`).
4. **Übernehmen** (`POST /api/resumes/tailor`, `{job_id, content}`): speichert den Entwurf als neue Version (PDF + Embedding) mit `resumes.target_job_id`. Erst hier wird etwas gespeichert; „Verwerfen“ verwirft den Entwurf.

Beide Endpunkte prüfen Anmeldung und Rolle `user`; die Vorschau zusätzlich, dass der Lebenslauf dem Nutzer gehört. Verbrauch je Entwurf ca. 3.000 Tokens (Zuschnitt + Prüfung mit `DEFAULT_MODEL`, aktuell `gpt-4.1-mini`) plus ein Embedding.

**Matching-Regel:** Eine zugeschnittene Version (`target_job_id` gesetzt) zählt **nur für ihre Zielstelle**, damit sie das Matching anderer Stellen nicht verzerrt. Alle Matching-Abfragen beachten deshalb `target_job_id IS NULL OR target_job_id = <Stelle>` (`find_matching_resumes(job_id=…)`, `count_active_matches`, `user_match_similarities`, `job_match_counts`). Die Kandidatensuche des KI-Assistenten berücksichtigt zugeschnittene Versionen nicht. Auf `/resumes` zeigt eine zugeschnittene Version nur ihre Zielstelle als Treffer.

**PDF-Sicherheit:** Das HTML zum Speichern kommt vom Client zurück. `write_html_as_pdf()` (`services/pdf_service.py`) rendert deshalb mit einem WeasyPrint-`URLFetcher` ohne erlaubte Protokolle, d.h. externe Ressourcen (`http`, `file:` …) werden nie abgerufen. Dafür ist WeasyPrint in `requirements.txt` auf `~=70.0` festgelegt.

## API-Dokumentation (Swagger / OpenAPI)

Alle `/api/*`-Endpunkte sind über [Swagger UI](https://swagger.io/tools/swagger-ui/) ([flasgger](https://github.com/flasgger/flasgger)) interaktiv dokumentiert und direkt im Browser testbar:

- **UI**: `http://localhost:5004/apidocs/` (Docker; lokal ohne Docker Port 5003)
- **Rohe OpenAPI-Spec**: `http://localhost:5004/apispec.json`

Auth läuft über das Flask-Session-Cookie: Endpoint `POST /api/auth/login` in Swagger UI mit „Try it out" ausführen (setzt das Cookie im Browser), danach funktionieren auch geschützte Endpunkte, solange `/apidocs/` und die App unter derselben Origin geöffnet sind. Die eigentlichen Parameter-/Response-Beschreibungen stehen als YAML-Docstrings direkt bei den jeweiligen Routen in `api/*.py`; die Konfiguration (Titel, Security-Definition fürs Session-Cookie, gemeinsame Error-/Success-Schemas) sitzt in `app.py`. Klassische Datei-Auslieferungsrouten (`/tools/resume/<datei>` etc.) tauchen bewusst **nicht** in der Spec auf (`rule_filter` beschränkt sie auf `/api/*`).

## Embeddings und Matching

Jeder Job und jeder Lebenslauf bekommt beim Anlegen/Ändern automatisch ein OpenAI-Embedding (`text-embedding-3-small`), gespeichert als [pgvector](https://github.com/pgvector/pgvector) `vector(1536)`. Die Ähnlichkeitssuche läuft nativ in SQL über Cosine-Distance, indiziert per HNSW-Index.

### Matching-Profil statt Rohtext

Eingebettet wird nicht der Rohtext, sondern ein KI-erzeugtes **Matching-Profil** (`services/match_profile_service.py`, `profile_and_embed()`, Modell `gpt-4.1-mini`, Spalte `match_profile` in `jobs`/`resumes`). Stellenangebote und Lebensläufe bekommen dasselbe Format:

```
Rolle: …
Berufsfeld: …
Fachkenntnisse: …
Werkzeuge und Technologien: …
Erfahrung: …
Ausbildung: …
Sprachen: …
```

Namen, Kontaktdaten, Orte, Hobbys, Firmenbeschreibungen, Benefits u.ä. lässt das Profil bewusst weg. Sie würden das Embedding sonst verwässern. Zeilen ohne Angabe fallen ganz weg, da Füllzeilen wie „keine Angabe“ unpassende Profile einander ähnlicher machen. Schlägt die Profil-Erzeugung fehl, bleibt der Eintrag ohne Embedding (kein Rückfall auf Rohtext, der nicht vergleichbar wäre), bis `backfill_embeddings.py` ihn nachholt. Beim Bearbeiten einer Stelle wird das Profil nur neu erzeugt, wenn sich Position oder Beschreibung geändert haben oder das Profil von einem älteren Prompt-Stand stammt.

Ergebnis auf den Testdaten (462 Paare, Stand 2026-11-30): Fachlich passende Paare liegen meist bei 0,75–0,88 (Median 0,81), unpassende bei 0,48–0,72 (Median 0,61). Bei Rohtext-Embeddings überlappten beide Bereiche (passend ab 0,40, unpassend bis 0,60). Das gemeinsame Format hebt alle Werte an, deshalb liegt `MIN_MATCH_SIMILARITY` (`models/base.py`) bei **0,73**, knapp über dem höchsten unpassenden Paar. Nach Änderungen am Profil-Prompt alle Profile neu berechnen und den Schwellwert neu prüfen.

### Harte Filter: Gültigkeit und Entfernung

Was sich nicht sinnvoll per Embedding vergleichen lässt, prüft die Datenbank direkt:

- **Gültigkeit**: Im Matching aus Sicht der Person (passende Stellen auf `/resumes`, „Passt zu dir“, Filter „Passende Stellenangebote“, Zahlenkachel) zählen nur heute gültige Stellen (`valid_from`/`valid_until`). Stellenanbieter sehen für ihre eigenen Stellen die Kandidat:innen auch nach Ablauf weiter. Auch der KI-Assistent schlägt nur gültige Stellen vor.
- **Entfernung**: Rolle `user` wählt in der Stellenangebote-Liste neben Suche und „Anzeigen“ eine Entfernung um die PLZ aus dem eigenen Profil: „Wohnortnähe (bis 10 km)“, „bis 25 
- 
- km“, „bis 50 km“, „bis 100 km“ oder „umzugsbereit“. „umzugsbereit“ ist die Voreinstellung und filtert nicht nach Entfernung. Die Auswahl steht in der URL (`?distance=near|25|50|100`), geht als Parameter `distance` an `GET /api/jobs` (Kilometer in `DISTANCE_KM`, `api/jobs.py`, Beschriftungen in `DISTANCE_OPTIONS`, `frontend/src/config.js`) und lässt sich mit „Passende Stellenangebote“ kombinieren. Ohne hinterlegte PLZ ist sie gesperrt. Gemessen wird die Luftlinie zwischen den PLZ-Mittelpunkten. Die SQL-Funktionen `zip_distance_km()` und `within_match_radius()` legt `db/db_init.py` an, die Koordinaten kommen aus `db/plz_geo_de.csv` (Tabelle `plz_geo`). Stellen ohne bzw. mit unbekannter PLZ bleiben in der Liste. Das übrige Matching (Kandidat:innen, Treffer auf `/resumes`, Zahlenkachel) filtert nicht nach Entfernung.

PLZ-Koordinaten: [GeoNames](https://www.geonames.org/) (`DE.zip` von download.geonames.org/export/zip/), Lizenz [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Je PLZ ist der Mittelwert aller GeoNames-Einträge gespeichert.

### Matching-Funktionen

`db.find_matching_jobs()` / `db.find_matching_resumes()` liefern die ähnlichsten Einträge ab `MIN_MATCH_SIMILARITY`. Sie sind die Grundlage für das Matching zwischen Kandidat und Stellenangebot (angezeigt auf `/resumes` bzw. `/jobs/<id>/edit`). Deaktivierte (gelöschte) Jobs/Lebensläufe fließen nicht mit ein, pro Person zählt die ähnlichste Version. Weitere Matching-Funktionen in `models/job.py`: `count_active_matches()` (Zahlenkachel), `user_match_similarities()` (Markierung „Passt zu dir“), `job_match_counts()` (Kandidaten-Anzahl für Stellenanbieter), `job_similarity()` (eine Stelle gegen ein Embedding). Für zugeschnittene Lebensläufe gilt die [Matching-Regel](#lebenslauf-auf-eine-stelle-zuschneiden).

### Prompt-Version, Backfill und Auswertung

Jedes Profil speichert den Prompt-Stand, mit dem es erzeugt wurde (`match_profile_version`, Konstante `PROFILE_VERSION` in `services/match_profile_service.py`, aktuell 2). Wer den Profil-Prompt ändert, erhöht `PROFILE_VERSION`. `backfill_embeddings.py` berechnet dann alle Einträge mit älterer Version neu, außerdem alle, denen Profil oder Embedding fehlt. Mit `--all` berechnet es alles neu. Beim Bearbeiten einer Stelle wird ein veraltetes Profil ebenfalls neu erzeugt.

```bash
docker compose exec app python backfill_embeddings.py [--all]
```

`eval_matching.py` prüft danach, ob das Matching besser oder schlechter geworden ist. Grundlage ist die fachliche Einordnung der Testdaten in `eval/matching_labels.json`: ein Fachgebiet je Stellen- und Lebenslauf-ID plus die Liste der Teiltreffer. Ausgegeben werden die Verteilung der Ähnlichkeit für passende, teilweise passende und unpassende Paare, eine Tabelle über die Schwellen 0,60 bis 0,85, die niedrigste Schwelle ohne unpassende Treffer und die Ausreißer bei der aktuellen `MIN_MATCH_SIMILARITY`. Das Skript liest nur. Neue Testdaten werden in der JSON-Datei ergänzt, nicht eingeordnete IDs meldet das Skript.

```bash
docker compose exec app python eval_matching.py
```

Stand 2026-11-30 bei 0,73: 51 von 52 passenden Paaren erkannt, kein unpassendes darüber (höchstes bei 0,724). Nicht erkannt wird nur Stelle 5 (IT-Fachanwendungen) ↔ Systemadministrator-Lebenslauf 33 mit 0,698. Mit den neu eingeordneten Testdaten (Stellen 19–24, Lebensläufe 22, 24, 28–31) lagen bei der vorherigen Schwelle 0,71 vier unpassende Paare darüber (0,713–0,724, z.B. Bürokauffrau ↔ Netzwerkadministrator, DevOps-Stelle ↔ Personalmanagerin), deshalb die Anhebung. Das frühere Fachgebiet `it` ist in `it-betrieb` (Stellen 5 und 18) und `software` aufgeteilt; Softwareentwickler-Lebensläufe gelten für IT-Betriebsstellen nur als teilweise passend. Umgekehrt gelten Systemadministratoren für Softwarestellen als teilweise passend (wegen der DevOps-Stelle 23, die zwischen beiden Bereichen liegt). `it-betrieb` ist mit Lebenslauf 33 (Systemadministrator, Testnutzer ToBr) abgedeckt.

### Begründung pro Treffer („Warum passt das?“)

In den Trefferlisten („Passende Kandidat:innen“ auf `/jobs/<id>/edit`, „Passende Stellenangebote“ auf `/resumes`, „Passende Stelle“ auf der Kandidatenseite `/users/<id>/edit?job=<job_id>`, erreicht über „Passende Kandidat:innen“) klappt „Warum passt das?“ unter jedem Treffer eine kurze KI-Begründung auf: ein Satz, „Passt“ (bis zu 5 Übereinstimmungen) und „Fehlt“ (bis zu 5 Anforderungen der Stelle, die der Lebenslauf nicht abdeckt). Komponente `frontend/src/components/MatchExplanation.jsx`, Endpoint `GET /api/jobs/<job_id>/match-explanation/<resume_id>`, Logik in `services/match_explanation_service.py`.

- **Erst beim Klick** wird die KI aufgerufen, nicht schon beim Laden der Seite. Grundlage sind nur die beiden Matching-Profile, das ist günstig (ca. 500 Tokens, `gpt-4.1-mini`).
- **Zwischenspeicher**: Tabelle `match_explanations`, je Stelle × Lebenslauf-Version. Der Schlüssel `profiles_hash` umfasst beide Profile und `EXPLANATION_VERSION`. Ändert sich ein Profil oder der Begründungs-Prompt, wird die Begründung neu erzeugt, sonst kommt sie ohne KI-Aufruf aus der Datenbank.
- **Berechtigung** wie bei den Trefferlisten: Admins, der Stellenanbieter der Stelle und die Person, der der Lebenslauf gehört.

## KI-Logging mit Langfuse

Alle KI-Vorgänge werden an [Langfuse](https://langfuse.com/) gemeldet (Python-SDK v5, `langfuse>=5.2,<6`). **Ein Trace = ein fachlicher Vorgang** (eine Frage an den Assistenten, ein Zuschneiden, ...), darunter die einzelnen Schritte mit Prompt, Antwort, Modell, Tokens, Kosten und Latenz.

**Aufbau:**
- `services/tracing.py` richtet den Langfuse-Client ein (inkl. Masking, s.u.) und stellt den Decorator `@traced(name, as_type=..., feature=...)` bereit. Er macht eine Service-Funktion zur Observation; ist sie die äußerste, wird sie Root-Observation eines neuen Traces. Argumente/Rückgabewerte werden **nicht** automatisch erfasst (OpenAI-Client, Logger, Embeddings ...) - die Funktion setzt Input/Output gezielt per `update_observation()`.
- `services/ai_clients.py` importiert zuerst `services.tracing` und erzeugt dann die Clients über den Langfuse-Drop-in `langfuse.openai.OpenAI`. Jeder `chat.completions`-/`embeddings`-Aufruf wird dadurch automatisch zur Generation bzw. zum Embedding unter der aktuellen Observation. Groq läuft über dieselbe Klasse mit Groqs OpenAI-kompatiblem Endpunkt.
- Trace-Attribute kommen aus der Flask-Session: `user_id`, Metadata `user_role`, ein Tag je Feature und beim Assistenten die Geräte-ID als `session_id` (alle Fragen eines Besuchers unter „Sessions“, auch ohne Login).

| Trace (Root) | Tag | Schritte darunter |
|---|---|---|
| `answer-assistant-question` (chain) | `assistant` | `embedding`, `retrieve-jobs` / `retrieve-resumes` (retriever), Generation `assistant` |
| `tailor-resume-preview` (chain) | `resume` | Generation `resume_tailor`, `check-unsupported-claims` (evaluator) mit Generation `resume_tailor_check`, `build-match-profile` |
| `save-tailored-resume`, `generate-resume` (chain), `upload-resume` | `resume` | `build-match-profile`, bei `generate-resume` vorher Generation `resume_generate` |
| `draft-cover-letter` | `cover-letter` | Generation `cover_letter` |
| `explain-match` | `matching` | Generation `match_explanation` (fehlt bei Cache-Treffer, Metadata `cached`) |
| `build-match-profile` (chain) | `matching` | Generation `match_profile_job` / `match_profile_resume`, `embedding` - eigener Trace beim Anlegen/Bearbeiten einer Stelle und je Eintrag in `backfill_embeddings.py` |
| `extract-joboffer-upload` | `job` | Generation `joboffer_extract` |
| `generate-joboffer` (chain) | `job` | Generation `joboffer_generate`, `embedding` |

Die Generation-Namen (`name=` am Aufruf) entsprechen denen im Token-Log von `services/ai_usage.py` und sollten stabil bleiben - Filter, Dashboards und Evaluatoren in Langfuse hängen daran. `build-match-profile` trägt die Prompt-Version (`PROFILE_VERSION`) als `version`, `explain-match` entsprechend `EXPLANATION_VERSION`.

**Score:** `tailor-resume-preview` bekommt den Score `unsupported_claims` (Anzahl der vom Prüfschritt gefundenen unbelegten Angaben, 0 = alles belegt; die Angaben selbst im Kommentar). Damit lässt sich in Langfuse verfolgen, wie oft das Zuschneiden etwas erfindet.

**Fehler:** Exceptions markieren die Observation automatisch als `ERROR`. Abgefangene API-Fehler, bei denen der Nutzer einen Ersatztext bekommt (Assistent), sowie fehlgeschlagene Matching-Profile werden explizit als `ERROR`/`WARNING` vermerkt - in Langfuse nach Level filterbar.

**Masking:** Personenbezogene Daten werden vor dem Versand an Langfuse ersetzt (`mask_otel_spans` in `services/tracing.py`, greift auch auf die Prompts/Antworten des OpenAI-Wrappers; Regeln in `services/pii_masking.py`), siehe [Datenschutz: Maskierung personenbezogener Daten](#datenschutz-maskierung-personenbezogener-daten).

## Datenschutz: Maskierung personenbezogener Daten

`services/pii_masking.py` maskiert alles, was die App selbst protokolliert: Span-Attribute vor dem Export an Langfuse, den Kommentar von Scores sowie jede Log-Zeile (globale `LogRecordFactory`, eingerichtet in `app.py` per `install_log_masking()` - gilt auch für werkzeug-Access-Logs).

| Daten | Ersetzung | Erkennung |
|---|---|---|
| Namen registrierter Nutzer | `<NAME>` | Ersetzungsliste aus `users` ("Vorname Nachname", "Nachname, Vorname", Nachname allein ab 3 Zeichen), Cache 5 min, sofort erneuert nach Anlegen/Ändern eines Nutzers |
| Straße + Hausnummer (samt direkt folgender PLZ/Ort) | `<ADRESSE>` | Regex |
| Geburtsdatum mit Kennzeichnung (`geb.`, `Geburtsdatum:` ...) | `<GEBURTSDATUM>` | Regex |
| E-Mail, Telefon, IBAN | `<E-MAIL>`, `<TELEFON>`, `<IBAN>` | Regex |
| Öffentliche IP-Adressen | IPv4 letztes Oktett `0`, IPv6 `/48` | Regex + `ipaddress` |

Bewusst **nicht** maskiert:
- Die KI-Anbieter (OpenAI/Groq) bekommen weiterhin den Klartext, da Anschreiben und Lebensläufe den echten Namen und die Anschrift brauchen.
- Unverändert bleiben auch die DB-Inhalte, darunter die IPs in `assistant_requests` und der Gesprächsverlauf des Assistenten (Tabellen `checkpoints*`, nach 7 Tagen ohne Aktivität gelöscht, siehe [KI-Assistent: Werkzeuge und Gedächtnis](#ki-assistent-werkzeuge-und-gedächtnis)).
- Ebenfalls erhalten bleiben `short_name` (Pseudonym), Firmennamen, Stellenorte ("12345 Berlin" ohne Straße davor), Daten im Werdegang und interne IPs (Docker-Netz, Loopback).

**Grenze:** Namen, die nicht in `users` stehen, werden nicht erkannt, etwa Ansprechpartner in Stellenanzeigen oder Personen in hochgeladenen Dokumenten Dritter. Traces von vor Einführung der Maskierung lassen sich nur in Langfuse selbst löschen.

**Tests:** `python -m unittest discover tests` (ohne DB und Langfuse, Standardbibliothek). Neue Erkennungsregeln dort mit Beispielen ergänzen, die maskiert werden bzw. unverändert bleiben müssen (`tests/test_pii_masking.py`).

**Konfiguration** (`.env`): `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, optional `LANGFUSE_TRACING_ENVIRONMENT` (im Docker-Compose-Setup voreingestellt auf `development`, damit lokale Tests sich vom Betrieb trennen lassen) und `LANGFUSE_RELEASE`. Fehlen die Keys, funktioniert die App unverändert, nur ohne Tracing. Langfuse sendet gepuffert im Hintergrund; kurzlebige Skripte müssen vor dem Beenden `get_client().flush()` aufrufen (wie `backfill_embeddings.py`).

**Neue KI-Aufrufe:** Client aus `services/ai_clients.py` verwenden, einen eigenen `name=` setzen und die aufrufende Service-Funktion mit `@traced(...)` versehen (verb-first, kebab-case, z.B. `summarize-resume`), Input/Output per `update_observation()` auf das Wesentliche beschränken.

## Datei-Uploads

`/resumes` und `/jobs` (Anlegen) bieten neben der KI-Generierung eine Dropzone für PDF/.docx/.odt (`.doc` bewusst nicht unterstützt). `document_extraction.py` liest den Text aus (`pypdf`/`python-docx`/`odfpy`). Beim Stellenangebot durchläuft der Text zusätzlich eine KI-Zusammenfassung. Originaldateien landen unverändert unter `data/resumes/` bzw. `data/joboffers/` (Uploads auf 10 MB begrenzt) und bleiben auch nach dem Löschen des zugehörigen Eintrags erhalten (siehe [Löschen = Deaktivieren](#löschen--deaktivieren)).

## Tech-Stack

- **Backend**: Flask (Python 3.14), reine JSON-API + Datei-Auslieferung, keine eigenen HTML-Seiten mehr
- **API-Doku**: [flasgger](https://github.com/flasgger/flasgger) (Swagger UI/OpenAPI) — siehe [API-Dokumentation](#api-dokumentation-swagger--openapi)
- **Datenbank**: PostgreSQL 16 (`pgvector/pgvector:pg16`) + [pgvector](https://github.com/pgvector/pgvector). Schema/Migration über psycopg2 (`db/db_init.py`); CRUD über [SQLAlchemy](https://pypi.org/project/SQLAlchemy/) (`models/`)
- **KI**: [OpenAI](https://pypi.org/project/openai/)-SDK (auch für Groq über dessen OpenAI-kompatiblen Endpunkt); [groq](https://pypi.org/project/groq/)-SDK nur noch für Fehlerklassen
- **KI-Agent**: [LangGraph](https://langchain-ai.github.io/langgraph/) (`create_react_agent`) + [langchain-openai](https://pypi.org/project/langchain-openai/) für den KI-Assistenten, Gesprächsverlauf über `langgraph-checkpoint-postgres` (psycopg 3)
- **KI-Logging**: [Langfuse](https://langfuse.com/) (Drop-in-Wrapper fürs OpenAI-SDK) — siehe [KI-Logging mit Langfuse](#ki-logging-mit-langfuse)
- **PDF-Erzeugung**: [WeasyPrint](https://pypi.org/project/weasyprint/) (HTML → PDF), braucht native Pango/Cairo-Bibliotheken (im Dockerfile eingerichtet)
- **Datei-Parsing**: [pypdf](https://pypi.org/project/pypdf/), [python-docx](https://pypi.org/project/python-docx/), [odfpy](https://pypi.org/project/odfpy/)
- **Frontend**: [React](https://react.dev/) + [Vite](https://vitejs.dev/) + [react-router-dom](https://reactrouter.com/) (`frontend/`), einzige Oberfläche der App
- **Styling**: `static/style.css` (von Flask ausgeliefert, per CORS für React freigegeben), Font Awesome
- **Rich-Text-Editor**: [Quill](https://quilljs.com/) (Stellenangebot-Beschreibung) + [DOMPurify](https://github.com/cure53/DOMPurify) zur Sanitisierung
- **Deployment**: Docker + docker-compose (App + PostgreSQL + React-Dev-Server)
- **CI**: GitHub Actions (Syntaxcheck, Smoke-Test, Docker-Build) — `.github/workflows/main.yml`

## Projektstruktur

```
app.py                     Flask-App-Setup, Swagger-Config, registriert die api/-Blueprints, Datei-Auslieferungsrouten, KI-Assistent-Seitenliste (build_site_map())
api/                       JSON-API fürs React-Frontend, inkl. YAML-Docstrings für Swagger
  auth.py                     /api/auth/me + login/register/logout
  jobs.py                     /api/jobs-Endpunkte
  customers.py                /api/customers-Endpunkte
  users.py                    /api/users-Endpunkte (kein Löschen; entfernt password_hash aus jeder Antwort)
  resumes.py                  /api/resumes-Endpunkte (Liste/Anzeige/Generieren/Hochladen/Löschen, Zuschneiden: /tailor/preview + /tailor)
  tools.py                    /api/tools/resume + /api/tools/joboffer (KI-Generierung)
  assistant.py                /api/assistant(/ask) für die Startseite
db/                        DB-Verbindung & Schema, von außen per `import db` genutzt (inkl. plz_geo_de.csv: PLZ-Koordinaten für die Entfernungssuche)
models/                    SQLAlchemy-ORM-Modelle + CRUD je Tabelle (user/customer/job/resume/match_explanation, base.py mit Engine/Session; job/customer/resume mit "deleted"-Flag statt Hard-Delete)
services/                  Von app.py und api/ gemeinsam genutzte Logik (tracing.py: Langfuse-Setup + @traced, pii_masking.py: Maskierung personenbezogener Daten)
tests/                     Unit-Tests (python -m unittest discover tests)
  assistant_service.py        KI-Assistent-Logik (`ask_assistant()`, LangGraph-Agent + Werkzeuge)
  assistant_memory.py         Gesprächsverlauf des Assistenten (Postgres-Checkpointer, Aufbewahrung)
  auth_service.py              Login-Session befüllen (`log_in_user()`)
  permissions.py                Rollen-/Berechtigungslogik
  resume_service.py / joboffer_service.py   KI-Generierung + Uploads (inkl. Embedding)
  resume_tailoring_service.py   Lebenslauf auf eine Stelle zuschneiden (Entwurf, Prüfschritt, Speichern)
  match_profile_service.py      Matching-Profil erzeugen + einbetten (Grundlage aller Embeddings)
  match_explanation_service.py  KI-Begründung eines Treffers ("Warum passt das?"), zwischengespeichert
  pdf_service.py                HTML-zu-PDF (WeasyPrint, ohne Abruf externer Ressourcen)
  ai_clients.py / text_utils.py Client-Instanzen (OpenAI + Groq, mit Langfuse-Tracing), KI-Antworten aufbereiten
frontend/                  React-SPA (Vite) - einzige Oberfläche
  src/pages/                   je eine Komponente pro Seite (Home, Jobs, Customers, Users, Tools, Resumes, Login, Register)
  src/components/              JobForm/-Table, CustomerForm/-Table, UserForm/-Table, JobUploadDropzone, Pager, RichTextEditor (Quill), ConfirmProvider (Lösch-Bestätigungsmodal), DetailHeader (Kopf der Detailseiten), TailorResumePanel (Lebenslauf zuschneiden)
  src/config.js                Zentrale Einstellungen (Einträge pro Seite)
embeddings.py              Embedding-Erzeugung, HTML-Stripping, Ähnlichkeits-Matching
document_extraction.py     Textextraktion aus PDF/.docx/.odt-Uploads
backfill_embeddings.py     Matching-Profile + Embeddings nachrechnen (fehlende/veraltete, --all für alle)
eval_matching.py           Matching-Qualität gegen eval/matching_labels.json auswerten
migrate_mysql_to_postgres.py  Einmaliges Migrationsskript MySQL → PostgreSQL
backup_db.ps1              DB-Backup per pg_dump + ZIP von data/ nach backups/ (siehe Datenbank-Backup)
static/                    style.css (von React genutzt), lokales Font Awesome, Logo (static/pics/)
data/                      Generierte/hochgeladene Dateien, von Git ausgeschlossen, per Bind-Mount persistent (./data)
Dockerfile                 Python-3.14-slim-Image für die App
docker-compose.yml         App + PostgreSQL + React-Dev-Server + TLS-Proxy
proxy/                     HAProxy-Konfiguration (TLS + ClientHello-Fingerprint) und Zertifikats-Skript
.github/workflows/main.yml CI: Syntaxcheck, Smoke-Test, Docker-Build
.env.example                Vorlage für Umgebungsvariablen
```

## Setup

### Voraussetzungen

- Python 3.14
- PostgreSQL-Server (lokal oder über Docker)
- API-Key für [OpenAI](https://platform.openai.com/), optional für [Groq](https://console.groq.com/)
- Node.js (für den React-Dev-Server, `frontend/`)

### Lokal ohne Docker

```bash
pip install -r requirements.txt
cp .env.example .env   # Werte eintragen, siehe unten
python app.py
```

Der Flask-Server läuft danach auf `http://localhost:5003` — liefert aber nur noch `/api/*` und ein paar Datei-Routen aus, **keine Seiten**. Für die eigentliche Oberfläche zusätzlich den React-Dev-Server starten:

```bash
cd frontend
npm install
npm run dev
```

Die App ist dann unter `http://localhost:5173` erreichbar.

#### WeasyPrint unter Windows

`pip install weasyprint` reicht unter Windows **nicht**: Der Import schlägt fehl, weil WeasyPrint native GTK-Bibliotheken (Pango/Cairo/GObject) lädt, die kein reines Python-Package sind. Betroffen sind nur die Tools-Endpunkte — **außer** der komplette App-Import schlägt fehl (`from weasyprint import HTML` steht ganz oben in `services/pdf_service.py`). Lokale Entwicklung unter Windows ohne Docker wird dafür nicht unterstützt — bitte über Docker Compose laufen lassen, dort ist alles eingerichtet.

### Mit Docker Compose

```bash
cp .env.example .env   # Werte eintragen
docker compose up --build
```

Startet App, PostgreSQL, den React-Dev-Server und den TLS-Proxy (HAProxy, siehe [Bot-Schutz](#bot-schutz-des-ki-assistenten)) zusammen; DB-Daten in einem benannten Volume (`stellenmarkt-su_aiproject_postgres_data` — Compose stellt den Projektnamen voran), generierte PDFs unter `./data`. Die Oberfläche läuft unter **`https://localhost:8444`** (selbstsigniertes Zertifikat, beim ersten Start vom Service `certgen` nach `proxy/certs/` erzeugt — Browser-Warnung einmalig bestätigen); dort ist alles same-origin, der Proxy verteilt Flask-Pfade an die App und den Rest an Vite. `http://localhost:5174` funktioniert weiterhin (Vite leitet die Flask-Pfade dann selbst weiter, `VITE_DEV_API_PROXY`), allerdings ohne TLS-Fingerprint. `http://localhost:5004` liefert nur die JSON-API/Swagger-Doku.

`docker-compose.yml` lädt `.env` nur **einmalig beim Erstellen** des App-Containers. Änderungen werden erst nach `docker compose up -d app` (Neuerstellung) wirksam. Reine Python-Änderungen übernimmt dagegen der Flask-Debug-Reloader automatisch; Änderungen an `requirements.txt`/dem `Dockerfile` brauchen `docker compose build app`.

### Umgebungsvariablen (`.env`)

| Variable | Bedeutung |
|---|---|
| `GROQ_API_KEY` | API-Key für Groq. **Optional**: leer/fehlend blendet die darüber erreichbaren Modelle automatisch aus |
| `OPENAI_API_KEY` | API-Key für OpenAI (Chat-Modelle + Embeddings). Pflicht |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` | API-Keys des Langfuse-Projekts. **Optional**: ohne Keys werden die KI-Aufrufe nicht getraced |
| `LANGFUSE_BASE_URL` | Langfuse-Instanz, z.B. `https://cloud.langfuse.com` (EU) oder `https://us.cloud.langfuse.com` (US) |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | Verbindungsdaten zur PostgreSQL-Datenbank |
| `SECRET_KEY` | Flask-Session-Secret |
| `PROXY_SHARED_SECRET` | Geteiltes Geheimnis zwischen TLS-Proxy und Flask (beliebiger langer Zufallswert, z.B. `python -c "import secrets;print(secrets.token_hex(32))"`). Ohne Wert werden TLS-Fingerprint und `X-Forwarded-For` ignoriert |
| `FLASK_DEBUG` | `1` aktiviert Flask-Debug-Modus (Auto-Reloader + Werkzeug-Debugger). Standard: aus. In `docker-compose.yml` für die Entwicklung gesetzt; **nie im öffentlichen Betrieb**, da der Debugger Codeausführung erlaubt |

`.env` ist per `.gitignore` von Git ausgeschlossen — nur `.env.example` wird versioniert.

### Ersten Admin-Nutzer anlegen

Es gibt bewusst keinen automatischen Bootstrap-Admin: Jede Registrierung über `/register` legt den Nutzer immer mit Rolle `user` an (`DEFAULT_ROLE` in `models/user.py`), unabhängig davon, ob es der erste Nutzer ist. Um die Anwendung überhaupt administrieren zu können (Nutzer-/Rollenverwaltung, Stellenanbieter anlegen, Tools), nach der Installation also:

1. Einmal ganz normal über `/register` registrieren.
2. Diesem Nutzer danach **direkt in der Datenbank** die Rolle `admin` zuweisen, z.B. mit Docker Compose:

   ```bash
   docker compose exec postgres psql -U <DB_USER> -d <DB_NAME> -c "UPDATE users SET role = 'admin' WHERE email = '<E-Mail des Nutzers>';"
   ```

   `<DB_USER>`/`<DB_NAME>` wie in der eigenen `.env` (siehe Tabelle oben). Die Rolle landet beim Login einmalig in der Flask-Session (`log_in_user()` in `services/auth_service.py`) und wird danach nicht live nachgeladen — ein bereits eingeloggter Nutzer muss sich also nach dem Rollenwechsel einmal ab- und wieder anmelden, damit die neue Rolle (und damit Zugriff auf Nutzerverwaltung, Tools etc.) wirksam wird.

### Datenbank-Backup

`backup_db.ps1` sichert die Datenbank des laufenden Containers `stellenmarkt_postgres` per `pg_dump` nach `backups/stellenmarkt_<yyyyMMdd_HHmmss>.sql` (von Git ausgeschlossen) und packt zusätzlich den Ordner `data/` (generierte und hochgeladene PDFs, auf die die DB verweist) nach `backups/stellenmarkt_<yyyyMMdd_HHmmss>_data.zip` (derzeit ca. 11 MB). Von beiden bleiben die letzten 14 erhalten. Manuell: `.\backup_db.ps1`.

Die ZIP-Einträge werden einzeln mit `/` als Trenner angelegt: `Compress-Archive` und `ZipFile.CreateFromDirectory` schreiben unter Windows PowerShell 5.1 Backslashes in die Pfade, solche ZIPs entpacken unter Linux nicht sauber.

Der Dump wird im Container geschrieben und per `docker cp` byte-genau geholt. Die Ausgabe von `docker exec` darf **nicht** durch PowerShell laufen: Windows PowerShell 5.1 dekodiert sie mit der Konsolen-Codepage (z.B. 850) und macht aus Umlauten Mojibake (`ö` → `├Â`). Aus demselben Grund beim Restore nicht `Get-Content … | docker exec` verwenden:

```powershell
docker cp backups\stellenmarkt_<Zeitstempel>.sql stellenmarkt_postgres:/tmp/restore.sql
docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
```

PDFs zurückspielen (überschreibt gleichnamige Dateien in `data/`):

```powershell
Expand-Archive backups\stellenmarkt_<Zeitstempel>_data.zip -DestinationPath data -Force
```

Für einen Restore in eine bereits initialisierte DB vorher das Schema leeren (`DROP SCHEMA public CASCADE; CREATE SCHEMA public;`) und danach `docker compose restart app`, damit `db_init` fehlende Migrationen nachzieht. Unter Windows PowerShell 5.1 zerlegt die Argumentübergabe an `docker exec` dabei verschachtelte Anführungszeichen — solche Befehle besser in Git Bash ausführen.

**Automatisch** läuft das Backup über die Windows-Aufgabe **„stellenmarkt-su DB Backup“**: täglich 17:05, verpasste Termine werden nachgeholt, Ausgabe nach `backups/task_log.txt`. Sie greift nur, wenn `stellenmarkt_postgres` zu dem Zeitpunkt läuft — sonst steht „Container … laeuft nicht“ im Log und es entsteht kein Backup. Anlegen auf einem neuen Rechner (PowerShell, im Projektordner):

```powershell
$proj = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"& '$proj\backup_db.ps1' *>> '$proj\backups\task_log.txt'`""
$trigger = New-ScheduledTaskTrigger -Daily -At '17:05'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
Register-ScheduledTask -TaskName 'stellenmarkt-su DB Backup' -Action $action -Trigger $trigger -Settings $settings
```

Testlauf: `Start-ScheduledTask -TaskName 'stellenmarkt-su DB Backup'`, Ergebnis in `backups/task_log.txt`.

## Frontend (React)

`frontend/` ist ein eigenständiges Vite-Projekt (Port 5173), das ausschließlich die JSON-API unter `api/` anspricht (CORS via `FRONTEND_ORIGIN`) und dieselbe Flask-Session/Business-Logik in `services/` nutzt.

Erwähnenswerte Details:
- **`/api/users`** entfernt `password_hash` aus jeder Antwort, bei den Lebensläufen im Nutzerprofil zusätzlich `embedding`/`content`.
- **`/api/jobs`** entfernt `embedding` (Liste und Einzelansicht) — die Liste mit 10 Einträgen schrumpfte dadurch von ca. 341 KB auf ca. 10 KB.
- **`/api/resumes`** entfernt `embedding`/`content`; die PDF-Auslieferung läuft über die eigene, besitzerschaftsgeprüfte Datei-Route `/resumes/<id>/file` (kein CORS nötig, da nur per `<iframe>`/`<a href>` eingebunden, nicht per `fetch()`).
- **Login/Registrieren/Abmelden**: eigene React-Formulare rufen `/api/auth/login` bzw. `/register` auf; `App.jsx` reicht `refreshUser()` per Outlet-Context an die Seiten weiter. Abmelden läuft im Konto-Menü als Button (`POST /api/auth/logout`), ohne Seitenwechsel.
- **Lösch-Bestätigung**: `ConfirmProvider`/`useConfirm()` (`src/components/ConfirmProvider.jsx`) ersetzt `window.confirm()` durch ein Modal im Look der restlichen Oberfläche; einmal in `App.jsx` um die ganze App gelegt.
- npm-Abhängigkeiten über die Standardkomponenten hinaus: `quill`, `dompurify`.

## Von MySQL migrieren

Bis einschließlich Commit vor der Postgres-Umstellung lief das Projekt auf MySQL 8.0. Bestandsdaten migriert `migrate_mysql_to_postgres.py` (Details im Skript-Docstring):

```bash
docker compose exec app python migrate_mysql_to_postgres.py
```

## KI-Assistent: Werkzeuge und Gedächtnis

`ask_assistant()` (`services/assistant_service.py`) ist ein LangGraph-ReAct-Agent (`create_react_agent`): Das gewählte Modell bekommt die Seitenliste als System-Prompt und entscheidet selbst, ob und welches Werkzeug es nutzt.

| Werkzeug | Zweck | Verfügbar für |
|---|---|---|
| `search_jobs` | Ähnlichkeitssuche über veröffentlichte Stellen (inkl. ID) | alle |
| `get_job_details` | Beschreibung/Anforderungen einer veröffentlichten Stelle (`db.get_active_job`) | alle |
| `search_resumes` | Personen, deren Lebenslauf passt (mit Namen) | Admins, Stellenanbieter (`user_read_permission`, wie in der App) |

- **Suchanfragen:** Modelle übergeben meist nur Stichworte („Python“). Die Werkzeuge betten sie deshalb als Profilzeile ein (`_query_embedding`), sonst liegt die Ähnlichkeit zu den Matching-Profilen unter dem Schwellwert.
- **Grenzen:** höchstens `MAX_TOOL_ROUNDS` (4) Werkzeugrunden je Frage, darüber kommt ein Ersatztext (`GraphRecursionError`).
- **Gedächtnis:** ein Verlauf je Gerät und Login (`device_id:user_id`, nach Logout kein Zugriff auf den Verlauf des vorherigen Nutzers) in Postgres über `langgraph-checkpoint-postgres` (`services/assistant_memory.py`, Tabellen legt `setup()` beim ersten Zugriff an).
  - Im Verlauf bleiben die letzten `MAX_HISTORY_MESSAGES` (20) Nachrichten.
  - Nach jeder Antwort wird der Thread auf den letzten Checkpoint gekürzt (`prune keep_latest`).
  - Verläufe ohne Aktivität seit 7 Tagen werden gelegentlich gelöscht (`purge_expired`).
  - Ist die DB für den Checkpointer nicht erreichbar, antwortet der Assistent ohne Verlauf.
  - Button **„Neues Gespräch“** auf der Startseite: `DELETE /api/assistant/history` löscht den Verlauf des Geräts/Logins. Aktiv ist er nur, wenn es einen Verlauf gibt (`has_history` aus `GET /api/assistant`, nach jeder Antwort gesetzt).
- **Langfuse:** ohne LangChain-Callback. Der OpenAI-Wrapper erfasst die Modellaufrufe von ChatOpenAI als Generation `assistant` (Name per `bind_tools(..., name="assistant")`), die Werkzeuge sind `@traced` (Typ `tool`). Ein zusätzlicher Callback würde jede Generation und ihre Kosten doppelt melden.
- **Token-Log:** `log_message_usage()` liest die Zahlen aus `usage_metadata` der LangChain-Nachrichten.

## KI-Assistent erweitern

Neue Modelle in `services/assistant_service.py` ergänzen: Eintrag in `AVAILABLE_MODELS`, `AVAILABE_MODEL_NAMES` und `MODEL_CLIENTS`. Ohne `GROQ_API_KEY` werden neue Groq-Modelle automatisch ausgeblendet. Das Modell muss Tool-Calling beherrschen (getestet: `gpt-4.1-mini`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`).

Neue Werkzeuge: Funktion mit `@tool` und `@traced("<name>", as_type="tool")` versehen (Docstring = Beschreibung fürs Modell), in `_tools_for_session()` eintragen und - falls nötig - per Rolle freigeben; im System-Prompt (`_system_prompt`) kurz sagen, wann das Modell es nutzen soll.

Neue React-Seiten tauchen **nicht** automatisch im System-Prompt auf — dafür in `app.py` einen Eintrag in `REACT_PAGES` (Pfad + Kurzbeschreibung) ergänzen; `build_site_map()` baut daraus die Seitenliste, die der KI-Assistent bei jeder Anfrage als Systemkontext bekommt. Das gilt auch für neue Funktionen auf bestehenden Seiten (z.B. „Lebenslauf anpassen“ auf der Stellen-Detailseite oder die Matching-Markierungen in der Stellenliste): Der Assistent kennt nur, was in der Beschreibung der jeweiligen Seite steht, und verneint sonst, dass es die Funktion gibt.
