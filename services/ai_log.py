"""Schreibt die Protokolle des Matchings (models/ai_log.py; KI-Verordnung
Art. 12/19/26). Anfragende Person und Rolle kommen aus der Flask-Session.

Protokolliert wird, was das Hochrisiko-System über Personen ausgibt bzw. was
über eine Person angezeigt wird - nicht die Stellensuche von Besucher:innen
(keine Personen betroffen). Ein Fehler beim Protokollieren bricht die
Funktion nicht ab, landet aber als Fehler im Log."""
import logging
import os
from datetime import timedelta

from flask import has_request_context, session

import db
from embeddings import EMBEDDING_MODEL
from services.match_profile_service import PROFILE_VERSION

_logger = logging.getLogger(__name__)

# Mindestens 6 Monate (Art. 19 Abs. 1, Art. 26 Abs. 6 KI-Verordnung).
MIN_RETENTION_DAYS = 183


def retention():
    try:
        days = int(os.environ.get("AI_LOG_RETENTION_DAYS", MIN_RETENTION_DAYS))
    except ValueError:
        days = MIN_RETENTION_DAYS
    return timedelta(days=max(days, MIN_RETENTION_DAYS))


def _actor():
    if not has_request_context():
        return {"actor_user_id": None, "actor_role": None, "actor_customer_id": None}
    return {"actor_user_id": session.get("user_id"), "actor_role": session.get("user_role"),
            "actor_customer_id": session.get("user_customer_id")}


def _score(value):
    return round(float(value), 4) if value is not None else None


def log_decision(function, results, job_id=None, resume_id=None, model=EMBEDDING_MODEL, detail=None):
    """function: matching_resumes | match_count | search_resumes | matching_jobs |
    match_score | match_explanation. results: Liste von dicts (IDs, score)."""
    try:
        db.add_ai_decision(function=function, results=results, job_id=job_id, resume_id=resume_id,
                           profile_version=PROFILE_VERSION, model=model, detail=detail, **_actor())
    except Exception:  # noqa: BLE001
        _logger.exception("KI-Protokoll (%s) konnte nicht geschrieben werden.", function)


def resume_results(rows):
    """Ergebnis aus find_matching_resumes-Zeilen."""
    return [{"resume_id": r["id"], "user_id": r["user_id"], "score": _score(r.get("similarity"))} for r in rows]


def job_results(rows):
    """Ergebnis aus find_matching_jobs-Zeilen bzw. {job_id: score}."""
    if isinstance(rows, dict):
        return [{"job_id": job_id, "score": _score(score)} for job_id, score in rows.items()]
    return [{"job_id": r["id"], "score": _score(r.get("similarity"))} for r in rows]


def log_access(action, subject_user_id, resume_id=None, job_id=None):
    """Zugriff auf Profil bzw. Lebenslauf einer anderen Person. Eigene
    Zugriffe werden nicht protokolliert."""
    actor = _actor()
    if not actor["actor_user_id"] or actor["actor_user_id"] == subject_user_id:
        return
    try:
        db.add_access(action=action, subject_user_id=subject_user_id, resume_id=resume_id, job_id=job_id, **actor)
    except Exception:  # noqa: BLE001
        _logger.exception("Zugriffsprotokoll (%s) konnte nicht geschrieben werden.", action)


# Ausgaben, die eine Person gegenüber Stellenanbietern bzw. der Administration
# zeigen (für die Übersicht der Person, KI-Verordnung Art. 86).
_SHOWN_FUNCTIONS = {
    "matching_resumes": "suggested",    # Kandidatenliste einer Stelle
    "match_score": "score_viewed",      # Einzelwert auf der Kandidatenseite
    "search_resumes": "search",         # Personensuche im Assistenten
    "match_explanation": "explained",   # Begründung abgerufen
}
_ACCESS_KINDS = {"profile_view": "profile_view", "resume_file": "resume_file"}


def visibility_report(user_id, limit=100):
    """Wer hat die Person gesehen? Aus Zugriffs- und KI-Protokoll, nur
    Stellenanbieter und Administration (eigene Aufrufe nicht), neueste zuerst.
    Je Ereignis: kind, at, by ("customer"/"admin"), company, job_id,
    job_position, resume_id, score. Gleiche Ereignisse (Art, Firma, Stelle)
    am selben Tag werden zusammengefasst (count)."""
    logs = db.logs_about_user(user_id)
    events = []
    for row in logs["accesses"]:
        if row["actor_role"] not in ("customer", "admin"):
            continue
        events.append({"kind": _ACCESS_KINDS.get(row["action"], row["action"]), "at": row["created_at"],
                       "by": row["actor_role"], "customer_id": row.get("actor_customer_id"),
                       "job_id": row.get("job_id"), "resume_id": row.get("resume_id"), "score": None})
    for row in logs["ai_decisions"]:
        kind = _SHOWN_FUNCTIONS.get(row["function"])
        if not kind or row.get("actor_role") not in ("customer", "admin") or row.get("actor_user_id") == user_id:
            continue
        own = next((r for r in row["results"] if r.get("user_id") == user_id), None)
        if own is None:
            continue
        events.append({"kind": kind, "at": row["created_at"], "by": row["actor_role"],
                       "customer_id": row.get("actor_customer_id"), "job_id": row.get("job_id"),
                       "resume_id": own.get("resume_id"), "score": own.get("score")})
    events.sort(key=lambda e: e["at"], reverse=True)

    merged, seen = [], {}
    for event in events:
        key = (event["kind"], event["by"], event["customer_id"], event["job_id"], event["at"].date())
        if key in seen:
            seen[key]["count"] += 1
            continue
        event["count"] = 1
        seen[key] = event
        merged.append(event)
    merged = merged[:limit]

    jobs, customers = db.names_for({e["job_id"] for e in merged if e["job_id"]},
                                   {e["customer_id"] for e in merged if e["customer_id"]})
    for event in merged:
        position, job_company = jobs.get(event["job_id"], (None, None))
        event["job_position"] = position
        # Firma der zugreifenden Person; ohne Zuordnung die Firma der Stelle.
        event["company"] = customers.get(event.pop("customer_id")) or (job_company if event["by"] == "customer" else None)
        event["at"] = event["at"].isoformat()
    return merged
