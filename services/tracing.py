"""Langfuse-Tracing: Client-Setup, Masking und der Decorator @traced.

Muss vor langfuse.openai importiert werden (passiert über services/ai_clients.py),
damit der OpenAI-Wrapper denselben, hier konfigurierten Client nutzt
(get_client() liefert die bereits erzeugte Instanz).

Aufbau eines Traces: Jeder fachliche Vorgang (Frage an den Assistenten,
Lebenslauf zuschneiden, ...) ist genau ein Trace. Seine Root-Observation kommt
von @traced an der Service-Funktion, die KI-Aufrufe des OpenAI-Wrappers hängen
als Generations/Embeddings darunter. Ruft ein @traced-Vorgang einen anderen auf
(z.B. generate_resume_document -> profile_and_embed), wird dieser zum Kind-Span.

Konfiguration über die .env: LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY,
LANGFUSE_BASE_URL, optional LANGFUSE_TRACING_ENVIRONMENT (z.B. development)
und LANGFUSE_RELEASE. Ohne Keys ist Tracing aus, die App läuft unverändert.
"""
import functools
import re

from flask import has_request_context, session
from langfuse import Langfuse, MaskOtelSpansResult, OtelSpanPatch, get_client, observe, propagate_attributes
from opentelemetry import trace as otel_trace

# E-Mail-Adressen und Telefonnummern (aus Lebensläufen, Anschreiben, Stellen-
# Kontaktdaten) werden vor dem Versand an Langfuse ersetzt - sie helfen beim
# Debuggen nicht. Namen und Anschriften bleiben bewusst erhalten: Sie sind Teil
# dessen, was das Modell sieht und übernehmen soll, und lassen sich nicht
# zuverlässig per Regex erkennen.
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Telefonnummer = beginnt mit + oder 0, mindestens 7 Ziffern insgesamt, Gruppen
# durch Leerzeichen, / oder - getrennt (z.B. "+49 30 1234567", "0171/1234567",
# "030-123 45 67"). Postleitzahlen, Jahreszahlen und Daten fallen nicht darunter.
_PHONE_RE = re.compile(r"(?<![\w.+])(?:\+\d{1,3}[ /-]?(?:\(0\)[ ]?)?|0)\d{2,5}(?:[ /-]?\d{2,}){1,4}(?![\w.])")


def _mask_phone(match):
    return "<TELEFON>" if sum(c.isdigit() for c in match.group(0)) >= 7 else match.group(0)


def mask_text(text):
    return _PHONE_RE.sub(_mask_phone, _EMAIL_RE.sub("<E-MAIL>", text))


def _mask_otel_spans(*, params):
    """Masking-Hook des Langfuse-Clients: läuft im Export-Thread auf jedem Span-
    Batch, also auch auf den Daten, die der OpenAI-Wrapper selbst setzt (Prompts,
    Antworten). Wirft er, verwirft Langfuse den ganzen Batch - daher defensiv."""
    patches = {}
    for span_id, span in params.spans.items():
        changed = {}
        for key, value in span.attributes.items():
            if isinstance(value, str):
                masked = mask_text(value)
                if masked != value:
                    changed[key] = masked
        if changed:
            patches[span_id] = OtelSpanPatch(set_attributes=changed)
    return MaskOtelSpansResult(span_patches=patches) if patches else None


langfuse = Langfuse(mask_otel_spans=_mask_otel_spans)


def _trace_attributes(feature):
    """Attribute für den ganzen Trace: Feature-Tag sowie - innerhalb eines
    Requests - Nutzer und Rolle aus der Flask-Session. Beim Assistenten
    zusätzlich die Geräte-ID als session_id, damit alle Fragen eines Besuchers
    in Langfuse unter "Sessions" zusammenstehen (auch ohne Login)."""
    attributes = {}
    if feature:
        attributes["tags"] = [feature]
    if has_request_context():
        if session.get("user_id") is not None:
            attributes["user_id"] = str(session["user_id"])
        if session.get("user_role"):
            attributes["metadata"] = {"user_role": session["user_role"]}
        if feature == "assistant" and session.get("device_id"):
            attributes["session_id"] = session["device_id"]
    return attributes


def traced(name, *, as_type="span", feature=None):
    """Macht die Funktion zu einer Langfuse-Observation namens name. Ist sie die
    äußerste (kein aktiver Span), wird sie zur Root-Observation eines neuen
    Traces und bekommt die Trace-Attribute (_trace_attributes(feature)).

    Funktionsargumente/Rückgabewerte werden bewusst NICHT automatisch erfasst
    (enthalten u.a. den OpenAI-Client, Logger und ganze DB-Zeilen inkl.
    Embeddings). Die Funktion setzt Input/Output selbst per update_observation(),
    zugeschnitten auf das, was man beim Durchsehen eines Traces braucht.
    Exceptions werden automatisch als Level ERROR an der Observation vermerkt."""
    def decorator(fn):
        observed = observe(name=name, as_type=as_type, capture_input=False, capture_output=False)(fn)

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if otel_trace.get_current_span().get_span_context().is_valid:
                return observed(*args, **kwargs)
            with propagate_attributes(**_trace_attributes(feature)):
                return observed(*args, **kwargs)
        return wrapper
    return decorator


def update_observation(**kwargs):
    """Input/Output/Metadata/Level/Version der aktuellen @traced-Observation
    setzen (Parameter wie Langfuse.update_current_span). Bei der Root-
    Observation ist das zugleich Input/Output des Traces."""
    get_client().update_current_span(**kwargs)


def score_trace(name, value, **kwargs):
    """Score am aktuellen Trace, z.B. Ergebnis eines automatischen Prüfschritts."""
    get_client().score_current_trace(name=name, value=value, **kwargs)
