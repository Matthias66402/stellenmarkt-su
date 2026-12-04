"""Tests für services/retention.py (Löschfristen) und die Aktivitätserfassung
in services/auth_service.py. Ohne DB und ohne SMTP (db.*/mailer werden ersetzt).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import shutil
import tempfile
import time
import unittest
from datetime import timedelta
from unittest import mock

from flask import Flask, session

import services.auth_service as auth
import services.retention as retention

INACTIVE = {"id": 9, "email": "alt@example.test", "first_name": "Alt"}


class RetentionTest(unittest.TestCase):
    def setUp(self):
        patches = [
            mock.patch.object(retention.db, "purge_deleted", return_value=(2, 1, ["/tools/resume/x.pdf"])),
            mock.patch.object(retention, "_delete_resume_files", return_value=1),
            mock.patch.object(retention.db, "inactive_users", return_value=[]),
            mock.patch.object(retention.db, "mark_inactivity_warned"),
            mock.patch.object(retention.db, "db_now", return_value="NOW"),
            mock.patch.object(retention.db, "purge_assistant_guard_data", return_value=5),
            mock.patch.object(retention.db, "purge_login_failures", return_value=3),
            mock.patch.object(retention.db, "purge_ai_logs", return_value=(4, 1)),
            mock.patch.object(retention, "delete_account"),
            mock.patch.object(retention.mailer, "send_mail"),
            mock.patch.object(retention.mailer, "configured", return_value=True),
            mock.patch.object(retention.db, "purge_deleted_jobs", return_value=(3, 1, ["/joboffers/a.pdf"])),
            mock.patch.object(retention, "_delete_job_files", return_value=2),
            mock.patch.object(retention.db, "purge_job_reports", return_value=6),
        ]
        (self.purge, self.files, self.inactive, self.mark, _now, self.guard_purge, self.login_purge,
         self.ai_log_purge,
         self.delete, self.send,
         self.smtp_ok, self.job_purge, self.job_files, self.report_purge) = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)

    def _env(self, **values):
        return mock.patch.dict(os.environ, {k: str(v) for k, v in values.items()})

    def test_purges_after_retention_days(self):
        with self._env(DELETED_RETENTION_DAYS=30, INACTIVE_ACCOUNT_MONTHS=0):
            summary = retention.run_retention()
        self.purge.assert_called_once_with(timedelta(days=30))
        self.files.assert_called_once_with(["/tools/resume/x.pdf"])
        self.assertEqual(summary, {"resumes_purged": 2, "cover_letters_purged": 1, "files_deleted": 1,
                                   "jobs_purged": 3, "customers_purged": 1, "job_files_deleted": 2,
                                   "guard_logs_purged": 5, "login_failures_purged": 3,
                                   "ai_logs_purged": 4, "access_logs_purged": 1, "job_reports_purged": 6,
                                   "warned": 0, "accounts_deleted": 0})
        # Entschiedene Meldungen von Stellenanzeigen: JOB_REPORT_RETENTION_DAYS, Standard 365.
        self.report_purge.assert_called_once_with(timedelta(days=365))
        # Fristen der Datenschutzerklärung: Missbrauchsschutz 2 Tage, Login-Fehlversuche 1 Tag.
        self.guard_purge.assert_called_once_with("NOW")
        self.login_purge.assert_called_once_with()
        # KI-Protokolle mindestens 6 Monate (Art. 19/26 KI-Verordnung)
        self.ai_log_purge.assert_called_once_with(timedelta(days=183))
        # Löschkonzept L2: ausgeblendete Stellen/Stellenanbieter mit derselben Frist,
        # verwaiste Uploads nach einem Tag.
        self.job_purge.assert_called_once_with(timedelta(days=30))
        self.job_files.assert_called_once_with(["/joboffers/a.pdf"], 24 * 3600)

    def test_inactive_accounts_off_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INACTIVE_ACCOUNT_MONTHS", None)
            retention.run_retention()
        self.inactive.assert_not_called()
        self.delete.assert_not_called()

    def test_no_deletion_without_smtp(self):
        self.smtp_ok.return_value = False
        with self._env(INACTIVE_ACCOUNT_MONTHS=12):
            summary = retention.run_retention()
        self.inactive.assert_not_called()
        self.delete.assert_not_called()
        self.assertEqual(summary["accounts_deleted"], 0)

    def test_warns_first_then_deletes_after_warning_period(self):
        # 1. Aufruf: bereits gewarnt und Frist abgelaufen -> löschen; 2.: neu inaktiv -> warnen
        self.inactive.side_effect = [[{**INACTIVE, "id": 8}], [INACTIVE]]
        with self._env(INACTIVE_ACCOUNT_MONTHS=12, INACTIVE_WARNING_DAYS=30):
            summary = retention.run_retention()
        first, second = self.inactive.call_args_list
        self.assertEqual(first.kwargs["warned_before"], timedelta(days=30))
        self.assertEqual(first.args[0], timedelta(days=360))
        self.assertNotIn("warned_before", second.kwargs)
        self.delete.assert_called_once_with(8)
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[0], "alt@example.test")
        self.mark.assert_called_once_with(9)
        self.assertEqual((summary["warned"], summary["accounts_deleted"]), (1, 1))

    def test_failed_mail_is_not_marked(self):
        self.inactive.side_effect = [[], [INACTIVE]]
        self.send.side_effect = OSError("SMTP down")
        with self._env(INACTIVE_ACCOUNT_MONTHS=12):
            summary = retention.run_retention()
        self.mark.assert_not_called()
        self.assertEqual(summary["warned"], 0)

    def test_dry_run_changes_nothing(self):
        self.inactive.side_effect = [[{**INACTIVE, "id": 8}], [INACTIVE]]
        with self._env(INACTIVE_ACCOUNT_MONTHS=12):
            summary = retention.run_retention(dry_run=True)
        self.purge.assert_not_called()
        self.job_purge.assert_not_called()
        self.guard_purge.assert_not_called()
        self.login_purge.assert_not_called()
        self.delete.assert_not_called()
        self.send.assert_not_called()
        self.assertEqual((summary["warned"], summary["accounts_deleted"]), (1, 1))


class JobFilesTest(unittest.TestCase):
    """Stellen-Dokumente: Dateien gelöschter Stellen und verwaiste Uploads."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        patch = mock.patch.object(retention, "JOBOFFER_DIR", self.dir)
        patch.start()
        self.addCleanup(patch.stop)

    def _file(self, name, age_hours):
        path = os.path.join(self.dir, name)
        open(path, "w").close()
        old = time.time() - age_hours * 3600
        os.utime(path, (old, old))

    def test_deleted_job_files_and_old_orphans(self):
        self._file("geloescht.pdf", 1)       # Stelle endgültig gelöscht
        self._file("verwaist_alt.pdf", 30)   # Upload ohne Stelle, älter als 24 h
        self._file("verwaist_neu.pdf", 2)    # Upload ohne Stelle, Formular evtl. noch offen
        self._file("in_benutzung.pdf", 100)  # gehört zu einer Stelle
        with mock.patch.object(retention.db, "job_document_links",
                               return_value={"/joboffers/in_benutzung.pdf"}):
            deleted = retention._delete_job_files(["/joboffers/geloescht.pdf", "/joboffers/../x"], 24 * 3600)
        self.assertEqual(deleted, 2)
        self.assertEqual(sorted(os.listdir(self.dir)), ["in_benutzung.pdf", "verwaist_neu.pdf"])

    def test_without_orphan_cleanup(self):
        self._file("verwaist_alt.pdf", 30)
        with mock.patch.object(retention.db, "job_document_links") as links:
            self.assertEqual(retention._delete_job_files([]), 0)
        links.assert_not_called()


class ActivityTest(unittest.TestCase):
    def test_request_with_login_touches_activity(self):
        app = Flask(__name__)
        app.secret_key = "test"
        user = {"id": 4, "short_name": "HK", "role": "user", "customer_id": None, "password_hash": "h"}
        with app.test_request_context(), \
                mock.patch.object(auth.db, "get_user", return_value=user), \
                mock.patch.object(auth.db, "touch_user_activity") as touch:
            auth.log_in_user(user)
            auth.refresh_session_user()
            touch.assert_called_once_with(4)
            touch.side_effect = RuntimeError("DB weg")
            auth.refresh_session_user()  # darf nicht scheitern
            self.assertEqual(session["user_id"], 4)


if __name__ == "__main__":
    unittest.main()
