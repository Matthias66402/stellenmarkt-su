from flask import session

import db


def job_management_permission():
    """Gibt zurück, für welche customer_id der eingeloggte Nutzer Stellen anlegen/
    bearbeiten/löschen darf: den String 'admin' für Admins (alle Kunden erlaubt),
    eine customer_id (int) für Rolle 'customer' mit zugeordnetem Stellenanbieter,
    sonst None (keine Berechtigung)."""
    role = session.get("user_role")
    if role == "admin":
        return "admin"
    if role == "customer" and session.get("user_customer_id"):
        return session["user_customer_id"]
    return None


def own_customer_for_session():
    """Der dem eingeloggten Nutzer zugeordnete Stellenanbieter (Rolle 'customer'),
    für die Anzeige im Stellen-Formular. None für alle anderen Rollen/ohne Zuordnung."""
    if session.get("user_role") == "customer" and session.get("user_customer_id"):
        return db.get_customer(session["user_customer_id"])
    return None


def user_read_permission():
    """True, wenn der eingeloggte Nutzer die User-Liste/-Profile (inkl. deren
    Lebensläufe) lesen darf: Admins und Nutzer mit Rolle 'customer'.
    Schreibender Zugriff (Anlegen/Bearbeiten) bleibt Admins vorbehalten, das
    prüfen die aufrufenden Routen zusätzlich selbst."""
    return session.get("user_role") in ("admin", "customer")


def candidate_visible(user):
    """True, wenn der eingeloggte Nutzer das Profil (inkl. Lebensläufe) von
    user sehen darf: Admins und die Person selbst immer, 'customer' nur
    Personen der Rolle 'user', die der Anzeige für Stellenanbieter zugestimmt
    haben (users.visible_to_employers, gleiche Regel wie
    models.user.visible_candidate_ids())."""
    if not user:
        return False
    role = session.get("user_role")
    if role == "admin" or session.get("user_id") == user["id"]:
        return True
    return role == "customer" and user.get("role") == "user" and bool(user.get("visible_to_employers"))


def customer_management_permission(customer_id):
    """True, wenn der eingeloggte Nutzer diesen Stellenanbieter anlegen/bearbeiten/
    löschen darf: Admins immer, Nutzer mit Rolle 'customer' nur den ihnen
    zugeordneten (Anlegen/Löschen bleibt Admins vorbehalten, das prüfen die
    aufrufenden Routen zusätzlich selbst)."""
    role = session.get("user_role")
    if role == "admin":
        return True
    return role == "customer" and session.get("user_customer_id") == customer_id


def visible_resume_for_file(filename):
    """Lebenslauf-Version zu einer Datei unter data/resumes, wenn ihre Person
    für den eingeloggten Nutzer sichtbar ist (candidate_visible), sonst None.
    Admins sehen auch ausgeblendete Versionen. Grundlage der Route
    /tools/resume/<filename> - die Dateinamen sind erratbar (Zeitstempel)."""
    role = session.get("user_role")
    if role not in ("admin", "customer"):
        return None
    resume = db.get_resume_by_file(filename, include_deleted=(role == "admin"))
    owner = db.get_user(resume["user_id"]) if resume else None
    return resume if owner and candidate_visible(owner) else None
