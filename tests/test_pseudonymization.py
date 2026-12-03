"""Tests der Pseudonymisierung vor KI-Aufrufen (Phase 1, Schritt 4):
Pseudonymizer in services/pii_masking.py und seine Verwendung beim
Matching-Profil, Zuschneiden, Anschreiben und Lebenslauf-Erzeugen. Ohne DB
und ohne Modell - ein falscher KI-Client hält alle Prompts fest.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import os
import types
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

import services.cover_letter_service as cover_letter  # noqa: E402
import services.match_profile_service as match_profile  # noqa: E402
import services.pii_masking as pii  # noqa: E402
import services.resume_service as resume_service  # noqa: E402
import services.resume_tailoring_service as tailoring  # noqa: E402
from services.pii_masking import Pseudonymizer  # noqa: E402

USER = {"id": 7, "first_name": "Claudia", "last_name": "Krullmann", "zip": "26122", "city": "Oldenburg"}
RESUME_TEXT = (
    "<h1>CLAUDIA KRULLMANN</h1><p>Musterweg 12, 26122 Oldenburg<br>Tel.: 0441 1234567 | "
    "claudia.k@example.de<br>Geburtsdatum: 01.02.1985</p>"
    "<h2>Berufserfahrung</h2><p>2015 - 2020 Bilanzbuchhalterin bei der Nordbank AG, Oldenburg. "
    "Jahresabschlüsse nach HGB, DATEV.</p><p>Wohnort: 26122 Oldenburg</p>"
    "<p>IBAN DE89 3704 0044 0532 0130 00</p><p>Claudia Krullmann</p>"
)
# Was nie an die KI gehen darf.
PERSONAL = ["Claudia", "CLAUDIA", "Krullmann", "KRULLMANN", "Musterweg 12", "0441 1234567",
            "claudia.k@example.de", "01.02.1985", "26122 Oldenburg", "DE89 3704"]
RESUME = {"id": 1, "user_id": 7, "content": RESUME_TEXT, "embedding": None}
JOB = {"id": 3, "position": "Bilanzbuchhalterin (m/w/d)", "customer_name": "Umweltbundesamt",
       "content": "<p>Wir suchen Unterstützung im Rechnungswesen. Ansprechpartnerin: Frau Lange.</p>"}


class FakeClient:
    """Hält alle Nachrichten fest und antwortet der Reihe nach mit answers."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.messages = []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.messages.extend(m["content"] for m in kwargs["messages"])
        message = types.SimpleNamespace(content=self.answers.pop(0))
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)], usage=None)

    def assert_no_personal_data(self, test):
        for text in self.messages:
            for value in PERSONAL:
                test.assertNotIn(value, text)


class PseudonymizerTest(unittest.TestCase):
    def test_roundtrip_and_tokens(self):
        p = Pseudonymizer(USER)
        masked = p.pseudonymize(RESUME_TEXT)
        for value in PERSONAL:
            self.assertNotIn(value, masked)
        self.assertEqual(p.restore(masked), RESUME_TEXT)
        # Fachliches bleibt lesbar.
        for kept in ("Bilanzbuchhalterin", "Nordbank AG, Oldenburg", "2015 - 2020", "HGB", "DATEV"):
            self.assertIn(kept, masked)

    def test_email_is_one_token_not_name_plus_rest(self):
        p = Pseudonymizer(USER)
        self.assertEqual(p.pseudonymize("Mail: claudia.k@example.de"), "Mail: [E-MAIL_1]")

    def test_email_split_by_pdf_extraction(self):
        # Beobachtet in einem hochgeladenen PDF-Lebenslauf.
        p = Pseudonymizer()
        self.assertEqual(p.pseudonymize("Kontakt\nmax@mailbox\n.org\nBerlin"), "Kontakt\n[E-MAIL_1]\nBerlin")
        self.assertEqual(p.pseudonymize("max@mail.example.de."), "[E-MAIL_2].")

    def test_same_value_same_token_across_texts(self):
        p = Pseudonymizer(USER)
        first = p.pseudonymize("Claudia Krullmann")
        self.assertEqual(p.pseudonymize("Gruß, Claudia Krullmann"), f"Gruß, {first}")

    def test_restore_tolerates_spaces(self):
        p = Pseudonymizer(USER)
        token = p.pseudonymize("Claudia Krullmann")
        self.assertEqual(p.restore(f"<p>[ {token[1:-1]} ]</p>"), "<p>Claudia Krullmann</p>")

    def test_invented_placeholders_removed_with_empty_lines(self):
        # Live beobachtet: Lebenslauf ohne E-Mail/Telefon, das Anschreiben
        # enthielt trotzdem [E-MAIL_1] und [TEL_1] im Absender.
        p = Pseudonymizer(USER)
        p.pseudonymize("Claudia Krullmann, 26122 Oldenburg")
        cases = {
            "<p>[NAME_1]<br>[WOHNORT_1]<br>[E-MAIL_1]<br>[TEL_1]</p>": "<p>Claudia Krullmann<br>26122 Oldenburg</p>",
            "<p>[NAME_1] | [E-MAIL_1] | [WOHNORT_1]</p>": "<p>Claudia Krullmann | 26122 Oldenburg</p>",
            "<p>[TEL_1]</p><p>Text, 1, 2</p>": "<p>Text, 1, 2</p>",
        }
        for answer, expected in cases.items():
            with self.subTest(answer=answer):
                self.assertEqual(p.restore(answer), expected)

    def test_without_person_only_regex(self):
        p = Pseudonymizer()
        self.assertEqual(p.pseudonymize("Claudia, 0441 1234567"), "Claudia, [TELEFON_1]")

    def test_placeholder_for_known_value(self):
        p = Pseudonymizer(USER)
        token = p.placeholder("NAME", "Claudia Krullmann")
        self.assertEqual(p.pseudonymize("Claudia Krullmann"), token)
        self.assertEqual(p.restore(f"<h1>{token}</h1>"), "<h1>Claudia Krullmann</h1>")


class MatchProfileTest(unittest.TestCase):
    def setUp(self):
        saved = (pii._names_re, pii._names_loaded_at)
        pii._names_re = pii._build_names_re([("Claudia", "Krullmann")])
        pii._names_loaded_at = float("inf")
        self.addCleanup(lambda: setattr(pii, "_names_re", saved[0]) or setattr(pii, "_names_loaded_at", saved[1]))

    def test_resume_text_masked_before_profile(self):
        client = FakeClient("Rolle: Bilanzbuchhalterin")
        with mock.patch.object(match_profile, "embed_text", return_value=[0.1]):
            fields = match_profile.profile_and_embed(client, "resume", RESUME_TEXT)
        self.assertEqual(fields["match_profile"], "Rolle: Bilanzbuchhalterin")
        for value in ("Claudia", "Krullmann", "Musterweg 12", "0441 1234567", "claudia.k@example.de",
                      "01.02.1985", "DE89 3704"):
            self.assertNotIn(value, client.messages[1])
        self.assertIn("Bilanzbuchhalterin", client.messages[1])

    def test_job_text_unchanged(self):
        client = FakeClient("Rolle: Buchhaltung")
        with mock.patch.object(match_profile, "embed_text", return_value=[0.1]):
            match_profile.profile_and_embed(client, "job", "Kontakt: lange@example.de")
        # unverändert, nur als Datenblock abgegrenzt (services/injection_guard.py)
        self.assertEqual(client.messages[1], '<dokument typ="job">\nKontakt: lange@example.de\n</dokument>')


class CoverLetterTest(unittest.TestCase):
    def test_prompt_pseudonymized_letter_restored(self):
        answer = ("<p>[NAME_1]<br>[ADRESSE_1]<br>[E-MAIL_1]</p><p><strong>Bewerbung</strong></p>"
                  "<p>Sehr geehrte Frau Lange, ...</p><p>Mit freundlichen Grüßen</p><p>[NAME_1]</p>")
        client = FakeClient(answer)
        customer = {"street": "Wörlitzer Platz", "street_number": "1", "zip": "06844", "city": "Dessau"}
        with mock.patch.object(cover_letter.db, "get_user", return_value=USER):
            letter = cover_letter.draft_cover_letter(client, "gpt-test", RESUME, JOB, customer)
        client.assert_no_personal_data(self)
        self.assertIn("[NAME_", client.messages[1])
        self.assertIn("Platzhalter", client.messages[0])
        self.assertIn("CLAUDIA KRULLMANN", letter)  # erste Schreibweise im Lebenslauf
        self.assertIn("Musterweg 12, 26122 Oldenburg", letter)
        self.assertIn("claudia.k@example.de", letter)
        self.assertNotIn("[", letter)


class TailoringTest(unittest.TestCase):
    def test_both_calls_pseudonymized_draft_restored(self):
        draft = "<h1>[NAME_1]</h1><p>[TELEFON_1]</p><p>Bilanzbuchhalterin</p>"
        check = '{"unsupported": ["[NAME_1] nennt HGB"]}'
        client = FakeClient(draft, check)
        with mock.patch.object(tailoring.db, "get_user", return_value=USER), \
                mock.patch.object(tailoring.db, "job_similarity", return_value=0.7), \
                mock.patch.object(tailoring, "profile_and_embed", return_value={"embedding": [0.1]}) as profile:
            result = tailoring.draft_tailored_resume(client, "gpt-test", RESUME, JOB)
        client.assert_no_personal_data(self)
        self.assertEqual(result["draft_html"], "<h1>CLAUDIA KRULLMANN</h1><p>0441 1234567</p><p>Bilanzbuchhalterin</p>")
        self.assertEqual(result["unsupported"], ["CLAUDIA KRULLMANN nennt HGB"])
        # Das Profil des Entwurfs maskiert selbst (profile_and_embed, siehe oben).
        profile.assert_called_once()


class GenerateResumeTest(unittest.TestCase):
    def test_name_and_place_as_placeholders(self):
        client = FakeClient("<h1>[NAME_1]</h1><p>[WOHNORT_1]</p><p>Buchhalterin</p>")
        with mock.patch.object(resume_service.db, "get_user", return_value=USER), \
                mock.patch.object(resume_service.db, "create_resume", return_value=11) as create, \
                mock.patch.object(resume_service, "write_html_as_pdf"), \
                mock.patch.object(resume_service, "url_for", return_value="/tools/resume/x.pdf"), \
                mock.patch.object(resume_service, "profile_and_embed", return_value={}), \
                mock.patch.object(resume_service.os, "makedirs"):
            resume_id = resume_service.generate_resume_document(
                client, "gpt-test", 7, "Buchhalterin aus 26122 Oldenburg, Spitzname Claudia")
        self.assertEqual(resume_id, 11)
        client.assert_no_personal_data(self)
        self.assertEqual(create.call_args.args[0],
                         "<h1>Claudia Krullmann</h1><p>26122 Oldenburg</p><p>Buchhalterin</p>")


if __name__ == "__main__":
    unittest.main()
