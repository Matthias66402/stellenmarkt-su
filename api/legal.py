"""Betreiberangaben für Impressum und Datenschutzerklärung (React-Seiten
/impressum und /datenschutz). Die Angaben stehen in der .env (LEGAL_*), damit
jede Installation ihre eigenen hat und nichts davon im Code steht."""
import os

from flask import Blueprint, jsonify

legal_api = Blueprint("legal_api", __name__, url_prefix="/api/legal")

# Feld -> (Umgebungsvariable, Pflichtangabe für Impressum/Datenschutzerklärung)
LEGAL_FIELDS = {
    "operator": ("LEGAL_OPERATOR", True),             # Name bzw. Firma inkl. Rechtsform
    "representative": ("LEGAL_REPRESENTATIVE", False),  # Vertretungsberechtigte Person (bei Firmen)
    "street": ("LEGAL_STREET", True),
    "zip_city": ("LEGAL_ZIP_CITY", True),
    "email": ("LEGAL_EMAIL", True),
    # Pflicht: zweiter schneller Kontaktweg neben der E-Mail (§ 5 Abs. 1 Nr. 2 DDG,
    # EuGH C-298/07; docs/compliance/impressum.md I1).
    "phone": ("LEGAL_PHONE", True),
    "register": ("LEGAL_REGISTER", False),            # z.B. "Amtsgericht Oldenburg, HRB 12345"
    "vat_id": ("LEGAL_VAT_ID", False),
    "dpo": ("LEGAL_DPO", False),                      # Datenschutzbeauftragte:r (Name + Kontakt), falls benannt
    "hosting": ("LEGAL_HOSTING", False),              # Hosting-Anbieter, falls nicht selbst betrieben
}


def legal_info():
    info = {key: (os.environ.get(var) or "").strip() or None for key, (var, _) in LEGAL_FIELDS.items()}
    info["missing"] = [var for key, (var, required) in LEGAL_FIELDS.items() if required and not info[key]]
    return info


@legal_api.route("", methods=["GET"])
def get_legal():
    """Betreiberangaben für Impressum und Datenschutzerklärung.
    ---
    tags:
      - Legal
    responses:
      200:
        description: Angaben aus LEGAL_* der .env; missing listet fehlende Pflichtangaben, retention die Löschfristen.
    """
    from services.retention import settings  # erst hier: zieht db/account_service nach

    return jsonify({**legal_info(), "retention": settings(), "ai": ai_settings(),
                    # Ablauf der Login-Sitzung ohne Aktivität (app.py), für den Cookie-Abschnitt.
                    "session_lifetime_hours": int(os.environ.get("SESSION_LIFETIME_HOURS", "8")),
                    # Aufbewahrung der KI-/Zugriffsprotokolle (services/ai_log.py)
                    "ai_log_retention_days": _ai_log_retention_days(),
                    # Kennzahlen der Gebrauchsanweisung (/ki-anleitung)
                    "matching": _matching_facts()})


def _matching_facts():
    from services.operator_instructions import matching_facts

    return matching_facts()


def _ai_log_retention_days():
    from services.ai_log import retention  # erst hier: zieht db nach

    return retention().days


def ai_settings():
    """KI-Anbieter, wie sie konfiguriert sind - die Datenschutzerklärung
    beschreibt danach Verarbeitungsort und Groq-Nutzung (Phase 1, Schritt 5)."""
    base_url = (os.environ.get("OPENAI_BASE_URL") or "").strip().lower()
    return {
        # Projekt mit Datenresidenz Europa über den EU-Endpunkt (services/ai_clients.py).
        "openai_eu": base_url.startswith("https://eu.api.openai.com"),
        "groq": bool((os.environ.get("GROQ_API_KEY") or "").strip()),
        # Groq auch für Admins/Stellenanbieter (services/assistant_service.models_for_session).
        "groq_for_personal_data": os.environ.get("GROQ_FOR_PERSONAL_DATA", "0") == "1",
    }
