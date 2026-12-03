# Zugriff auf Endgeräte (§ 25 TDDDG)

Stand: 03.12.2026 · Phase 1, Schritt 6 des Sicherheitsplans

§ 25 Abs. 1 TDDDG verlangt eine Einwilligung, bevor Informationen im Endgerät
gespeichert oder dort gespeicherte Informationen ausgelesen werden. Keine
Einwilligung ist nötig, wenn das **unbedingt erforderlich** ist, damit ein
**ausdrücklich gewünschter** Dienst bereitgestellt werden kann (§ 25 Abs. 2 Nr. 2).
Dieses Dokument listet alle Zugriffe der Anwendung und begründet für jeden die
Ausnahme. Die Verarbeitung der so erhobenen personenbezogenen Daten richtet sich
daneben nach der DSGVO (siehe Datenschutzerklärung, Abschnitt 3).

**Ergebnis:** Die Anwendung nutzt nur unbedingt erforderliche Zugriffe. Es gibt
keine Analyse-, Werbe- oder Drittanbieter-Cookies, daher kein Cookie-Banner und
keine Einwilligungsabfrage.

## Bestandsaufnahme

| # | Zugriff | Wann | Inhalt | Lebensdauer | Zweck | Code |
|---|---|---|---|---|---|---|
| 1 | Session-Cookie `session` (Flask, signiert, `HttpOnly`, `SameSite=Lax`, im Betrieb `Secure`) | beim Laden des Assistenten auf der Startseite (`GET /api/assistant`) oder bei der Anmeldung | Geräte-ID (Zufallswert), nach Anmeldung Nutzer-ID, Rolle, Kurzname, Stellenanbieter, Fingerabdruck des Passwort-Hashes | ohne Anmeldung bis zum Schließen des Browsers; nach Anmeldung `SESSION_LIFETIME_HOURS` (Standard 8) ohne Aktivität | Anmeldung; Missbrauchsschutz des Assistenten (Anfrage-Limits, Sperren); Zuordnung des Assistent-Verlaufs | `app.py`, `services/auth_service.py`, `api/assistant.py` |
| 2 | Browser-Fingerprint (Auslesen von Browsermerkmalen, Header `X-Client-Fingerprint`) | nur beim Abschicken einer Frage an den Assistenten | SHA-256 über User-Agent, Sprachen, Zeitzone, Bildschirmgröße/Farbtiefe, Pixelverhältnis, Prozessorzahl, Plattform, Canvas-Testgrafik; nur der Hash verlässt den Browser | wird nicht im Browser gespeichert; serverseitig im Anfrage-Protokoll 2 Tage | Missbrauchsschutz: Limits gelten auch nach dem Löschen von Cookies | `frontend/src/api/fingerprint.js`, `services/assistant_guard.py` |
| 3 | Local Storage, Session Storage, IndexedDB | – | nicht genutzt | – | – | – |
| 4 | Inhalte Dritter (Schriften, Skripte, Karten, Videos, Tracking) | – | keine; Schriften und CSS werden lokal ausgeliefert (Phase 0, Schritt 5) | – | – | `frontend/` |

Nicht unter § 25 fallen Angaben, die der Browser bei jeder Verbindung ohnehin
mitsendet und die nicht aus dem Endgerät ausgelesen werden: IP-Adresse,
HTTP-Header (`User-Agent`, `Accept-Language`, `Sec-Fetch-*`) und der
TLS-ClientHello, den HAProxy als `X-TLS-*` weiterreicht
(`services/bot_signals.py`). Sie werden nach der DSGVO (Art. 6 Abs. 1 lit. f)
verarbeitet und mit den Anfrage-Protokollen nach 2 Tagen gelöscht. Diese
Abgrenzung ist nicht unumstritten; sie sollte in der rechtlichen Prüfung
bestätigt werden.

## Begründung je Zugriff

**1. Session-Cookie**
- Die Anmeldung ist ohne ein Sitzungsmerkmal technisch nicht möglich; das ist
  der Standardfall der Ausnahme.
- Die Geräte-ID wird gesetzt, wenn die Startseite den Assistenten lädt, weil
  der Assistent dort ohne Anmeldung angeboten wird. Er ist kostenpflichtig
  (KI-Aufrufe) und ohne Anfrage-Limits automatisiert ausnutzbar; die Limits
  brauchen einen Schlüssel je Gerät, die IP allein trifft hinter NAT viele
  Unbeteiligte (siehe `services/assistant_guard.py`). Missbrauchs- und
  Sicherheitsmaßnahmen für den gewünschten Dienst zählen nach Auffassung der
  Datenschutzkonferenz (Orientierungshilfe Telemedien) zu den unbedingt
  erforderlichen Zwecken.
- Dieselbe ID ordnet den Assistent-Verlauf zu (Rückfragen im Gespräch). Das ist
  Teil des vom Nutzer gestarteten Gesprächs, kein eigener Zweck.
- Warum nicht erst beim ersten `/ask`: Ein Client, der ohne Geräte-Cookie fragt,
  gilt als Bot-Signal und wird gedrosselt (`services/bot_signals.py`). Würde
  die ID erst bei der ersten Frage gesetzt, träfe das jeden echten Besucher.
  Der Inhalt bleibt ein Zufallswert ohne Bezug zu anderen Websites.

**2. Browser-Fingerprint**
- Wird nur berechnet, wenn der Nutzer aktiv eine Frage abschickt, also den
  Assistenten ausdrücklich nutzt.
- Erforderlich, weil sich die Limits sonst durch Löschen des Cookies umgehen
  ließen; ohne Fingerprint drosselt der Server strenger, der Dienst bleibt
  nutzbar.
- Datensparsam: Nur ein Hash wird übertragen; keine Wiedererkennung über
  andere Websites, keine Profilbildung, keine Weitergabe; Löschung nach 2 Tagen.

## Fristen und Umsetzung

- Anfrage-Protokolle (`assistant_requests`: IP, Geräte-ID, Fingerprint): 2 Tage,
  abgelaufene Sperren (`assistant_bans`) beim nächsten Aufräumen. Login-Fehlversuche
  (`login_failures`): 1 Tag. Gelöscht wird nebenbei bei der Nutzung und
  zusätzlich im täglichen Löschlauf (`services/retention.py`), damit die Fristen
  auch ohne Nutzung gelten.
- Assistent-Verlauf: 7 Tage ohne Aktivität bzw. sofort mit „Neues Gespräch“.

## Pflege

Bei jeder neuen Speicherung im Browser (Cookie, Local Storage, Service Worker,
eingebettete Inhalte Dritter, Analyse-Werkzeug) diese Tabelle und die
Datenschutzerklärung (Abschnitt 3, „Cookies“) anpassen. Dient ein Zugriff nicht
unbedingt dem gewünschten Dienst (z.B. Reichweitenmessung), ist vorher eine
Einwilligung nötig.
