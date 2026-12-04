"""Löschfristen (DSGVO Art. 5 Abs. 1 e, Speicherbegrenzung).

run_retention() erledigt:
1. Ausgeblendete ("gelöschte") Lebensläufe und Anschreiben nach
   DELETED_RETENTION_DAYS (Standard 30) endgültig entfernen, samt
   Lebenslauf-Datei und KI-Begründungen. Ebenso ausgeblendete Stellen (samt
   hochgeladenem Dokument) und Stellenanbieter
   (models/retention.purge_deleted_jobs); hochgeladene Stellen-Dokumente, die
   nach ORPHAN_UPLOAD_HOURS zu keiner Stelle gehören (Upload ohne Speichern),
   werden gelöscht.
2. Inaktive Konten - nur wenn INACTIVE_ACCOUNT_MONTHS > 0 (Standard 0 = aus,
   für den Testbetrieb). Ablauf:
   - Nutzer ohne Aktivität seit INACTIVE_ACCOUNT_MONTHS bekommen eine
     Warn-E-Mail (services/mailer.py).
   - Wer danach INACTIVE_WARNING_DAYS (Standard 30) lang inaktiv bleibt, wird
     vollständig gelöscht (services/account_service.delete_account).
   - Jede Anmeldung bzw. Nutzung setzt die Warnung zurück.
   - Ohne SMTP-Konfiguration wird niemand gelöscht, weil ohne Warnung
     niemand gelöscht werden soll; es steht dann eine Warnung im Log.
   Admins sind ausgenommen.
4. KI-Entscheidungs- und Zugriffsprotokolle (services/ai_log.py) nach
   AI_LOG_RETENTION_DAYS (Standard und Minimum 183 Tage).
3. Protokolle des Missbrauchsschutzes (assistant_requests, 2 Tage) und
   Login-Fehlversuche (1 Tag) löschen - auch wenn der Assistent bzw. die
   Anmeldung gerade niemand nutzt (dort wird sonst nur nebenbei aufgeräumt).

Zeitplan: start_scheduler() (app.py) startet einen Hintergrund-Thread, der
kurz nach dem Start und dann alle 24 Stunden läuft. Ein Postgres-Advisory-
Lock verhindert parallele Läufe mehrerer Worker. Manuell:
    python -m services.retention            # ausführen
    python -m services.retention --dry-run  # nur anzeigen
"""
import logging
import os
import threading
import time
from datetime import timedelta

from sqlalchemy import text

import db
from models.base import get_session
from services import mailer
from services.account_service import _delete_resume_files, delete_account
from services.joboffer_service import JOBOFFER_DIR

_logger = logging.getLogger(__name__)
_LOCK_ID = 74_210_001  # beliebige, feste Kennung für pg_try_advisory_lock
_INTERVAL = 24 * 3600
_FIRST_RUN_DELAY = 60
_started = False


def _int_env(name, default):
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


def settings():
    """Aktuelle Fristen (auch für die Datenschutzerklärung, api/legal.py)."""
    return {
        "deleted_retention_days": _int_env("DELETED_RETENTION_DAYS", 30) or 30,
        "inactive_account_months": _int_env("INACTIVE_ACCOUNT_MONTHS", 0),
        "inactive_warning_days": _int_env("INACTIVE_WARNING_DAYS", 30) or 30,
        # Entschiedene Meldungen von Stellenanzeigen (DSA, api/job_reports.py):
        # so lange nach der Entscheidung, für Widersprüche und Nachfragen.
        "job_report_retention_days": _int_env("JOB_REPORT_RETENTION_DAYS", 365) or 365,
    }


def _warning_text(user, cfg):
    login_url = os.environ.get("APP_BASE_URL", "").rstrip("/") + "/login"
    return (
        f"Hallo {user['first_name']},\n\n"
        f"du hast dich seit über {cfg['inactive_account_months']} Monaten nicht mehr beim Stellenmarkt "
        "angemeldet. Damit wir deine Daten nicht länger als nötig speichern, löschen wir dein Konto "
        f"mit allen Lebensläufen in {cfg['inactive_warning_days']} Tagen.\n\n"
        "Wenn du dein Konto behalten möchtest, melde dich einfach an"
        + (f": {login_url}" if login_url != "/login" else ".") + "\n\n"
        "Wenn du nichts tust, wird dein Konto endgültig gelöscht.\n"
    )


def _handle_inactive(cfg, dry_run):
    months = cfg["inactive_account_months"]
    result = {"warned": 0, "accounts_deleted": 0}
    if not months:
        return result
    if not mailer.configured():
        _logger.warning("INACTIVE_ACCOUNT_MONTHS=%s, aber SMTP ist nicht konfiguriert - inaktive Konten "
                        "werden weder gewarnt noch gelöscht.", months)
        return result
    inactive_for = timedelta(days=30 * months)
    warning_period = timedelta(days=cfg["inactive_warning_days"])

    for user in db.inactive_users(inactive_for, warned_before=warning_period):
        if not dry_run:
            delete_account(user["id"])
        result["accounts_deleted"] += 1

    for user in db.inactive_users(inactive_for):
        if dry_run:
            result["warned"] += 1
            continue
        try:
            mailer.send_mail(user["email"], "Dein Konto beim Stellenmarkt wird gelöscht",
                             _warning_text(user, cfg))
        except Exception as e:  # noqa: BLE001 - beim nächsten Lauf erneut versuchen
            _logger.warning("Warn-E-Mail an Nutzer %s fehlgeschlagen: %s", user["id"], e)
            continue
        db.mark_inactivity_warned(user["id"])
        result["warned"] += 1
    return result


# Hochgeladene Stellen-Dokumente ohne Stelle: Der Upload speichert die Datei
# vor dem Anlegen der Stelle (app.py, extract_job_upload) - wird die Stelle
# nicht gespeichert, bliebe sie sonst für immer liegen.
ORPHAN_UPLOAD_HOURS = 24


def _delete_job_files(links, orphans_older_than=None):
    """Löscht die Stellen-Dokumente zu links (nur Dateinamen direkt in
    JOBOFFER_DIR) und, mit orphans_older_than (Sekunden), Dateien dort, die
    älter sind und zu keiner Stelle gehören. Gibt die Zahl gelöschter Dateien
    zurück."""
    names = {os.path.basename(link or "") for link in links} - {""}
    if orphans_older_than is not None and os.path.isdir(JOBOFFER_DIR):
        used = {os.path.basename(link) for link in db.job_document_links()}
        cutoff = time.time() - orphans_older_than
        for name in os.listdir(JOBOFFER_DIR):
            path = os.path.join(JOBOFFER_DIR, name)
            if name not in used and os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                names.add(name)
    deleted = 0
    for name in names:
        try:
            os.remove(os.path.join(JOBOFFER_DIR, name))
            deleted += 1
        except FileNotFoundError:
            pass
        except OSError as e:
            _logger.warning("Stellen-Dokument %s konnte nicht gelöscht werden: %s", name, e)
    return deleted


def run_retention(dry_run=False):
    """Ein Durchlauf; gibt eine Zusammenfassung zurück. dry_run zählt nur die
    inaktiven Konten (Lebensläufe/Anschreiben werden auch dann nicht gelöscht)."""
    cfg = settings()
    summary = {"resumes_purged": 0, "cover_letters_purged": 0, "files_deleted": 0}
    if not dry_run:
        resumes, letters, links = db.purge_deleted(timedelta(days=cfg["deleted_retention_days"]))
        summary.update(resumes_purged=resumes, cover_letters_purged=letters,
                       files_deleted=_delete_resume_files(links))
        # Nach den Anschreiben: Stellen mit Anschreiben bleiben stehen.
        jobs, customers, job_links = db.purge_deleted_jobs(timedelta(days=cfg["deleted_retention_days"]))
        summary.update(jobs_purged=jobs, customers_purged=customers,
                       job_files_deleted=_delete_job_files(job_links, ORPHAN_UPLOAD_HOURS * 3600))
        # Missbrauchsschutz-Protokolle (2 Tage) und Login-Fehlversuche (1 Tag):
        # Fristen aus der Datenschutzerklärung, unabhängig davon, ob der
        # Assistent bzw. die Anmeldung gerade genutzt wird.
        summary["guard_logs_purged"] = db.purge_assistant_guard_data(db.db_now())
        summary["login_failures_purged"] = db.purge_login_failures()
        # KI- und Zugriffsprotokolle: AI_LOG_RETENTION_DAYS, mindestens 6 Monate.
        from services.ai_log import retention as ai_log_retention
        summary["ai_logs_purged"], summary["access_logs_purged"] = db.purge_ai_logs(ai_log_retention())
        summary["job_reports_purged"] = db.purge_job_reports(timedelta(days=cfg["job_report_retention_days"]))
    summary.update(_handle_inactive(cfg, dry_run))
    return summary


def _run_locked():
    """run_retention() nur, wenn kein anderer Prozess gerade läuft."""
    with get_session() as session:
        if not session.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": _LOCK_ID}).scalar():
            return None
        try:
            summary = run_retention()
            _logger.info("Löschfristen angewendet: %s", summary)
            return summary
        finally:
            session.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": _LOCK_ID})


def _loop():
    time.sleep(_FIRST_RUN_DELAY)
    while True:
        try:
            _run_locked()
        except Exception as e:  # noqa: BLE001 - der Thread darf nicht sterben
            _logger.warning("Löschfristen konnten nicht angewendet werden: %s", e)
        time.sleep(_INTERVAL)


def start_scheduler():
    """Startet den täglichen Lauf im Hintergrund (einmal je Prozess).
    RETENTION_JOB=0 schaltet ihn ab (z.B. für Skripte)."""
    global _started
    if _started or os.environ.get("RETENTION_JOB", "1") == "0":
        return
    _started = True
    threading.Thread(target=_loop, name="retention", daemon=True).start()


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)
    print(run_retention(dry_run="--dry-run" in sys.argv))
