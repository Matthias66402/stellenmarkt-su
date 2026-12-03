import os

# Zuerst den Langfuse-Client samt Masking konfigurieren (services/tracing.py),
# erst danach den Wrapper importieren - der nutzt dann diese Instanz.
import services.tracing  # noqa: F401

# Langfuse-Drop-in für das OpenAI-SDK: jeder chat.completions-/embeddings-Aufruf
# wird automatisch als Generation bzw. Embedding (Prompt, Antwort, Modell,
# Tokens, Kosten, Latenz) an Langfuse gemeldet - innerhalb eines @traced-
# Vorgangs als Kind seiner Observation. Fehlen die Langfuse-Keys, verhält sich
# der Client wie das normale OpenAI-SDK (Tracing nur deaktiviert).
from langfuse.openai import OpenAI

# OPENAI_BASE_URL (optional): z.B. https://eu.api.openai.com/v1 für ein OpenAI-
# Projekt mit Datenresidenz Europa (Verarbeitung in der EU, ohne Speicherung -
# der API-Schlüssel muss aus diesem Projekt stammen). Leer = Standard-Endpunkt.
# Gilt für alle OpenAI-Aufrufe, auch Embeddings und den Assistenten.
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "").strip() or None

openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], base_url=OPENAI_BASE_URL)

# Groq ist OpenAI-kompatibel und läuft deshalb über denselben Langfuse-Wrapper
# statt über das groq-SDK, damit auch diese Aufrufe getraced werden. API-Fehler
# kommen dadurch als openai.APIStatusError (wird überall bereits abgefangen).
# Optional: ohne (nicht-leeren) GROQ_API_KEY bleibt der Client None.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
groq_client = OpenAI(api_key=GROQ_API_KEY, base_url="https://api.groq.com/openai/v1") if GROQ_API_KEY else None
