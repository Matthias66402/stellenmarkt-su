"""Endgültiges Löschen eines Nutzerkontos mit allen zugehörigen Zeilen
(DSGVO Art. 17) und Export dieser Zeilen (Art. 15/20). Dateien,
Assistent-Verlauf und Langfuse behandelt services/account_service.py."""
from sqlalchemy import delete, or_, select, update

from models.assistant_guard import AssistantRequest
from models.base import get_session, to_dict
from models.cover_letter import CoverLetter
from models.customer import Customer
from models.job import Job
from models.match_explanation import MatchExplanation
from models.resume import Resume
from models.retention import UserActivity
from models.review_request import ReviewRequest
from models.job_report import JobReport
from models.user import User


def delete_user_account(user_id):
    """Löscht in einer Transaktion: KI-Begründungen und Anschreiben zu den
    Lebensläufen des Nutzers, alle Lebenslauf-Versionen (auch die nur als
    gelöscht markierten), den Nutzer selbst. In den Bot-Schutz-Protokollen
    (assistant_requests, nach 2 Tagen ohnehin gelöscht) wird nur der Bezug
    zum Nutzer entfernt.

    Gibt die document_links der gelöschten Lebensläufe zurück, die von keinem
    anderen Lebenslauf mehr verwendet werden (deren Dateien darf der Aufrufer
    löschen), oder None, wenn es den Nutzer nicht gibt."""
    with get_session() as session:
        if session.get(User, user_id) is None:
            return None
        resume_ids = select(Resume.id).where(Resume.user_id == user_id)
        links = set(session.scalars(
            select(Resume.document_link).where(Resume.user_id == user_id, Resume.document_link.isnot(None))))
        session.execute(delete(MatchExplanation).where(MatchExplanation.resume_id.in_(resume_ids)))
        session.execute(delete(CoverLetter).where(
            (CoverLetter.user_id == user_id) | CoverLetter.resume_id.in_(resume_ids)))
        session.execute(delete(ReviewRequest).where(ReviewRequest.user_id == user_id))
        session.execute(delete(Resume).where(Resume.user_id == user_id))
        session.execute(update(AssistantRequest).where(AssistantRequest.user_id == user_id).values(user_id=None))
        session.execute(delete(User).where(User.id == user_id))
        session.flush()
        if links:
            still_used = set(session.scalars(select(Resume.document_link).where(Resume.document_link.in_(links))))
            links -= still_used
        return sorted(links)


def export_user_rows(user_id):
    """Alle Zeilen, die delete_user_account() löschen würde, als dicts - dazu
    der zugeordnete Stellenanbieter und die letzte Aktivität. Lebensläufe und
    Anschreiben auch in ausgeblendeten (noch nicht endgültig gelöschten)
    Versionen, denn auch die sind gespeichert. Gibt None zurück, wenn es den
    Nutzer nicht gibt. Bereinigt (Passwort-Hash, Embeddings) wird im
    Aufrufer (services/account_service.export_account)."""
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None:
            return None
        resume_ids = select(Resume.id).where(Resume.user_id == user_id)
        resumes = session.scalars(select(Resume).where(Resume.user_id == user_id).order_by(Resume.id)).all()
        explanations = session.scalars(select(MatchExplanation)
                                       .where(MatchExplanation.resume_id.in_(resume_ids))
                                       .order_by(MatchExplanation.resume_id, MatchExplanation.job_id)).all()
        letters = session.scalars(select(CoverLetter)
                                  .where(or_(CoverLetter.user_id == user_id, CoverLetter.resume_id.in_(resume_ids)))
                                  .order_by(CoverLetter.id)).all()
        requests = session.scalars(select(AssistantRequest).where(AssistantRequest.user_id == user_id)
                                   .order_by(AssistantRequest.id)).all()
        reviews = session.scalars(select(ReviewRequest).where(ReviewRequest.user_id == user_id)
                                  .order_by(ReviewRequest.id)).all()
        # Eigene Meldungen von Stellenanzeigen (nur solche, die angemeldet abgegeben wurden).
        job_reports = session.scalars(select(JobReport).where(JobReport.reporter_user_id == user_id)
                                      .order_by(JobReport.id)).all()
        # Stellentitel, damit Begründungen und Anschreiben lesbar sind.
        job_ids = ({e.job_id for e in explanations}
                   | {letter.job_id for letter in letters}
                   | {r.job_id for r in reviews if r.job_id}
                   | {r.target_job_id for r in resumes if r.target_job_id})
        positions = (dict(session.execute(select(Job.id, Job.position).where(Job.id.in_(job_ids))).all())
                     if job_ids else {})
        return {
            "user": to_dict(user),
            "customer": to_dict(session.get(Customer, user.customer_id)) if user.customer_id else None,
            "activity": to_dict(session.get(UserActivity, user_id)),
            "resumes": [to_dict(r) for r in resumes],
            "match_explanations": [to_dict(e) for e in explanations],
            "cover_letters": [to_dict(letter) for letter in letters],
            "assistant_requests": [to_dict(r) for r in requests],
            # handled_by (ID eines Admins) bleibt drin - Name/E-Mail des Admins nicht.
            "review_requests": [to_dict(r) for r in reviews],
            "job_reports": [{k: v for k, v in to_dict(r).items() if k != "handled_by"} for r in job_reports],
            "job_positions": positions,
        }


def count_admins():
    with get_session() as session:
        return len(session.scalars(select(User.id).where(User.role == "admin")).all())
