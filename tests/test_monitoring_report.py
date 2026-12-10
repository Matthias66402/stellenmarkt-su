"""Tests für monitoring_report.summarize (KI-Verordnung Art. 72,
docs/compliance/post-market-monitoring.md, risikomanagement.md M4). Ohne
Datenbank - synthetische Protokollzeilen.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import unittest
from datetime import datetime, timedelta
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

import monitoring_report as mr  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0)
SINCE = NOW - timedelta(days=30)


def _list(customer, job, users, score=0.80):
    return {"function": "matching_resumes", "actor_role": "customer", "actor_customer_id": customer,
            "job_id": job, "resume_id": None, "results": [{"user_id": u, "score": score} for u in users]}


def _explain(customer, job, user):
    return {"function": "match_explanation", "actor_role": "customer", "actor_customer_id": customer,
            "job_id": job, "resume_id": None, "results": [{"user_id": user}]}


class SummarizeTest(unittest.TestCase):
    def test_review_rate_counts_explanations_and_opened_profiles(self):
        decisions = [_list(1, 10, [100, 101, 102]), _list(1, 10, [100]),  # Liste zweimal angesehen
                     _explain(1, 10, 100), _explain(2, 10, 101)]           # 101: andere Firma zählt nicht
        accesses = [{"actor_role": "customer", "actor_customer_id": 1, "job_id": 10, "subject_user_id": 102}]
        report = mr.summarize(decisions, accesses, [], NOW, SINCE, threshold=0.75)
        self.assertEqual(report["m4_gezeigte_personen"], 3)
        self.assertEqual(report["m4_mit_begruendung"], 1)
        self.assertEqual(report["m4_mit_profil_oder_lebenslauf"], 1)
        self.assertEqual(report["m4_mit_pruefung"], 2)
        self.assertEqual(report["warnungen"], [])  # unter MIN_PAIRS_FOR_RATE keine Warnung

    def test_low_review_rate_warns(self):
        decisions = [_list(1, job, [job * 10 + i for i in range(5)]) for job in range(1, 6)]  # 25 Personen
        decisions.append(_explain(1, 1, 10))
        report = mr.summarize(decisions, [], [], NOW, SINCE, threshold=0.75)
        self.assertEqual(report["m4_gezeigte_personen"], 25)
        self.assertTrue(any(w.startswith("M4:") for w in report["warnungen"]))

    def test_scores_near_threshold_warn(self):
        report = mr.summarize([_list(1, 1, [1, 2, 3], score=0.76)], [], [], NOW, SINCE, threshold=0.75)
        self.assertEqual(report["werte_knapp_ueber_schwelle"], 3)
        self.assertTrue(any("knapp über der Schwelle" in w for w in report["warnungen"]))

    def test_overdue_review_requests_and_injections_warn(self):
        reviews = [{"id": 1, "created_at": NOW - timedelta(days=31), "status": "open"},
                   {"id": 2, "created_at": NOW - timedelta(days=2), "status": "open"},
                   {"id": 3, "created_at": NOW - timedelta(days=40), "status": "done"}]
        decisions = [{"function": "injection_suspected", "actor_role": "user", "actor_customer_id": None,
                      "job_id": None, "resume_id": 5, "results": [{"kind": "resume", "patterns": ["score"]}]}]
        report = mr.summarize(decisions, [], reviews, NOW, SINCE)
        self.assertEqual(report["pruefantraege_offen"], 2)
        self.assertEqual(report["pruefantraege_neu"], 1)
        self.assertEqual(report["pruefantraege_ueberfaellig"], [1])
        self.assertEqual(report["injection_verdacht"], 1)
        self.assertEqual(len(report["warnungen"]), 2)

    def test_review_outcomes_counted_and_system_error_warns(self):
        reviews = [{"id": 1, "created_at": NOW - timedelta(days=5), "status": "done",
                    "handled_at": NOW - timedelta(days=1), "outcome": "confirmed"},
                   {"id": 2, "created_at": NOW - timedelta(days=5), "status": "done",
                    "handled_at": NOW - timedelta(days=1), "outcome": "system_error"},
                   {"id": 3, "created_at": NOW - timedelta(days=90), "status": "done",
                    "handled_at": NOW - timedelta(days=60), "outcome": "system_error"},  # vor dem Zeitraum
                   {"id": 4, "created_at": NOW - timedelta(days=5), "status": "done",
                    "handled_at": NOW - timedelta(days=2), "outcome": None}]            # vor Einführung des Felds
        report = mr.summarize([], [], reviews, NOW, SINCE)
        self.assertEqual(report["pruefantraege_ergebnisse"], {"confirmed": 1, "ohne": 1, "system_error": 1})
        self.assertEqual(report["pruefantraege_fehler_im_system"], [2])
        self.assertEqual(len(report["warnungen"]), 1)
        self.assertIn("Fehler im System", report["warnungen"][0])

    def test_paused_matching_is_reported(self):
        with mock.patch.dict(os.environ, {"MATCHING_PAUSED": "1"}):
            report = mr.summarize([], [], [], NOW, SINCE)
        self.assertTrue(report["matching_angehalten"])
        self.assertTrue(report["warnungen"])


if __name__ == "__main__":
    unittest.main()
