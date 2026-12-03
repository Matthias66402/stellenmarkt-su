import os
from datetime import datetime

from flask import url_for

import db
from document_extraction import extract_document_text
from embeddings import strip_html_to_text
from services.ai_usage import log_token_usage
from services import injection_guard
from services.match_profile_service import profile_and_embed
from services.pdf_service import write_html_as_pdf
from services.pii_masking import PLACEHOLDER_RULE, Pseudonymizer
from services.text_utils import DOCUMENT_HTML_RULE, clean_ai_response
from services.tracing import traced, update_observation

RESUME_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "resumes")


@traced("generate-resume", as_type="chain", feature="resume")
def generate_resume_document(openai_client, model, user_id, spec, logger=None):
    """Erzeugt per LLM einen Lebenslauf-PDF für user_id auf Basis von spec, speichert
    ihn (inkl. Embedding) als neuen Eintrag in resumes und gibt dessen id zurück.
    Lässt GroqAPIStatusError/OpenAIAPIStatusError zum Aufrufer durch."""
    update_observation(input={"for_user_id": user_id, "spec": spec})
    selected_user = db.get_user(user_id)
    # Name und Wohnort des Nutzers gehen nur als Platzhalter an die KI (auch in
    # spec), der fertige Lebenslauf bekommt die echten Werte (services/pii_masking.py).
    pseudonymizer = Pseudonymizer(selected_user)
    if selected_user:
        name = pseudonymizer.placeholder("NAME", f"{selected_user['first_name']} {selected_user['last_name']}")
        spec = pseudonymizer.pseudonymize(spec)
    if selected_user and selected_user.get("zip") and selected_user.get("city"):
        place = pseudonymizer.placeholder("WOHNORT", f"{selected_user['zip']} {selected_user['city']}")
        system_content = (
            "Du erstellst einen Lebenslauf auf Basis der Vorgaben des Nutzers. "
            "Name und Wohnort sind vorgegeben und müssen unverändert übernommen werden, "
            "alle weiteren Angaben (Ausbildung, Erfahrung, Qualifikationen) darfst du frei "
            "und kreativ erfinden. "
            f"{PLACEHOLDER_RULE} "
            f"Antworte ausschließlich mit dem fertigen Lebenslauf ({DOCUMENT_HTML_RULE}), "
            "ohne zusätzliche Erklärungen."
        )
        user_content = f"Name: {name}\nWohnort: {place}\n\n{spec}"
    elif selected_user:
        system_content = (
            "Du erstellst einen Lebenslauf auf Basis der Vorgaben des Nutzers. "
            "Der Name ist vorgegeben und muss unverändert übernommen werden. Einen Wohnort hat "
            "der Nutzer nicht hinterlegt - den darfst du ebenso wie alle weiteren Angaben "
            "(Ausbildung, Erfahrung, Qualifikationen) frei und kreativ erfinden. "
            f"{PLACEHOLDER_RULE} "
            f"Antworte ausschließlich mit dem fertigen Lebenslauf ({DOCUMENT_HTML_RULE}), "
            "ohne zusätzliche Erklärungen."
        )
        user_content = f"Name: {name}\n\n{spec}"
    else:
        system_content = (
            "Du erstellst einen Dummy-Lebenslauf mit frei erfundenen, kreativen Personendaten  "
            "(keine echten Personen) auf Basis der Vorgaben des Nutzers. "
            f"Antworte ausschließlich mit dem fertigen Lebenslauf ({DOCUMENT_HTML_RULE}), "
            "ohne zusätzliche Erklärungen."
        )
        user_content = spec

    response = openai_client.chat.completions.create(
        model=model,
        name="resume_generate",  # Name der Generation in Langfuse
        messages=[
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
    )
    log_token_usage("resume_generate", model, response)
    resume_text = pseudonymizer.restore(clean_ai_response(response.choices[0].message.content))

    os.makedirs(RESUME_DIR, exist_ok=True)
    filename = f"lebenslauf_{datetime.now():%Y%m%d_%H%M%S}.pdf"
    write_html_as_pdf(resume_text, os.path.join(RESUME_DIR, filename), ai_generated=True)
    file_url = url_for('view_resume', filename=filename)
    match_fields = profile_and_embed(openai_client, "resume", strip_html_to_text(resume_text), logger)
    resume_id = db.create_resume(resume_text, file_url, user_id, ai_generated=True, **match_fields)
    update_observation(output={"resume_id": resume_id, "document_link": file_url})
    return resume_id


@traced("upload-resume", feature="resume")
def create_resume_from_upload(openai_client, user_id, uploaded_file, logger=None):
    """Liest eine hochgeladene Lebenslauf-Datei (PDF/.docx/.odt) aus, speichert sie
    unverändert samt Embedding auf Basis des ausgelesenen Texts als neuen Eintrag in
    resumes und gibt dessen id zurück. Gibt None zurück, wenn sich kein Text
    extrahieren ließ (z.B. gescanntes PDF ohne Textebene)."""
    resume_text = extract_document_text(uploaded_file.filename, uploaded_file.stream).strip()
    update_observation(input={"filename": uploaded_file.filename, "extracted_chars": len(resume_text)})
    if not resume_text:
        update_observation(level="WARNING", status_message="Kein Text extrahierbar")
        return None

    ext = os.path.splitext(uploaded_file.filename)[1].lower()
    os.makedirs(RESUME_DIR, exist_ok=True)
    filename = f"lebenslauf_{datetime.now():%Y%m%d_%H%M%S}{ext}"
    uploaded_file.stream.seek(0)
    uploaded_file.save(os.path.join(RESUME_DIR, filename))
    file_url = url_for('view_resume', filename=filename)
    match_fields = profile_and_embed(openai_client, "resume", strip_html_to_text(resume_text), logger)
    resume_id = db.create_resume(resume_text, file_url, user_id, **match_fields)
    # Prompt-Injection-Verdacht vermerken (services/injection_guard.py), nicht blockieren.
    injection_guard.flag_document("resume_upload", resume_text, resume_id=resume_id)
    update_observation(output={"resume_id": resume_id, "document_link": file_url})
    return resume_id
