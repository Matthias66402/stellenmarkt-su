"""Tests für Phase 2, Schritt 5 (Gebrauchsanweisung für Betreiber, KI-Verordnung
Art. 13/26): services/operator_instructions.py, POST /api/users/me/instructions-ack,
/api/auth/me und die Sperre der Personensuche im Assistenten.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import datetime
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask, session  # noqa: E402

from api import auth, customers, users  # noqa: E402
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



class AdminStatusTest(_AppCase):
    """Admins sehen je Stellenanbieter-Konto, ob die aktuelle Anleitung bestätigt ist."""
    USERS = [
        {"id": 5, "role": "customer", "first_name": "A", "last_name": "A", "instructions_ack_version": V,
         "instructions_ack_at": datetime.datetime(2026, 12, 4, 13, 29)},
        {"id": 6, "role": "customer", "first_name": "B", "last_name": "B", "instructions_ack_version": V - 1,
         "instructions_ack_at": None},
        {"id": 7, "role": "user", "first_name": "C", "last_name": "C", "instructions_ack_version": None,
         "instructions_ack_at": None},
    ]

    def _list(self):
        with mock.patch.object(users.db, "list_users", return_value=[dict(u) for u in self.USERS]),                 mock.patch.object(users.db, "last_seen_by_user", return_value={}),                 mock.patch.object(users.db, "list_customers", return_value=[]):
            return self.client.get("/api/users").get_json()

    def test_admin_sees_status_per_employer(self):
        self._login("admin")
        data = self._list()
        by_id = {u["id"]: u for u in data["users"]}
        self.assertTrue(by_id[5]["instructions_current"])
        self.assertFalse(by_id[6]["instructions_current"])
        self.assertEqual(by_id[5]["instructions_ack_at"], "2026-12-04T13:29:00")  # ISO wie die übrigen Daten
        self.assertNotIn("instructions_current", by_id[7])  # nur Stellenanbieter
        self.assertEqual(data["instructions_version"], V)

    def _get_user(self, user_id, row):
        with mock.patch.object(users.db, "get_user", return_value=dict(row)),                 mock.patch.object(users.db, "list_resumes_for_user", return_value=[]),                 mock.patch.object(users.ai_log, "log_access"):
            return self.client.get(f"/api/users/{user_id}").get_json()["user"]

    def test_employer_sees_own_status_in_settings(self):
        self._login("customer", ack=V)  # eingeloggt als Konto 5
        own = self._get_user(5, self.USERS[0])
        self.assertTrue(own["instructions_current"])
        self.assertEqual(own["instructions_ack_at"], "2026-12-04T13:29:00")

    def test_employer_view_has_no_status(self):
        self._login("customer", ack=V)
        data = self._list()
        self.assertTrue(all("instructions_current" not in u for u in data["users"]))


class CustomerAccountsStatusTest(_AppCase):
    """Auf der Seite eines Stellenanbieters sehen Admins dessen Konten mit Stand."""
    ACCOUNTS = [{"id": 5, "first_name": "A", "last_name": "A", "role": "customer", "email": "a@x.de",
                 "instructions_ack_version": V, "instructions_ack_at": datetime.datetime(2026, 12, 4, 13, 29)},
                {"id": 6, "first_name": "B", "last_name": "B", "role": "customer", "email": "b@x.de",
                 "instructions_ack_version": None, "instructions_ack_at": None}]

    def setUp(self):
        super().setUp()
        self.app.register_blueprint(customers.customers_api)

    def _get(self):
        with mock.patch.object(customers.db, "get_customer", return_value={"id": 2, "company_name": "F"}),                 mock.patch.object(customers.db, "list_customer_accounts",
                                  return_value=[dict(a) for a in self.ACCOUNTS]) as accounts,                 mock.patch.object(customers, "customer_management_permission", return_value=False):
            return self.client.get("/api/customers/2").get_json()["customer"], accounts

    def test_admin_sees_accounts_with_status(self):
        self._login("admin")
        customer, accounts = self._get()
        accounts.assert_called_once_with(2)
        a, b = customer["accounts"]
        self.assertTrue(a["instructions_current"])
        self.assertEqual(a["instructions_ack_at"], "2026-12-04T13:29:00")
        self.assertFalse(b["instructions_current"])
        self.assertNotIn("email", a)  # nur Name und Stand

    def test_others_see_no_accounts(self):
        for role in ("customer", "user", None):
            self._login(role, ack=V)
            customer, accounts = self._get()
            self.assertNotIn("accounts", customer)
            accounts.assert_not_called()


if __name__ == "__main__":
    unittest.main()
