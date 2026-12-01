import logging

# Eigener Logger mit eigenem Handler, damit der Token-Verbrauch unabhängig von
# der Flask-Logkonfiguration erscheint - auch in Skripten ohne App-Kontext
# (z.B. backfill_embeddings.py).
_logger = logging.getLogger("ai_usage")
if not _logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s [ai_usage] %(message)s"))
    _logger.addHandler(_handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def log_token_usage(purpose, model, response):
    """Protokolliert den Token-Verbrauch einer Chat- oder Embedding-Antwort
    (OpenAI wie Groq). Felder, die ein Anbieter/Modell nicht liefert (z.B.
    gecachte oder Reasoning-Tokens), werden als 0 ausgegeben."""
    usage = getattr(response, "usage", None)
    if usage is None:
        _logger.info("%s model=%s usage=nicht geliefert", purpose, model)
        return
    prompt_details = getattr(usage, "prompt_tokens_details", None)
    completion_details = getattr(usage, "completion_tokens_details", None)
    _logger.info(
        "%s model=%s input=%s (cached=%s) output=%s (reasoning=%s) total=%s",
        purpose,
        model,
        getattr(usage, "prompt_tokens", 0) or 0,
        getattr(prompt_details, "cached_tokens", 0) or 0,
        getattr(usage, "completion_tokens", 0) or 0,
        getattr(completion_details, "reasoning_tokens", 0) or 0,
        getattr(usage, "total_tokens", 0) or 0,
    )


def log_message_usage(purpose, model, message):
    """Wie log_token_usage, aber für eine LangChain-AIMessage (KI-Assistent über
    LangGraph): die Zahlen stehen dort in usage_metadata."""
    usage = getattr(message, "usage_metadata", None)
    if not usage:
        _logger.info("%s model=%s usage=nicht geliefert", purpose, model)
        return
    _logger.info(
        "%s model=%s input=%s (cached=%s) output=%s (reasoning=%s) total=%s",
        purpose,
        model,
        usage.get("input_tokens", 0) or 0,
        (usage.get("input_token_details") or {}).get("cache_read", 0) or 0,
        usage.get("output_tokens", 0) or 0,
        (usage.get("output_token_details") or {}).get("reasoning", 0) or 0,
        usage.get("total_tokens", 0) or 0,
    )
