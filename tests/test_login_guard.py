"""Tests für services/login_guard.py (Login-Bremse) - ohne DB, die
db-Funktionen werden durch eine kleine In-Memory-Liste ersetzt.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import datetime
import os
import unittest
from unittest import mock

os.environ.setdefault("SECRET_KEY", "test-secret")

import services.login_guard as guard  # noqa: E402

NOW = datetime.datetime(2026, 12, 2, 12, 0, 0)


class LoginGuardTest(unittest.TestCase):
    def setUp(self):
        self.failures = []  # (zeit, account_key, ip)
        self.now = NOW
        patches = [
            mock.patch.object(guard.db, "db_now", side_effect=lambda: self.now),
            mock.patch.object(guard.db, "record_login_failure",
                              side_effect=lambda key, ip: self.failures.append((self.now, key, ip))),
            mock.patch.object(guard.db, "login_failure_times", side_effect=self._times),
            mock.patch.object(guard.db, "clear_login_failures", side_effect=lambda key: self.failures.__setitem__(
                slice(None), [f for f in self.failures if f[1] != key])),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _times(self, kind, value, since):
        index = 1 if kind == "account" else 2
        return sorted(f[0] for f in self.failures if f[index] == value and f[0] >= since)

    def fail(self, email, ip="203.0.113.9", times=1):
        for _ in range(times):
            guard.record_failure(email, ip)

    def test_account_limit_then_window(self):
        self.fail("a@example.invalid", times=guard.ACCOUNT_LIMIT - 1)
        self.assertIsNone(guard.retry_after("a@example.invalid", "198.51.100.1"))
        self.fail("a@example.invalid")
        self.assertEqual(guard.retry_after("A@Example.invalid ", "198.51.100.1"), 15 * 60)
        self.now = NOW + guard.WINDOW
        self.assertIsNone(guard.retry_after("a@example.invalid", "198.51.100.1"))

    def test_ip_limit_over_many_accounts(self):
        for i in range(guard.IP_LIMIT):
            self.fail(f"konto{i}@example.invalid")
        self.assertIsNotNone(guard.retry_after("neu@example.invalid", "203.0.113.9"))
        self.assertIsNone(guard.retry_after("neu@example.invalid", "198.51.100.1"))

    def test_success_resets_account(self):
        self.fail("a@example.invalid", times=guard.ACCOUNT_LIMIT)
        guard.record_success("a@example.invalid")
        self.assertIsNone(guard.retry_after("a@example.invalid", "198.51.100.1"))

    def test_email_stored_only_as_hmac(self):
        self.fail("a@example.invalid")
        key = self.failures[0][1]
        self.assertNotIn("example", key)
        self.assertEqual(len(key), 64)


if __name__ == "__main__":
    unittest.main()
