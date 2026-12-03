"""Tests für services/model_versions.py (Risikomanagement M5: feste bzw.
überwachte Modellstände). Ohne Modell - ein falscher Client meldet den Stand.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import types
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from services import match_profile_service as mps  # noqa: E402
from services import model_versions as mv  # noqa: E402


def _response(model, content="Rolle: Bilanzbuchhalter:in"):
    message = types.SimpleNamespace(content=content)
    return types.SimpleNamespace(model=model, choices=[types.SimpleNamespace(message=message)], usage=None)


class ApiModelTest(unittest.TestCase):
    def test_alias_by_default(self):
        with mock.patch.dict(os.environ, {"OPENAI_PIN_SNAPSHOTS": "0"}):
            self.assertEqual(mv.api_model("gpt-4.1-mini"), "gpt-4.1-mini")

    def test_snapshot_when_pinned(self):
        with mock.patch.dict(os.environ, {"OPENAI_PIN_SNAPSHOTS": "1"}):
            self.assertEqual(mv.api_model("gpt-4.1-mini"), "gpt-4.1-mini-2025-04-14")
            # Modelle ohne Eintrag (Groq) bleiben unverändert.
            self.assertEqual(mv.api_model("openai/gpt-oss-20b"), "openai/gpt-oss-20b")


class DriftTest(unittest.TestCase):
    def test_same_snapshot_no_drift(self):
        self.assertIsNone(mv.snapshot_drift("gpt-4.1-mini", "gpt-4.1-mini-2025-04-14"))
        self.assertIsNone(mv.snapshot_drift("gpt-4.1-mini-2025-04-14", "gpt-4.1-mini-2025-04-14"))

    def test_new_snapshot_is_drift(self):
        drift = mv.snapshot_drift("gpt-4.1-mini", "gpt-4.1-mini-2026-09-01")
        self.assertIn("gpt-4.1-mini-2026-09-01", drift)
        self.assertIn("gpt-4.1-mini-2025-04-14", drift)

    def test_unknown_model_or_missing_answer(self):
        self.assertIsNone(mv.snapshot_drift("openai/gpt-oss-20b", "openai/gpt-oss-20b"))
        self.assertIsNone(mv.snapshot_drift("gpt-4.1-mini", None))

    def test_check_warns_once_per_new_snapshot(self):
        mv._warned.clear()
        self.addCleanup(mv._warned.clear)
        with mock.patch.object(mv, "update_observation") as trace, self.assertLogs(mv._logger, "WARNING") as logs:
            for _ in range(3):
                mv.check_snapshot("gpt-4.1-mini", _response("gpt-4.1-mini-2026-09-01"))
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(trace.call_count, 3)

    def test_release_check_reports_drift(self):
        client = mock.Mock()
        client.chat.completions.create.return_value = _response("gpt-4.1-mini-2026-09-01")
        [(model, resolved, drift)] = mv.release_check(client, ["gpt-4.1-mini"])
        self.assertEqual((model, resolved), ("gpt-4.1-mini", "gpt-4.1-mini-2026-09-01"))
        self.assertTrue(drift)


class ProfileUsesPinningTest(unittest.TestCase):
    def test_profile_call_uses_api_model_and_checks_snapshot(self):
        client = mock.Mock()
        client.chat.completions.create.return_value = _response("gpt-4.1-mini-2025-04-14")
        with mock.patch.dict(os.environ, {"OPENAI_PIN_SNAPSHOTS": "1"}), \
                mock.patch.object(mps, "log_token_usage"), mock.patch.object(mps, "update_observation"), \
                mock.patch.object(mps, "check_snapshot") as check:
            self.assertEqual(mps.build_match_profile(client, "resume", "Bilanzbuchhalterin"),
                             "Rolle: Bilanzbuchhalter:in")
        self.assertEqual(client.chat.completions.create.call_args.kwargs["model"], "gpt-4.1-mini-2025-04-14")
        check.assert_called_once()


if __name__ == "__main__":
    unittest.main()
