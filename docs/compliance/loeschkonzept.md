# Löschkonzept (Art. 5 Abs. 1 e, Art. 17 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 2 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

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
| 12 | Server-Protokolle (Docker/Gunicorn/HAProxy) | **offen** (Lücke L1) | – | Personendaten werden vor dem Schreiben maskiert |
| 13 | Stellen (`jobs`) und Stellenanbieter (`customers`) | **keine** (Lücke L2) | – | „Löschen“ blendet nur aus (`deleted`), Zeilen und Dateien bleiben |
| 14 | E-Mails zu Betroffenenanfragen | **offen** | Betreiber | Vorschlag: 3 Jahre nach Abschluss (Nachweis, Verjährung) |
| 15 | Bei KI-Anbietern | nach Vertrag des Anbieters | Anbieter | siehe `auftragsverarbeiter.md`. Ziel ist keine Speicherung (EU-Projekt bzw. Zero Data Retention). |

## Lücken

| # | Lücke | Vorschlag |
|---|---|---|
| L1 | Docker-Logs wachsen ohne Rotation. Mit dem Standard-Logtreiber bleiben sie, bis der Container neu erstellt wird. | In `docker-compose.prod.yml` je Dienst `logging: {driver: json-file, options: {max-size: "10m", max-file: "5"}}` setzen und das Ergebnis hier eintragen (etwa 14 Tage bei normalem Verkehr). |
| L2 | Gelöschte Stellen und Stellenanbieter bleiben unbegrenzt mit Text und hochgeladenem Dokument stehen. Sie können Namen von Ansprechpartner:innen enthalten. Ausgeblendet werden sie wegen der Verweise aus Protokollen und Anschreiben. | Löschlauf erweitern: ausgeblendete Stellen nach 30 Tagen bzw. abgelaufene Stellen nach 183 Tagen (nach den Protokollen) endgültig löschen, Dokument entfernen, Verweise auf `NULL`. Stellenanbieter ohne Stellen und Konten ebenso. |
| L3 | Konten von Stellenanbietern (`customer`) haben keine eigene Regel für das Ende der Geschäftsbeziehung. | Beim Deaktivieren eines Stellenanbieters die zugehörigen Konten löschen oder die Rolle auf `user` setzen. In die Nutzungsbedingungen aufnehmen. |

L1 und L2 sind vor dem Betrieb zu schließen. Das ist eine Codeänderung, die
ich als eigenen Schritt vorschlage.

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
