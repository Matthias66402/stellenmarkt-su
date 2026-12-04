import io
import math
from datetime import date

from flask import Blueprint, jsonify, request, send_file, session
from werkzeug.security import check_password_hash, generate_password_hash

import db
from db import DEFAULT_ROLE, ROLES
from services.permissions import candidate_visible, job_management_permission, user_read_permission
from services import ai_log, bot_signals, login_guard
from services.operator_instructions import INSTRUCTIONS_VERSION, matching_allowed, self_test_passed
from services.account_service import delete_account, export_account
from services.auth_service import log_in_user, log_out_user
from services.pii_masking import invalidate_known_names

users_api = Blueprint("users_api", __name__, url_prefix="/api/users")

_DATE_FIELDS = ("created_at", "updated_at", "visible_consent_at", "instructions_ack_at")


def _serialize_dates(row):
    for field in _DATE_FIELDS:
        value = row.get(field)
        if value is not None and hasattr(value, "isoformat"):
            row[field] = value.isoformat()
    return row


def _serialize_resume(row):
    """Wie in api/resumes.py: embedding/match_profile (nur fürs Matching) und content
    (voller Text, die Anzeige läuft über die Datei) gehören nicht in die Antwort."""
    row = _serialize_dates(dict(row))
    row.pop("embedding", None)
    row.pop("match_profile", None)
    row.pop("content", None)
    row.pop("deleted_at", None)
    return row


def _serialize_user(row):
    """Wie _serialize_dates, entfernt zusätzlich den Passwort-Hash - der darf
    die API nie verlassen, auch nicht gehasht."""
    row = _serialize_dates(dict(row))
    row.pop("password_hash", None)
    return row


def _is_admin():
    return session.get("user_role") == "admin"


def _with_instructions_status(user):
    """Für Admins und das eigene Konto bei Stellenanbieter-Konten: hat das Konto die aktuelle
    Anleitung zum KI-Matching bestätigt? Seit Version 3 heißt das auch:
    Selbsttest bestanden und prüfende Personen bestätigt (ki-kompetenz.md S1).
    Bestätigte Version und Zeitpunkt stehen schon in instructions_ack_version/_at."""
    if user.get("role") == "customer":
        user["instructions_current"] = user.get("instructions_ack_version") == INSTRUCTIONS_VERSION
    return user


def _is_self(user_id):
    """True, wenn user_id der eingeloggte Nutzer selbst ist (eigenes Profil)."""
    return session.get("user_id") is not None and session.get("user_id") == user_id


@users_api.route("", methods=["GET"])
def list_users():
    """Alle Nutzer auflisten (Admins und 'customer'-Nutzer).
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    responses:
      200:
        description: Nutzerliste (ohne Passwort-Hash) plus verfügbare Rollen und Stellenanbieter.
      403:
        description: Nicht berechtigt.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if not user_read_permission():
        return jsonify(error="Nicht berechtigt - Bitte kontaktieren Sie uns für weitere Informationen."), 403
    # 'customer' sieht nur Bewerber:innen, die der Anzeige zugestimmt haben.
    users = [_serialize_user(u) for u in db.list_users(visible_candidates_only=not _is_admin())]
    # Letzte Aktivität (Löschfristen, services/retention.py) nur für Admins.
    if _is_admin():
        last_seen = db.last_seen_by_user()
        for user in users:
            seen = last_seen.get(user["id"])
            user["last_seen_at"] = seen.isoformat() if seen else None
            _with_instructions_status(user)
    return jsonify(
        users=users,
        roles=ROLES,
        customers=[_serialize_dates(dict(c)) for c in db.list_customers()],
        instructions_version=INSTRUCTIONS_VERSION,
    )


@users_api.route("", methods=["POST"])
def create_user():
    """Neuen Nutzer anlegen, inkl. Rollenvergabe (nur Admins).
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [first_name, last_name, short_name, email, password]
          properties:
            first_name: {type: string}
            last_name: {type: string}
            short_name: {type: string}
            email: {type: string, format: email}
            password: {type: string, format: password}
            role: {type: string, description: "Eine der verfügbaren Rollen, siehe GET /api/users."}
            zip: {type: string}
            city: {type: string}
            customer_id: {type: integer, description: "Nur bei role='customer' berücksichtigt."}
    responses:
      201:
        description: Nutzer wurde angelegt.
        schema:
          $ref: '#/definitions/SuccessResponse'
      400:
        description: Pflichtfeld fehlt.
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: Nicht berechtigt.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if not _is_admin():
        return jsonify(error="Nicht berechtigt - Bitte kontaktieren Sie uns für weitere Informationen."), 403

    data = request.get_json(silent=True) or {}
    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    short_name = (data.get("short_name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    role = data.get("role") or DEFAULT_ROLE
    if role not in ROLES:
        role = DEFAULT_ROLE
    zip_code = (data.get("zip") or "").strip() or None
    city = (data.get("city") or "").strip() or None
    customer_id = data.get("customer_id") or None
    if role != "customer":
        customer_id = None

    if not (first_name and last_name and short_name and email and password):
        return jsonify(error="Bitte alle Pflichtfelder ausfüllen."), 400

    db.create_user(first_name, last_name, short_name, email, generate_password_hash(password), role, zip_code, city, customer_id)
    invalidate_known_names()
    return jsonify(success=True), 201


@users_api.route("/<int:user_id>", methods=["GET"])
def get_user(user_id):
    """Einen Nutzer ansehen, inkl. dessen Lebensläufen (Admins und 'customer'-Nutzer,
    außerdem jeder eingeloggte Nutzer sich selbst).
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
      - name: job_id
        in: query
        type: integer
        required: false
        description: "Optional: Stelle, für die matching_job (Ähnlichkeit der besten Lebenslauf-Version) berechnet wird - nur für Admins, den Stellenanbieter der Stelle oder die Person selbst."
    responses:
      200:
        description: Nutzer (ohne Passwort-Hash) plus dessen Lebensläufe und ggf. matching_job.
      403:
        description: Nicht berechtigt.
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: Nicht gefunden.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if not (user_read_permission() or _is_self(user_id)):
        return jsonify(error="Nicht berechtigt - Bitte kontaktieren Sie uns für weitere Informationen."), 403

    user = db.get_user(user_id)
    # Ohne Einwilligung wie nicht vorhanden - verrät nicht, ob es die Person gibt.
    if not user or not candidate_visible(user):
        return jsonify(error="Nicht gefunden."), 404

    resumes = db.list_resumes_for_user(user_id)
    job_id = request.args.get("job_id", type=int)
    # Zugriffsprotokoll (KI-Verordnung Art. 26, Auskunft Art. 15/86): wer hat
    # das Profil einer anderen Person geöffnet; eigene Aufrufe zählen nicht.
    ai_log.log_access("profile_view", user_id, job_id=job_id)
    serialized = _serialize_user(user)
    if _is_admin() or _is_self(user_id):  # Admins und das eigene Konto (Einstellungen)
        _with_instructions_status(serialized)
    return jsonify(
        user=serialized,
        resumes=[_serialize_resume(r) for r in resumes],
        matching_job=_matching_job(job_id, user_id, resumes),
    )


def _matching_job(job_id, user_id, resumes):
    """'Passende Stelle' auf der Kandidatenseite (erreicht über 'Passende
    Kandidat:innen' einer Stelle): Ähnlichkeit der besten Lebenslauf-Version
    zu genau dieser Stelle. Gleiche Sichtbarkeit wie die Begründung (Admin,
    Stellenanbieter der Stelle, Person selbst) und gleiche Regeln wie
    find_matching_resumes: zugeschnittene Versionen zählen nur für ihre
    Zielstelle. None ohne job_id/Berechtigung, sonst resume_id/similarity
    None, wenn (noch) kein Embedding vorliegt."""
    if not job_id:
        return None
    job = db.get_job(job_id)
    if not job:
        return None
    permission = job_management_permission()
    if not (permission == "admin" or permission == job["customer_id"] or _is_self(user_id)):
        return None
    if not matching_allowed():  # angehalten oder Gebrauchsanweisung nicht bestätigt
        return None

    best_resume_id, best_similarity = None, None
    for resume in resumes:
        if resume.get("target_job_id") not in (None, job_id):
            continue
        similarity = db.job_similarity(job_id, resume.get("embedding"))
        if similarity is not None and (best_similarity is None or similarity > best_similarity):
            best_resume_id, best_similarity = resume["id"], similarity
    if best_resume_id is not None:
        ai_log.log_decision("match_score", [{"resume_id": best_resume_id, "user_id": user_id,
                                             "score": round(best_similarity, 4)}], job_id=job_id)
    return {
        "id": job["id"], "position": job["position"], "city": job["city"],
        "customer_name": job["customer_name"], "resume_id": best_resume_id, "similarity": best_similarity,
    }


@users_api.route("/me/seen-by", methods=["GET"])
def my_seen_by():
    """Wer hat mich gesehen? Zugriffe von Stellenanbietern und Administration
    auf Profil und Lebenslauf sowie Matching-Ausgaben, in denen die Person
    vorkam (KI-Verordnung Art. 86, aus den Protokollen von Schritt 3). Nur
    Rolle 'user', nur für sich selbst.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    responses:
      200:
        description: "events: kind (suggested, score_viewed, search, explained, profile_view, resume_file), at, by (customer/admin), company, job_id, job_position, resume_id, score, count; retention_days."
      403:
        description: Nur für angemeldete Bewerber:innen.
    """
    if session.get("user_role") != "user" or not session.get("user_id"):
        return jsonify(error="Nicht berechtigt."), 403
    return jsonify(events=ai_log.visibility_report(session["user_id"]), retention_days=ai_log.retention().days)


@users_api.route("/me/instructions-ack", methods=["POST"])
def acknowledge_instructions():
    """Gebrauchsanweisung des Matchings bestätigen (Stellenanbieter, KI-Verordnung
    Art. 13/26). Erst danach zeigt die App ihnen Kandidatenlisten, Trefferzahlen,
    Einzelwerte, Begründungen und die Personensuche. Verlangt den bestandenen
    Selbsttest (alle Antworten richtig) und die Bestätigung, dass die prüfenden
    Personen die Anleitung kennen (KI-Verordnung Art. 4, 26 Abs. 2).
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - in: body
        name: body
        schema:
          type: object
          required: [version, answers, staff_trained]
          properties:
            version: {type: integer, description: "gelesene Version (instructions_version aus /api/legal)"}
            answers: {type: array, items: {type: integer}, description: "gewählte Option je Frage des Selbsttests (self_test aus /api/legal)"}
            staff_trained: {type: boolean, description: "Die Personen, die Vorschläge prüfen, kennen die Anleitung."}
    responses:
      200:
        description: Bestätigt.
      400:
        description: Selbsttest nicht bestanden oder Bestätigung zum Personal fehlt.
      403:
        description: Nur für Stellenanbieter.
      409:
        description: Veraltete Version gelesen - Seite neu laden.
    """
    if session.get("user_role") != "customer" or not session.get("user_id"):
        return jsonify(error="Nicht berechtigt."), 403
    data = request.get_json(silent=True) or {}
    if data.get("version") != INSTRUCTIONS_VERSION:
        return jsonify(error="Die Anleitung wurde inzwischen geändert. Bitte lade die Seite neu."), 409
    if not self_test_passed(data.get("answers")):
        return jsonify(error="Bitte beantworte alle Fragen des Selbsttests richtig."), 400
    if data.get("staff_trained") is not True:
        return jsonify(error="Bitte bestätige, dass die prüfenden Personen die Anleitung kennen."), 400
    db.acknowledge_instructions(session["user_id"], INSTRUCTIONS_VERSION)
    session["instructions_ack_version"] = INSTRUCTIONS_VERSION
    return jsonify(ok=True, version=INSTRUCTIONS_VERSION)


@users_api.route("/me/visibility", methods=["PUT"])
def update_my_visibility():
    """Einwilligung, für Stellenanbieter sichtbar zu sein, erteilen oder
    widerrufen (nur Rolle 'user', nur für sich selbst).
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [visible]
          properties:
            visible: {type: boolean}
    responses:
      200:
        description: Neuer Stand der Einwilligung.
      403:
        description: Nicht angemeldet oder nicht Rolle user.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if session.get("user_role") != "user" or not session.get("user_id"):
        return jsonify(error="Nicht berechtigt."), 403
    data = request.get_json(silent=True) or {}
    db.set_visible_to_employers(session["user_id"], data.get("visible") is True)
    user = db.get_user(session["user_id"])
    consent_at = user["visible_consent_at"]
    return jsonify(visible_to_employers=user["visible_to_employers"],
                   visible_consent_at=consent_at.isoformat() if consent_at else None)


@users_api.route("/<int:user_id>", methods=["PUT"])
def update_user(user_id):
    """Nutzer bearbeiten: jeder eingeloggte Nutzer sich selbst, Admins zusätzlich
    die Rolle fremder Nutzer.

    Eigener Eintrag: alle Felder inkl. Passwort; role/customer_id aber nur bei
    Admins und nur, wenn mitgeschickt (sonst bleiben sie unverändert). Fremde
    Nutzer (nur Admins): nur role und customer_id, der Rest wird ignoriert.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [first_name, last_name, short_name, email]
          properties:
            first_name: {type: string}
            last_name: {type: string}
            short_name: {type: string}
            email: {type: string, format: email}
            password: {type: string, format: password, description: "Optional - nur bei Änderung angeben."}
            role: {type: string}
            zip: {type: string}
            city: {type: string}
            customer_id: {type: integer, description: "Nur bei role='customer' berücksichtigt."}
    responses:
      200:
        description: Nutzer wurde aktualisiert.
        schema:
          $ref: '#/definitions/SuccessResponse'
      400:
        description: Pflichtfeld fehlt.
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: Nicht berechtigt.
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: Nicht gefunden.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    is_self = _is_self(user_id)
    if not (is_self or _is_admin()):
        return jsonify(error="Nicht berechtigt."), 403

    current = db.get_user(user_id)
    if not current:
        return jsonify(error="Nicht gefunden."), 404

    data = request.get_json(silent=True) or {}
    # Rolle nur durch Admins und nur, wenn mitgeschickt - das eigene Profil
    # (Konto-Menü -> 'Bearbeiten') zeigt keine Rolle an und schickt keine.
    if _is_admin() and "role" in data:
        role = data.get("role") or DEFAULT_ROLE
        if role not in ROLES:
            role = DEFAULT_ROLE
        customer_id = data.get("customer_id") or None
        if role != "customer":
            customer_id = None
    else:
        role = current["role"]
        customer_id = current["customer_id"]

    # Fremde Nutzer: Admins dürfen nur Rolle (inkl. Stellenanbieter-Zuordnung)
    # ändern, Stammdaten und Passwort nur beim eigenen Eintrag.
    if not is_self:
        db.update_user_role(user_id, role, customer_id)
        return jsonify(success=True)

    first_name = (data.get("first_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    short_name = (data.get("short_name") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    password_hash = generate_password_hash(password) if password else None
    zip_code = (data.get("zip") or "").strip() or None
    city = (data.get("city") or "").strip() or None

    if not (first_name and last_name and short_name and email):
        return jsonify(error="Bitte alle Pflichtfelder ausfüllen."), 400
    existing = db.get_user_by_email(email)
    if existing and existing["id"] != user_id:
        return jsonify(error="Diese E-Mail-Adresse ist bereits registriert."), 400

    db.update_user(user_id, first_name, last_name, short_name, email, role, password_hash, zip_code, city, customer_id)
    invalidate_known_names()
    # Session neu schreiben: Kurzname/Rolle für das Konto-Menü und - nach einer
    # Passwortänderung - der neue auth_stamp; andere Sitzungen mit dem alten
    # Passwort sind damit abgemeldet (services/auth_service.py).
    log_in_user(db.get_user(user_id))
    return jsonify(success=True)


def _last_admin(user):
    """True, wenn user der einzige Admin ist - dann darf das Konto nicht
    gelöscht werden, sonst hätte niemand mehr Admin-Rechte."""
    return user["role"] == "admin" and db.count_admins() <= 1


def _confirm_own_password():
    """Eingeloggten Nutzer laden und das Passwort aus dem Body prüfen (Löschen,
    Export). Fehlversuche zählen für die Login-Bremse. Gibt (user, None) oder
    (None, Fehlerantwort) zurück."""
    user_id = session.get("user_id")
    user = db.get_user(user_id) if user_id else None
    if not user:
        return None, (jsonify(error="Nicht angemeldet."), 401)

    ip = bot_signals.client_ip(request.headers, request.remote_addr)
    wait = login_guard.retry_after(user["email"], ip)
    if wait:
        response = jsonify(error=f"Zu viele Fehlversuche. Bitte in ca. {math.ceil(wait / 60)} Minute(n) "
                                 "erneut versuchen.", retry_after=wait)
        response.status_code = 429
        response.headers["Retry-After"] = str(wait)
        return None, response

    data = request.get_json(silent=True) or {}
    if not check_password_hash(user["password_hash"], data.get("password") or ""):
        login_guard.record_failure(user["email"], ip)
        return None, (jsonify(error="Das Passwort ist falsch."), 401)
    return user, None


def _export_response(user_id):
    archive = export_account(user_id)
    if archive is None:
        return jsonify(error="Nicht gefunden."), 404
    response = send_file(io.BytesIO(archive), mimetype="application/zip", as_attachment=True,
                         download_name=f"stellenmarkt-daten-{date.today():%Y-%m-%d}.zip")
    response.headers["Cache-Control"] = "no-store"
    return response


@users_api.route("/me/export", methods=["POST"])
def export_my_data():
    """Eigene Daten als ZIP herunterladen (DSGVO Art. 15 Auskunft, Art. 20
    Datenübertragbarkeit) - mit Passwort bestätigt, weil das Archiv alle
    Lebensläufe enthält. Inhalt: daten.json (Konto, Lebenslauf-Versionen mit
    Text und Matching-Profil, KI-Begründungen, Anschreiben, Assistent-
    Verlauf, Missbrauchsschutz-Protokolle, Einwilligung), LIESMICH.txt
    (Zwecke, Empfänger, Fristen) und die Lebenslauf-Dateien.
    POST statt GET, damit das Passwort nicht in der URL steht.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    produces:
      - application/zip
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [password]
          properties:
            password: {type: string, format: password}
    responses:
      200:
        description: ZIP-Archiv mit allen Daten.
      401:
        description: Nicht angemeldet oder Passwort falsch.
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: Zu viele Fehlversuche.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    user, error = _confirm_own_password()
    if error:
        return error
    login_guard.record_success(user["email"])
    return _export_response(user["id"])


@users_api.route("/<int:user_id>/export", methods=["GET"])
def export_user_data(user_id):
    """Daten eines Nutzers als ZIP (nur Admins, z.B. für Auskunftsanfragen per
    E-Mail). Inhalt wie POST /api/users/me/export.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    produces:
      - application/zip
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: ZIP-Archiv mit allen Daten.
      403:
        description: Nicht berechtigt.
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: Nicht gefunden.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if not _is_admin():
        return jsonify(error="Nicht berechtigt."), 403
    return _export_response(user_id)


@users_api.route("/me", methods=["DELETE"])
def delete_my_account():
    """Eigenes Konto endgültig löschen (DSGVO Art. 17) - mit Passwort bestätigt.

    Löscht Nutzer, alle Lebensläufe samt Dateien, Matching-Profile,
    KI-Begründungen, Anschreiben, den Assistent-Verlauf und (im Hintergrund)
    die Langfuse-Traces des Nutzers; danach ist die Sitzung beendet.
    Falsche Passwörter zählen für die Login-Bremse.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [password]
          properties:
            password: {type: string, format: password}
    responses:
      200:
        description: Konto gelöscht, Sitzung beendet.
        schema:
          $ref: '#/definitions/SuccessResponse'
      401:
        description: Nicht angemeldet oder Passwort falsch.
        schema:
          $ref: '#/definitions/ErrorResponse'
      409:
        description: Einziger Admin - Konto kann nicht gelöscht werden.
        schema:
          $ref: '#/definitions/ErrorResponse'
      429:
        description: Zu viele Fehlversuche.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    user, error = _confirm_own_password()
    if error:
        return error
    if _last_admin(user):
        return jsonify(error="Du bist der einzige Admin. Ernenne zuerst einen weiteren Admin."), 409

    login_guard.record_success(user["email"])
    delete_account(user["id"])
    log_out_user()
    return jsonify(success=True)


@users_api.route("/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    """Konto eines anderen Nutzers endgültig löschen (nur Admins, z.B. für
    Löschanfragen per E-Mail). Umfang wie DELETE /api/users/me.
    ---
    tags:
      - Users
    security:
      - sessionAuth: []
    parameters:
      - name: user_id
        in: path
        type: integer
        required: true
    responses:
      200:
        description: Konto gelöscht.
        schema:
          $ref: '#/definitions/SuccessResponse'
      403:
        description: Nicht berechtigt (auch für das eigene Konto - dafür DELETE /api/users/me).
        schema:
          $ref: '#/definitions/ErrorResponse'
      404:
        description: Nicht gefunden.
        schema:
          $ref: '#/definitions/ErrorResponse'
      409:
        description: Einziger Admin.
        schema:
          $ref: '#/definitions/ErrorResponse'
    """
    if not _is_admin() or _is_self(user_id):
        return jsonify(error="Nicht berechtigt."), 403
    user = db.get_user(user_id)
    if not user:
        return jsonify(error="Nicht gefunden."), 404
    if _last_admin(user):
        return jsonify(error="Der einzige Admin kann nicht gelöscht werden."), 409
    delete_account(user_id)
    return jsonify(success=True)
