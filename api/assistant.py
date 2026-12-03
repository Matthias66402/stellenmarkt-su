from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request, session

from services import assistant_guard, assistant_memory
from services.assistant_service import DEFAULT_MODEL, ask_assistant, models_for_session

# Längere Fragen treiben die Token-Kosten, ohne für Fragen zur Website nötig zu sein.
MAX_QUESTION_LENGTH = 1000

assistant_api = Blueprint("assistant_api", __name__, url_prefix="/api/assistant")


@assistant_api.route("", methods=["GET"])
def get_assistant_info():
    """Verfügbare KI-Modelle für den Assistenten auf der Startseite.
    ---
    tags:
      - Assistant
    responses:
      200:
        description: Liste der verfügbaren Modelle plus Standardmodell; has_history = es gibt einen gespeicherten Gesprächsverlauf.
        schema:
          type: object
          properties:
            models:
              type: array
              items: {type: string}
            default_model: {type: string}
            has_history: {type: boolean}
    """
    # Geräte-ID für die Anfrage-Limits (services/assistant_guard.py) - landet im
    # ohnehin signierten Flask-Session-Cookie. Wer /ask ohne vorheriges Laden
    # der Seite aufruft (typisch für Bots), hat keine und wird hart gedrosselt.
    session.setdefault("device_id", uuid4().hex)
    return jsonify(models=models_for_session(), default_model=DEFAULT_MODEL,
                   has_history=assistant_memory.has_history())


@assistant_api.route("/history", methods=["DELETE"])
def delete_history():
    """Gesprächsverlauf des Assistenten für dieses Gerät/Login löschen ("Neues Gespräch").
    ---
    tags:
      - Assistant
    responses:
      200:
        description: Verlauf gelöscht (deleted=false ohne Geräte-ID oder wenn die DB nicht erreichbar war).
        schema:
          type: object
          properties:
            deleted: {type: boolean}
    """
    return jsonify(deleted=assistant_memory.delete_history())


@assistant_api.route("/ask", methods=["POST"])
def ask():
    """Frage an den KI-Assistenten stellen (beantwortet anhand der aktuellen Seitenliste der App).
    ---
    tags:
      - Assistant
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [question]
          properties:
            question: {type: string}
            model: {type: string, description: "Optional - eines der Modelle aus GET /api/assistant."}
      - in: header
        name: X-Client-Fingerprint
        type: string
        required: false
        description: SHA-256 (hex) des Browser-Fingerprints; fehlt er, gilt die Anfrage als verdächtig.
    responses:
      200:
        description: Antwort des Assistenten.
        schema:
          type: object
          properties:
            answer: {type: string}
            model: {type: string}
      400:
        description: question fehlt oder ist zu lang.
        schema:
          $ref: '#/definitions/ErrorResponse'
      403:
        description: Client vorübergehend gesperrt (Bot-Verdacht oder Hämmern), siehe Retry-After.
        schema:
          $ref: '#/definitions/RateLimitResponse'
      429:
        description: Burst-/Tageslimit bzw. Drossel für verdächtige Clients erreicht, siehe Retry-After.
        schema:
          $ref: '#/definitions/RateLimitResponse'
    """
    # Lazy import: build_site_map() gehört inhaltlich zu den in app.py registrierten
    # Routen und braucht app.url_map - ein Import auf Modulebene würde einen
    # Zirkelbezug erzeugen, da app.py dieses Blueprint beim Start importiert.
    from app import build_site_map

    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return jsonify(error="Bitte eine Frage eingeben."), 400
    if len(question) > MAX_QUESTION_LENGTH:
        return jsonify(error=f"Die Frage darf höchstens {MAX_QUESTION_LENGTH} Zeichen lang sein."), 400

    decision = assistant_guard.check(request.headers, request.method, request.remote_addr, session,
                                     current_app.logger)
    if not decision.allowed:
        response = jsonify(error=decision.message, reason=decision.reason, retry_after=decision.retry_after)
        response.status_code = decision.status
        response.headers["Retry-After"] = str(decision.retry_after)
        return response

    answer, resolved_model = ask_assistant(question, data.get("model"), build_site_map(), current_app.logger)
    return jsonify(answer=answer, model=resolved_model)
