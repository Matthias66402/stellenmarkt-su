"""Tests für services/auth_service.py - Login-Session, Abgleich mit der DB bei
jeder Anfrage (Rolle, gelöschte Nutzer, Passwortwechsel). Ohne DB (db.get_user
wird ersetzt).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import unittest
from unittest import mock

from flask import Flask, session

import services.auth_service as auth

_app = Flask(__name__)
_app.secret_key = "test"

USER = {"id": 4, "short_name": "HK", "role": "customer", "customer_id": 2, "password_hash": "scrypt:abc$salt$hash"}


class AuthSessionTest(unittest.TestCase):
    def setUp(self):
        # Aktivitätserfassung (Löschfristen) schreibt in die DB - hier nicht nötig.
        patch = mock.patch.object(auth.db, "touch_user_activity")
        patch.start()
        self.addCleanup(patch.stop)

    def test_login_clears_old_data_keeps_device_and_is_permanent(self):
        with _app.test_request_context():
            session.update(device_id="dev1", user_role="admin", leftover="x")
            auth.log_in_user(USER)
            self.assertTrue(session.permanent)
            self.assertEqual(session["device_id"], "dev1")
            self.assertNotIn("leftover", session)
            self.assertEqual((session["user_id"], session["user_role"]), (4, "customer"))
            self.assertNotIn(USER["password_hash"], session["auth_stamp"])

    def test_role_change_applies_immediately(self):
        with _app.test_request_context():
            auth.log_in_user(USER)
            session["user_role"] = "admin"  # veraltet bzw. manipuliert
            with mock.patch.object(auth.db, "get_user", return_value={**USER, "role": "user", "customer_id": None}):
                auth.refresh_session_user()
            self.assertEqual((session["user_role"], session["user_customer_id"]), ("user", None))

    def test_password_change_logs_out_other_sessions(self):
        with _app.test_request_context():
            auth.log_in_user(USER)
            session["device_id"] = "dev1"
            with mock.patch.object(auth.db, "get_user", return_value={**USER, "password_hash": "scrypt:neu"}):
                auth.refresh_session_user()
            self.assertNotIn("user_id", session)
            self.assertEqual(session["device_id"], "dev1")

    def test_deleted_user_logged_out(self):
        with _app.test_request_context():
            auth.log_in_user(USER)
            with mock.patch.object(auth.db, "get_user", return_value=None):
                auth.refresh_session_user()
            self.assertNotIn("user_id", session)

    def test_anonymous_untouched(self):
        with _app.test_request_context():
            session["device_id"] = "dev1"
            with mock.patch.object(auth.db, "get_user") as get_user:
                auth.refresh_session_user()
            get_user.assert_not_called()
            self.assertEqual(dict(session), {"device_id": "dev1"})


if __name__ == "__main__":
    unittest.main()
