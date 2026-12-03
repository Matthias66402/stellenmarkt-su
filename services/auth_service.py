import hashlib
import logging

from flask import session

import db

_logger = logging.getLogger(__name__)


def _auth_stamp(user):
    """Kurzer Fingerabdruck des Passwort-Hashes. Er steht in der Session und
    wird bei jeder Anfrage verglichen (refresh_session_user): Nach einer
    Passwortänderung sind alle anderen Sitzungen ungültig. Der Hash selbst ist
    gesalzen, der Fingerabdruck verrät nichts über das Passwort."""
    return hashlib.sha256(user["password_hash"].encode()).hexdigest()[:16]


def _clear_keep_device():
    """Session leeren, die Geräte-ID der KI-Assistent-Limits (api/assistant.py)
    bleibt - sonst gälte die nächste Frage auf der Startseite als Bot ohne Cookie."""
    device_id = session.get("device_id")
    session.clear()
    if device_id:
        session["device_id"] = device_id


def log_in_user(user):
    """Schreibt die Login-Session für einen Nutzer (dict wie von db.get_user()/
    db.get_user_by_email()). Die Session wird vorher geleert (keine Reste einer
    früheren Anmeldung) und läuft nach PERMANENT_SESSION_LIFETIME ohne
    Aktivität ab (app.py)."""
    _clear_keep_device()
    session.permanent = True
    session["user_id"] = user["id"]
    session["user_short_name"] = user["short_name"]
    session["user_role"] = user["role"]
    session["user_customer_id"] = user.get("customer_id")
    session["auth_stamp"] = _auth_stamp(user)
    session["instructions_ack_version"] = user.get("instructions_ack_version")


def log_out_user():
    _clear_keep_device()


def refresh_session_user():
    """Bei jeder Anfrage mit Login (before_request in app.py): Rolle,
    Stellenanbieter-Zuordnung und Kurzname aus der DB übernehmen - eine
    Rollenänderung durch einen Admin wirkt sofort, nicht erst nach dem nächsten
    Login. Gelöschte Nutzer und Sitzungen von vor einer Passwortänderung werden
    abgemeldet."""
    user_id = session.get("user_id")
    if not user_id:
        return
    user = db.get_user(user_id)
    if not user or session.get("auth_stamp") != _auth_stamp(user):
        log_out_user()
        return
    session["user_role"] = user["role"]
    session["user_customer_id"] = user.get("customer_id")
    session["user_short_name"] = user["short_name"]
    # Bestätigte Gebrauchsanweisung (services/operator_instructions.py)
    session["instructions_ack_version"] = user.get("instructions_ack_version")
    _touch_activity(user_id)


def _touch_activity(user_id):
    """Letzte Aktivität für die Löschfristen (services/retention.py) - darf die
    Anfrage nie scheitern lassen."""
    try:
        db.touch_user_activity(user_id)
    except Exception as e:  # noqa: BLE001
        _logger.warning("Aktivität von Nutzer %s nicht gespeichert: %s", user_id, e)
