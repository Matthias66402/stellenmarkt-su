"""Anfragen auf menschliche Prüfung einer Matching-Einschätzung (Einwand),
Phase 2, Schritt 2 des Sicherheitsplans (KI-Verordnung Art. 14, DSGVO
Art. 22 Abs. 3): Bewerber:innen können verlangen, dass ein Mensch eine
Einschätzung ("Passt zu dir · 62 %", Begründung) prüft. Admins bearbeiten
die Anfragen auf /reviews (api/review_requests.py)."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, func, select

from models.base import Base, get_session, to_dict
from models.job import Job
from models.user import User

STATUSES = ("open", "done")
# Festes Ergebnis einer erledigten Prüfung (zusätzlich zur Begründung in
# admin_note); wird in monitoring_report.py ausgewertet.
OUTCOMES = {
    "confirmed": "Einschätzung bestätigt",
    "not_accurate": "Einschätzung trifft nicht zu",
    "system_error": "Fehler im System",
}


class ReviewRequest(Base):
    __tablename__ = "review_requests"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    # Bezug (optional): Stelle und Lebenslauf-Version des Treffers. SET NULL,
    # damit endgültig gelöschte Lebensläufe die Anfrage nicht blockieren.
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"))
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"))
    # Einschätzung zum Zeitpunkt der Anfrage, damit der Admin sieht, worauf
    # sie sich bezog (der Wert kann sich nach Änderungen verschieben).
    similarity = Column(String(10))
    message = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="open", server_default="open")
    handled_at = Column(DateTime)
    handled_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    admin_note = Column(Text)
    outcome = Column(String(20))


def create_review_request(user_id, message, job_id=None, resume_id=None, similarity=None):
    with get_session() as session:
        item = ReviewRequest(user_id=user_id, message=message, job_id=job_id, resume_id=resume_id,
                             similarity=similarity)
        session.add(item)
        session.flush()
        return item.id


def count_open_review_requests(user_id=None):
    with get_session() as session:
        stmt = select(func.count(ReviewRequest.id)).where(ReviewRequest.status == "open")
        if user_id is not None:
            stmt = stmt.where(ReviewRequest.user_id == user_id)
        return session.scalar(stmt)


def list_review_requests(user_id=None, status=None):
    """Anfragen, neueste zuerst, mit Name/E-Mail der Person und Stellentitel.
    user_id: nur die eigenen (Ansicht der Person), sonst alle (Admin)."""
    with get_session() as session:
        stmt = (select(ReviewRequest, User.first_name, User.last_name, User.email, Job.position)
                .join(User, User.id == ReviewRequest.user_id)
                .outerjoin(Job, Job.id == ReviewRequest.job_id)
                .order_by(ReviewRequest.created_at.desc(), ReviewRequest.id.desc()))
        if user_id is not None:
            stmt = stmt.where(ReviewRequest.user_id == user_id)
        if status:
            stmt = stmt.where(ReviewRequest.status == status)
        rows = []
        for item, first_name, last_name, email, position in session.execute(stmt).all():
            row = to_dict(item)
            row.update(user_name=f"{first_name} {last_name}".strip(), user_email=email, job_position=position)
            rows.append(row)
        return rows


def get_review_request(request_id):
    with get_session() as session:
        return to_dict(session.get(ReviewRequest, request_id))


def resolve_review_request(request_id, admin_id, note, status="done", outcome=None):
    """Status setzen (done = erledigt, open = wieder öffnen) samt Notiz und
    Ergebnis (OUTCOMES). False, wenn es die Anfrage nicht gibt."""
    with get_session() as session:
        item = session.get(ReviewRequest, request_id)
        if item is None:
            return False
        item.status = status
        item.admin_note = note
        item.outcome = outcome
        item.handled_by = admin_id if status == "done" else None
        item.handled_at = func.current_timestamp() if status == "done" else None
        return True


def admin_emails():
    """E-Mail-Adressen aller Admins (Benachrichtigung über neue Anfragen)."""
    with get_session() as session:
        return list(session.scalars(select(User.email).where(User.role == "admin")).all())
