"""Gunicorn-Konfiguration für den Betrieb (FLASK_DEBUG != 1, siehe Dockerfile).

In der Entwicklung (FLASK_DEBUG=1) startet das Dockerfile weiter den Flask-Server
mit Reloader. Werte per Umgebungsvariable überschreibbar.
"""
import os

bind = "0.0.0.0:5003"

# Mehrere Prozesse mit je mehreren Threads: KI-Aufrufe warten meist auf das Netz,
# Threads reichen dafür; die Prozesse verteilen die CPU-Last (PDF-Erzeugung).
worker_class = "gthread"
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
threads = int(os.environ.get("GUNICORN_THREADS", "4"))

# Assistent mit mehreren Werkzeug-Runden oder Lebenslauf-Zuschnitt dauern länger
# als der Standard von 30 s.
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30

# Worker nach einer Zahl von Anfragen frisch starten (begrenzt Speicherlecks);
# der Jitter verhindert, dass alle Worker gleichzeitig neu starten.
max_requests = 1000
max_requests_jitter = 100

# Kein preload_app: Jeder Worker baut seine DB-Pools, den Langfuse-Exporter und den
# Checkpointer nach dem Fork selbst auf (Verbindungen und Threads überstehen fork() nicht).

# Logs auf stdout/stderr (docker logs). Die Access-Log-Zeilen laufen durch die
# PII-Maskierung, die app.py in jedem Worker installiert.
accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOGLEVEL", "info")
