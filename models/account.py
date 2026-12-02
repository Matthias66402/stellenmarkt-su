"""Endgültiges Löschen eines Nutzerkontos mit allen zugehörigen Zeilen
(DSGVO Art. 17). Dateien, Assistent-Verlauf und Langfuse räumt
services/account_service.py auf."""
from sqlalchemy import delete, select, update

from models.assistant_guard import AssistantRequest
from models.base import get_session
from models.cover_letter import CoverLetter
from models.match_explanation import MatchExplanation
from models.resume import Resume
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
        session.execute(delete(Resume).where(Resume.user_id == user_id))
        session.execute(update(AssistantRequest).where(AssistantRequest.user_id == user_id).values(user_id=None))
        session.execute(delete(User).where(User.id == user_id))
        session.flush()
        if links:
            still_used = set(session.scalars(select(Resume.document_link).where(Resume.document_link.in_(links))))
            links -= still_used
        return sorted(links)


def count_admins():
    with get_session() as session:
        return len(session.scalars(select(User.id).where(User.role == "admin")).all())
