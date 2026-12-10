"""Tests für Phase 2, Schritt 2 (Matching als Vorschlag): Anfragen auf
menschliche Prüfung einer Einschätzung (api/review_requests.py).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask  # noqa: E402

from api import review_requests as rr  # noqa: E402

USER = {"id": 7, "first_name": "Bea", "last_name": "Muster", "role": "user"}
JOB = {"id": 3, "position": "Bilanzbuchhalterin"}
OWN_RESUME = {"id": 11, "user_id": 7, "embedding": [0.1]}


def _app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(rr.review_requests_api)
    return app


class ReviewRequestApiTest(unittest.TestCase):
    def setUp(self):
        self.client = _app().test_client()
        patches = {
            "get_job": mock.patch.object(rr.db, "get_job", return_value=JOB),
            "get_resume": mock.patch.object(rr.db, "get_resume", return_value=OWN_RESUME),
            "get_user": mock.patch.object(rr.db, "get_user", return_value=USER),
            "job_similarity": mock.patch.object(rr.db, "job_similarity", return_value=0.6234),
            "count_open": mock.patch.object(rr.db, "count_open_review_requests", return_value=0),
            "create": mock.patch.object(rr.db, "create_review_request", return_value=42),
            "resolve": mock.patch.object(rr.db, "resolve_review_request", return_value=True),
            "list": mock.patch.object(rr.db, "list_review_requests", return_value=[]),
            "thread": mock.patch.object(rr.threading, "Thread"),
            # Unabhängig von SMTP_HOST in der lokalen .env (Mailpit); Tests mit
            # E-Mail patchen configured selbst auf True.
            "mail_configured": mock.patch.object(rr.mailer, "configured", return_value=False),
        }
        self.m = {name: p.start() for name, p in patches.items()}
        for p in patches.values():
            self.addCleanup(p.stop)

    def _login(self, role, user_id=7):
        with self.client.session_transaction() as s:
            s.update(user_id=user_id, user_role=role)

    def _post(self, **body):
        return self.client.post("/api/review-requests", json=body)

    def test_applicant_creates_request_with_score_snapshot(self):
        self._login("user")
        res = self._post(message="Meine Erfahrung fehlt.", job_id=3, resume_id=11)
        self.assertEqual(res.status_code, 201)
        self.m["create"].assert_called_once_with(7, "Meine Erfahrung fehlt.", job_id=3, resume_id=11,
                                                 similarity="62.3")
        self.m["thread"].return_value.start.assert_called_once()  # Admin-Benachrichtigung im Hintergrund

    def test_only_applicants(self):
        for role in (None, "customer", "admin"):
            if role:
                self._login(role)
            self.assertEqual(self._post(message="Bitte prüfen, danke.").status_code, 403)
        self.m["create"].assert_not_called()

    def test_foreign_resume_rejected(self):
        self._login("user")
        self.m["get_resume"].return_value = {**OWN_RESUME, "user_id": 99}
        self.assertEqual(self._post(message="Bitte prüfen, danke.", resume_id=11).status_code, 400)
        self.m["create"].assert_not_called()

    def test_message_length_and_open_limit(self):
        self._login("user")
        self.assertEqual(self._post(message="kurz").status_code, 400)
        self.assertEqual(self._post(message="x" * 2001).status_code, 400)
        self.assertEqual(self._post(message="Bitte prüfen, danke.", job_id="abc").status_code, 400)
        self.m["count_open"].return_value = rr.MAX_OPEN_PER_USER
        self.assertEqual(self._post(message="Bitte prüfen, danke.").status_code, 429)
        self.m["create"].assert_not_called()

    def test_admin_list_and_resolve(self):
        self._login("user")
        self.assertEqual(self.client.get("/api/review-requests").status_code, 403)
        self.assertEqual(self.client.patch("/api/review-requests/1", json={"admin_note": "ok"}).status_code, 403)
        self._login("admin", user_id=1)
        self.assertEqual(self.client.get("/api/review-requests?status=open").status_code, 200)
        self.m["list"].assert_called_with(status="open")
        # Erledigt nur mit festem Ergebnis und Begründung
        self.assertEqual(self.client.patch("/api/review-requests/5", json={"status": "done"}).status_code, 400)
        self.assertEqual(self.client.patch("/api/review-requests/5",
                                           json={"status": "done", "admin_note": "Geprüft."}).status_code, 400)
        self.assertEqual(self.client.patch("/api/review-requests/5",
                                           json={"status": "done", "outcome": "confirmed"}).status_code, 400)
        self.assertEqual(self.client.patch("/api/review-requests/5",
                                           json={"status": "done", "outcome": "egal", "admin_note": "x"}).status_code,
                         400)
        self.m["resolve"].assert_not_called()
        res = self.client.patch("/api/review-requests/5",
                                json={"status": "done", "outcome": "confirmed", "admin_note": "Geprüft."})
        self.assertEqual(res.status_code, 200)
        self.m["resolve"].assert_called_once_with(5, 1, "Geprüft.", "done", "confirmed")
        self.assertFalse(res.get_json()["mail"])  # ohne SMTP keine E-Mail
        self.m["thread"].assert_not_called()

    def test_done_mails_result_to_person(self):
        self._login("admin", user_id=1)
        person = {**USER, "email": "bea@example.org"}
        with mock.patch.object(rr.mailer, "configured", return_value=True), \
                mock.patch.object(rr.db, "get_review_request", return_value={"id": 5, "user_id": 7, "job_id": 3}), \
                mock.patch.object(rr.db, "get_user", return_value=person):
            res = self.client.patch("/api/review-requests/5",
                                    json={"status": "done", "outcome": "not_accurate",
                                          "admin_note": "Kenntnis fehlt im Lebenslauf."})
            self.assertTrue(res.get_json()["mail"])
            args = self.m["thread"].call_args.kwargs["args"]
            self.assertEqual(args[:2], (5, "bea@example.org"))
            for part in ("Bea Muster", "Bilanzbuchhalterin", "Einschätzung trifft nicht zu",
                         "Kenntnis fehlt im Lebenslauf.", "Deine Prüfanfragen"):
                self.assertIn(part, args[2])
            # Wieder öffnen schickt nichts
            self.m["thread"].reset_mock()
            self.client.patch("/api/review-requests/5", json={"status": "open"})
            self.m["thread"].assert_not_called()

    def test_result_text_link_only_with_base_url(self):
        with mock.patch.dict(os.environ, {"APP_BASE_URL": "https://stellen.example/"}):
            self.assertIn("https://stellen.example/resumes", rr.result_text("Bea", None, "ok"))
        with mock.patch.dict(os.environ, {"APP_BASE_URL": ""}):
            text = rr.result_text("Bea", None, "ok")
        self.assertNotIn("/resumes", text)
        self.assertTrue(text.endswith("„Deine Prüfanfragen“.\n"))

    def test_result_mail_errors_are_logged(self):
        with mock.patch.object(rr.mailer, "send_mail", side_effect=OSError("down")), \
                self.assertLogs(rr._logger, level="WARNING"):
            rr._notify_requester(5, "bea@example.org", "Text")

    def test_own_list_hides_admin_details(self):
        self._login("user")
        self.m["list"].return_value = [{"id": 1, "handled_by": 1, "user_email": "a@b.de", "message": "x",
                                        "created_at": None, "handled_at": None}]
        data = self.client.get("/api/review-requests/mine").get_json()
        self.m["list"].assert_called_with(user_id=7)
        self.assertNotIn("handled_by", data["review_requests"][0])
        self.assertNotIn("user_email", data["review_requests"][0])


class NotifyTest(unittest.TestCase):
    def test_mails_all_admins_and_survives_errors(self):
        with mock.patch.object(rr.mailer, "configured", return_value=True), \
                mock.patch.object(rr.db, "admin_emails", return_value=["a@x.de", "b@x.de"]), \
                mock.patch.object(rr.mailer, "send_mail", side_effect=[OSError("down"), None]) as send:
            rr._notify_admins(42, "Bea Muster", "Bilanzbuchhalterin")
        self.assertEqual(send.call_count, 2)
        self.assertIn("Bilanzbuchhalterin", send.call_args.args[2])

    def test_no_mail_without_smtp(self):
        with mock.patch.object(rr.mailer, "configured", return_value=False), \
                mock.patch.object(rr.mailer, "send_mail") as send:
            rr._notify_admins(42, "Bea Muster", None)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
