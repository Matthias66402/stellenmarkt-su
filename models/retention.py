"""Löschfristen (DSGVO Art. 5 Abs. 1 e, Speicherbegrenzung) und letzte
Aktivität je Nutzer. Ablauf und Konfiguration: services/retention.py."""
from datetime import timedelta

from sqlalchemy import Column, DateTime, ForeignKey, Integer, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert

from models.base import Base, get_session
from models.cover_letter import CoverLetter
from models.match_explanation import MatchExplanation
from models.resume import Resume
from models.user import User


class UserActivity(Base):
    __tablename__ = "user_activity"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    last_seen_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    # Zeitpunkt der Warn-E-Mail vor der Löschung wegen Inaktivität; jede neue
    # Aktivität setzt ihn zurück.
    inactivity_warned_at = Column(DateTime)


def touch_user_activity(user_id, min_interval=timedelta(hours=1)):
    """Letzte Aktivität auf jetzt setzen - höchstens einmal je min_interval
    (sonst ein Schreibzugriff bei jeder Anfrage). Setzt eine Inaktivitäts-
    Warnung zurück."""
    stmt = insert(UserActivity).values(user_id=user_id)
    stmt = stmt.on_conflict_do_update(
        index_elements=[UserActivity.user_id],
        set_={"last_seen_at": func.current_timestamp(), "inactivity_warned_at": None},
        where=UserActivity.last_seen_at < func.current_timestamp() - min_interval,
    )
    with get_session() as session:
        session.execute(stmt)


def last_seen_by_user():
    """{user_id: last_seen_at} für die Nutzerliste der Admins."""
    with get_session() as session:
        return dict(session.execute(select(UserActivity.user_id, UserActivity.last_seen_at)).all())


def purge_deleted(older_than):
    """Entfernt ausgeblendete (deleted=true) Lebensläufe und Anschreiben, die
    vor mehr als older_than (timedelta) gelöscht wurden, endgültig. KI-
    Begründungen der Lebensläufe werden mitgelöscht, Anschreiben, die aus
    einer solchen Version erstellt wurden, verlieren nur den Bezug.

    Gibt (Anzahl Lebensläufe, Anzahl Anschreiben, document_links ohne
    verbleibende Verwendung) zurück - die Dateien löscht der Aufrufer."""
    cutoff = func.current_timestamp() - older_than
    with get_session() as session:
        expired = select(Resume.id).where(Resume.deleted.is_(True), Resume.deleted_at < cutoff)
        links = set(session.scalars(
            select(Resume.document_link).where(Resume.id.in_(expired), Resume.document_link.isnot(None))))
        session.execute(delete(MatchExplanation).where(MatchExplanation.resume_id.in_(expired)))
        session.execute(update(CoverLetter).where(CoverLetter.resume_id.in_(expired)).values(resume_id=None))
        resumes = session.execute(delete(Resume).where(Resume.deleted.is_(True), Resume.deleted_at < cutoff))
        letters = session.execute(
            delete(CoverLetter).where(CoverLetter.deleted.is_(True), CoverLetter.deleted_at < cutoff))
        session.flush()
        if links:
            links -= set(session.scalars(select(Resume.document_link).where(Resume.document_link.in_(links))))
        return resumes.rowcount, letters.rowcount, sorted(links)


def purge_deleted_jobs(older_than):
    """Entfernt ausgeblendete Stellen und Stellenanbieter, die vor mehr als
    older_than gelöscht wurden, endgültig (Löschkonzept, Lücke L2).

    - Stellen: KI-Begründungen werden mitgelöscht, zugeschnittene Lebensläufe
      verlieren nur den Bezug (target_job_id), Prüfanträge ebenso (FK mit
      ON DELETE SET NULL). Stellen mit einem Anschreiben bleiben stehen,
      solange es das Anschreiben gibt - es gehört der Bewerberin bzw. dem
      Bewerber und zeigt die Stelle an; der Text der Stelle steckt ohnehin
      darin. Die KI-Protokolle behalten die job_id ("Wer hat dich gesehen?"
      zeigt dann "eine Stelle").
    - Stellenanbieter: erst, wenn keine Stelle und kein Konto mehr auf sie
      verweist.

    Gibt (Anzahl Stellen, Anzahl Stellenanbieter, document_links ohne
    verbleibende Verwendung) zurück - die Dateien löscht der Aufrufer."""
    from models.customer import Customer
    from models.job import Job

    cutoff = func.current_timestamp() - older_than
    with get_session() as session:
        expired = (select(Job.id)
                   .where(Job.deleted.is_(True), Job.deleted_at < cutoff,
                          ~select(CoverLetter.id).where(CoverLetter.job_id == Job.id).exists())
                   .scalar_subquery())
        job_ids = list(session.scalars(select(Job.id).where(Job.id.in_(expired))))
        links = set()
        if job_ids:
            links = set(session.scalars(
                select(Job.document_link).where(Job.id.in_(job_ids), Job.document_link.isnot(None))))
            session.execute(delete(MatchExplanation).where(MatchExplanation.job_id.in_(job_ids)))
            session.execute(update(Resume).where(Resume.target_job_id.in_(job_ids)).values(target_job_id=None))
            session.execute(delete(Job).where(Job.id.in_(job_ids)))
            session.flush()
            if links:
                links -= set(session.scalars(select(Job.document_link).where(Job.document_link.in_(links))))
        customers = session.execute(
            delete(Customer).where(
                Customer.deleted.is_(True), Customer.deleted_at < cutoff,
                ~select(Job.id).where(Job.customer_id == Customer.id).exists(),
                ~select(User.id).where(User.customer_id == Customer.id).exists()))
        return len(job_ids), customers.rowcount, sorted(links)


def job_document_links():
    """Alle document_links von Stellen (auch ausgeblendeter) - für das
    Aufräumen verwaister Uploads."""
    from models.job import Job

    with get_session() as session:
        return set(session.scalars(select(Job.document_link).where(Job.document_link.isnot(None))))


def inactive_users(inactive_for, warned_before=None):
    """Nutzer (ohne Admins), deren letzte Aktivität länger als inactive_for
    zurückliegt - ohne Aktivitätseintrag (nie angemeldet) zählt das
    Anlagedatum. warned_before=None: noch nicht gewarnt; sonst: gewarnt vor
    mehr als warned_before (timedelta), also reif für die Löschung."""
    now = func.current_timestamp()
    last_seen = func.coalesce(UserActivity.last_seen_at, User.created_at)
    stmt = (
        select(User.id, User.email, User.first_name, last_seen.label("last_seen_at"))
        .outerjoin(UserActivity, UserActivity.user_id == User.id)
        .where(User.role != "admin", last_seen < now - inactive_for)
    )
    if warned_before is None:
        stmt = stmt.where(UserActivity.inactivity_warned_at.is_(None))
    else:
        stmt = stmt.where(UserActivity.inactivity_warned_at < now - warned_before)
    with get_session() as session:
        return [dict(row) for row in session.execute(stmt).mappings().all()]


def mark_inactivity_warned(user_id):
    """Warnzeitpunkt setzen - legt den Aktivitätseintrag bei Bedarf an
    (last_seen_at dann = Anlagedatum des Nutzers)."""
    created = select(User.created_at).where(User.id == user_id).scalar_subquery()
    stmt = insert(UserActivity).values(user_id=user_id, last_seen_at=created,
                                       inactivity_warned_at=func.current_timestamp())
    stmt = stmt.on_conflict_do_update(index_elements=[UserActivity.user_id],
                                      set_={"inactivity_warned_at": func.current_timestamp()})
    with get_session() as session:
        session.execute(stmt)
