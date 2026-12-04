"""Tests für Phase 2, Schritt 5 (Gebrauchsanweisung für Betreiber, KI-Verordnung
Art. 13/26): services/operator_instructions.py, POST /api/users/me/instructions-ack,
/api/auth/me und die Sperre der Personensuche im Assistenten.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask, session  # noqa: E402

from api import auth, users  # noqa: E402
from services import assistant_service, auth_service, operator_instructions as oi  # noqa: E402

V = oi.INSTRUCTIONS_VERSION


class _AppCase(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(users.users_api)
        self.app.register_blueprint(auth.auth_api)
        self.client = self.app.test_client()

    def _login(self, role, ack=None):
        with self.client.session_transaction() as s:
            s.clear()
            if role:
                s.update(user_id=5, user_role=role, user_customer_id=2 if role == "customer" else None,
                         instructions_ack_version=ack)


class MatchingAllowedTest(_AppCase):
    def _allowed(self, role, ack=None):
        with self.app.test_request_context():
            session.update(user_role=role, instructions_ack_version=ack)
            return oi.matching_allowed(), oi.instructions_required()

    def test_only_customers_need_to_confirm_current_version(self):
        self.assertEqual(self._allowed("customer"), (False, True))
        self.assertEqual(self._allowed("customer", V - 1), (False, True))
        self.assertEqual(self._allowed("customer", V), (True, False))
        for role in ("admin", "user", None):
            self.assertEqual(self._allowed(role), (True, False))

    def test_pause_stops_matching_except_for_admins(self):
        # MATCHING_PAUSED (Art. 14 Abs. 4 e, docs/compliance/menschliche-aufsicht.md)
        with mock.patch.dict(os.environ, {"MATCHING_PAUSED": "1"}):
            self.assertEqual(self._allowed("customer", V), (False, False))
            self.assertEqual(self._allowed("user"), (False, False))
            self.assertEqual(self._allowed("admin"), (True, False))
            with self.app.test_request_context():
                session.update(user_id=5, user_role="customer", user_customer_id=2, instructions_ack_version=V)
                self.assertTrue(oi.matching_facts()["paused"])
                self.assertNotIn(assistant_service.search_resumes, assistant_service._tools_for_session())
        with mock.patch.dict(os.environ, {"MATCHING_PAUSED": "0"}):
            self.assertEqual(self._allowed("customer", V), (True, False))

    def test_assistant_person_search_needs_confirmation(self):
        with self.app.test_request_context():
            session.update(user_id=5, user_role="customer", user_customer_id=2)
            self.assertNotIn(assistant_service.search_resumes, assistant_service._tools_for_session())
            session["instructions_ack_version"] = V
            self.assertIn(assistant_service.search_resumes, assistant_service._tools_for_session())

    def test_person_search_only_with_validated_models(self):
        # menschliche-aufsicht.md Abschnitt 5: geprüft ist nur PERSON_SEARCH_MODELS
        with self.app.test_request_context():
            session.update(user_id=5, user_role="customer", user_customer_id=2, instructions_ack_version=V)
            for model in assistant_service.PERSON_SEARCH_MODELS:
                self.assertIn(assistant_service.search_resumes, assistant_service._tools_for_session(model))
            for model in ("gpt-5-mini", "gpt-4o-mini", "openai/gpt-oss-20b"):
                self.assertNotIn(assistant_service.search_resumes, assistant_service._tools_for_session(model))
        prompt = assistant_service._system_prompt("/ Start", False, other_model_needed=True)
        self.assertIn("gpt-4.1-mini", prompt)
        self.assertNotIn("search_resumes", prompt)

    def test_session_takes_value_from_db(self):
        user = {"id": 5, "role": "customer", "customer_id": 2, "short_name": "k", "password_hash": "h",
                "instructions_ack_version": V}
        with self.app.test_request_context(), \
                mock.patch.object(auth_service.db, "get_user", return_value=user), \
                mock.patch.object(auth_service, "_touch_activity"):
            session.update(user_id=5, auth_stamp=auth_service._auth_stamp(user))
            auth_service.refresh_session_user()
            self.assertEqual(session["instructions_ack_version"], V)

    def test_facts(self):
        facts = oi.matching_facts()
        self.assertEqual(facts["instructions_version"], V)
        self.assertEqual(facts["min_similarity"], 0.75)
        self.assertEqual(facts["self_test"], oi.SELF_TEST)  # Fragen für /ki-anleitung


class AcknowledgeApiTest(_AppCase):
    RIGHT = [q["correct"] for q in oi.SELF_TEST]

    def _post(self, version, answers=None, staff_trained=True):
        body = {"version": version, "answers": self.RIGHT if answers is None else answers,
                "staff_trained": staff_trained}
        with mock.patch.object(users.db, "acknowledge_instructions") as ack:
            return self.client.post("/api/users/me/instructions-ack", json=body), ack

    def test_customer_confirms_current_version(self):
        self._login("customer")
        self.assertTrue(self.client.get("/api/auth/me").get_json()["user"]["instructions_required"])
        response, ack = self._post(V)
        self.assertEqual(response.status_code, 200)
        ack.assert_called_once_with(5, V)
        self.assertFalse(self.client.get("/api/auth/me").get_json()["user"]["instructions_required"])

    def test_outdated_version_and_other_roles(self):
        self._login("customer")
        response, ack = self._post(V - 1)
        self.assertEqual(response.status_code, 409)
        ack.assert_not_called()
        for role in (None, "user", "admin"):
            self._login(role)
            self.assertEqual(self._post(V)[0].status_code, 403)

    def test_self_test_and_staff_confirmation_required(self):
        self._login("customer")
        wrong = list(self.RIGHT)
        wrong[0] = 1 - wrong[0]
        for answers in (wrong, self.RIGHT[:-1], "alles richtig", []):
            response, ack = self._post(V, answers=answers)
            self.assertEqual(response.status_code, 400, answers)
            ack.assert_not_called()
        response, ack = self._post(V, staff_trained=False)
        self.assertEqual(response.status_code, 400)
        ack.assert_not_called()
        self.assertTrue(self.client.get("/api/auth/me").get_json()["user"]["instructions_required"])

    def test_self_test_is_served_and_consistent(self):
        self.assertEqual(len(oi.SELF_TEST), 5)
        for q in oi.SELF_TEST:
            self.assertIn(q["correct"], range(len(q["options"])))
            self.assertTrue(q["explanation"])
        self.assertTrue(oi.self_test_passed(self.RIGHT))
        self.assertFalse(oi.self_test_passed(None))


if __name__ == "__main__":
    unittest.main()
