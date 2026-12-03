"""Feste Modellstände (Risikomanagement M5, docs/compliance/risikomanagement.md).

Ein Modellname wie "gpt-4.1-mini" zeigt auf den jeweils aktuellen Stand des
Anbieters. Ändert OpenAI ihn, verschieben sich Matching-Profile, Prozentwerte
und Begründungen, ohne dass hier etwas geändert wurde - die Auswertungen
(Matching, Fairness, Red-Team) gelten dann nicht mehr.

Zwei Wege:
1. OPENAI_PIN_SNAPSHOTS=1: Aufrufe gehen direkt an den Stand mit Datum
   (SNAPSHOTS). Braucht ein OpenAI-Projekt, das diese Modelle freigibt - das
   Projekt der Testphase erlaubt nur die Kurznamen (403).
2. Sonst (Standard): Aufrufe mit dem Kurznamen; check_snapshot() vergleicht
   den Stand, den die Antwort meldet (response.model), mit SNAPSHOTS und
   warnt bei Abweichung (Log, Langfuse). release_check() macht dasselbe vor
   einem Release (eval_matching.py, eval/run_red_team.py) und lässt die
   Prüfung scheitern.

Ein neuer Stand ist eine Änderung nach docs/compliance/technische-
dokumentation.md 2f: Auswertungen wiederholen, dann SNAPSHOTS anpassen.
"""
import logging
import os

from services.tracing import update_observation

_logger = logging.getLogger(__name__)

# Geprüfter Stand je Kurzname (ermittelt 03.12.2026 über response.model).
# text-embedding-3-small hat keine Stände mit Datum; ein neues Embedding-
# Modell bekäme einen neuen Namen.
SNAPSHOTS = {
    "gpt-4.1-mini": "gpt-4.1-mini-2025-04-14",
    "gpt-4o-mini": "gpt-4o-mini-2024-07-18",
    "gpt-5-mini": "gpt-5-mini-2025-08-07",
}

_warned = set()


def pin_snapshots():
    return os.environ.get("OPENAI_PIN_SNAPSHOTS", "0") == "1"


def api_model(model):
    """Modell-ID für den API-Aufruf: mit OPENAI_PIN_SNAPSHOTS=1 der Stand mit
    Datum, sonst unverändert (auch für Modelle ohne Eintrag, z.B. Groq)."""
    return SNAPSHOTS.get(model, model) if pin_snapshots() else model


def snapshot_drift(model, resolved):
    """Abweichung als Text, wenn resolved (response.model) nicht der geprüfte
    Stand von model ist; sonst None."""
    expected = SNAPSHOTS.get(model) or SNAPSHOTS.get(_alias_of(model))
    if not expected or not resolved or resolved == expected:
        return None
    return f"{model} antwortet mit Stand {resolved}, geprüft ist {expected}"


def _alias_of(snapshot):
    return next((alias for alias, snap in SNAPSHOTS.items() if snap == snapshot), None)


def check_snapshot(model, response):
    """Nach einem Aufruf: warnt einmal je neuem Stand (Log) und bei jedem
    Aufruf im Langfuse-Trace. Darf nie abbrechen. Gibt die Abweichung zurück."""
    try:
        drift = snapshot_drift(model, getattr(response, "model", None))
    except Exception:  # noqa: BLE001
        return None
    if drift:
        if drift not in _warned:
            _warned.add(drift)
            _logger.warning("Modellstand geändert: %s - Auswertungen wiederholen "
                            "(docs/compliance/technische-dokumentation.md 2f)", drift)
        try:
            update_observation(level="WARNING", status_message=f"Modellstand geändert: {drift}")
        except Exception:  # noqa: BLE001
            pass
    return drift


def release_check(client, models):
    """Vor einem Release: je Modell ein kurzer Aufruf, gemeldeter Stand gegen
    SNAPSHOTS. Gibt [(model, resolved, drift_or_None)] zurück."""
    results = []
    for model in models:
        kwargs = {"max_completion_tokens": 16} if model.startswith("gpt-5") else {"max_tokens": 1}
        response = client.chat.completions.create(model=api_model(model), name="snapshot_check",
                                                  messages=[{"role": "user", "content": "1"}], **kwargs)
        results.append((model, response.model, snapshot_drift(model, response.model)))
    return results
