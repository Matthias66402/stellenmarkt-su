"""Gebrauchsanweisung des Matchings für Betreiber (KI-Verordnung Art. 13,
Phase 2, Schritt 5): Stellenanbieter setzen das Hochrisiko-System Matching
ein und müssen Zweck, Grenzen und die Bedeutung der Prozentwerte kennen
(Art. 26 Abs. 1). Der Text steht in frontend/src/pages/OperatorInstructionsPage.jsx,
die Kennzahlen liefert /api/legal (matching_facts).

Stellenanbieter bestätigen die Anweisung einmal je Version; bis dahin
bekommen sie keine Ausgaben des Matchings (matching_allowed). Bei einer
inhaltlichen Änderung INSTRUCTIONS_VERSION erhöhen - dann müssen alle
erneut bestätigen."""
from flask import session

from embeddings import EMBEDDING_MODEL
from models.base import MIN_MATCH_SIMILARITY
from services.match_profile_service import PROFILE_MODEL, PROFILE_VERSION

INSTRUCTIONS_VERSION = 1

# Höchstzahl der Vorschläge je Stelle (find_matching_resumes(top_k=5), api/jobs.py)
CANDIDATES_PER_JOB = 5


def instructions_required():
    """True für eingeloggte Stellenanbieter ohne Bestätigung der aktuellen
    Version (Wert aus der Session, refresh_session_user)."""
    return (session.get("user_role") == "customer"
            and session.get("instructions_ack_version") != INSTRUCTIONS_VERSION)


def matching_allowed():
    """Darf die Sitzung Ausgaben des Matchings über andere Personen sehen?
    Nein nur für Stellenanbieter ohne Bestätigung; die Rollenprüfung selbst
    machen die Aufrufer wie bisher."""
    return not instructions_required()


def matching_facts():
    return {
        "instructions_version": INSTRUCTIONS_VERSION,
        "min_similarity": MIN_MATCH_SIMILARITY,
        "candidates_per_job": CANDIDATES_PER_JOB,
        "profile_version": PROFILE_VERSION,
        "profile_model": PROFILE_MODEL,
        "embedding_model": EMBEDDING_MODEL,
    }
