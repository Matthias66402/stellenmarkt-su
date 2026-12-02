"""Tests für das Löschen von Konten (DSGVO Art. 17): services/account_service.py
und die Routen DELETE /api/users/me und DELETE /api/users/<id>. Ohne DB
(db.* wird ersetzt).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import tempfile
import unittest
from unittest import mock

from flask import Flask
from werkzeug.security import generate_password_hash

import services.account_service as account
from api import users as users_api

USER = {"id": 7, "email": "anna@example.test", "role": "user", "short_name": "AB",
        "password_hash": generate_password_hash("richtig")}
ADMIN = {**USER, "id": 1, "role": "admin"}


def _app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(users_api.users_api)
    return app


class DeleteAccountServiceTest(unittest.TestCase):
    def test_deletes_files_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.pdf", "b.docx", "fremd.pdf"):
                open(os.path.join(tmp, name), "w").close()
            links = ["/tools/resume/a.pdf", "/tools/resume/b.docx", "/tools/resume/fehlt.pdf"]
            with mock.patch.object(account, "RESUME_DIR", tmp), \
                    mock.patch.object(account.db, "delete_user_account", return_value=links) as delete_rows, \
                    mock.patch.object(account, "_delete_assistant_history", return_value=2), \
                    mock.patch.object(account, "_delete_langfuse_traces") as langfuse:
                summary = account.delete_account(7, background=False)
            delete_rows.assert_called_once_with(7)
            langfuse.assert_called_once_with(7)
            self.assertEqual(summary, {"files_deleted": 2, "assistant_threads_deleted": 2})
            self.assertEqual(os.listdir(tmp), ["fremd.pdf"])

    def test_paths_outside_resume_dir_are_not_touched(self):
        with tempfile.TemporaryDirectory() as outer:
            inner = os.path.join(outer, "resumes")
            os.mkdir(inner)
            secret = os.path.join(outer, "geheim.txt")
            open(secret, "w").close()
            with mock.patch.object(account, "RESUME_DIR", inner):
                self.assertEqual(account._delete_resume_files(["../geheim.txt", ""]), 0)
            self.assertTrue(os.path.exists(secret))

    def test_unknown_user(self):
        with mock.patch.object(account.db, "delete_user_account", return_value=None):
            self.assertIsNone(account.delete_account(99, background=False))


class DeleteAccountRouteTest(unittest.TestCase):
    def setUp(self):
        self.client = _app().test_client()
        patches = [
            mock.patch.object(users_api.db, "get_user", side_effect=lambda uid: {1: ADMIN, 7: USER}.get(uid)),
            mock.patch.object(users_api.db, "count_admins", return_value=1),
            mock.patch.object(users_api.login_guard, "retry_after", return_value=None),
            mock.patch.object(users_api.login_guard, "record_failure"),
            mock.patch.object(users_api.login_guard, "record_success"),
            mock.patch.object(users_api, "delete_account"),
        ]
        self.mocks = [p.start() for p in patches]
        self.record_failure, self.delete_account = self.mocks[3], self.mocks[5]
        for p in patches:
            self.addCleanup(p.stop)

    def _login(self, user):
        with self.client.session_transaction() as s:
            s.update(user_id=user["id"], user_role=user["role"], device_id="dev")

    def test_requires_login(self):
        self.assertEqual(self.client.delete("/api/users/me", json={"password": "x"}).status_code, 401)
        self.delete_account.assert_not_called()

    def test_wrong_password_counts_as_failure(self):
        self._login(USER)
        response = self.client.delete("/api/users/me", json={"password": "falsch"})
        self.assertEqual(response.status_code, 401)
        self.record_failure.assert_called_once()
        self.delete_account.assert_not_called()

    def test_throttled(self):
        self._login(USER)
        self.mocks[2].return_value = 600
        response = self.client.delete("/api/users/me", json={"password": "richtig"})
        self.assertEqual(response.status_code, 429)
        self.delete_account.assert_not_called()

    def test_deletes_and_logs_out(self):
        self._login(USER)
        response = self.client.delete("/api/users/me", json={"password": "richtig"})
        self.assertEqual(response.status_code, 200)
        self.delete_account.assert_called_once_with(7)
        with self.client.session_transaction() as s:
            self.assertNotIn("user_id", s)
            self.assertEqual(s.get("device_id"), "dev")

    def test_last_admin_cannot_delete_self(self):
        self._login(ADMIN)
        response = self.client.delete("/api/users/me", json={"password": "richtig"})
        self.assertEqual(response.status_code, 409)
        self.delete_account.assert_not_called()

    def test_admin_deletes_other_user(self):
        self._login(ADMIN)
        self.assertEqual(self.client.delete("/api/users/7").status_code, 200)
        self.delete_account.assert_called_once_with(7)

    def test_only_admins_delete_others(self):
        self._login(USER)
        self.assertEqual(self.client.delete("/api/users/1").status_code, 403)
        self.delete_account.assert_not_called()

    def test_admin_cannot_use_admin_route_on_self(self):
        self._login(ADMIN)
        self.assertEqual(self.client.delete("/api/users/1").status_code, 403)


if __name__ == "__main__":
    unittest.main()
