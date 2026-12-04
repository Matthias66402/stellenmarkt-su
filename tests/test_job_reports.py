"""Tests für das Melden rechtswidriger Stellenanzeigen (Digital Services Act
Art. 16, 17; api/job_reports.py, docs/compliance/impressum.md I3). Ohne
Datenbank - db-Funktionen gemockt.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from datetime import datetime
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask  # noqa: E402

from api import job_reports as jr  # noqa: E402

JOB = {"id": 3, "position": "Bilanzbuchhalter (m/w/d)", "customer_id": 9, "customer_name": "Muster GmbH"}
REPORT = {"id": 42, "status": "open", "job_id": 3, "job_position": "Bilanzbuchhalter (m/w/d)",
          "customer_id": 9, "reason": "diskriminierung", "reporter_email": "melder@example.org"}
VALID = {"job_id": 3, "reason": "diskriminierung", "message": "Gesucht wird nur bis 35 Jahre.",
         "name": "Max Melder", "email": "melder@example.org", "good_faith": True}


def _app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(jr.job_reports_api)
    return app


class JobReportApiTest(unittest.TestCase):
    def setUp(self):
        self.client = _app().test_client()
        patches = {
            "get_job": mock.patch.object(jr.db, "get_job", return_value=JOB),
            "get_user": mock.patch.object(jr.db, "get_user", return_value={
                "id": 7, "first_name": "Bea", "last_name": "Muster", "email": "bea@example.org"}),
            "db_now": mock.patch.object(jr.db, "db_now", return_value=datetime(2026, 12, 4, 12, 0)),
            "count_recent": mock.patch.object(jr.db, "count_recent_job_reports", return_value=0),
            "create": mock.patch.object(jr.db, "create_job_report", return_value=42),
            "get_report": mock.patch.object(jr.db, "get_job_report", return_value=dict(REPORT)),
            "decide": mock.patch.object(jr.db, "decide_job_report", return_value=True),
            "delete_job": mock.patch.object(jr.db, "delete_job"),
            "customer_emails": mock.patch.object(jr.db, "customer_emails", return_value=["hr@muster.example"]),
            "list": mock.patch.object(jr.db, "list_job_reports", return_value=[]),
            "count_open": mock.patch.object(jr.db, "count_open_job_reports", return_value=0),
            "thread": mock.patch.object(jr.threading, "Thread"),
            "mail": mock.patch.object(jr.mailer, "configured", return_value=False),
        }
        self.m = {name: p.start() for name, p in patches.items()}
        for p in patches.values():
            self.addCleanup(p.stop)

    def _login(self, role, user_id=7):
        with self.client.session_transaction() as s:
            s.update(user_id=user_id, user_role=role)

    def test_anonymous_report(self):
        res = self.client.post("/api/job-reports", json=VALID)
        self.assertEqual(res.status_code, 201)
        self.m["create"].assert_called_once_with(JOB, "diskriminierung", VALID["message"], "Max Melder",
                                                 "melder@example.org", reporter_user_id=None)
        self.m["thread"].return_value.start.assert_called_once()  # Bestätigung und Admins im Hintergrund

    def test_logged_in_report_takes_name_and_email_from_account(self):
        self._login("user")
        body = {k: v for k, v in VALID.items() if k not in ("name", "email")}
        res = self.client.post("/api/job-reports", json=body)
        self.assertEqual(res.status_code, 201)
        self.m["create"].assert_called_once_with(JOB, "diskriminierung", VALID["message"], "Bea Muster",
                                                 "bea@example.org", reporter_user_id=7)

    def test_required_fields(self):
        for field, value in (("reason", "egal"), ("message", "kurz"), ("name", ""), ("email", "keine-mail"),
                             ("good_faith", False)):
            res = self.client.post("/api/job-reports", json={**VALID, field: value})
            self.assertEqual(res.status_code, 400, field)
        self.m["create"].assert_not_called()

    def test_unknown_job(self):
        self.m["get_job"].return_value = None
        self.assertEqual(self.client.post("/api/job-reports", json=VALID).status_code, 404)

    def test_flood_limit(self):
        self.m["count_recent"].return_value = jr.MAX_PER_EMAIL_PER_DAY
        self.assertEqual(self.client.post("/api/job-reports", json=VALID).status_code, 429)

    def test_list_and_decide_only_for_admins(self):
        self._login("customer")
        self.assertEqual(self.client.get("/api/job-reports").status_code, 403)
        res = self.client.patch("/api/job-reports/42", json={"decision": "kept", "reason": "Kein Verstoß erkennbar."})
        self.assertEqual(res.status_code, 403)
        self.m["decide"].assert_not_called()

    def test_remove_deletes_job_and_returns_statement_of_reasons(self):
        self._login("admin", user_id=1)
        reason = "Das Höchstalter benachteiligt ältere Bewerber:innen (§ 11 AGG)."
        res = self.client.patch("/api/job-reports/42", json={"decision": "removed", "reason": reason})
        self.assertEqual(res.status_code, 200)
        self.m["delete_job"].assert_called_once_with(3)
        self.m["decide"].assert_called_once_with(42, 1, "removed", reason)
        data = res.get_json()
        self.assertFalse(data["mail"])
        self.assertIn("entfernt", data["reporter_text"])
        # Art. 17 Abs. 3: Maßnahme, Sachverhalt, keine automatischen Mittel, Rechtsgrundlage, Rechtsbehelf
        for part in ("Entfernung der Anzeige", reason, "automatische Mittel", "2022/2065", "Rechtsbehelf"):
            self.assertIn(part, data["customer_text"])
        self.assertEqual(data["customer_emails"], ["hr@muster.example"])
        self.assertNotIn("melder@example.org", data["customer_text"])  # meldende Person bleibt verborgen

    def test_keep_does_not_touch_job(self):
        self._login("admin", user_id=1)
        res = self.client.patch("/api/job-reports/42", json={"decision": "kept", "reason": "Kein Verstoß erkennbar."})
        self.assertEqual(res.status_code, 200)
        self.m["delete_job"].assert_not_called()
        self.assertIsNone(res.get_json()["customer_text"])

    def test_decision_needs_reason_and_is_final(self):
        self._login("admin", user_id=1)
        self.assertEqual(self.client.patch("/api/job-reports/42", json={"decision": "removed", "reason": "zu"})
                         .status_code, 400)
        self.m["get_report"].return_value = {**REPORT, "status": "done"}
        self.assertEqual(self.client.patch("/api/job-reports/42",
                                           json={"decision": "removed", "reason": "Begründung lang genug."})
                         .status_code, 409)
        self.m["delete_job"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
