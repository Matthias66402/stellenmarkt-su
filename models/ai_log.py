"""Protokolle für das Hochrisiko-KI-System Matching (KI-Verordnung Art. 12,
19, 26 Abs. 6), Phase 2, Schritt 3 des Sicherheitsplans:

- ai_decision_log: jede Ausgabe des Matchings (Kandidatenlisten,
  Trefferzahlen, Personensuche im Assistenten, passende Stellen, Einzelwerte,
  KI-Begründungen) mit anfragender Person, Rolle, Ergebnis (IDs und Werte),
  Version des Matching-Profils und Modell.
- access_log: wer hat welches Profil bzw. welchen Lebenslauf einer anderen
  Person geöffnet.

Nur für Admins lesbar (api/ai_logs.py). Aufbewahrung AI_LOG_RETENTION_DAYS
(mindestens 183 Tage), gelöscht im täglichen Löschlauf (services/retention.py).
Mit einem Konto werden sie nicht gelöscht (Aufbewahrungspflicht; enthalten
nur IDs, keine Namen oder Texte)."""
from sqlalchemy import Column, DateTime, Integer, String, delete, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB

from models.base import Base, get_session, to_dict


class AiDecisionLog(Base):
    __tablename__ = "ai_decision_log"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    function = Column(String(40), nullable=False)
    actor_user_id = Column(Integer)          # NULL = nicht angemeldet
    actor_role = Column(String(20))
    actor_customer_id = Column(Integer)
    job_id = Column(Integer)                 # Bezugsstelle, falls eine
    resume_id = Column(Integer)              # Bezugs-Lebenslauf, falls einer
    # Ergebnis: Liste von Objekten, z.B. {"resume_id": 4, "user_id": 2, "score": 0.81}
    results = Column(JSONB, nullable=False)
    profile_version = Column(Integer)
    model = Column(String(80))
    # Technische Zusatzangabe (z.B. Schwellwert, Anzahl), nie Freitext von Nutzern.
    detail = Column(String(300))


class AccessLog(Base):
    __tablename__ = "access_log"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    action = Column(String(30), nullable=False)    # profile_view | resume_file
    actor_user_id = Column(Integer, nullable=False)
    actor_role = Column(String(20), nullable=False)
    actor_customer_id = Column(Integer)
    subject_user_id = Column(Integer, nullable=False)
    resume_id = Column(Integer)
    job_id = Column(Integer)                       # Kontext (?job=), falls vorhanden


def add_ai_decision(**fields):
    with get_session() as session:
        session.add(AiDecisionLog(**fields))


def add_access(**fields):
    with get_session() as session:
        session.add(AccessLog(**fields))


def list_ai_decisions(limit=100, offset=0, function=None, user_id=None):
    """Neueste zuerst. user_id: Einträge, bei denen die Person anfragte oder
    im Ergebnis vorkommt."""
    with get_session() as session:
        stmt = select(AiDecisionLog).order_by(AiDecisionLog.id.desc())
        if function:
            stmt = stmt.where(AiDecisionLog.function == function)
        if user_id is not None:
            stmt = stmt.where(or_(AiDecisionLog.actor_user_id == user_id,
                                  AiDecisionLog.results.contains([{"user_id": user_id}])))
        total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        rows = session.scalars(stmt.limit(limit).offset(offset)).all()
        return [to_dict(r) for r in rows], total


def list_access(limit=100, offset=0, user_id=None):
    """Neueste zuerst. user_id: als zugreifende oder betroffene Person."""
    with get_session() as session:
        stmt = select(AccessLog).order_by(AccessLog.id.desc())
        if user_id is not None:
            stmt = stmt.where(or_(AccessLog.actor_user_id == user_id, AccessLog.subject_user_id == user_id))
        total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        rows = session.scalars(stmt.limit(limit).offset(offset)).all()
        return [to_dict(r) for r in rows], total


def logs_about_user(user_id):
    """Für den Datenexport (Art. 15): Zugriffe auf die Person und
    KI-Ausgaben, in denen sie vorkommt oder die sie angefragt hat."""
    decisions, _ = list_ai_decisions(limit=None, user_id=user_id)
    with get_session() as session:
        accesses = [to_dict(r) for r in session.scalars(
            select(AccessLog).where(AccessLog.subject_user_id == user_id).order_by(AccessLog.id)).all()]
    return {"ai_decisions": decisions, "accesses": accesses}


def names_for(job_ids, customer_ids):
    """Stellentitel (auch gelöschter Stellen) und Firmennamen für die
    Anzeige der Protokolle bei Betroffenen: ({job_id: (titel, firma)},
    {customer_id: firma})."""
    from models.customer import Customer
    from models.job import Job

    with get_session() as session:
        jobs = {}
        if job_ids:
            rows = session.execute(select(Job.id, Job.position, Customer.company_name)
                                   .join(Customer, Customer.id == Job.customer_id)
                                   .where(Job.id.in_(job_ids))).all()
            jobs = {job_id: (position, company) for job_id, position, company in rows}
        customers = {}
        if customer_ids:
            customers = dict(session.execute(select(Customer.id, Customer.company_name)
                                             .where(Customer.id.in_(customer_ids))).all())
        return jobs, customers


def purge_ai_logs(keep):
    """Einträge älter als keep (timedelta) löschen; gibt (KI, Zugriffe) zurück."""
    with get_session() as session:
        cutoff = func.localtimestamp() - keep
        ai = session.execute(delete(AiDecisionLog).where(AiDecisionLog.created_at < cutoff)).rowcount
        access = session.execute(delete(AccessLog).where(AccessLog.created_at < cutoff)).rowcount
        return ai, access
