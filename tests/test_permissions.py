"""Tests für services/permissions.py - Sichtbarkeit von Bewerber:innen für
Stellenanbieter nur mit Einwilligung (users.visible_to_employers). Ohne DB.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import unittest

from flask import Flask, session

from services.permissions import candidate_visible

_app = Flask(__name__)
_app.secret_key = "test"

CANDIDATE = {"id": 2, "role": "user", "visible_to_employers": False}
VISIBLE_CANDIDATE = {"id": 3, "role": "user", "visible_to_employers": True}
VISIBLE_CUSTOMER = {"id": 4, "role": "customer", "visible_to_employers": True}


class CandidateVisibleTest(unittest.TestCase):
    def check(self, role, user_id, user):
        with _app.test_request_context():
            if role:
                session["user_role"] = role
                session["user_id"] = user_id
            return candidate_visible(user)

    def test_customer_needs_consent(self):
        self.assertFalse(self.check("customer", 5, CANDIDATE))
        self.assertTrue(self.check("customer", 5, VISIBLE_CANDIDATE))

    def test_customer_never_sees_other_roles(self):
        self.assertFalse(self.check("customer", 5, VISIBLE_CUSTOMER))

    def test_admin_and_self_always(self):
        self.assertTrue(self.check("admin", 1, CANDIDATE))
        self.assertTrue(self.check("user", 2, CANDIDATE))

    def test_other_users_and_anonymous_never(self):
        self.assertFalse(self.check("user", 6, VISIBLE_CANDIDATE))
        self.assertFalse(self.check(None, None, VISIBLE_CANDIDATE))
        self.assertFalse(self.check("admin", 1, None))


if __name__ == "__main__":
    unittest.main()
