"""Gesprächsverlauf des KI-Assistenten: LangGraph-Checkpointer in Postgres.

Ein Verlauf (LangGraph-"Thread") je Gerät und Login, siehe thread_id(). Die
Tabellen (checkpoints, checkpoint_blobs, checkpoint_writes,
checkpoint_migrations) legt PostgresSaver.setup() beim ersten Zugriff an.

Datensparsam:
- Nach jeder Antwort wird der Thread auf den letzten Checkpoint gekürzt
  (prune keep_latest) - ältere Zwischenstände braucht der Assistent nicht.
- Die Zahl der Nachrichten im Verlauf begrenzt assistant_service
  (MAX_HISTORY_MESSAGES).
- Threads ohne Aktivität seit RETENTION werden gelegentlich ganz gelöscht.

Der Checkpointer braucht psycopg 3 (die übrige App nutzt psycopg2 über
SQLAlchemy). Ist die DB nicht erreichbar, liefert get_checkpointer() None und
der Assistent antwortet ohne Verlauf, statt zu scheitern.
"""
import atexit
import logging
import os
import random
import threading
from datetime import datetime, timedelta, timezone

from flask import session

RETENTION = timedelta(days=7)
# Aufräumen nur bei jeder ~100. Frage, wie beim Bot-Schutz (services/assistant_guard.py).
_PURGE_PROBABILITY = 0.01

_logger = logging.getLogger(__name__)
_lock = threading.Lock()
_checkpointer = None
_init_failed_at = None
_RETRY_AFTER = timedelta(minutes=1)


def _conninfo():
    from psycopg.conninfo import make_conninfo
    return make_conninfo(host=os.environ["DB_HOST"], port=os.environ["DB_PORT"], dbname=os.environ["DB_NAME"],
                         user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"])


def get_checkpointer():
    """PostgresSaver mit Connection-Pool (Flask bedient Anfragen in Threads),
    beim ersten Aufruf angelegt inkl. Tabellen. None, wenn das nicht klappt -
    neuer Versuch frühestens nach _RETRY_AFTER."""
    global _checkpointer, _init_failed_at
    if _checkpointer is not None:
        return _checkpointer
    with _lock:
        if _checkpointer is not None:
            return _checkpointer
        now = datetime.now(timezone.utc)
        if _init_failed_at and now - _init_failed_at < _RETRY_AFTER:
            return None
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
            pool = ConnectionPool(_conninfo(), min_size=1, max_size=5, open=True,
                                  kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
            # Pool beim Beenden schließen (sonst Warnung beim Interpreter-Shutdown).
            atexit.register(pool.close)
            saver = PostgresSaver(pool)
            saver.setup()
            _checkpointer = saver
        except Exception as e:  # noqa: BLE001 - ohne Verlauf weiterarbeiten
            _logger.warning("Gesprächsverlauf des Assistenten nicht verfügbar: %s", e)
            _init_failed_at = now
            return None
    return _checkpointer


def thread_id():
    """Verlauf je Gerät (device_id aus dem Session-Cookie) und Login - so sieht
    nach einem Logout niemand am selben Browser den Verlauf des vorherigen
    Nutzers. None ohne device_id (z.B. Bots ohne Cookie): dann kein Verlauf."""
    device_id = session.get("device_id")
    if not device_id:
        return None
    return f"{device_id}:{session.get('user_id') or 'anon'}"


def has_history():
    """True, wenn für das aktuelle Gerät/Login ein gespeicherter Verlauf mit
    mindestens einer Nachricht existiert (für den Button "Neues Gespräch")."""
    thread = thread_id()
    checkpointer = get_checkpointer() if thread else None
    if not checkpointer:
        return False
    try:
        saved = checkpointer.get_tuple({"configurable": {"thread_id": thread}})
    except Exception as e:  # noqa: BLE001
        _logger.warning("Verlauf %s konnte nicht gelesen werden: %s", thread, e)
        return False
    return bool(saved and saved.checkpoint.get("channel_values", {}).get("messages"))


def delete_history():
    """Löscht den Verlauf des aktuellen Geräts/Logins vollständig ("Neues
    Gespräch"). Gibt False zurück, wenn es keine Geräte-ID gibt oder die DB
    nicht erreichbar ist."""
    thread = thread_id()
    checkpointer = get_checkpointer() if thread else None
    if not checkpointer:
        return False
    try:
        checkpointer.delete_thread(thread)
    except Exception as e:  # noqa: BLE001
        _logger.warning("Verlauf %s konnte nicht gelöscht werden: %s", thread, e)
        return False
    return True


def compact_thread(checkpointer, thread):
    """Nur den letzten Checkpoint des Threads behalten."""
    try:
        checkpointer.prune([thread], strategy="keep_latest")
    except Exception as e:  # noqa: BLE001 - Aufräumen darf die Antwort nicht verhindern
        _logger.warning("Verlauf %s konnte nicht gekürzt werden: %s", thread, e)


def purge_expired(checkpointer, force=False):
    """Löscht Threads, deren letzter Checkpoint älter als RETENTION ist. Läuft
    nur gelegentlich (force=True: immer). Gibt die Anzahl gelöschter Threads zurück."""
    if not force and random.random() >= _PURGE_PROBABILITY:
        return 0
    cutoff = datetime.now(timezone.utc) - RETENTION
    try:
        with checkpointer.conn.connection() as conn:
            rows = conn.execute(
                "SELECT thread_id FROM checkpoints GROUP BY thread_id "
                "HAVING max((checkpoint->>'ts')::timestamptz) < %s", (cutoff,)).fetchall()
        threads = [row["thread_id"] for row in rows]
        if threads:
            checkpointer.prune(threads, strategy="delete")
        return len(threads)
    except Exception as e:  # noqa: BLE001
        _logger.warning("Alte Assistenten-Verläufe konnten nicht gelöscht werden: %s", e)
        return 0
