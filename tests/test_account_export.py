"""Tests für den Datenexport (DSGVO Art. 15/20): export_account() in
services/account_service.py und die Routen POST /api/users/me/export und
GET /api/users/<id>/export. Ohne DB (db.* wird ersetzt).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import datetime
import io
import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

from flask import Flask
from werkzeug.security import generate_password_hash

import services.account_service as account
from api import users as users_api

USER = {"id": 7, "email": "anna@example.test", "role": "user", "short_name": "AB",
        "first_name": "Anna", "last_name": "Beispiel", "password_hash": generate_password_hash("richtig")}
ADMIN = {**USER, "id": 1, "role": "admin", "first_name": "Ada", "last_name": "Admin"}


def _rows():
    return {
        "user": dict(USER, created_at=datetime.datetime(2026, 1, 2, 3, 4, 5)),
        "customer": None,
        "activity": {"user_id": 7, "last_seen_at": datetime.datetime(2026, 12, 1), "inactivity_warned_at": None},
        "resumes": [
            {"id": 1, "user_id": 7, "content": "Lebenslauf A", "match_profile": "Rolle: Buchhalterin",
             "embedding": [0.1] * 3, "document_link": "/tools/resume/a.pdf", "deleted": False,
             "target_job_id": None},
            {"id": 2, "user_id": 7, "content": "Lebenslauf B", "match_profile": "Rolle: Buchhalterin",
             "embedding": [0.2] * 3, "document_link": "/tools/resume/../geheim.txt", "deleted": True,
             "target_job_id": 3},
        ],
        "match_explanations": [{"job_id": 3, "resume_id": 1, "summary": "passt"}],
        "cover_letters": [{"id": 5, "job_id": 3, "resume_id": None, "content": "Sehr geehrte ..."}],
        "assistant_requests": [{"id": 9, "user_id": 7, "ip": "203.0.113.1", "allowed": True}],
        "review_requests": [{"id": 4, "user_id": 7, "job_id": 3, "message": "Bitte pruefen", "status": "open"}],
        "job_positions": {3: "Bilanzbuchhalterin"},
    }


def _app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.register_blueprint(users_api.users_api)
    return app


# Protokolle (Phase 2, Schritt 3): ein Zugriff durch einen Stellenanbieter,
# eine Kandidatenliste mit dieser und einer anderen Person, eine Liste nur
# mit anderen Personen (gehört nicht in den Export).
LOGS = {
    "accesses": [{"created_at": datetime.datetime(2026, 12, 3, 9, 0), "action": "profile_view",
                  "actor_user_id": 5, "actor_role": "customer", "actor_customer_id": 2,
                  "subject_user_id": 7, "resume_id": None, "job_id": 3}],
    "ai_decisions": [
        {"created_at": datetime.datetime(2026, 12, 3, 9, 1), "function": "matching_resumes",
         "actor_user_id": 5, "actor_role": "customer", "actor_customer_id": 2, "job_id": 3, "resume_id": None,
         "results": [{"resume_id": 1, "user_id": 7, "score": 0.8}, {"resume_id": 9, "user_id": 8, "score": 0.79}],
         "profile_version": 2, "model": "text-embedding-3-small"},
        {"created_at": datetime.datetime(2026, 12, 3, 9, 2), "function": "matching_resumes",
         "actor_user_id": 5, "actor_role": "customer", "actor_customer_id": 2, "job_id": 4, "resume_id": None,
         "results": [{"resume_id": 9, "user_id": 8, "score": 0.9}], "profile_version": 2, "model": "x"},
    ],
}


class ExportServiceTest(unittest.TestCase):
    def _export(self, tmp, history=None):
        with mock.patch.object(account, "RESUME_DIR", tmp), \
                mock.patch.object(account.db, "export_user_rows", return_value=_rows()), \
                mock.patch.object(account.db, "login_failure_times",
                                  return_value=[datetime.datetime(2026, 12, 2, 8, 0)]) as failures, \
                mock.patch.object(account, "_assistant_history", return_value=history),                 mock.patch.object(account.db, "logs_about_user", return_value=LOGS),                 mock.patch.object(account.db, "get_customer", return_value={"company_name": "Kohl GmbH"}):
            data = account.export_account(7)
        failures.assert_called_once()
        self.assertEqual(failures.call_args.args[:2], ("account", account.login_guard.account_key(USER["email"])))
        return zipfile.ZipFile(io.BytesIO(data))

    def test_contents(self):
        with tempfile.TemporaryDirectory() as outer:
            tmp = os.path.join(outer, "resumes")
            os.mkdir(tmp)
            with open(os.path.join(tmp, "a.pdf"), "wb") as f:
                f.write(b"%PDF a")
            # Liegt außerhalb von RESUME_DIR - darf nie im Export landen.
            with open(os.path.join(outer, "geheim.txt"), "w") as f:
                f.write("geheim")
            archive = self._export(tmp, history=[{"geraet": "dev", "nachrichten": []}])

        self.assertEqual(sorted(archive.namelist()), ["LIESMICH.txt", "daten.json", "lebenslaeufe/a.pdf"])
        self.assertEqual(archive.read("lebenslaeufe/a.pdf"), b"%PDF a")
        data = json.loads(archive.read("daten.json"))
        self.assertNotIn("password_hash", data["konto"])
        self.assertEqual(data["konto"]["created_at"], "2026-01-02T03:04:05")
        self.assertEqual([r["id"] for r in data["lebenslaeufe"]], [1, 2])
        for resume in data["lebenslaeufe"]:
            self.assertNotIn("embedding", resume)
            self.assertIn("content", resume)
            self.assertIn("match_profile", resume)
        self.assertEqual(data["lebenslaeufe"][0]["datei_im_export"], "lebenslaeufe/a.pdf")
        self.assertNotIn("datei_im_export", data["lebenslaeufe"][1])
        self.assertEqual(data["lebenslaeufe"][1]["zielstelle"], "Bilanzbuchhalterin")
        self.assertEqual(data["ki_begruendungen"][0]["stelle"], "Bilanzbuchhalterin")
        self.assertEqual(data["anschreiben"][0]["stelle"], "Bilanzbuchhalterin")
        self.assertEqual(data["assistent_anfragen"][0]["ip"], "203.0.113.1")
        self.assertEqual(data["fehlgeschlagene_anmeldungen"], ["2026-12-02T08:00:00"])
        self.assertEqual(data["assistent_verlauf"], [{"geraet": "dev", "nachrichten": []}])
        self.assertIn("Art. 15", archive.read("LIESMICH.txt").decode("utf-8"))
        logs = data["protokolle"]
        self.assertEqual(logs["zugriffe_auf_dein_profil"][0]["von"], "customer (Kohl GmbH)")
        self.assertNotIn("actor_user_id", logs["zugriffe_auf_dein_profil"][0])
        # Nur der eigene Eintrag der Liste, keine anderen Personen (Art. 15 Abs. 4)
        self.assertEqual([d["ergebnis"] for d in logs["ki_ausgaben"]],
                         [[{"resume_id": 1, "user_id": 7, "score": 0.8}]])

    def test_unknown_user(self):
        with mock.patch.object(account.db, "export_user_rows", return_value=None):
            self.assertIsNone(account.export_account(99))


class ThirdPartyMaskTest(unittest.TestCase):
    """Antworten des Assistenten nennen bei Stellenanbietern andere Personen -
    deren Namen und Profil-Links gehören nicht in die Auskunft (Art. 15 Abs. 4)."""

    def test_masks_others_keeps_own(self):
        names = [("Anna", "Beispiel"), ("Erika", "Testfrau"), ("Max", "Probemann")]
        with mock.patch.object(account.db, "list_user_names", return_value=names):
            mask = account._third_party_masker(USER)
        answer = ("Passend: [Erika Testfrau](/users/501/edit) und Probemann (/users/502/edit). "
                  "Dein Profil: [Anna Beispiel](/users/7/edit)")
        self.assertEqual(mask(answer), "Passend: [<NAME>](/users/<ID>/edit) und <NAME> (/users/<ID>/edit). "
                                       "Dein Profil: [Anna Beispiel](/users/7/edit)")


class ExportRouteTest(unittest.TestCase):
    def setUp(self):
        self.client = _app().test_client()
        patches = [
            mock.patch.object(users_api.db, "get_user", side_effect=lambda uid: {1: ADMIN, 7: USER}.get(uid)),
            mock.patch.object(users_api.login_guard, "retry_after", return_value=None),
            mock.patch.object(users_api.login_guard, "record_failure"),
            mock.patch.object(users_api.login_guard, "record_success"),
            mock.patch.object(users_api, "export_account",
                              side_effect=lambda uid: b"PK-zip" if uid in (1, 7) else None),
        ]
        self.mocks = [p.start() for p in patches]
        self.retry_after, self.record_failure, self.export = self.mocks[1], self.mocks[2], self.mocks[4]
        for p in patches:
            self.addCleanup(p.stop)

    def _login(self, user):
        with self.client.session_transaction() as s:
            s.update(user_id=user["id"], user_role=user["role"], device_id="dev")

    def test_requires_login(self):
        self.assertEqual(self.client.post("/api/users/me/export", json={"password": "x"}).status_code, 401)
        self.export.assert_not_called()

    def test_wrong_password_counts_as_failure(self):
        self._login(USER)
        response = self.client.post("/api/users/me/export", json={"password": "falsch"})
        self.assertEqual(response.status_code, 401)
        self.record_failure.assert_called_once()
        self.export.assert_not_called()

    def test_throttled(self):
        self._login(USER)
        self.retry_after.return_value = 600
        self.assertEqual(self.client.post("/api/users/me/export", json={"password": "richtig"}).status_code, 429)
        self.export.assert_not_called()

    def test_own_export(self):
        self._login(USER)
        response = self.client.post("/api/users/me/export", json={"password": "richtig"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"PK-zip")
        self.assertEqual(response.mimetype, "application/zip")
        self.assertIn("attachment; filename=stellenmarkt-daten-", response.headers["Content-Disposition"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.export.assert_called_once_with(7)

    def test_get_not_allowed_for_own_export(self):
        # Kein GET ohne Passwort (z.B. per Link in fremder Sitzung).
        self._login(USER)
        self.assertEqual(self.client.get("/api/users/me/export").status_code, 405)

    def test_admin_exports_other_user(self):
        self._login(ADMIN)
        self.assertEqual(self.client.get("/api/users/7/export").status_code, 200)
        self.export.assert_called_once_with(7)
        self.assertEqual(self.client.get("/api/users/99/export").status_code, 404)

    def test_only_admins_export_others(self):
        self._login(USER)
        self.assertEqual(self.client.get("/api/users/1/export").status_code, 403)
        self.assertEqual(self.client.get("/api/users/7/export").status_code, 403)
        self.export.assert_not_called()


if __name__ == "__main__":
    unittest.main()
