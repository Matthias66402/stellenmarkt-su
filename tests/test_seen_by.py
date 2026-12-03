"""Tests für Phase 2, Schritt 4 (Erklärung für Betroffene, KI-Verordnung
Art. 86): services/ai_log.visibility_report und GET /api/users/me/seen-by.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from datetime import datetime
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask  # noqa: E402

from api import users  # noqa: E402
from services import ai_log  # noqa: E402

ME = 7


def _decision(function, at, results, actor=(5, "customer", 2), job_id=3):
    user_id, role, customer_id = actor
    return {"created_at": at, "function": function, "actor_user_id": user_id, "actor_role": role,
            "actor_customer_id": customer_id, "job_id": job_id, "resume_id": None, "results": results}


LOGS = {
    "accesses": [
        {"created_at": datetime(2026, 12, 3, 10, 0), "action": "profile_view", "actor_user_id": 5,
         "actor_role": "customer", "actor_customer_id": 2, "subject_user_id": ME, "resume_id": None, "job_id": 3},
        {"created_at": datetime(2026, 12, 3, 10, 5), "action": "profile_view", "actor_user_id": 5,
         "actor_role": "customer", "actor_customer_id": 2, "subject_user_id": ME, "resume_id": None, "job_id": 3},
        {"created_at": datetime(2026, 12, 2, 9, 0), "action": "resume_file", "actor_user_id": 1,
         "actor_role": "admin", "actor_customer_id": None, "subject_user_id": ME, "resume_id": 11, "job_id": None},
    ],
    "ai_decisions": [
        _decision("matching_resumes", datetime(2026, 12, 3, 9, 0),
                  [{"resume_id": 11, "user_id": ME, "score": 0.81}, {"resume_id": 12, "user_id": 8, "score": 0.8}]),
        # nicht enthalten: eigene Abfrage, Liste ohne mich, Funktionen ohne Anzeige an Dritte
        _decision("match_explanation", datetime(2026, 12, 3, 9, 30), [{"resume_id": 11, "user_id": ME}],
                  actor=(ME, "user", None)),
        _decision("matching_resumes", datetime(2026, 12, 3, 9, 40), [{"resume_id": 12, "user_id": 8, "score": 0.9}]),
        _decision("matching_jobs", datetime(2026, 12, 3, 9, 50), [{"job_id": 3, "score": 0.81}],
                  actor=(ME, "user", None)),
    ],
}


class VisibilityReportTest(unittest.TestCase):
    def _report(self):
        with mock.patch.object(ai_log.db, "logs_about_user", return_value=LOGS), \
                mock.patch.object(ai_log.db, "names_for",
                                  return_value=({3: ("Bilanzbuchhalterin", "Kohl GmbH")}, {2: "Kohl GmbH"})):
            return ai_log.visibility_report(ME)

    def test_events(self):
        events = self._report()
        self.assertEqual([e["kind"] for e in events], ["profile_view", "suggested", "resume_file"])
        view, suggested, file_ = events
        # zwei Aufrufe desselben Profils am selben Tag zusammengefasst
        self.assertEqual(view["count"], 2)
        self.assertEqual((view["company"], view["job_position"]), ("Kohl GmbH", "Bilanzbuchhalterin"))
        # nur der eigene Wert, nicht die anderen Personen der Liste
        self.assertEqual((suggested["score"], suggested["resume_id"]), (0.81, 11))
        self.assertNotIn("results", suggested)
        self.assertEqual((file_["by"], file_["company"]), ("admin", None))
        for event in events:
            self.assertNotIn("actor_user_id", event)
            self.assertNotIn("customer_id", event)
            self.assertIsInstance(event["at"], str)


class SeenByApiTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(users.users_api)
        self.client = app.test_client()

    def _get(self, role):
        with self.client.session_transaction() as s:
            s.clear()
            if role:
                s.update(user_id=ME, user_role=role)
        with mock.patch.object(users.ai_log, "visibility_report", return_value=[]) as report:
            return self.client.get("/api/users/me/seen-by"), report

    def test_only_applicants_for_themselves(self):
        response, report = self._get("user")
        self.assertEqual(response.status_code, 200)
        report.assert_called_once_with(ME)
        self.assertGreaterEqual(response.get_json()["retention_days"], 183)
        for role in (None, "customer", "admin"):
            self.assertEqual(self._get(role)[0].status_code, 403)


if __name__ == "__main__":
    unittest.main()
