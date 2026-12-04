"""Tests für die Auswertungs-DB (services/eval_db.py, create_eval_db.py;
docs/compliance/datenschutzerklaerung.md P5): Auswertungen laufen nie auf der
Datenbank des Betriebs, die Kopie enthält keine Personendaten. Ohne Datenbank.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

import create_eval_db  # noqa: E402
from services import eval_db  # noqa: E402


class EvalDbNameTest(unittest.TestCase):
    def setUp(self):
        eval_db._live_db_name = None

    def tearDown(self):
        eval_db._live_db_name = None

    def test_default_name_and_switch(self):
        with mock.patch.dict(os.environ, {"DB_NAME": "stellenmarkt"}, clear=False):
            os.environ.pop("EVAL_DB_NAME", None)
            self.assertEqual(eval_db.use_eval_db(), "stellenmarkt_eval")
            self.assertEqual(os.environ["DB_NAME"], "stellenmarkt_eval")
            # zweiter Aufruf bleibt bei derselben Datenbank, kein "_eval_eval"
            self.assertEqual(eval_db.use_eval_db(), "stellenmarkt_eval")
            self.assertEqual(eval_db.live_db_name(), "stellenmarkt")

    def test_refuses_live_database(self):
        with mock.patch.dict(os.environ, {"DB_NAME": "stellenmarkt", "EVAL_DB_NAME": "stellenmarkt"}):
            with self.assertRaises(SystemExit):
                eval_db.use_eval_db()
            self.assertEqual(os.environ["DB_NAME"], "stellenmarkt")


class CreateEvalDbTest(unittest.TestCase):
    def test_only_in_development_mode(self):
        with mock.patch.dict(os.environ, {"FLASK_DEBUG": "0"}), \
                mock.patch.object(create_eval_db.db, "get_connection") as connect:
            with self.assertRaises(SystemExit):
                create_eval_db.main([])
            connect.assert_not_called()

    def test_anonymize(self):
        text = "Erika Muster\nerika@example.com, Tel. 0170 1234567\nBilanzbuchhaltung seit 2016"
        jobs = [{"id": 1, "customer_id": 2, "content": "Kontakt: hr@firma.de", "document_link": "x.pdf"}]
        resumes = [{"id": 5, "user_id": 7, "content": text, "document_link": "r.pdf"}]
        customers = [{"id": 2, "company_name": "Echte GmbH", "street": "Hauptstr.", "street_number": "3",
                      "zip": "26121", "city": "Oldenburg"}]
        users = [{"id": 7, "role": "customer"}]
        with mock.patch("services.pii_masking._known_names_re", return_value=None):
            jobs, resumes, customers, persons = create_eval_db.anonymize(jobs, resumes, customers, users)
        self.assertNotIn("hr@firma.de", jobs[0]["content"])
        self.assertNotIn("erika@example.com", resumes[0]["content"])
        self.assertNotIn("1234567", resumes[0]["content"])
        self.assertIn("Bilanzbuchhaltung", resumes[0]["content"])
        self.assertIsNone(jobs[0]["document_link"])
        self.assertIsNone(resumes[0]["document_link"])
        self.assertEqual(customers[0]["company_name"], "Testfirma 2")
        self.assertEqual(customers[0]["city"], "Teststadt")
        self.assertEqual(persons, [{"id": 7, "first_name": "Testperson", "last_name": "7", "short_name": "T7",
                                    "email": "testperson7@example.invalid", "password_hash": "!", "role": "user"}])


if __name__ == "__main__":
    unittest.main()
