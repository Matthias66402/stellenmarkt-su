"""Gebrauchsanweisung des Matchings für Betreiber (KI-Verordnung Art. 13,
Phase 2, Schritt 5): Stellenanbieter setzen das Hochrisiko-System Matching
ein und müssen Zweck, Grenzen und die Bedeutung der Prozentwerte kennen
(Art. 26 Abs. 1). Der Text steht in frontend/src/pages/OperatorInstructionsPage.jsx,
die Kennzahlen liefert /api/legal (matching_facts).

Stellenanbieter bestätigen die Anweisung einmal je Version; bis dahin
bekommen sie keine Ausgaben des Matchings (matching_allowed). Bei einer
inhaltlichen Änderung INSTRUCTIONS_VERSION erhöhen - dann müssen alle
erneut bestätigen.

MATCHING_PAUSED=1 hält das Matching an (KI-Verordnung Art. 14 Abs. 4 e,
Art. 20; docs/compliance/menschliche-aufsicht.md): keine Vorschläge,
Trefferzahlen, Einzelwerte, Begründungen, kein "Passt zu dir" und keine
Personensuche im Assistenten - außer für Admins, die den Fehler untersuchen.
Gespeicherte Profile und Protokolle bleiben unverändert."""
import os

from flask import session

from embeddings import EMBEDDING_MODEL
from models.base import MIN_MATCH_SIMILARITY
from services.match_profile_service import PROFILE_MODEL, PROFILE_VERSION

# 2: Profil-Version 4 (Sprachen zählen nicht, Berufsbezeichnungen
# vereinheitlicht), Schwelle 0,75, Kennzahlen der Testdaten neu, Anbieter,
# Protokolle, Anhalten des Matchings (docs/compliance/gebrauchsanweisung-betreiber.md).
# 3: Selbsttest (Abschnitt 8) und Bestätigung, dass die prüfenden Personen die
# Anleitung kennen (KI-Verordnung Art. 4, 26 Abs. 2; docs/compliance/ki-kompetenz.md S1).
INSTRUCTIONS_VERSION = 3

# Selbsttest zur Anleitung (docs/compliance/ki-kompetenz.md Abschnitt 3). Die
# Seite zeigt Fragen und Erklärungen; bestätigen lässt sich die Anleitung erst,
# wenn alle Antworten stimmen (geprüft in POST /api/users/me/instructions-ack).
# Gespeichert wird nur die Bestätigung, nicht die Antworten. Fragen oder
# Lösungen ändern = INSTRUCTIONS_VERSION erhöhen.
SELF_TEST = [
    {
        "question": "Eine Person hat 92 %, eine andere 78 %. Ist die erste besser geeignet?",
        "options": ["Ja, der höhere Wert zeigt die bessere Eignung.",
                    "Nein. Beide sind fachlich ähnlich; über die Eignung entscheide ich anhand des Lebenslaufs."],
        "correct": 1,
        "explanation": "Der Wert misst die Ähnlichkeit der Texte, nicht die Eignung (Abschnitt 3).",
    },
    {
        "question": "Eine Bewerbung ist eingegangen, die Person steht aber nicht in den Vorschlägen. "
                    "Darf ich deshalb absagen?",
        "options": ["Ja, das Matching hat sie nicht vorgeschlagen.",
                    "Nein. Wer nicht vorgeschlagen wird, ist nicht abgelehnt; ich prüfe die Bewerbung selbst."],
        "correct": 1,
        "explanation": "Die Liste ist begrenzt und zeigt nur sichtbare Personen; "
                       "fehlende Vorschläge sind kein Ablehnungsgrund (Abschnitte 3 und 5).",
    },
    {
        "question": "Die Stelle verlangt sehr gute Englischkenntnisse. Prüft das Matching das?",
        "options": ["Ja, Sprachen fließen in den Wert ein.",
                    "Nein. Sprachen zählen nicht; ich prüfe sie selbst im Lebenslauf."],
        "correct": 1,
        "explanation": "Sprachkenntnisse und formale Voraussetzungen prüft das Matching nicht (Abschnitt 4).",
    },
    {
        "question": "Mir fällt auf, dass ältere Bewerber:innen nie vorgeschlagen werden. Was tue ich?",
        "options": ["Ich melde es dem Plattformbetreiber und nutze das Matching bis zur Antwort nicht.",
                    "Nichts, das Matching berücksichtigt das Alter nicht."],
        "correct": 0,
        "explanation": "Bei Verdacht auf Benachteiligung melden und die Nutzung aussetzen "
                       "(Abschnitt 5, Art. 26 Abs. 5 KI-Verordnung).",
    },
    {
        "question": "Darf ich die Vorschlagsliste an eine andere Firma weitergeben?",
        "options": ["Ja, wenn die andere Firma eine ähnliche Stelle hat.",
                    "Nein. Ich nutze die Vorschläge nur für die Stelle, zu der sie gehören."],
        "correct": 1,
        "explanation": "Die Daten der Personen dürfen nicht für andere Zwecke genutzt "
                       "oder weitergegeben werden (Abschnitt 5).",
    },
]


def self_test_passed(answers):
    """True, wenn answers (Liste der gewählten Optionen) alle Fragen richtig beantwortet."""
    return (isinstance(answers, list) and len(answers) == len(SELF_TEST)
            and all(a == q["correct"] for a, q in zip(answers, SELF_TEST)))

# Höchstzahl der Vorschläge je Stelle (find_matching_resumes(top_k=5), api/jobs.py)
CANDIDATES_PER_JOB = 5


def instructions_required():
    """True für eingeloggte Stellenanbieter ohne Bestätigung der aktuellen
    Version (Wert aus der Session, refresh_session_user)."""
    return (session.get("user_role") == "customer"
            and session.get("instructions_ack_version") != INSTRUCTIONS_VERSION)


def matching_paused():
    """True, wenn der Anbieter das Matching angehalten hat (MATCHING_PAUSED=1),
    für alle außer Admins."""
    return os.environ.get("MATCHING_PAUSED", "0") == "1" and session.get("user_role") != "admin"


def matching_allowed():
    """Darf die Sitzung Ausgaben des Matchings sehen? Nein, solange das
    Matching angehalten ist, und für Stellenanbieter ohne Bestätigung; die
    Rollenprüfung selbst machen die Aufrufer wie bisher."""
    return not matching_paused() and not instructions_required()


def matching_facts():
    return {
        "instructions_version": INSTRUCTIONS_VERSION,
        "paused": matching_paused(),
        "min_similarity": MIN_MATCH_SIMILARITY,
        "candidates_per_job": CANDIDATES_PER_JOB,
        "profile_version": PROFILE_VERSION,
        "profile_model": PROFILE_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "self_test": SELF_TEST,
    }
