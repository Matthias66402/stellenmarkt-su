"""Lesezugriff auf die KI- und Zugriffsprotokolle (models/ai_log.py) - nur
für Admins (KI-Verordnung Art. 12/19/26). Geschrieben werden sie von
services/ai_log.py, gelöscht im täglichen Löschlauf."""
from flask import Blueprint, jsonify, request, session

import db

ai_logs_api = Blueprint("ai_logs_api", __name__, url_prefix="/api/ai-logs")

FUNCTIONS = ("matching_resumes", "match_count", "search_resumes", "matching_jobs", "match_score",
             "match_explanation", "injection_suspected")
PER_PAGE = 50


def _rows(rows):
    for row in rows:
        if row.get("created_at"):
            row["created_at"] = row["created_at"].isoformat()
    return rows


def _paging():
    page = max(request.args.get("page", 1, type=int), 1)
    return page, (page - 1) * PER_PAGE


@ai_logs_api.route("/decisions", methods=["GET"])
def list_decisions():
    """KI-Protokoll: Ausgaben des Matchings (nur Admins), neueste zuerst.
    ---
    tags:
      - AI logs
    security:
      - sessionAuth: []
    parameters:
      - {in: query, name: function, type: string, enum: [matching_resumes, match_count, search_resumes, matching_jobs, match_score, match_explanation, injection_suspected]}
      - {in: query, name: user_id, type: integer, description: "Person als Anfragende oder im Ergebnis"}
      - {in: query, name: page, type: integer}
    responses:
      200:
        description: entries, total, page, per_page
      403:
        description: Nur für Admins.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    function = request.args.get("function") or None
    if function and function not in FUNCTIONS:
        return jsonify(error="Unbekannte Funktion."), 400
    page, offset = _paging()
    rows, total = db.list_ai_decisions(limit=PER_PAGE, offset=offset, function=function,
                                       user_id=request.args.get("user_id", type=int))
    return jsonify(entries=_rows(rows), total=total, page=page, per_page=PER_PAGE, functions=FUNCTIONS)


@ai_logs_api.route("/access", methods=["GET"])
def list_access():
    """Zugriffsprotokoll: geöffnete Profile und Lebensläufe anderer Personen (nur Admins).
    ---
    tags:
      - AI logs
    security:
      - sessionAuth: []
    parameters:
      - {in: query, name: user_id, type: integer, description: "Person als Zugreifende oder Betroffene"}
      - {in: query, name: page, type: integer}
    responses:
      200:
        description: entries, total, page, per_page
      403:
        description: Nur für Admins.
    """
    if session.get("user_role") != "admin":
        return jsonify(error="Nicht berechtigt."), 403
    page, offset = _paging()
    rows, total = db.list_access(limit=PER_PAGE, offset=offset, user_id=request.args.get("user_id", type=int))
    return jsonify(entries=_rows(rows), total=total, page=page, per_page=PER_PAGE)
