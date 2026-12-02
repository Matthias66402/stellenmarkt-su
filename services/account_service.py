"""Konto endgültig löschen (DSGVO Art. 17, "Recht auf Vergessenwerden").

delete_account() entfernt alles, was zu einem Nutzer gehört:
- Datenbank (models/account.py): Nutzer, alle Lebenslauf-Versionen inkl.
  Matching-Profil und Embedding, KI-Begründungen, Anschreiben; in den
  Bot-Schutz-Protokollen nur den Bezug zum Nutzer.
- Dateien: hochgeladene und erzeugte Lebensläufe unter data/resumes.
- Gesprächsverlauf des KI-Assistenten (LangGraph-Threads "<gerät>:<user_id>").
- Langfuse-Traces mit dieser user_id - im Hintergrund und nur nach bestem
  Bemühen (externer Dienst). Schlägt das fehl, wird es protokolliert; die
  Traces laufen dann mit der Aufbewahrungsfrist des Langfuse-Projekts aus.

Nicht gelöscht werden die verschlüsselten Backups; sie rotieren nach
14 Tagen (backup_db.ps1).
"""
import logging
import os
import threading

import db
from services.pii_masking import invalidate_known_names
from services.resume_service import RESUME_DIR

_logger = logging.getLogger(__name__)
_LANGFUSE_PAGE = 100


def _delete_resume_files(links):
    """Löscht die Dateien zu den document_links (nur Dateinamen direkt in
    RESUME_DIR, keine Pfade außerhalb). Gibt die Zahl gelöschter Dateien zurück."""
    deleted = 0
    for link in links:
        name = os.path.basename(link or "")
        if not name:
            continue
        path = os.path.join(RESUME_DIR, name)
        try:
            os.remove(path)
            deleted += 1
        except FileNotFoundError:
            pass
        except OSError as e:
            _logger.warning("Lebenslauf-Datei %s konnte nicht gelöscht werden: %s", name, e)
    return deleted


def _delete_assistant_history(user_id):
    """Löscht alle Assistent-Threads des Nutzers (auf allen Geräten). Gibt die
    Zahl gelöschter Threads zurück, None wenn der Verlauf nicht erreichbar ist."""
    from services.assistant_memory import get_checkpointer

    checkpointer = get_checkpointer()
    if not checkpointer:
        return None
    try:
        with checkpointer.conn.connection() as conn:
            rows = conn.execute("SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE %s",
                                (f"%:{int(user_id)}",)).fetchall()
        threads = [row["thread_id"] for row in rows]
        for thread in threads:
            checkpointer.delete_thread(thread)
        return len(threads)
    except Exception as e:  # noqa: BLE001
        _logger.warning("Assistent-Verlauf von Nutzer %s konnte nicht gelöscht werden: %s", user_id, e)
        return None


def _delete_langfuse_traces(user_id):
    """Sucht alle Traces mit dieser user_id und löscht sie über die Langfuse-API."""
    if not os.environ.get("LANGFUSE_SECRET_KEY"):
        return
    try:
        from langfuse import get_client

        api = get_client().api
        trace_ids, cursor = set(), None
        while True:
            page = api.observations.get_many(user_id=str(user_id), fields="core,basic", limit=_LANGFUSE_PAGE,
                                             cursor=cursor)
            # Nur Einträge, deren user_id nachweislich passt - würde der Filter
            # der API einmal ignoriert, dürfen keine fremden Traces gelöscht werden.
            trace_ids.update(o.trace_id for o in page.data if o.trace_id and o.user_id == str(user_id))
            cursor = getattr(page.meta, "cursor", None)
            if not cursor or not page.data:
                break
        ids = sorted(trace_ids)
        for start in range(0, len(ids), _LANGFUSE_PAGE):
            api.trace.delete_multiple(trace_ids=ids[start:start + _LANGFUSE_PAGE])
        _logger.info("Langfuse: %d Traces von Nutzer %s gelöscht.", len(ids), user_id)
    except Exception as e:  # noqa: BLE001
        # Häufigster Grund: dem API-Schlüssel fehlt die Berechtigung "traces:delete".
        _logger.warning("Langfuse-Traces von Nutzer %s konnten nicht gelöscht werden: %s",
                        user_id, str(e)[-200:])


def delete_account(user_id, background=True):
    """Löscht das Konto user_id vollständig. Gibt eine Zusammenfassung zurück
    oder None, wenn es den Nutzer nicht gibt."""
    links = db.delete_user_account(user_id)
    if links is None:
        return None
    invalidate_known_names()
    summary = {
        "files_deleted": _delete_resume_files(links),
        "assistant_threads_deleted": _delete_assistant_history(user_id),
    }
    if background:
        threading.Thread(target=_delete_langfuse_traces, args=(user_id,), daemon=True).start()
    else:
        _delete_langfuse_traces(user_id)
    _logger.info("Konto %s gelöscht: %s", user_id, summary)
    return summary
