"""Tests für Phase 1, Schritt 5 (KI-Anbieter und Drittland): Groq-Modelle
nur ohne Personensuche (models_for_session), OPENAI_BASE_URL für den
Assistenten und die Angaben für die Datenschutzerklärung (api/legal.py).

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask, session  # noqa: E402

import services.assistant_service as a  # noqa: E402
from api import legal  # noqa: E402

GROQ_MODEL = "openai/gpt-oss-20b"
FAKE_GROQ = object()


class ModelsForSessionTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        # Groq "konfiguriert", unabhängig davon, ob die Testumgebung einen Key hat.
        patches = [
            mock.patch.object(a, "groq_client", FAKE_GROQ),
            mock.patch.object(a, "AVAILABLE_MODELS", {GROQ_MODEL: "Groq", a.DEFAULT_MODEL: "OpenAI"}),
            mock.patch.object(a, "MODEL_CLIENTS", {GROQ_MODEL: FAKE_GROQ, a.DEFAULT_MODEL: a.openai_client}),
            mock.patch.dict(os.environ, {"GROQ_FOR_PERSONAL_DATA": "0"}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _models(self, role):
        with self.app.test_request_context():
            if role:
                session["user_role"] = role
            return set(a.models_for_session())

    def test_groq_only_without_people_search(self):
        self.assertIn(GROQ_MODEL, self._models(None))
        self.assertIn(GROQ_MODEL, self._models("user"))
        self.assertNotIn(GROQ_MODEL, self._models("customer"))
        self.assertNotIn(GROQ_MODEL, self._models("admin"))
        self.assertIn(a.DEFAULT_MODEL, self._models("customer"))

    def test_switch_allows_groq_for_everyone(self):
        with mock.patch.dict(os.environ, {"GROQ_FOR_PERSONAL_DATA": "1"}):
            self.assertIn(GROQ_MODEL, self._models("customer"))

    def test_ask_falls_back_to_default_model(self):
        # Ein Stellenanbieter schickt trotzdem ein Groq-Modell (alter Client,
        # direkter API-Aufruf): Es wird das Standardmodell verwendet.
        with self.app.test_request_context():
            session["user_role"] = "customer"
            with mock.patch.object(a, "_chat_model", side_effect=RuntimeError("stop")) as chat_model, \
                    mock.patch.object(a.assistant_memory, "thread_id", return_value=None):
                with self.assertRaises(RuntimeError):
                    a.ask_assistant("Ich suche einen Buchhalter", GROQ_MODEL, "/ Start")
        self.assertEqual(chat_model.call_args.args[0], a.DEFAULT_MODEL)


class OpenAIBaseUrlTest(unittest.TestCase):
    def test_assistant_uses_configured_endpoint(self):
        with mock.patch.object(a, "OPENAI_BASE_URL", "https://eu.api.openai.com/v1"):
            model = a._chat_model(a.DEFAULT_MODEL, [])
        self.assertEqual(model.bound.openai_api_base, "https://eu.api.openai.com/v1")


class LegalAiSettingsTest(unittest.TestCase):
    def test_settings(self):
        env = {"OPENAI_BASE_URL": "https://eu.api.openai.com/v1", "GROQ_API_KEY": "x", "GROQ_FOR_PERSONAL_DATA": ""}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(legal.ai_settings(),
                             {"openai_eu": True, "groq": True, "groq_for_personal_data": False})
        with mock.patch.dict(os.environ, {"OPENAI_BASE_URL": "", "GROQ_API_KEY": ""}):
            self.assertEqual(legal.ai_settings(),
                             {"openai_eu": False, "groq": False, "groq_for_personal_data": False})


if __name__ == "__main__":
    unittest.main()
