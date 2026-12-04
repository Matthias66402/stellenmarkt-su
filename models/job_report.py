"""Meldungen rechtswidriger Stellenanzeigen (Digital Services Act Art. 16, 17;
docs/compliance/impressum.md I3): Jede Person kann eine Anzeige melden, auch
ohne Konto. Admins entscheiden auf /reports, ob die Anzeige entfernt wird
(api/job_reports.py). Die Meldung behält Stellentitel und Stellenanbieter als
Kopie, damit sie nach dem endgültigen Löschen der Stelle lesbar bleibt.
Aufbewahrung: JOB_REPORT_RETENTION_DAYS nach der Entscheidung (Löschlauf)."""
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, delete, func, select

from models.base import Base, get_session, to_dict

STATUSES = ("open", "done")
DECISIONS = ("removed", "kept")


class JobReport(Base):
    __tablename__ = "job_reports"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="SET NULL"))
    job_position = Column(String(300), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="SET NULL"))
    customer_name = Column(String(255))
    reason = Column(String(30), nullable=False)
    message = Column(Text, nullable=False)
    # Art. 16 Abs. 2 c: Name und E-Mail der meldenden Person; das Konto nur,
    # wenn sie angemeldet war (SET NULL bei Kontolöschung).
    reporter_name = Column(String(200), nullable=False)
    reporter_email = Column(String(255), nullable=False)
    reporter_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    status = Column(String(20), nullable=False, default="open", server_default="open")
    decision = Column(String(20))
    decision_reason = Column(Text)
    handled_at = Column(DateTime)
    handled_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    # Ob Meldende:r bzw. Stellenanbieter per E-Mail benachrichtigt wurden.
    reporter_notified = Column(Boolean, nullable=False, default=False, server_default="false")
    customer_notified = Column(Boolean, nullable=False, default=False, server_default="false")


def create_job_report(job, reason, message, reporter_name, reporter_email, reporter_user_id=None):
    with get_session() as session:
        item = JobReport(job_id=job["id"], job_position=job["position"], customer_id=job.get("customer_id"),
                         customer_name=job.get("customer_name"), reason=reason, message=message,
                         reporter_name=reporter_name, reporter_email=reporter_email,
                         reporter_user_id=reporter_user_id)
        session.add(item)
        session.flush()
        return item.id


def count_recent_job_reports(reporter_email, since):
    """Meldungen einer E-Mail-Adresse seit since (Schutz vor Flut)."""
    with get_session() as session:
        return session.scalar(select(func.count(JobReport.id))
                              .where(func.lower(JobReport.reporter_email) == reporter_email.lower(),
                                     JobReport.created_at >= since))


def count_open_job_reports():
    with get_session() as session:
        return session.scalar(select(func.count(JobReport.id)).where(JobReport.status == "open"))


def list_job_reports(status=None):
    with get_session() as session:
        stmt = select(JobReport).order_by(JobReport.created_at.desc(), JobReport.id.desc())
        if status:
            stmt = stmt.where(JobReport.status == status)
        return [to_dict(item) for item in session.scalars(stmt).all()]


def get_job_report(report_id):
    with get_session() as session:
        return to_dict(session.get(JobReport, report_id))


def decide_job_report(report_id, admin_id, decision, reason):
    """Entscheidung festhalten (status done). False, wenn es die Meldung nicht gibt."""
    with get_session() as session:
        item = session.get(JobReport, report_id)
        if item is None:
            return False
        item.status = "done"
        item.decision = decision
        item.decision_reason = reason
        item.handled_by = admin_id
        item.handled_at = func.current_timestamp()
        return True


def mark_job_report_notified(report_id, reporter=None, customer=None):
    with get_session() as session:
        item = session.get(JobReport, report_id)
        if item is None:
            return
        if reporter is not None:
            item.reporter_notified = reporter
        if customer is not None:
            item.customer_notified = customer


def customer_emails(customer_id):
    """E-Mail-Adressen der Konten eines Stellenanbieters (Begründung nach Art. 17)."""
    from models.user import User

    if customer_id is None:
        return []
    with get_session() as session:
        return list(session.scalars(select(User.email).where(User.customer_id == customer_id)).all())


def purge_job_reports(older_than):
    """Entfernt entschiedene Meldungen, deren Entscheidung älter als older_than
    (timedelta) ist. Offene Meldungen bleiben, bis sie entschieden sind."""
    with get_session() as session:
        cutoff = func.localtimestamp() - older_than
        result = session.execute(delete(JobReport).where(JobReport.status == "done",
                                                         JobReport.handled_at < cutoff))
        return result.rowcount
