# Löschkonzept (Art. 5 Abs. 1 e, Art. 17 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 2 und 3 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Das Konzept regelt, wann welche personenbezogenen Daten gelöscht werden, wer
oder was das auslöst und wo es im Code steht. Fristen, die die
Datenschutzerklärung (Abschnitt 3 und 7) nennt, müssen mit dieser Tabelle
übereinstimmen. Bei Änderungen beide pflegen.

## Mechanismen

| Mechanismus | Auslöser | Code |
|---|---|---|
| **Täglicher Löschlauf** | Hintergrund-Thread kurz nach dem Start, dann alle 24 Stunden. Ein Postgres-Advisory-Lock verhindert parallele Läufe. Manuell: `python -m services.retention [--dry-run]`. | `services/retention.py`, `models/retention.py` |
| **Kontolöschung** | Person selbst (Profil → „Konto löschen“, mit Passwort) oder Administration (Löschanfrage per E-Mail) | `services/account_service.py`, `models/account.py` |
| **Löschen einzelner Dokumente** | Person blendet einen Lebenslauf oder ein Anschreiben aus. Der Löschlauf entfernt es nach der Frist endgültig. | `models/resume.py`, `models/cover_letter.py` |
| **Nebenbei** | Bot-Schutz und Login-Bremse räumen bei jeder Anfrage ihre abgelaufenen Einträge auf; der Löschlauf zusätzlich. | `services/assistant_guard.py`, `services/login_guard.py` |
| **Assistent-Verlauf** | „Neues Gespräch“ sofort, sonst `purge_expired` nach 7 Tagen ohne Aktivität | `services/assistant_memory.py` |
| **Datensicherung** | `backup_db.ps1` behält die letzten 14 Sicherungen | `backup_db.ps1` |

## Löschklassen

| # | Daten | Frist | Auslöser | Bemerkung |
|---|---|---|---|---|
| 1 | Konto (`users`, `user_activity`), Lebensläufe aller Versionen mit Dateien, Matching-Profile, Embeddings, KI-Begründungen, Anschreiben, Prüfanträge (`review_requests`), Assistent-Verläufe | sofort | Kontolöschung | in einer Transaktion. Dateien unter `data/resumes` danach. Langfuse-Traces mit der Nutzer-ID im Hintergrund (API-Key braucht `traces:delete`). |
| 2 | Inaktive Konten (wie 1) | `INACTIVE_ACCOUNT_MONTHS` ohne Aktivität, dann Warn-E-Mail, dann `INACTIVE_WARNING_DAYS` (30) | Löschlauf | **Im Testbetrieb aus** (`INACTIVE_ACCOUNT_MONTHS=0`). Läuft nur mit SMTP. Admins ausgenommen. Vorschlag für den Betrieb: 12 Monate. |
| 3 | Ausgeblendete Lebensläufe samt Datei, Profil, Embedding, Begründungen | 30 Tage (`DELETED_RETENTION_DAYS`) | Löschlauf | Anschreiben aus dieser Version bleiben, `resume_id` wird `NULL`. Auf Anfrage früher (Administration). |
| 4 | Ausgeblendete Anschreiben | 30 Tage | Löschlauf | |
| 5 | Assistent-Verlauf (`checkpoints*`) | 7 Tage ohne Aktivität | `purge_expired` | höchstens 20 Nachrichten je Verlauf |
| 6 | Bot-Schutz: Anfragen (`assistant_requests`) | 2 Tage | Anfrage, Löschlauf | Bei Kontolöschung wird nur `user_id` entfernt. Der Rest läuft mit der Frist aus. |
| 7 | Bot-Schutz: Sperren (`assistant_bans`) | Ablauf der Sperre (1 Stunde) | Anfrage, Löschlauf | |
| 8 | Login-Fehlversuche (`login_failures`) | 1 Tag | Anmeldung, Löschlauf | E-Mail nur als HMAC |
| 9 | KI-Protokoll (`ai_decision_log`), Zugriffsprotokoll (`access_log`) | 183 Tage (`AI_LOG_RETENTION_DAYS`, kleinere Werte werden auf 183 angehoben) | Löschlauf | **bleiben nach der Kontolöschung** bis zum Fristablauf. Rechtsgrundlage Art. 6 Abs. 1 c mit Art. 19, 26 Abs. 6 KI-Verordnung. Enthalten nur IDs und Werte. |
| 10 | Langfuse-Traces | **offen**: Aufbewahrung im Langfuse-Projekt setzen (Vorschlag 30 Tage) | Langfuse | Mit dem Konto gelöscht (Klasse 1) |
| 11 | Datensicherungen (DB-Dump, `data/`) | 14 Sicherungen (täglich, also etwa 14 Tage) | `backup_db.ps1` | Gelöschte Daten verschwinden aus den Sicherungen spätestens nach 14 Tagen. Wird eine Sicherung zurückgespielt, sind Löschungen danach zu wiederholen (Abschnitt „Wiederherstellung“). |
| 12 | Server-Protokolle (Docker/Gunicorn/HAProxy) | höchstens 5 × 10 MB je Dienst, älteste Datei wird überschrieben | Docker (`docker-compose.prod.yml`, `x-logging`) | Personendaten werden vor dem Schreiben maskiert. Wie viele Tage das sind, hängt vom Verkehr ab; nach dem Start im Betrieb messen und hier eintragen. |
| 13 | Ausgeblendete Stellen (`jobs`) samt hochgeladenem Dokument | 30 Tage nach dem Löschen (`deleted_at`, `DELETED_RETENTION_DAYS`) | Löschlauf (`purge_deleted_jobs`) | KI-Begründungen werden mitgelöscht, zugeschnittene Lebensläufe und Prüfanträge verlieren nur den Bezug. **Ausnahme:** Solange ein Anschreiben auf die Stelle verweist, bleibt sie stehen. Das Anschreiben gehört der Bewerberin bzw. dem Bewerber und enthält die Stelle ohnehin. Die KI-Protokolle behalten die Nummer; „Wer hat dich gesehen?“ zeigt dann „eine Stelle“. |
| 13a | Ausgeblendete Stellenanbieter (`customers`) | 30 Tage, sobald keine Stelle und kein Konto mehr auf sie verweist | Löschlauf | Konten von Stellenanbietern siehe L3 |
| 13b | Hochgeladene Stellen-Dokumente ohne Stelle (Upload, danach nicht gespeichert) | 24 Stunden (`ORPHAN_UPLOAD_HOURS`) | Löschlauf | Der erste Lauf am 03.12.2026 entfernte 42 solcher Dateien aus der Testphase. |
| 13c | Meldungen von Stellenanzeigen (`job_reports`, DSA) | 365 Tage nach der Entscheidung (`JOB_REPORT_RETENTION_DAYS`); offene Meldungen bleiben bis zur Entscheidung | Löschlauf (`purge_job_reports`) | Bei Kontolöschung der meldenden Person nur `reporter_user_id` auf `NULL`; Name und E-Mail gehören zur Meldung und laufen mit der Frist aus. Stellentitel und Stellenanbieter stehen als Kopie darin, damit die Meldung nach dem endgültigen Löschen der Stelle lesbar bleibt. |
| 14 | E-Mails zu Betroffenenanfragen | **offen** | Betreiber | Vorschlag: 3 Jahre nach Abschluss (Nachweis, Verjährung) |
| 15 | Bei KI-Anbietern | nach Vertrag des Anbieters | Anbieter | siehe `auftragsverarbeiter.md`. Ziel ist keine Speicherung (EU-Projekt bzw. Zero Data Retention). |

## Lücken

| # | Lücke | Vorschlag |
|---|---|---|
| L1 | ~~Docker-Logs wachsen ohne Rotation.~~ | **geschlossen** (Phase 4, Schritt 3): Rotation in `docker-compose.prod.yml`, Klasse 12 |
| L2 | ~~Gelöschte Stellen und Stellenanbieter bleiben unbegrenzt stehen.~~ | **geschlossen** (Phase 4, Schritt 3): Klassen 13, 13a, 13b |
| L2a | **Abgelaufene**, nicht gelöschte Stellen bleiben unbegrenzt sichtbar. Der Assistent nennt sie bewusst als abgelaufen. | Entscheidung offen: zum Beispiel 183 Tage nach `valid_until` ausblenden, dann greift Klasse 13. |
| L3 | Konten von Stellenanbietern (`customer`) haben keine eigene Regel für das Ende der Geschäftsbeziehung. | Beim Deaktivieren eines Stellenanbieters die zugehörigen Konten löschen oder die Rolle auf `user` setzen. In die Nutzungsbedingungen aufnehmen. |

L3 und L2a sind Entscheidungen des Betreibers.

## Wiederherstellung aus einer Sicherung

Nach dem Zurückspielen einer Sicherung können Daten wieder auftauchen, die
inzwischen gelöscht waren:

1. Den Löschlauf sofort ausführen (`python -m services.retention`). Das
   erledigt die Klassen 3 bis 9.
2. Kontolöschungen seit dem Datum der Sicherung erneut ausführen. Sie stehen
   bisher nirgends gesammelt. **Offen:** gelöschte Nutzer-IDs mit
   Löschdatum für 14 Tage vorhalten oder die Löschanfragen aus dem
   E-Mail-Verkehr nehmen.

## Verantwortung und Kontrolle

- **Löschlauf:** Er schreibt bei jedem Lauf die Zahl der gelöschten Einträge ins Log. Die Administration prüft monatlich, dass er läuft (Log-Zeile „Löschfristen angewendet: …“).
- **Datenschutzerklärung:** Bei einer Änderung von Fristen (Umgebungsvariablen) wird sie angepasst. Sie liest die Fristen über `/api/legal` aus derselben Konfiguration.
- **Überprüfung:** Das Konzept wird jährlich und bei neuen Datenarten überprüft.
