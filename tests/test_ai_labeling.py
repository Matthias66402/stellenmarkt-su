"""Tests für Phase 2, Schritt 1 (KI-Kennzeichnung, Art. 50 KI-Verordnung):
PDF-Metadaten bei KI-Dokumenten und das Feld ai_generated an allen Stellen,
an denen die KI Stellenanzeigen, Lebensläufe oder Anschreiben erzeugt.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import io
import os
import unittest
from unittest import mock

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")

from flask import Flask  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from services import joboffer_service, pdf_service, resume_service, resume_tailoring_service  # noqa: E402


def _metadata(pdf_bytes):
    return dict(PdfReader(io.BytesIO(pdf_bytes)).metadata or {})


def _ai_response(content):
    message = mock.Mock(content=content)
    return mock.Mock(choices=[mock.Mock(message=message)], usage=None)


class PdfMetadataTest(unittest.TestCase):
    def test_ai_pdf_is_marked(self):
        meta = _metadata(pdf_service.html_to_pdf_bytes("<p>Text</p>", ai_generated=True))
        self.assertIn("KI-generiert", meta.get("/Keywords", ""))
        self.assertIn("Art. 50", meta.get("/Subject", ""))
        self.assertIn("KI-generiert", meta.get("/Creator", ""))

    def test_other_pdf_is_not_marked(self):
        meta = _metadata(pdf_service.html_to_pdf_bytes("<p>Text</p>"))
        self.assertNotIn("/Keywords", meta)
        self.assertNotIn("/Subject", meta)


class GenerationSitesTest(unittest.TestCase):
    """Jede Erzeugung speichert ai_generated=True und markiert das PDF."""

    def setUp(self):
        self.app = Flask(__name__)
        self.app.add_url_rule("/tools/resume/<filename>", "view_resume", lambda filename: "")
        self.app.add_url_rule("/tools/joboffer/<filename>", "view_joboffer", lambda filename: "")
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        self.client = mock.Mock()

    def test_generated_joboffer(self):
        self.client.chat.completions.create.return_value = _ai_response(
            '{"position": "Koch (m/w/d)", "zip": "26121", "city": "Oldenburg", "content": "<p>Text</p>"}')
        with mock.patch.object(joboffer_service, "write_html_as_pdf") as write_pdf, \
                mock.patch.object(joboffer_service, "profile_and_embed", return_value={}), \
                mock.patch.object(joboffer_service.db, "create_job") as create_job, \
                mock.patch.object(joboffer_service.db, "get_customer", return_value=None, create=True):
            joboffer_service.generate_joboffer(self.client, "gpt-test", None, "Koch in Oldenburg")
        self.assertTrue(write_pdf.call_args.kwargs.get("ai_generated"))
        self.assertTrue(create_job.call_args.kwargs.get("ai_generated"))

    def test_generated_resume(self):
        self.client.chat.completions.create.return_value = _ai_response("<h1>Lebenslauf</h1>")
        with mock.patch.object(resume_service, "write_html_as_pdf") as write_pdf, \
                mock.patch.object(resume_service, "profile_and_embed", return_value={}), \
                mock.patch.object(resume_service.db, "get_user", return_value={"id": 3, "first_name": "Test", "last_name": "Person", "city": None}), \
                mock.patch.object(resume_service.db, "create_resume", return_value=1) as create_resume:
            resume_service.generate_resume_document(self.client, "gpt-test", 3, "Bäcker")
        self.assertTrue(write_pdf.call_args.kwargs.get("ai_generated"))
        self.assertTrue(create_resume.call_args.kwargs.get("ai_generated"))

    def test_tailored_resume(self):
        with mock.patch.object(resume_tailoring_service, "write_html_as_pdf") as write_pdf, \
                mock.patch.object(resume_tailoring_service, "profile_and_embed", return_value={}), \
                mock.patch.object(resume_tailoring_service.db, "create_resume", return_value=1) as create_resume:
            resume_tailoring_service.save_tailored_resume(self.client, 3, 7, "<p>Lebenslauf</p>")
        self.assertTrue(write_pdf.call_args.kwargs.get("ai_generated"))
        self.assertTrue(create_resume.call_args.kwargs.get("ai_generated"))
        self.assertEqual(create_resume.call_args.kwargs.get("target_job_id"), 7)


if __name__ == "__main__":
    unittest.main()
