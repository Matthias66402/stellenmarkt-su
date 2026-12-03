import json
import os
from datetime import datetime

from flask import url_for

import db
from embeddings import strip_html_to_text
from services.ai_usage import log_token_usage
from services.injection_guard import DATA_RULE, strip_remote_content, wrap_document
from services.match_profile_service import profile_and_embed
from services.pii_masking import PLACEHOLDER_RULE, Pseudonymizer
from services.pdf_service import write_html_as_pdf
from services.resume_service import RESUME_DIR
from services.text_utils import DOCUMENT_HTML_RULE, clean_ai_response, compact_whitespace
from services.tracing import score_trace, traced, update_observation

_TAILOR_SYSTEM_PROMPT = (
    "Du passt einen bestehenden Lebenslauf an ein konkretes Stellenangebot an, damit die "
    "Eignung für genau diese Stelle besser sichtbar wird. Dabei gilt streng: Du darfst "
    "NICHTS erfinden. Verwende ausschließlich Fakten, die im Original-Lebenslauf stehen.\n"
    "Erlaubt: umformulieren, umsortieren, für die Stelle relevante Erfahrungen und "
    "Kenntnisse hervorheben und ausführlicher darstellen, weniger relevante kürzen oder "
    "weglassen, ein kurzes Profil oben aus den vorhandenen Angaben formulieren, Begriffe "
    "aus dem Stellenangebot verwenden - aber nur dort, wo das Original dieselbe Tätigkeit "
    "oder Kenntnis tatsächlich belegt.\n"
    "Verboten: neue Kenntnisse, Tools, Tätigkeiten, Arbeitgeber, Stationen, Abschlüsse, "
    "Zertifikate, Sprachen, Zahlen, Zeiträume oder Erfolge hinzufügen; Niveaus oder "
    "Dauer übertreiben; Anforderungen der Stelle ergänzen, die im Original fehlen.\n"
    "Name, Kontaktdaten, Zeiträume und Arbeitgeber unverändert übernehmen. Schreibe in "
    "der Sprache des Original-Lebenslaufs.\n"
    f"{PLACEHOLDER_RULE}\n"
    f"Antworte ausschließlich mit dem fertigen Lebenslauf ({DOCUMENT_HTML_RULE}), "
    "ohne zusätzliche Erklärungen.\n"
    f"{DATA_RULE}"
)

_CHECK_SYSTEM_PROMPT = (
    "Du prüfst, ob ein überarbeiteter Lebenslauf Angaben enthält, die im Original-"
    "Lebenslauf nicht belegt sind (neue Kenntnisse, Tätigkeiten, Stationen, Abschlüsse, "
    "Zahlen, Zeiträume, übertriebene Niveaus). Umformulierungen, Kürzungen und "
    "Umsortierungen sind erlaubt und keine Abweichung. Antworte ausschließlich mit JSON "
    'der Form {"unsupported": ["<kurze Beschreibung der unbelegten Angabe>", ...]} - '
    "eine leere Liste, wenn alles belegt ist. Schreibe in der Sprache des Lebenslaufs. "
    "Platzhalter in eckigen Klammern wie [NAME_1] stehen für persönliche Angaben und sind "
    "keine Abweichung. "
    f"{DATA_RULE}"
)


def _job_text(job):
    return f"Position: {job['position']}\n\n{strip_html_to_text(job['content'])}"


@traced("check-unsupported-claims", as_type="evaluator")
def _check_unsupported_claims(openai_client, model, original, draft_html, logger=None):
    """Zweiter KI-Aufruf: listet Aussagen des Entwurfs ohne Beleg im Original.
    Liefert bei unlesbarer Antwort eine Liste mit einem Hinweis statt eines
    Fehlers, damit die Vorschau trotzdem erscheint."""
    # Die vollständigen Texte stehen in der Generation darunter.
    update_observation(input={"original_chars": len(original), "draft_chars": len(draft_html)})
    response = openai_client.chat.completions.create(
        model=model,
        name="resume_tailor_check",  # Name der Generation in Langfuse
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _CHECK_SYSTEM_PROMPT},
            {"role": "user", "content": (
                f"ORIGINAL-LEBENSLAUF:\n{wrap_document(original, 'lebenslauf')}\n\n"
                f"ÜBERARBEITETER LEBENSLAUF:\n"
                f"{wrap_document(compact_whitespace(strip_html_to_text(draft_html)), 'entwurf')}"
            )},
        ],
    )
    log_token_usage("resume_tailor_check", model, response)
    try:
        unsupported = json.loads(clean_ai_response(response.choices[0].message.content)).get("unsupported", [])
        unsupported = [str(item) for item in unsupported if str(item).strip()]
    except (ValueError, AttributeError) as e:
        if logger:
            logger.warning("Prüfschritt beim Zuschneiden nicht auswertbar: %s", e)
        update_observation(level="WARNING", status_message=f"Prüfschritt nicht auswertbar: {e}")
        return ["Die automatische Prüfung konnte nicht ausgewertet werden - bitte den Entwurf selbst gegenlesen."]
    update_observation(output=unsupported)
    # Als Score am Trace: in Langfuse lässt sich so filtern/auswerten, wie oft
    # das Zuschneiden unbelegte Angaben erfindet (0 = alles belegt).
    score_trace("unsupported_claims", len(unsupported), data_type="NUMERIC",
                comment="; ".join(unsupported)[:500] or None)
    return unsupported


@traced("tailor-resume-preview", as_type="chain", feature="resume")
def draft_tailored_resume(openai_client, model, resume, job, logger=None):
    """Erzeugt einen auf job zugeschnittenen Entwurf von resume, ohne ihn zu
    speichern: HTML-Entwurf, Liste unbelegter Angaben (Prüfschritt) sowie die
    Ähnlichkeit zur Stelle vor und nach dem Zuschneiden. Lässt
    GroqAPIStatusError/OpenAIAPIStatusError zum Aufrufer durch."""
    update_observation(input={"resume_id": resume["id"], "job_id": job["id"], "job_position": job["position"]})
    # Die KI sieht statt Name, Anschrift, E-Mail usw. nur Platzhalter; der
    # Entwurf bekommt danach die echten Werte zurück (services/pii_masking.py).
    pseudonymizer = Pseudonymizer(db.get_user(resume["user_id"]))
    original = pseudonymizer.pseudonymize(compact_whitespace(resume["content"]))
    response = openai_client.chat.completions.create(
        model=model,
        name="resume_tailor",  # Name der Generation in Langfuse
        messages=[
            {"role": "system", "content": _TAILOR_SYSTEM_PROMPT},
            {"role": "user", "content": (f"STELLENANGEBOT:\n{wrap_document(_job_text(job), 'stellenangebot')}\n\n"
                                         f"ORIGINAL-LEBENSLAUF:\n{wrap_document(original, 'lebenslauf')}")},
        ],
    )
    log_token_usage("resume_tailor", model, response)
    # ohne Bilder/eingebettete Inhalte: kein Datenabfluss über URLs (injection_guard)
    draft_pseudonymized = strip_remote_content(clean_ai_response(response.choices[0].message.content))

    unsupported = _check_unsupported_claims(openai_client, model, original, draft_pseudonymized, logger)
    draft_html = pseudonymizer.restore(draft_pseudonymized)
    unsupported = [pseudonymizer.restore(item) for item in unsupported]
    # Wie beim Speichern über das Matching-Profil, damit similarity_after mit
    # den gespeicherten Embeddings vergleichbar ist.
    draft_embedding = profile_and_embed(openai_client, "resume", strip_html_to_text(draft_html), logger)["embedding"]
    result = {
        "draft_html": draft_html,
        "unsupported": unsupported,
        "similarity_before": db.job_similarity(job["id"], resume.get("embedding")),
        "similarity_after": db.job_similarity(job["id"], draft_embedding),
    }
    update_observation(output={key: result[key] for key in ("unsupported", "similarity_before", "similarity_after")})
    return result


@traced("save-tailored-resume", feature="resume")
def save_tailored_resume(openai_client, user_id, job_id, html, logger=None):
    """Speichert einen (in der Vorschau bestätigten) zugeschnittenen Lebenslauf
    als neue Version mit target_job_id = job_id: PDF + Embedding, wie bei
    generate_resume_document. Gibt die id des neuen Eintrags zurück."""
    os.makedirs(RESUME_DIR, exist_ok=True)
    filename = f"lebenslauf_{datetime.now():%Y%m%d_%H%M%S}.pdf"
    write_html_as_pdf(html, os.path.join(RESUME_DIR, filename), ai_generated=True)
    file_url = url_for('view_resume', filename=filename)
    update_observation(input={"job_id": job_id})
    match_fields = profile_and_embed(openai_client, "resume", strip_html_to_text(html), logger)
    resume_id = db.create_resume(html, file_url, user_id, target_job_id=job_id, ai_generated=True, **match_fields)
    update_observation(output={"resume_id": resume_id, "document_link": file_url})
    return resume_id
