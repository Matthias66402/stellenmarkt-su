# Technische und organisatorische Maßnahmen (Art. 32 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 2 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Dieses Dokument listet die Maßnahmen zum Schutz personenbezogener Daten nach
Art. 32 Abs. 1. Die Gliederung folgt den Schutzzielen dort: Vertraulichkeit,
Integrität, Verfügbarkeit und Belastbarkeit, Wiederherstellbarkeit, Prüfung.
Jede Maßnahme verweist auf den Code. Die Spalte **Stand** zeigt, was umgesetzt
ist und was vom Hosting oder vom Betreiber abhängt.

Schutzbedarf: **hoch**. Gründe:
- Lebensläufe können Daten nach Art. 9 enthalten.
- Es geht um berufliche Chancen.
- Das Matching ist ein Hochrisiko-KI-System (`dsfa.md`).

## 1. Vertraulichkeit

### Zutritt (Rechenzentrum, Server)

| Maßnahme | Stand |
|---|---|
| Physischer Schutz der Server | **offen**: hängt vom Hosting ab (`LEGAL_HOSTING`). Zertifikat des Anbieters (ISO 27001 oder BSI C5) im Vertrag festhalten. |
| Ablageort der Datensicherungen | **offen**: Bisher liegen sie unter `backups/` auf demselben Rechner. Mindestens eine Kopie gehört an einen zweiten Ort. |

### Zugang (Anmeldung an Systemen)

| Maßnahme | Code | Stand |
|---|---|---|
| Passwörter nur als gesalzener Hash (Werkzeug `generate_password_hash`). Gleiche Rechenzeit für unbekannte Konten, damit die Antwortzeit nichts verrät. | `api/auth.py` | umgesetzt |
| Login-Bremse: ab 5 Fehlversuchen je Konto oder 30 je IP in 15 Minuten wird gesperrt (429). E-Mail nur als HMAC gespeichert. | `services/login_guard.py` | umgesetzt |
| Session-Cookie: `HttpOnly`, `SameSite=Lax`, im Betrieb `Secure`, signiert mit `SECRET_KEY`. Ablauf nach 8 Stunden ohne Aktivität. Abmeldung nach Passwortänderung oder Kontolöschung. | `services/auth_service.py` | umgesetzt |
| Passwortbestätigung für Export und Kontolöschung | `api/users.py` | umgesetzt |
| Zweiter Faktor für Admin-Konten | – | **offen**: empfohlen vor dem Betrieb, weil Admins alle Daten sehen |
| Server-Zugang (SSH, Docker) nur mit Schlüssel, nur für benannte Personen | – | **offen**: Betreiber und Hosting |
| Geheimnisse (`SECRET_KEY`, API-Keys, DB-Passwort) nur in `.env`, nicht in Git und nicht im Image | `.gitignore`, `.dockerignore` | umgesetzt |

### Zugriff (Rechte innerhalb der Anwendung)

| Maßnahme | Code | Stand |
|---|---|---|
| Rollen `user`, `customer`, `admin`, serverseitig geprüft. Rollenwechsel wirken sofort. | `services/permissions.py`, `refresh_session_user()` | umgesetzt |
| Bewerberdaten für Stellenanbieter nur mit Einwilligung, auf allen Wegen: Listen, Zahlen, Profil, Datei, Begründung, Personensuche | `visible_candidate_ids()`, `candidate_visible()`, `visible_resume_for_file()` | umgesetzt |
| Kandidatendaten erst nach bestätigter Gebrauchsanweisung | `services/operator_instructions.py` | umgesetzt |
| Stellenanbieter bearbeiten nur eigene Stellen | `job_management_permission()` | umgesetzt |
| Assistent: Personensuche nur als Werkzeug für `customer`/`admin`, Positivliste der Felder, Ausgabefilter | `services/assistant_service.py` | umgesetzt |
| KI- und Zugriffsprotokolle nur für Admins lesbar | `api/ai_logs.py` | umgesetzt |
| Datenbank im Betrieb ohne veröffentlichten Port, nur im Docker-Netz erreichbar | `docker-compose.prod.yml` | umgesetzt |

### Trennung

| Maßnahme | Stand |
|---|---|
| Entwicklung und Betrieb getrennt: eigene `.env`, `docker-compose.prod.yml`, Langfuse-Umgebung `production` | umgesetzt |
| Testdaten für Auswertungen synthetisch (Fairness, Red-Team) | umgesetzt |
| Protokolle (KI, Bot-Schutz) in eigenen Tabellen mit eigenen Fristen | umgesetzt |

### Pseudonymisierung und Minimierung

| Maßnahme | Code | Stand |
|---|---|---|
| Lebensläufe pseudonymisiert an die KI. Name, Anschrift, E-Mail, Telefon, Geburtsdatum und IBAN werden zu Platzhaltern und erst danach auf dem Server wieder eingesetzt. | `services/pii_masking.py`, `tests/test_pseudonymization.py` | umgesetzt |
| Matching-Profil ohne Namen, Kontaktdaten und geschützte Merkmale | `services/match_profile_service.py` | umgesetzt |
| Maskierung in Langfuse-Traces und in jeder Log-Zeile | `services/tracing.py`, `install_log_masking()` | umgesetzt |
| Protokolle nur mit IDs und Werten, ohne Texte und Fragen | `services/ai_log.py` | umgesetzt |
| Login-Fehlversuche als HMAC, Fingerprint nur als Hash | `services/login_guard.py`, `frontend/src/api/fingerprint.js` | umgesetzt |

### Verschlüsselung

| Maßnahme | Stand |
|---|---|
| TLS zwischen Browser und HAProxy, HSTS im Betrieb | umgesetzt. **Offen:** Im Repository liegt nur ein Zertifikat für `localhost`; für den Betrieb ein echtes Zertifikat einrichten (z.B. Let's Encrypt). |
| TLS zu OpenAI, Groq und Langfuse (HTTPS) | umgesetzt |
| Datensicherungen mit age verschlüsselt. Der private Schlüssel liegt getrennt. | umgesetzt (`backup_db.ps1`) |
| Verschlüsselung der Datenbank und von `data/` auf dem Datenträger | **offen**: Festplattenverschlüsselung beim Hosting |

## 2. Integrität

| Maßnahme | Code | Stand |
|---|---|---|
| Schutz gegen Prompt-Injection: Dokumente als Datenblock, Formatprüfung des Profils, keine Bilder in KI-Ausgaben, Verdachtsfälle im Protokoll | `services/injection_guard.py` | umgesetzt |
| HTML aus Editor und KI wird vor der Anzeige bereinigt; Bilder und eingebettete Inhalte werden nicht geladen | `frontend/src/components/safeHtml.js` | umgesetzt |
| PDF-Erzeugung ohne Abruf externer Ressourcen | `services/pdf_service.py` | umgesetzt |
| Upload-Grenze 10 MB, nur PDF, DOCX, ODT | `app.py`, `document_extraction.py` | umgesetzt |
| Sicherheits-Header (nosniff, Frame-Schutz, Referrer-Policy, Permissions-Policy); CSP im Betrieb | `proxy/haproxy.cfg` | umgesetzt |
| Keine Inhalte Dritter im Browser | `frontend/` | umgesetzt |
| Nachvollziehbarkeit: KI-Protokoll, Zugriffsprotokoll, „Wer hat dich gesehen?“ | `services/ai_log.py` | umgesetzt |
| Eingabekontrolle für Admin-Änderungen an fremden Konten und Stellen | – | **offen**: Änderungen durch Admins werden noch nicht protokolliert |

## 3. Verfügbarkeit und Belastbarkeit

| Maßnahme | Stand |
|---|---|
| Bot-Schutz des Assistenten: Limits je Gerät, Fingerprint und Konto, Tageskontingent, Sperren | umgesetzt (`services/assistant_guard.py`) |
| Gunicorn mit mehreren Workern, Healthcheck der Datenbank | umgesetzt (`gunicorn.conf.py`, `docker-compose.yml`) |
| Ausfall eines KI-Anbieters: Die Funktion meldet einen Fehler, Daten gehen nicht verloren. Fehlende Profile holt `backfill_embeddings.py` nach. | umgesetzt |
| Überwachung (Erreichbarkeit, Speicherplatz, Fehlerrate) | **offen**: Betreiber und Hosting |

## 4. Wiederherstellbarkeit

| Maßnahme | Stand |
|---|---|
| Tägliche verschlüsselte Sicherung von Datenbank und `data/`, die letzten 14 bleiben | umgesetzt (Windows-Aufgabe, `backup_db.ps1`). Für einen Linux-Server ist ein Gegenstück nötig (**offen**). |
| Wiederherstellung dokumentiert | umgesetzt (README, `backup_db.ps1`) |
| Wiederherstellung regelmäßig testen | **offen**: Vorschlag vierteljährlich, Ergebnis hier vermerken |
| Löschungen nach einer Wiederherstellung wiederholen | `loeschkonzept.md`, Abschnitt „Wiederherstellung“ |

## 5. Regelmäßige Prüfung (Art. 32 Abs. 1 d)

| Maßnahme | Rhythmus | Stand |
|---|---|---|
| Unit-Tests (Rechte, Pseudonymisierung, Protokolle, Ausgabefilter, Injection) | bei jedem Push (CI) | umgesetzt |
| pip-audit, npm audit, Bandit | bei Push/PR auf main, wöchentlich | umgesetzt (`.github/workflows/security.yml`) |
| Dependabot-Updates | wöchentlich | umgesetzt |
| Red-Team-Runner gegen die echten Modelle | vor jedem Release | umgesetzt (`eval/run_red_team.py`) |
| Fairness-Auswertung | bei jeder Änderung an Profil oder Modell | umgesetzt (`eval_matching.py --fairness`) |
| Durchsicht der KI-Protokolle auf Auffälligkeiten (Injection-Verdacht, ungewöhnliche Abrufmengen) | monatlich | **offen**: Verantwortliche Person benennen |
| Überprüfung dieses Dokuments | jährlich, bei Änderungen am Hosting | – |

## 6. Organisatorisch

| Maßnahme | Stand |
|---|---|
| Verträge zur Auftragsverarbeitung | **offen** (`auftragsverarbeiter.md`) |
| Verpflichtung auf Vertraulichkeit für alle mit Admin-Zugang | **offen** |
| Schulung zu KI und Datenschutz für Admins und Stellenanbieter | Unterlage und Nachweis in `ki-kompetenz.md`; Selbsttest auf `/ki-anleitung` und externe Schulung offen |
| Ablauf bei Datenschutzvorfällen (Meldung binnen 72 Stunden, Art. 33) | Entwurf (`vorfallmeldung.md` Abschnitt 4); Behörde, Ansprechperson und Register offen |
| Gebrauchsanweisung und Pflichten der Stellenanbieter | umgesetzt (`/ki-anleitung`) |

## Offene Punkte vor dem Betrieb (Zusammenfassung)

1. Hosting festlegen: physischer Schutz, Festplattenverschlüsselung, Zertifikat.
2. TLS-Zertifikat für die echte Domain einrichten.
3. Sicherungen an einem zweiten Ort ablegen, Backup-Skript für den Server, Wiederherstellung testen.
4. Zweiter Faktor für Admin-Konten.
5. Änderungen durch Admins protokollieren.
6. Überwachung einrichten, Verantwortliche für Protokolldurchsicht und Vorfälle benennen.
