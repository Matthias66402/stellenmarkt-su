"""Unit-Tests ohne echte API-Schlüssel: services/ai_clients.py liest
OPENAI_API_KEY schon beim Import (os.environ[...]), .env lädt nur app.py.
Fehlt der Schlüssel (z.B. Testlauf in PyCharm), wird ein Platzhalter gesetzt -
wie in der CI (dummy-key-for-ci). Die Tests rufen keine Modelle auf; ein
gesetzter echter Schlüssel bleibt unverändert.

Greift nur, wenn die Tests als Paket geladen werden (z.B. "python -m unittest
tests.test_assistant_output" oder PyCharm mit dem Projekt als Wurzel). Bei
"python -m unittest discover tests" werden die Module ohne Paket geladen -
daher setzen Testmodule, die services.* importieren, den Platzhalter
zusätzlich selbst."""
import os

os.environ.setdefault("OPENAI_API_KEY", "dummy-key-for-tests")
