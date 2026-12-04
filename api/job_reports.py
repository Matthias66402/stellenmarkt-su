"""Rechtswidrige Stellenanzeigen melden - Digital Services Act Art. 16, 17
(docs/compliance/impressum.md I3).

- Jede Person meldet eine Anzeige, auch ohne Konto: Grund, Begründung, Name,
  E-Mail und die Erklärung, nach bestem Wissen zu handeln (Art. 16 Abs. 2).
  Sie bekommt eine Eingangsbestätigung (Abs. 4), die Admins eine
  Benachrichtigung - beides per E-Mail, wenn SMTP konfiguriert ist.
- Admins entscheiden auf /reports ohne automatische Mittel (Abs. 6): Anzeige
  entfernen oder bestehen lassen, mit Begründung. Die meldende Person erfährt
  die Entscheidung (Abs. 5), der Stellenanbieter bei einer Entfernung eine
  Begründung mit Rechtsbehelf (Art. 17). Ohne SMTP liefert die Antwort die
  Texte, damit die Administration sie selbst verschickt."""
import logging
import re
import threading
from datetime import timedelta

from flask import Blueprint, jsonify, request, session

import db
from services import mailer

job_reports_api = Blueprint("job_reports_api", __name__, url_prefix="/api/job-reports")
_logger = logging.getLogger(__name__)

REASONS = {
    "diskriminierung": "Diskriminierung (z.B. Alter, Geschlecht, Herkunft, Religion, Behinderung; § 11 AGG)",
    "betrug": "Betrug oder Täuschung (z.B. erfundene Stelle, Datenabgriff, Vorabzahlung)",
    "persoenlichkeitsrecht": "Verletzung von Persönlichkeitsrechten oder Datenschutz",
    "sonstiges": "Sonstiger rechtswidriger Inhalt",
}
DECISIONS = {"removed": "entfernt", "kept": "nicht entfernt"}
MESSAGE_MIN = 10
MESSAGE_MAX = 2000
REASON_MIN = 10
# Schutz vor Flut: so viele Meldungen je E-Mail-Adresse und Tag.
MAX_PER_EMAIL_PER_DAY = 5
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _serialize(row):
    row = dict(row)
    for key in ("created_at", "handled_at"):
        if row.get(key):
            row[key] = row[key].isoformat()
    row["reason_label"] = REASONS.get(row.get("reason"), row.get("reason"))
    return row


def _send(to, subject, body):
    try:
        mailer.send_mail(to, subject, body)
        return True
    except Exception:  # noqa: BLE001 - eine Benachrichtigung darf den Ablauf nicht abbrechen
        _logger.warning("E-Mail zu einer Meldung konnte nicht gesendet werden.", exc_info=True)
        return False


def confirmation_text(report_id, position):
    return (f"Wir haben deine Meldung Nr. {report_id} zur Stellenanzeige „{position}“ erhalten.\n\n"
            "Ein Mensch prüft sie; automatische Entscheidungen gibt es dabei nicht. "
            "Über das Ergebnis informieren wir dich an diese Adresse.\n")


def reporter_decision_text(report, decision, reason):
    return (f"Zu deiner Meldung Nr. {report['id']} zur Stellenanzeige „{report['job_position']}“ "
            f"haben wir entschieden: Die Anzeige wurde {DECISIONS[decision]}.\n\n"
            f"Begründung: {reason}\n\n"
            "Die Entscheidung hat ein Mensch ohne automatische Mittel getroffen. "
            "Bist du nicht einverstanden, kannst du uns antworten oder den Rechtsweg beschreiten.\n")


def customer_statement_text(report, reason):
    """Begründung nach Art. 17 Abs. 3 DSA an den Stellenanbieter."""
    return (f"Ihre Stellenanzeige „{report['job_position']}“ wurde von der Plattform entfernt.\n\n"
            f"Art der Maßnahme: Entfernung der Anzeige (sie ist nicht mehr sichtbar).\n"
            f"Anlass: Meldung eines Dritten wegen: {REASONS.get(report['reason'], report['reason'])}.\n"
            f"Sachverhalt und Gründe: {reason}\n"
            "Automatische Mittel: Die Meldung wurde von einem Menschen geprüft und entschieden; "
            "automatische Mittel wurden nicht eingesetzt.\n"
            "Rechtsgrundlage: Die Anzeige ist nach unserer Prüfung rechtswidrig "
            "(Art. 3 Buchst. h Verordnung (EU) 2022/2065).\n\n"
            "Rechtsbehelf: Sie können der Entscheidung widersprechen, indem Sie auf diese Nachricht "
            "antworten; wir prüfen sie dann erneut. Außerdem steht Ihnen der Rechtsweg zu den "
            "ordentlichen Gerichten offen.\n")


def _after_create(report_id, position, email):
    if not mailer.configured():
        return
    _send(email, "Eingang deiner Meldung", confirmation_text(report_id, position))
    for admin in db.admin_emails():
        _send(admin, "Neue Meldung einer Stellenanzeige",
              f"Neue Meldung Nr. {report_id} zur Stellenanzeige „{position}“. Bitte bearbeiten unter /reports.\n")


def _after_decision(report, decision, reporter_text, customer_text):
    if not mailer.configured():
        return
    reporter_ok = _send(report["reporter_email"], "Entscheidung zu deiner Meldung", reporter_text)
    customer_ok = None
    if customer_text:
        recipients = db.customer_emails(report.get("customer_id"))
        customer_ok = bool(recipients) and all(
            [_send(to, "Entfernung Ihrer Stellenanzeige", customer_text) for to in recipients])
    db.mark_job_report_notified(report["id"], reporter=reporter_ok, customer=customer_ok)


@job_reports_api.route("", methods=["POST"])
def create_job_report():
    """Stellenanzeige als rechtswidrig melden (DSA Art. 16), auch ohne Anmeldung.
    ---
    tags:
      - Job reports
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [job_id, reason, message, name, email, good_faith]
          properties:
            job_id: {type: integer}
            reason: {type: string, enum: [diskriminierung, betrug, persoenlichkeitsrecht, sonstiges]}
            message: {type: string, description: "Warum ist die Anzeige rechtswidrig? 10-2000 Zeichen."}
            name: {type: string, description: "Pflicht ohne Anmeldung; angemeldet aus dem Konto."}
            email: {type: string, description: "Pflicht ohne Anmeldung; angemeldet aus dem Konto."}
            good_faith: {type: boolean, description: "Erklärung, nach bestem Wissen zu handeln (Art. 16 Abs. 2 d)."}
    responses:
      201:
        description: Meldung gespeichert.
      400:
        description: Angaben fehlen oder sind ungültig.
      404:
        description: Stelle nicht gefunden.
      429:
        description: Zu viele Meldungen von dieser E-Mail-Adresse.
    """
    data = request.get_json(silent=True) or {}
    reason = data.get("reason")
    message = (data.get("message") or "").strip()
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    user_id = session.get("user_id")
    account = db.get_user(user_id) if user_id else None
    if account:  # angemeldet: Name und E-Mail aus dem Konto
        name = name or f"{account['first_name']} {account['last_name']}".strip()
        email = email or account["email"]
    if reason not in REASONS:
        return jsonify(error="Bitte einen Grund auswählen."), 400
    if not MESSAGE_MIN <= len(message) <= MESSAGE_MAX:
        return jsonify(error=f"Bitte begründe die Meldung in {MESSAGE_MIN} bis {MESSAGE_MAX} Zeichen."), 400
    if not 2 <= len(name) <= 200:
        return jsonify(error="Bitte gib deinen Namen an."), 400
    if len(email) > 255 or not _EMAIL_RE.match(email):
        return jsonify(error="Bitte gib eine gültige E-Mail-Adresse an."), 400
    if data.get("good_faith") is not True:
        return jsonify(error="Bitte bestätige, dass deine Angaben nach bestem Wissen richtig sind."), 400
    try:
        job = db.get_job(int(data.get("job_id")))
    except (TypeError, ValueError):
        job = None
    if not job:
        return jsonify(error="Stelle nicht gefunden."), 404
    if db.count_recent_job_reports(email, db.db_now() - timedelta(days=1)) >= MAX_PER_EMAIL_PER_DAY:
        return jsonify(error="Von dieser E-Mail-Adresse kamen heute schon mehrere Meldungen. "
                             "Bitte versuche es morgen wieder."), 429

    report_id = db.create_job_report(job, reason, message, name, email,
                                      reporter_user_id=account and account["id"])
    threading.Thread(target=_after_create, daemon=True, args=(report_id, job["position"], email)).start()
    return jsonify(success=True, id=report_id, confirmation_mail=mailer.configured()), 201


@job_reports_api.route("", methods=["GET"])
def list_job_reports():
    """Alle Meldungen (nur Admins), optional ?status=open|done.
    ---
    tags:
      - Job reports
    security:
      - sessionAuth: []
    parameters:
      - in: query
        name: status
        type: string
        enum: [open, done]
    responses:
      200:
        description: Meldungen, neueste zuerst, dazu open_count und reasons.
      403:
        description: Nur für Admins.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    status = request.args.get("status")
    if status not in (None, "", "open", "done"):
        return jsonify(error="Unbekannter Status."), 400
    rows = db.list_job_reports(status=status or None)
    return jsonify(job_reports=[_serialize(r) for r in rows], open_count=db.count_open_job_reports())


@job_reports_api.route("/<int:report_id>", methods=["PATCH"])
def decide_job_report(report_id):
    """Über eine Meldung entscheiden (nur Admins): Anzeige entfernen oder nicht.
    ---
    tags:
      - Job reports
    security:
      - sessionAuth: []
    parameters:
      - in: path
        name: report_id
        type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [decision, reason]
          properties:
            decision: {type: string, enum: [removed, kept]}
            reason: {type: string, description: "Begründung; geht an die meldende Person und bei Entfernung an den Stellenanbieter."}
    responses:
      200:
        description: Entschieden; enthält die Benachrichtigungstexte und ob sie per E-Mail gehen.
      400:
        description: Entscheidung oder Begründung fehlt.
      403:
        description: Nur für Admins.
      404:
        description: Meldung nicht gefunden.
      409:
        description: Schon entschieden.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    data = request.get_json(silent=True) or {}
    decision = data.get("decision")
    reason = (data.get("reason") or "").strip()[:MESSAGE_MAX]
    if decision not in DECISIONS:
        return jsonify(error="Bitte entscheiden: entfernen oder bestehen lassen."), 400
    if len(reason) < REASON_MIN:
        return jsonify(error="Bitte die Entscheidung begründen."), 400
    report = db.get_job_report(report_id)
    if not report:
        return jsonify(error="Meldung nicht gefunden."), 404
    if report["status"] == "done":
        return jsonify(error="Über diese Meldung ist schon entschieden."), 409

    if decision == "removed" and report.get("job_id"):
        db.delete_job(report["job_id"])
    db.decide_job_report(report_id, session["user_id"], decision, reason)
    reporter_text = reporter_decision_text(report, decision, reason)
    customer_text = customer_statement_text(report, reason) if decision == "removed" else None
    threading.Thread(target=_after_decision, daemon=True,
                     args=(report, decision, reporter_text, customer_text)).start()
    return jsonify(success=True, mail=mailer.configured(), reporter_text=reporter_text,
                   customer_text=customer_text,
                   customer_emails=db.customer_emails(report.get("customer_id")) if customer_text else [])
