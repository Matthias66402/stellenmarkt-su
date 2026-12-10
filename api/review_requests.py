"""Menschliche Prüfung einer Matching-Einschätzung anfordern (Einwand) -
KI-Verordnung Art. 14 (menschliche Aufsicht), DSGVO Art. 22 Abs. 3.

Bewerber:innen (Rolle 'user') schicken zu einem Treffer (Stelle +
Lebenslauf-Version) eine Nachricht; Admins sehen alle Anfragen auf /reviews,
prüfen Einschätzung und Begründung und vermerken das Ergebnis: fest
(bestätigt / trifft nicht zu / Fehler im System, models/review_request.OUTCOMES)
und als Begründung im Freitext. Wenn SMTP
konfiguriert ist (services/mailer.py), bekommen Admins eine E-Mail zu jeder neuen
Anfrage und die Person eine E-Mail mit dem Ergebnis, sobald die Anfrage erledigt
ist; ohne SMTP steht das Ergebnis nur unter "Meine Lebensläufe"."""
import os
import logging
import threading

from flask import Blueprint, jsonify, request, session

import db
from models.review_request import OUTCOMES
from services import mailer

review_requests_api = Blueprint("review_requests_api", __name__, url_prefix="/api/review-requests")
_logger = logging.getLogger(__name__)

MESSAGE_MIN = 10
MESSAGE_MAX = 2000
# Schutz vor Flut: so viele offene Anfragen darf eine Person gleichzeitig haben.
MAX_OPEN_PER_USER = 5


def _serialize(row):
    row = dict(row)
    for key in ("created_at", "handled_at"):
        if row.get(key):
            row[key] = row[key].isoformat()
    row["outcome_label"] = OUTCOMES.get(row.get("outcome"))
    return row


def _notify_admins(request_id, user_name, position):
    if not mailer.configured():
        return
    body = (f"{user_name} bittet um eine menschliche Prüfung der Matching-Einschätzung"
            f"{f' zur Stelle „{position}“' if position else ''}.\n\n"
            f"Bitte bearbeiten unter /reviews (Anfrage {request_id}).\n")
    for email in db.admin_emails():
        try:
            mailer.send_mail(email, "Neue Anfrage auf menschliche Prüfung", body)
        except Exception:  # noqa: BLE001 - Benachrichtigung darf die Anfrage nicht scheitern lassen
            _logger.warning("Benachrichtigung über Prüfanfrage %s an Admin fehlgeschlagen.", request_id,
                            exc_info=True)


def result_text(user_name, position, note, outcome=None):
    """E-Mail an die Person, sobald ihre Anfrage erledigt ist (ohne Namen des Admins)."""
    label = OUTCOMES.get(outcome)
    base_url = os.environ.get("APP_BASE_URL", "").rstrip("/")
    link = f": {base_url}/resumes" if base_url else "."  # ohne APP_BASE_URL kein halber Link
    return (f"Hallo {user_name},\n\n"
            f"deine Anfrage auf menschliche Prüfung der Matching-Einschätzung"
            f"{f' zur Stelle „{position}“' if position else ''} ist erledigt.\n\n"
            + (f"Ergebnis der Prüfung: {label}\n\nBegründung: {note}\n\n" if label
               else f"Ergebnis der Prüfung: {note}\n\n") +
            "Die Prüfung hat ein Mensch vorgenommen. Du findest das Ergebnis auch unter "
            f"„Meine Lebensläufe“ im Kasten „Deine Prüfanfragen“{link}\n")


def _notify_requester(request_id, email, body):
    try:
        mailer.send_mail(email, "Deine Prüfanfrage ist erledigt", body)
    except Exception:  # noqa: BLE001 - Benachrichtigung darf die Entscheidung nicht scheitern lassen
        _logger.warning("Benachrichtigung über erledigte Prüfanfrage %s fehlgeschlagen.", request_id,
                        exc_info=True)


@review_requests_api.route("", methods=["POST"])
def create_review_request():
    """Menschliche Prüfung einer Einschätzung anfordern (nur Rolle 'user', eigene Lebensläufe).
    ---
    tags:
      - Review requests
    security:
      - sessionAuth: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [message]
          properties:
            message: {type: string, description: "Was soll geprüft werden? 10-2000 Zeichen."}
            job_id: {type: integer}
            resume_id: {type: integer, description: "Eigene Lebenslauf-Version des Treffers."}
    responses:
      201:
        description: Anfrage gespeichert.
      400:
        description: Nachricht zu kurz/lang oder unbekannte Stelle/Lebenslauf.
      403:
        description: Nur für angemeldete Bewerber:innen.
      429:
        description: Zu viele offene Anfragen.
    """
    user_id = session.get("user_id")
    if not user_id or session.get("user_role") != "user":
        return jsonify(error="Nur für angemeldete Bewerber:innen."), 403
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not MESSAGE_MIN <= len(message) <= MESSAGE_MAX:
        return jsonify(error=f"Bitte beschreibe dein Anliegen in {MESSAGE_MIN} bis {MESSAGE_MAX} Zeichen."), 400

    try:
        job_id = int(data["job_id"]) if data.get("job_id") is not None else None
        resume_id = int(data["resume_id"]) if data.get("resume_id") is not None else None
    except (TypeError, ValueError):
        return jsonify(error="Ungültige Stelle bzw. ungültiger Lebenslauf."), 400
    job = resume = None
    if job_id is not None:
        job = db.get_job(job_id)
        if not job:
            return jsonify(error="Stelle nicht gefunden."), 400
    if resume_id is not None:
        resume = db.get_resume(resume_id)
        if not resume or resume["user_id"] != user_id:
            return jsonify(error="Lebenslauf nicht gefunden."), 400
    if db.count_open_review_requests(user_id) >= MAX_OPEN_PER_USER:
        return jsonify(error="Du hast schon mehrere offene Anfragen. Bitte warte, bis sie bearbeitet sind."), 429

    similarity = None
    if job and resume:
        value = db.job_similarity(job["id"], resume.get("embedding"))
        similarity = f"{value * 100:.1f}" if value is not None else None
    request_id = db.create_review_request(user_id, message, job_id=job and job["id"],
                                          resume_id=resume and resume["id"], similarity=similarity)
    user = db.get_user(user_id)
    threading.Thread(target=_notify_admins, daemon=True,
                     args=(request_id, f"{user['first_name']} {user['last_name']}",
                           job and job["position"])).start()
    return jsonify(success=True, id=request_id), 201


@review_requests_api.route("/mine", methods=["GET"])
def my_review_requests():
    """Eigene Anfragen mit Status und Antwort.
    ---
    tags:
      - Review requests
    security:
      - sessionAuth: []
    responses:
      200:
        description: Liste der eigenen Anfragen.
      401:
        description: Nicht angemeldet.
    """
    user_id = session.get("user_id")
    if not user_id:
        return jsonify(error="Nicht angemeldet."), 401
    rows = db.list_review_requests(user_id=user_id)
    for row in rows:
        row.pop("handled_by", None)
        row.pop("user_email", None)
    return jsonify(review_requests=[_serialize(r) for r in rows])


@review_requests_api.route("", methods=["GET"])
def list_review_requests():
    """Alle Anfragen (nur Admins), optional ?status=open|done.
    ---
    tags:
      - Review requests
    security:
      - sessionAuth: []
    parameters:
      - in: query
        name: status
        type: string
        enum: [open, done]
    responses:
      200:
        description: Anfragen, neueste zuerst, dazu open_count.
      403:
        description: Nur für Admins.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    status = request.args.get("status")
    if status not in (None, "", "open", "done"):
        return jsonify(error="Unbekannter Status."), 400
    rows = db.list_review_requests(status=status or None)
    return jsonify(review_requests=[_serialize(r) for r in rows], open_count=db.count_open_review_requests(),
                   outcomes=OUTCOMES)


@review_requests_api.route("/<int:request_id>", methods=["PATCH"])
def update_review_request(request_id):
    """Anfrage als erledigt markieren bzw. wieder öffnen (nur Admins).
    ---
    tags:
      - Review requests
    security:
      - sessionAuth: []
    parameters:
      - in: path
        name: request_id
        type: integer
        required: true
      - in: body
        name: body
        schema:
          type: object
          properties:
            status: {type: string, enum: [open, done]}
            outcome: {type: string, enum: [confirmed, not_accurate, system_error], description: "Ergebnis der Prüfung; Pflicht bei done."}
            admin_note: {type: string, description: "Begründung des Ergebnisses; sieht die Person in ihrer Übersicht."}
    responses:
      200:
        description: Gespeichert.
      403:
        description: Nur für Admins.
      404:
        description: Anfrage nicht gefunden.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    data = request.get_json(silent=True) or {}
    status = data.get("status", "done")
    if status not in ("open", "done"):
        return jsonify(error="Unbekannter Status."), 400
    note = (data.get("admin_note") or "").strip()[:MESSAGE_MAX] or None
    outcome = data.get("outcome") or None
    if outcome is not None and outcome not in OUTCOMES:
        return jsonify(error="Unbekanntes Ergebnis."), 400
    if status == "done" and not outcome:
        return jsonify(error="Bitte das Ergebnis der Prüfung auswählen."), 400
    if status == "done" and not note:
        return jsonify(error="Bitte das Ergebnis der Prüfung kurz begründen."), 400
    if not db.resolve_review_request(request_id, session["user_id"], note, status, outcome):
        return jsonify(error="Anfrage nicht gefunden."), 404
    mail = False
    if status == "done" and mailer.configured():
        item = db.get_review_request(request_id)
        person = db.get_user(item["user_id"]) if item else None
        if person and person.get("email"):
            job = db.get_job(item["job_id"]) if item.get("job_id") else None
            name = f"{person.get('first_name') or ''} {person.get('last_name') or ''}".strip()
            body = result_text(name, job["position"] if job else None, note, outcome)
            threading.Thread(target=_notify_requester, daemon=True,
                             args=(request_id, person["email"], body)).start()
            mail = True
    return jsonify(success=True, mail=mail)
