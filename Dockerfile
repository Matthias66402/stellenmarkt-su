FROM python:3.15-slim

WORKDIR /app

# WeasyPrint (PDF-Erzeugung für die Tools-Seiten) braucht Pango/Cairo zum Rendern von HTML/CSS.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 libcairo2 \
    libgdk-pixbuf-2.0-0 shared-mime-info fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# requirements.lock legt die exakten Versionen fest (Reproduzierbarkeit, KI-Verordnung Art. 15).
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock

COPY . .

EXPOSE 5003

# FLASK_DEBUG=1: Flask-Entwicklungsserver mit Reloader und Debugger (Compose-Standard).
# Sonst gunicorn mit mehreren Workern (gunicorn.conf.py) für den Betrieb.
CMD ["sh", "-c", "if [ \"$FLASK_DEBUG\" = 1 ]; then exec python app.py; else exec gunicorn -c gunicorn.conf.py app:app; fi"]
