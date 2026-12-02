"""Login-Bremse gegen das Durchprobieren von Passwörtern.

Gezählt werden fehlgeschlagene Anmeldungen im Fenster WINDOW:
- je Konto (E-Mail): ab ACCOUNT_LIMIT Fehlversuchen wird weiteres Probieren
  für dieses Konto gebremst, egal von welcher IP (gezielter Angriff);
- je IP: ab IP_LIMIT Fehlversuchen über alle Konten (Durchprobieren vieler
  Konten). Großzügiger, weil hinter NAT viele Nutzer eine IP teilen.

Gebremst heißt: 429 mit Retry-After, bis genug Fehlversuche aus dem Fenster
gefallen sind - das Passwort wird dann gar nicht erst geprüft. Eine
erfolgreiche Anmeldung setzt den Zähler des Kontos zurück.

Gespeichert wird statt der E-Mail ein HMAC mit SECRET_KEY (nicht
umkehrbar, auch nicht per Wörterbuch ohne den Schlüssel), Einträge werden
nach einem Tag gelöscht (models/login_guard.py)."""
import hashlib
import hmac
import math
import os
from datetime import timedelta

import db

WINDOW = timedelta(minutes=15)
ACCOUNT_LIMIT = 5
IP_LIMIT = 30


def account_key(email):
    secret = os.environ.get("SECRET_KEY", "").encode()
    return hmac.new(secret, (email or "").strip().lower().encode(), hashlib.sha256).hexdigest()


def retry_after(email, ip):
    """Sekunden bis zum nächsten erlaubten Versuch, oder None, wenn der Login
    geprüft werden darf."""
    now = db.db_now()
    wait = None
    for kind, value, limit in (("account", account_key(email), ACCOUNT_LIMIT), ("ip", ip, IP_LIMIT)):
        times = db.login_failure_times(kind, value, now - WINDOW)
        if len(times) >= limit:
            # Die (len - limit + 1)-älteste Fehlanmeldung muss aus dem Fenster fallen.
            seconds = max(1, math.ceil((times[len(times) - limit] + WINDOW - now).total_seconds()))
            wait = seconds if wait is None else max(wait, seconds)
    return wait


def record_failure(email, ip):
    db.record_login_failure(account_key(email), ip)


def record_success(email):
    db.clear_login_failures(account_key(email))
