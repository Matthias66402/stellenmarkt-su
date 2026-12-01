import os

from groq import APIStatusError as GroqAPIStatusError
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, trim_messages
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langgraph.prebuilt import create_react_agent
from openai import APIStatusError as OpenAIAPIStatusError

import db
from embeddings import embed_text, strip_html_to_text
from services import assistant_memory
from services.ai_clients import GROQ_API_KEY, openai_client, groq_client
from services.ai_usage import log_message_usage
from services.permissions import user_read_permission
from services.text_utils import compact_whitespace, strip_think_block
from services.tracing import traced, update_observation

_GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Verfügbare Zauberer (KI-Modelle). Key = Modell-ID, Value = Anzeigename.
# Weitere Modelle können hier einfach ergänzt werden.
AVAILABLE_MODELS = {
    "openai/gpt-oss-20b": "Groq - gpt-oss-20b (Standard, schnell)",
    "openai/gpt-oss-120b": "Groq - gpt-oss-120b (groß & mächtig)",
    "qwen/qwen3.8-27b": "Qwen - qwen3.8-27b (kompakt & clever)",
    "gpt-5-mini": "OpenAI - gpt-5-mini",
    "gpt-4o-mini": "OpenAI - gpt-4o-mini",
    "gpt-4.1-mini": "OpenAI - gpt-4.1-mini",
}
DEFAULT_MODEL = "gpt-4.1-mini"

AVAILABE_MODEL_NAMES = {
    "openai/gpt-oss-20b": "Groq - Standard",
    "openai/gpt-oss-120b": "Groq - Mächtig",
    "qwen/qwen3.8-27b": "Qwen - Kompakt",
    "gpt-5-mini": "OpenAI - gpt-5-mini",
    "gpt-4o-mini": "OpenAI - gpt-4o-mini",
    "gpt-4.1-mini": "OpenAI - gpt-4.1-mini",
}

# Groq ist optional: ohne (nicht-leeren) GROQ_API_KEY ist groq_client None
# (services/ai_clients.py) und darüber erreichbare Modelle werden weiter unten
# aus allen drei Dicts herausgefiltert.

# Welcher Client (Groq oder OpenAI) für welches Modell zuständig ist.
MODEL_CLIENTS = {
    "openai/gpt-oss-20b": groq_client,
    "openai/gpt-oss-120b": groq_client,
    "qwen/qwen3.8-27b": groq_client,
    "gpt-5-mini": openai_client,
    "gpt-4o-mini": openai_client,
    "gpt-4.1-mini": openai_client,
}

# Modelle, die reasoning_effort unterstützen (siehe ask_assistant).
REASONING_MODELS = {"openai/gpt-oss-20b", "openai/gpt-oss-120b", "gpt-5-mini"}

if groq_client is None:
    _unavailable_models = {model_id for model_id, model_client in MODEL_CLIENTS.items() if model_client is None}
    AVAILABLE_MODELS = {k: v for k, v in AVAILABLE_MODELS.items() if k not in _unavailable_models}
    AVAILABE_MODEL_NAMES = {k: v for k, v in AVAILABE_MODEL_NAMES.items() if k not in _unavailable_models}
    MODEL_CLIENTS = {k: v for k, v in MODEL_CLIENTS.items() if k not in _unavailable_models}


# Niedrigerer Schwellwert als MIN_MATCH_SIMILARITY (0.73, fürs Resume<->Job-
# Matching zwischen zwei Matching-Profilen gleichen Formats): hier steht eine
# kurze Frage gegen ein ganzes Profil, das liefert naturgemäß
# niedrigere Kosinus-Ähnlichkeiten, obwohl der Treffer inhaltlich passt. Das
# Modell entscheidet über den Prompt selbst, ob ein Treffer aus der Liste
# tatsächlich zur Frage passt.
_QUESTION_MATCH_MIN_SIMILARITY = 0.3


@traced("retrieve-jobs", as_type="retriever")
def _relevant_jobs_context(embedding, query=None, logger=None):
    """Sucht per Embedding-Ähnlichkeit (dieselbe pgvector-Suche wie beim
    Resume<->Job-Matching) die zur Frage passendsten, aktuell veröffentlichten
    Stellenangebote und formatiert sie als kurzen Kontext-Block für den
    Assistenten. Gibt None zurück, wenn kein Embedding vorliegt oder keine
    ausreichend ähnlichen Jobs existieren - der Assistent fällt dann auf sein
    Wissen über die Seitenstruktur zurück, statt Details zu erfinden."""
    update_observation(input={"query": query, "top_k": 5, "min_similarity": _QUESTION_MATCH_MIN_SIMILARITY})
    if not embedding:
        update_observation(output=[], level="WARNING", status_message="Kein Embedding der Frage")
        return None
    jobs = db.find_matching_jobs(embedding, top_k=5, min_similarity=_QUESTION_MATCH_MIN_SIMILARITY)
    update_observation(output=[
        {"job_id": job["id"], "position": job["position"], "customer": job["customer_name"],
         "similarity": round(float(job["similarity"]), 3) if job.get("similarity") is not None else None}
        for job in jobs
    ])
    if not jobs:
        return None
    lines = []
    for job in jobs:
        city = job.get("city") or "Ort nicht angegeben"
        if job.get("valid_from") or job.get("valid_until"):
            valid = f"gültig {job.get('valid_from') or '?'} bis {job.get('valid_until') or '?'}"
        else:
            valid = "kein Gültigkeitszeitraum hinterlegt"
        lines.append(f"- {job['position']} bei {job['customer_name']} ({city}), {valid} [ID {job['id']}]")
    return "\n".join(lines)


@traced("retrieve-resumes", as_type="retriever")
def _relevant_resumes_context(embedding, query=None, logger=None):
    """Analog zu _relevant_jobs_context, aber für Lebensläufe (find_matching_resumes):
    sucht die zur Frage passendsten Lebensläufe samt zugehöriger Nutzer. Gibt
    None zurück, wenn kein Embedding vorliegt oder nichts ausreichend ähnlich ist."""
    update_observation(input={"query": query, "top_k": 5, "min_similarity": _QUESTION_MATCH_MIN_SIMILARITY})
    if not embedding:
        update_observation(output=[], level="WARNING", status_message="Kein Embedding der Frage")
        return None
    resumes = db.find_matching_resumes(embedding, top_k=5, min_similarity=_QUESTION_MATCH_MIN_SIMILARITY)
    update_observation(output=[
        {"resume_id": resume["id"], "short_name": resume["short_name"],
         "similarity": round(float(resume["similarity"]), 3) if resume.get("similarity") is not None else None}
        for resume in resumes
    ])
    if not resumes:
        return None
    lines = []
    for resume in resumes:
        name = f"{resume['first_name']} {resume['last_name']}".strip() or resume["short_name"]
        created = resume["created_at"].date().isoformat() if resume.get("created_at") else "?"
        lines.append(f"- {name} (Kurzname: {resume['short_name']}), Lebenslauf vom {created}")
    return "\n".join(lines)


# --- Werkzeuge -------------------------------------------------------------
# Das Modell entscheidet selbst, ob und womit es sucht (LangGraph-ReAct-Agent,
# siehe ask_assistant). Docstring = Beschreibung fürs Modell, Typen = Schema.
# Tracing ohne LangChain-Callback: Der Langfuse-OpenAI-Wrapper (services/
# ai_clients.py) patcht das OpenAI-SDK global und erfasst damit auch die Aufrufe
# von ChatOpenAI als Generation "assistant" - ein zusätzlicher Callback würde
# jede Generation (und ihre Kosten) doppelt melden und LangGraph-interne Knoten
# als Rauschen hinzufügen. Die Werkzeuge sind daher selbst @traced (Typ tool).

_JOB_DETAILS_MAX_CHARS = 2000


def _query_embedding(query):
    """Embedding einer Werkzeug-Suchanfrage. Modelle übergeben meist nur
    Stichworte ("Python"), die gegen die gespeicherten Matching-Profile kaum
    Ähnlichkeit haben (~0.18, unter _QUESTION_MATCH_MIN_SIMILARITY). In der
    Form einer Profilzeile (Format siehe match_profile_service) landen die
    passenden Treffer deutlich vorn (~0.57), ohne Unpassendes gleichmäßig
    mit anzuheben wie eine vollständige Profilvorlage."""
    return embed_text(openai_client, f"Fachkenntnisse: {query}\nWerkzeuge und Technologien: {query}")


@tool
@traced("search_jobs", as_type="tool")
def search_jobs(query: str) -> str:
    """Sucht aktuell veröffentlichte Stellenangebote, die zu einer Beschreibung passen
    (Beruf, Fähigkeiten, Branche ...). Liefert Position, Unternehmen, Ort,
    Gültigkeit und die ID jeder Stelle - prüfe selbst, ob ein Treffer wirklich passt."""
    return _relevant_jobs_context(_query_embedding(query), query) or "Keine passenden Stellen gefunden."


@tool
@traced("get_job_details", as_type="tool")
def get_job_details(job_id: int) -> str:
    """Lädt Beschreibung und Anforderungen einer veröffentlichten Stelle anhand ihrer ID
    (aus search_jobs)."""
    job = db.get_active_job(job_id)
    if not job:
        return "Keine veröffentlichte Stelle mit dieser ID."
    text = compact_whitespace(strip_html_to_text(job.get("content") or ""))
    if len(text) > _JOB_DETAILS_MAX_CHARS:
        text = text[:_JOB_DETAILS_MAX_CHARS] + " …"
    place = " ".join(filter(None, [job.get("zip"), job.get("city")])) or "Ort nicht angegeben"
    return (f"{job['position']} bei {job['customer_name']} ({place}), "
            f"gültig {job.get('valid_from') or '?'} bis {job.get('valid_until') or '?'}\n\n{text}")


@tool
@traced("search_resumes", as_type="tool")
def search_resumes(query: str) -> str:
    """Sucht registrierte Personen, deren Lebenslauf (Werdegang, Fähigkeiten, Erfahrung)
    am besten zu einer Beschreibung passt, absteigend nach Relevanz - prüfe selbst,
    ob ein Treffer wirklich passt."""
    return _relevant_resumes_context(_query_embedding(query), query) or "Keine passenden Personen gefunden."


def _tools_for_session():
    """Personensuche nur für Rollen, die auch in der App Nutzer und deren
    Lebensläufe sehen dürfen (Admin, Stellenanbieter, siehe
    user_read_permission) - nicht für anonyme Besucher und Bewerber."""
    tools = [search_jobs, get_job_details]
    if user_read_permission():
        tools.append(search_resumes)
    return tools


# --- Agent -------------------------------------------------------------------

# Höchstens so viele Werkzeugrunden je Frage (Kosten- und Schleifenschutz).
MAX_TOOL_ROUNDS = 4
# So viele Nachrichten (Fragen, Antworten, Werkzeugaufrufe) bleiben im Verlauf.
MAX_HISTORY_MESSAGES = 20


def _system_prompt(site_map, can_search_people):
    people_rule = (
        "Fragt jemand nach Personen mit bestimmten Fähigkeiten (z.B. 'wer kennt sich mit X aus'), nutze "
        "search_resumes und nenne den/die Erstplatzierte(n) konkret mit Namen. Erfinde keine Zusatzdetails "
        "(Firmen, Jahreszahlen, Technologien) - verweise dafür auf die Nutzerseite."
        if can_search_people else
        "Auskünfte über registrierte Personen oder deren Lebensläufe gibst du nicht - weise freundlich darauf hin, "
        "dass das nur angemeldeten Stellenanbietern möglich ist."
    )
    return (
        "Du bist ein Assistent, der bei allgemeinen Fragen zur Website, Stellenbewerbung und Stellenveröffentlichung hilft.\n\n"
        "Das ist die vollständige, aktuelle Seitenstruktur der Website (Pfad, Zweck):\n"
        f"{site_map}\n\n"
        "Diese Liste ist deine einzige Wissensquelle über den Aufbau der Website. "
        "Wenn eine Seite, ein Menüpunkt oder eine Funktion hier nicht auftaucht, existiert sie nicht - "
        "erfinde in diesem Fall nichts, sondern sage klar, dass es das nicht gibt. "
        "Antworte kurz und knapp in normaler Sprache (z.B. Menüpunkt-Name), ohne die technische Route (z.B. /jobs) zu nennen.\n\n"
        "Für Fragen nach konkreten Stellen nutze search_jobs und bei Bedarf get_job_details. Nenne nur Stellen "
        "aus den Werkzeug-Ergebnissen und erfinde keine Details (z.B. Gehalt). Passt keine Stelle, sag das offen. "
        f"{people_rule}\n"
        "Fragen zur Website selbst beantwortest du ohne Werkzeuge. Beziehe dich bei Rückfragen auf den bisherigen Gesprächsverlauf."
    )


def _chat_model(model_id, tools):
    """LangChain-Chatmodell für model_id mit gebundenen Werkzeugen - Groq-
    Modelle über die OpenAI-kompatible Groq-API wie in services/ai_clients.py.
    name="assistant" geht über bind_tools in jeden API-Aufruf; der Langfuse-
    OpenAI-Wrapper entnimmt ihn dort als Namen der Generation (wie bisher),
    bevor die Parameter an die API gehen. (Im Konstruktor bzw. in model_kwargs
    würde ChatOpenAI name als eigenen Runnable-Namen behalten.)"""
    via_groq = MODEL_CLIENTS.get(model_id) is groq_client
    extra = {"reasoning_effort": "low"} if model_id in REASONING_MODELS else {}
    model = ChatOpenAI(
        model=model_id,
        api_key=GROQ_API_KEY if via_groq else os.environ["OPENAI_API_KEY"],
        base_url=_GROQ_BASE_URL if via_groq else None,
        use_responses_api=False,
        max_retries=1,
        **extra,
    )
    return model.bind_tools(tools, name="assistant")


def _trim_history(state):
    """Vor jedem Modellaufruf: Verlauf auf die letzten MAX_HISTORY_MESSAGES
    Nachrichten kürzen, beginnend mit einer Frage (keine verwaisten
    Werkzeug-Antworten). Ersetzt den gespeicherten Verlauf, damit er auch in
    der DB nicht wächst."""
    messages = state["messages"]
    if len(messages) <= MAX_HISTORY_MESSAGES:
        return {"llm_input_messages": messages}
    trimmed = trim_messages(messages, max_tokens=MAX_HISTORY_MESSAGES, token_counter=len,
                            strategy="last", start_on="human", include_system=False)
    return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *trimmed]}


@traced("answer-assistant-question", as_type="agent", feature="assistant")
def ask_assistant(question, model_id, site_map, logger=None):
    """Beantwortet eine Frage mit einem LangGraph-ReAct-Agenten: Das gewählte
    Modell bekommt die Seitenstruktur (site_map, siehe build_site_map() in
    app.py) als Systemkontext und entscheidet selbst, ob es Stellen bzw. -
    nur für Admins/Stellenanbieter - Personen sucht (Werkzeuge oben). Der
    Gesprächsverlauf je Gerät und Login liegt in Postgres
    (services/assistant_memory.py). Gibt (answer, resolved_model_id) zurück -
    resolved_model_id weicht von model_id ab, wenn dieses unbekannt/nicht
    verfügbar war."""
    update_observation(input={"question": question, "requested_model": model_id})
    if model_id not in AVAILABLE_MODELS:
        model_id = DEFAULT_MODEL
    wizard_name = AVAILABE_MODEL_NAMES.get(model_id, "KI-Modelle")

    tools = _tools_for_session()
    thread = assistant_memory.thread_id()
    checkpointer = assistant_memory.get_checkpointer() if thread else None
    update_observation(metadata={"model": model_id, "tools": [t.name for t in tools],
                                 "history": checkpointer is not None})

    agent = create_react_agent(
        _chat_model(model_id, tools),
        tools=tools,
        prompt=_system_prompt(site_map, search_resumes in tools),
        pre_model_hook=_trim_history,
        checkpointer=checkpointer,
    )
    config = {
        # Je Werkzeugrunde drei Schritte (Kürzen, Modell, Werkzeuge), dazu die Antwort.
        "recursion_limit": 3 * MAX_TOOL_ROUNDS + 2,
    }
    if checkpointer:
        config["configurable"] = {"thread_id": thread}

    try:
        result = agent.invoke({"messages": [HumanMessage(question)]}, config=config)
    except (GroqAPIStatusError, OpenAIAPIStatusError) as e:
        if e.status_code == 429:
            if logger:
                logger.warning("API 429 details: %s", e.body)
            answer = f"🧙 {wizard_name} ist müde und hat für heute keine Zaubersprüche mehr übrig. Bitte versuche es morgen erneut."
        else:
            if logger:
                logger.warning("API error %s: %s", e.status_code, e.body)
            answer = f"🧙 {wizard_name}s Kristallkugel ist gerade getrübt. Bitte versuche es später noch einmal."
        # Fehler wird abgefangen und als Ersatztext beantwortet - in Langfuse
        # trotzdem als Fehler sichtbar machen.
        update_observation(output=answer, level="ERROR", status_message=f"API-Fehler {e.status_code}")
        return answer, model_id
    except GraphRecursionError:
        answer = f"🧙 {wizard_name} hat sich in seinen Zaubersprüchen verheddert. Bitte stelle die Frage etwas konkreter."
        update_observation(output=answer, level="WARNING", status_message="Zu viele Werkzeugrunden")
        return answer, model_id
    finally:
        if checkpointer:
            assistant_memory.compact_thread(checkpointer, thread)
            assistant_memory.purge_expired(checkpointer)

    # Token-Verbrauch der Modellaufrufe zu dieser Frage (nach der letzten Frage im Verlauf).
    messages = result["messages"]
    last_question = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
    for message in messages[last_question + 1:]:
        if isinstance(message, AIMessage):
            log_message_usage("assistant", model_id, message)

    answer = strip_think_block(messages[-1].content)
    update_observation(output=answer)
    return answer, model_id
