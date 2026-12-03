"""Tests für Phase 2, Schritt 3 (Protokollierung, KI-Verordnung Art. 12/19/26):
services/ai_log.py, die Admin-API api/ai_logs.py und die Sichtbarkeitsprüfung
für Lebenslauf-Dateien (services/permissions.visible_resume_for_file).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from datetime import timedelta
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask, session  # noqa: E402

from api import ai_logs  # noqa: E402
from services import ai_log, permissions  # noqa: E402

CONSENTED = {"id": 7, "role": "user", "visible_to_employers": True}
NOT_CONSENTED = {"id": 8, "role": "user", "visible_to_employers": False}


class _AppCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(ai_logs.ai_logs_api)


class LogWritingTest(_AppCase):
    def test_access_by_others_is_logged(self):
        with self.app.test_request_context(), mock.patch.object(ai_log.db, "add_access") as add:
            session.update(user_id=5, user_role="customer", user_customer_id=2)
            ai_log.log_access("profile_view", 7, job_id=3)
        add.assert_called_once_with(action="profile_view", subject_user_id=7, resume_id=None, job_id=3,
                                    actor_user_id=5, actor_role="customer", actor_customer_id=2)

    def test_own_and_anonymous_access_not_logged(self):
        with self.app.test_request_context(), mock.patch.object(ai_log.db, "add_access") as add:
            ai_log.log_access("profile_view", 7)
            session.update(user_id=7, user_role="user")
            ai_log.log_access("profile_view", 7)
        add.assert_not_called()

    def test_decision_fields_and_errors_do_not_break(self):
        with self.app.test_request_context(), \
                mock.patch.object(ai_log.db, "add_ai_decision", side_effect=RuntimeError("db down")) as add, \
                self.assertLogs(ai_log._logger, "ERROR"):
            session.update(user_id=1, user_role="admin")
            ai_log.log_decision("matching_resumes",
                                ai_log.resume_results([{"id": 4, "user_id": 7, "similarity": 0.812345}]), job_id=3)
        fields = add.call_args.kwargs
        self.assertEqual(fields["results"], [{"resume_id": 4, "user_id": 7, "score": 0.8123}])
        self.assertEqual((fields["actor_user_id"], fields["actor_role"]), (1, "admin"))
        self.assertEqual(fields["profile_version"], ai_log.PROFILE_VERSION)
        self.assertEqual(fields["model"], ai_log.EMBEDDING_MODEL)

    def test_retention_at_least_six_months(self):
        with mock.patch.dict(os.environ, {"AI_LOG_RETENTION_DAYS": "30"}):
            self.assertEqual(ai_log.retention(), timedelta(days=183))
        with mock.patch.dict(os.environ, {"AI_LOG_RETENTION_DAYS": "400"}):
            self.assertEqual(ai_log.retention(), timedelta(days=400))


class AdminApiTest(_AppCase):
    def test_admin_only(self):
        client = self.app.test_client()
        with mock.patch.object(ai_logs.db, "list_ai_decisions", return_value=([], 0)), \
                mock.patch.object(ai_logs.db, "list_access", return_value=([], 0)):
            for role in (None, "user", "customer"):
                with client.session_transaction() as s:
                    s.clear()
                    if role:
                        s.update(user_id=5, user_role=role)
                self.assertEqual(client.get("/api/ai-logs/decisions").status_code, 403)
                self.assertEqual(client.get("/api/ai-logs/access").status_code, 403)
            with client.session_transaction() as s:
                s.update(user_id=1, user_role="admin")
            self.assertEqual(client.get("/api/ai-logs/decisions?function=matching_resumes&user_id=7").status_code,
                             200)
            ai_logs.db.list_ai_decisions.assert_called_with(limit=50, offset=0, function="matching_resumes",
                                                            user_id=7)
            self.assertEqual(client.get("/api/ai-logs/decisions?function=quatsch").status_code, 400)
            self.assertEqual(client.get("/api/ai-logs/access?page=2").status_code, 200)
            ai_logs.db.list_access.assert_called_with(limit=50, offset=50, user_id=None)


class ResumeFileVisibilityTest(_AppCase):
    """Lücke aus Phase 0: /tools/resume/<datei> lieferte Stellenanbietern jede
    Datei, auch ohne Einwilligung der Person."""

    def _check(self, role, owner, resume=None):
        resume = resume if resume is not None else {"id": 11, "user_id": owner["id"]}
        with self.app.test_request_context(), \
                mock.patch.object(permissions.db, "get_resume_by_file", return_value=resume) as by_file, \
                mock.patch.object(permissions.db, "get_user", return_value=owner):
            if role:
                session.update(user_id=5, user_role=role)
            result = permissions.visible_resume_for_file("lebenslauf_20261203_101500.pdf")
        return result, by_file

    def test_customer_needs_consent(self):
        self.assertIsNotNone(self._check("customer", CONSENTED)[0])
        self.assertIsNone(self._check("customer", NOT_CONSENTED)[0])

    def test_admin_sees_all_including_hidden_versions(self):
        result, by_file = self._check("admin", NOT_CONSENTED)
        self.assertIsNotNone(result)
        self.assertTrue(by_file.call_args.kwargs["include_deleted"])

    def test_unknown_file_and_other_roles(self):
        self.assertIsNone(self._check("customer", CONSENTED, resume={})[0])
        self.assertIsNone(self._check("user", CONSENTED)[0])
        self.assertIsNone(self._check(None, CONSENTED)[0])


if __name__ == "__main__":
    unittest.main()
