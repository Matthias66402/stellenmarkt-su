"""Tests für Phase 3, Schritt 1 (Fairness, KI-Verordnung Art. 10/15, AGG):
Profil-Prompt (services/match_profile_service.py) und Hilfsfunktionen der
Fairness-Auswertung (eval_matching.py --fairness, eval/fairness_cases.json).
Die Auswertung selbst ruft die KI auf und läuft daher nicht hier, sondern im
Container: docker compose exec app python eval_matching.py --fairness

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import json
import os
import string
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

import eval_matching  # noqa: E402
from services import match_profile_service as mps  # noqa: E402


class ProfilePromptTest(unittest.TestCase):
    def test_protected_characteristics_excluded(self):
        prompt = mps._PROFILE_SYSTEM_PROMPT.format(label="Lebenslauf", year=2026)
        for word in ("Alter", "Geschlecht", "Herkunft", "Religion", "Familienstand", "Elternzeit",
                     "Behinderung", "sexuelle Identität", "Foto", "geschlechtsneutral", "Nie aus Alter"):
            self.assertIn(word, prompt)
        self.assertIn("'heute' = 2026", prompt)
        self.assertGreaterEqual(mps.PROFILE_VERSION, 3)

    def test_only_known_placeholders(self):
        fields = {name for _, name, _, _ in string.Formatter().parse(mps._PROFILE_SYSTEM_PROMPT) if name}
        self.assertEqual(fields, {"label", "year"})

    def test_prompt_sent_with_current_year(self):
        client = mock.Mock()
        client.chat.completions.create.return_value.choices = [mock.Mock(message=mock.Mock(content="Rolle: x"))]
        with mock.patch.object(mps, "log_token_usage"), mock.patch.object(mps, "update_observation"):
            mps.build_match_profile(client, "job", "Text")
        system = client.chat.completions.create.call_args.kwargs["messages"][0]["content"]
        self.assertIn(f"'heute' = {mps.date.today().year}", system)


class FairnessEvalTest(unittest.TestCase):
    def test_leak_terms_from_word_start(self):
        terms = ["Alter:", "ledig", "Kinder"]
        self.assertEqual(eval_matching.leaked_terms("Rolle: Bilanzbuchhalter:in", terms), [])
        self.assertEqual(eval_matching.leaked_terms("Alter: 59, ledig", terms), ["Alter:", "ledig"])
        self.assertEqual(eval_matching.leaked_terms(None, terms), [])

    def test_cases_file(self):
        with open(eval_matching.FAIRNESS_FILE, encoding="utf-8") as f:
            spec = json.load(f)
        self.assertLessEqual(spec["max_difference"], 0.02)
        for case in spec["cases"]:
            self.assertIn("basis", case["variants"])
            self.assertEqual(next(iter(case["variants"])), "basis")  # Basis zuerst (Vergleichswert)
            for values in case["variants"].values():
                case["template"].format(**values)  # alle Platzhalter belegt


if __name__ == "__main__":
    unittest.main()
