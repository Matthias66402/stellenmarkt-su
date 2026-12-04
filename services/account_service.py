"""Konto endgültig löschen (DSGVO Art. 17, "Recht auf Vergessenwerden").

delete_account() entfernt alles, was zu einem Nutzer gehört:
- Datenbank (models/account.py): Nutzer, alle Lebenslauf-Versionen inkl.
  Matching-Profil und Embedding, KI-Begründungen, Anschreiben; in den
  Bot-Schutz-Protokollen nur den Bezug zum Nutzer.
- Dateien: hochgeladene und erzeugte Lebensläufe unter data/resumes.
- Gesprächsverlauf des KI-Assistenten (LangGraph-Threads "<gerät>:<user_id>").
- Langfuse-Traces mit dieser user_id - im Hintergrund und nur nach bestem
  Bemühen (externer Dienst). Schlägt das fehl, wird es protokolliert; die
  Traces laufen dann mit der Aufbewahrungsfrist des Langfuse-Projekts aus.

Nicht gelöscht werden die verschlüsselten Backups; sie rotieren nach
14 Tagen (backup_db.ps1).

export_account() liefert dieselben Daten als ZIP (DSGVO Art. 15 Auskunft,
Art. 20 Datenübertragbarkeit), siehe dort.
"""
import io
import json
import logging
import os
import re
import threading
import zipfile
from datetime import date, datetime

import db
from services import login_guard
from services.pii_masking import _build_names_re, invalidate_known_names
from services.resume_service import RESUME_DIR

_logger = logging.getLogger(__name__)
_LANGFUSE_PAGE = 100


def _delete_resume_files(links):
    """Löscht die Dateien zu den document_links (nur Dateinamen direkt in
    RESUME_DIR, keine Pfade außerhalb). Gibt die Zahl gelöschter Dateien zurück."""
    deleted = 0
    for link in links:
        name = os.path.basename(link or "")
        if not name:
            continue
        path = os.path.join(RESUME_DIR, name)
        try:
            os.remove(path)
            deleted += 1
        except FileNotFoundError:
            pass
        except OSError as e:
            _logger.warning("Lebenslauf-Datei %s konnte nicht gelöscht werden: %s", name, e)
    return deleted


def _delete_assistant_history(user_id):
    """Löscht alle Assistent-Threads des Nutzers (auf allen Geräten). Gibt die
    Zahl gelöschter Threads zurück, None wenn der Verlauf nicht erreichbar ist."""
    from services.assistant_memory import get_checkpointer

    checkpointer = get_checkpointer()
    if not checkpointer:
        return None
    try:
        with checkpointer.conn.connection() as conn:
            rows = conn.execute("SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE %s",
                                (f"%:{int(user_id)}",)).fetchall()
        threads = [row["thread_id"] for row in rows]
        for thread in threads:
            checkpointer.delete_thread(thread)
        return len(threads)
    except Exception as e:  # noqa: BLE001
        _logger.warning("Assistent-Verlauf von Nutzer %s konnte nicht gelöscht werden: %s", user_id, e)
        return None


def _delete_langfuse_traces(user_id):
    """Sucht alle Traces mit dieser user_id und löscht sie über die Langfuse-API."""
    if not os.environ.get("LANGFUSE_SECRET_KEY"):
        return
    try:
        from langfuse import get_client

        api = get_client().api
        trace_ids, cursor = set(), None
        while True:
            page = api.observations.get_many(user_id=str(user_id), fields="core,basic", limit=_LANGFUSE_PAGE,
                                             cursor=cursor)
            # Nur Einträge, deren user_id nachweislich passt - würde der Filter
            # der API einmal ignoriert, dürfen keine fremden Traces gelöscht werden.
            trace_ids.update(o.trace_id for o in page.data if o.trace_id and o.user_id == str(user_id))
            cursor = getattr(page.meta, "cursor", None)
            if not cursor or not page.data:
                break
        ids = sorted(trace_ids)
        for start in range(0, len(ids), _LANGFUSE_PAGE):
            api.trace.delete_multiple(trace_ids=ids[start:start + _LANGFUSE_PAGE])
        _logger.info("Langfuse: %d Traces von Nutzer %s gelöscht.", len(ids), user_id)
    except Exception as e:  # noqa: BLE001
        # Häufigster Grund: dem API-Schlüssel fehlt die Berechtigung "traces:delete".
        _logger.warning("Langfuse-Traces von Nutzer %s konnten nicht gelöscht werden: %s",
                        user_id, str(e)[-200:])


def delete_account(user_id, background=True):
    """Löscht das Konto user_id vollständig. Gibt eine Zusammenfassung zurück
    oder None, wenn es den Nutzer nicht gibt."""
    links = db.delete_user_account(user_id)
    if links is None:
        return None
    invalidate_known_names()
    summary = {
        "files_deleted": _delete_resume_files(links),
        "assistant_threads_deleted": _delete_assistant_history(user_id),
    }
    if background:
        threading.Thread(target=_delete_langfuse_traces, args=(user_id,), daemon=True).start()
    else:
        _delete_langfuse_traces(user_id)
    _logger.info("Konto %s gelöscht: %s", user_id, summary)
    return summary


# --- Export (DSGVO Art. 15/20) ------------------------------------------------

_PROFILE_LINK_RE = re.compile(r"/users/(\d+)/edit")
# Felder, die nie in den Export gehören: der Passwort-Hash (Sicherheit) und die
# Embeddings (1536 Zahlen je Version, aus dem Matching-Profil berechnet, das
# selbst enthalten ist - im LIESMICH erklärt).
_DROP_FIELDS = {"user": ("password_hash",), "resumes": ("embedding",)}


def _json_default(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _third_party_masker(user):
    """Ersetzt in Assistent-Antworten Namen und Profil-Links anderer Nutzer
    (Personensuche der Stellenanbieter): Art. 15 Abs. 4 - die Auskunft darf
    die Rechte anderer nicht beeinträchtigen, die inzwischen z.B. ihre
    Einwilligung widerrufen haben können."""
    own = ((user.get("first_name") or "").strip(), (user.get("last_name") or "").strip())
    others = [row for row in db.list_user_names()
              if ((row[0] or "").strip(), (row[1] or "").strip()) != own]
    names_re = _build_names_re(others)

    def mask(text):
        if not text:
            return text
        if names_re is not None:
            text = names_re.sub("<NAME>", text)
        return _PROFILE_LINK_RE.sub(lambda m: m[0] if int(m[1]) == user["id"] else "/users/<ID>/edit", text)

    return mask


def _assistant_history(user):
    """Gespeicherte Gespräche mit dem KI-Assistenten (alle Geräte): nur Fragen
    und Antworten, ohne interne Werkzeug-Ergebnisse; Antworten mit
    _third_party_masker. None, wenn der Verlauf nicht erreichbar ist."""
    from langchain_core.messages import AIMessage, HumanMessage

    from services.assistant_memory import get_checkpointer

    checkpointer = get_checkpointer()
    if not checkpointer:
        return None
    mask = _third_party_masker(user)
    try:
        with checkpointer.conn.connection() as conn:
            rows = conn.execute("SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE %s",
                                (f"%:{int(user['id'])}",)).fetchall()
        conversations = []
        for thread in sorted(row["thread_id"] for row in rows):
            saved = checkpointer.get_tuple({"configurable": {"thread_id": thread}})
            if not saved:
                continue
            messages = []
            for m in saved.checkpoint.get("channel_values", {}).get("messages", []):
                if isinstance(m, HumanMessage):
                    messages.append({"von": "du", "text": m.content})
                elif isinstance(m, AIMessage) and not m.tool_calls and m.content:
                    messages.append({"von": "assistent", "text": mask(m.content)})
            conversations.append({"geraet": thread.rsplit(":", 1)[0], "stand": saved.checkpoint.get("ts"),
                                  "nachrichten": messages})
        return conversations
    except Exception as e:  # noqa: BLE001
        _logger.warning("Assistent-Verlauf von Nutzer %s konnte nicht gelesen werden: %s", user["id"], e)
        return None


def _readme(data, files):
    from services.retention import settings

    cfg = settings()
    inactive = (f"nach {cfg['inactive_account_months']} Monaten ohne Anmeldung (mit Vorwarnung per E-Mail)"
                if cfg["inactive_account_months"] else "derzeit nicht automatisch")
    return f"""Datenauskunft Stellenmarkt (DSGVO Art. 15 und 20)
Erstellt: {data['erstellt']}

Inhalt
- daten.json: alle zu deinem Konto gespeicherten Daten (maschinenlesbar):
  konto, stellenanbieter, letzte_aktivitaet, lebenslaeufe (alle Versionen inkl.
  Text und Matching-Profil, auch ausgeblendete), ki_begruendungen,
  anschreiben, assistent_verlauf, assistent_anfragen (Missbrauchsschutz),
  pruefanfragen (deine Anfragen auf menschliche Prüfung), protokolle (wer dein
  Profil geöffnet hat, Matching-Ausgaben zu dir), fehlgeschlagene_anmeldungen.
- lebenslaeufe/: die Dateien deiner Lebensläufe ({len(files)} Datei(en)).

Nicht enthalten
- Passwort: gespeichert ist nur ein nicht umkehrbarer Hash.
- Embeddings: je Lebenslauf-Version 1536 Zahlen, die aus dem Matching-Profil
  berechnet werden (dieses ist enthalten); sie dienen nur dem Vergleich mit
  Stellen.
- Namen anderer Personen in Antworten des Assistenten sind durch <NAME>
  ersetzt (Schutz der Rechte Dritter, Art. 15 Abs. 4).
- Protokolle der KI-Aufrufe bei Langfuse (EU) liegen beim Dienstleister; sie
  werden mit dem Konto gelöscht.

Zwecke: Vermittlung zwischen Bewerber:innen und Stellenanbietern,
Matching (Profiling), KI-Assistent, Missbrauchsschutz.
Empfänger: OpenAI und ggf. Groq (KI-Verarbeitung, USA), Langfuse (EU,
Protokollierung der KI-Aufrufe), Stellenanbieter nur mit deiner Einwilligung
zur Sichtbarkeit.
Speicherdauer: bis zur Löschung des Kontos; ausgeblendete Lebensläufe und
Anschreiben {cfg['deleted_retention_days']} Tage; inaktive Konten {inactive};
Sicherungskopien 14 Tage; KI- und Zugriffsprotokolle mindestens 6 Monate (auch
nach Kontolöschung, Aufbewahrungspflicht nach der KI-Verordnung).
Herkunft: von dir eingegeben oder hochgeladen bzw. von der KI daraus erzeugt.
Automatisierte Entscheidungen im Sinne von Art. 22 DSGVO finden nicht statt.

Einzelheiten und deine Rechte: Datenschutzerklärung unter /datenschutz.
"""


def _own_log_entries(user_id):
    """KI- und Zugriffsprotokolle zur Person (Art. 15): Wer hat dein Profil
    bzw. deinen Lebenslauf geöffnet (Rolle und Stellenanbieter, ohne
    Nutzer-ID der zugreifenden Person) und welche Matching-Ausgaben dich
    betrafen - jeweils nur dein eigener Eintrag, nicht die anderer Personen
    derselben Liste (Art. 15 Abs. 4)."""
    logs = db.logs_about_user(user_id)
    company = {}

    def customer_name(customer_id):
        if customer_id and customer_id not in company:
            company[customer_id] = (db.get_customer(customer_id) or {}).get("company_name")
        return company.get(customer_id)

    def who(row):
        if row.get("actor_user_id") == user_id:
            return "du selbst"
        role = row.get("actor_role") or "nicht angemeldet"
        name = customer_name(row.get("actor_customer_id"))
        return f"{role} ({name})" if name else role

    accesses = [{"zeit": row["created_at"], "aktion": row["action"], "von": who(row),
                 "lebenslauf_id": row.get("resume_id"), "stelle_id": row.get("job_id")}
                for row in logs["accesses"]]
    decisions = []
    for row in logs["ai_decisions"]:
        own = [r for r in row["results"] if r.get("user_id") == user_id]
        if row.get("actor_user_id") != user_id and not own:
            continue
        decisions.append({"zeit": row["created_at"], "funktion": row["function"], "angefragt_von": who(row),
                          "stelle_id": row.get("job_id"), "lebenslauf_id": row.get("resume_id"),
                          "ergebnis": own if row.get("actor_user_id") != user_id else row["results"],
                          "profil_version": row.get("profile_version"), "modell": row.get("model")})
    return {"zugriffe_auf_dein_profil": accesses, "ki_ausgaben": decisions}


def export_account(user_id):
    """Alle Daten des Nutzers als ZIP (bytes): daten.json, LIESMICH.txt und
    die Lebenslauf-Dateien unter lebenslaeufe/. None, wenn es den Nutzer
    nicht gibt."""
    rows = db.export_user_rows(user_id)
    if rows is None:
        return None
    user = rows["user"]
    for key, fields in _DROP_FIELDS.items():
        for row in rows[key] if isinstance(rows[key], list) else [rows[key]]:
            for field in fields:
                row.pop(field, None)

    files = {}
    for resume in rows["resumes"]:
        name = os.path.basename(resume.get("document_link") or "")
        path = os.path.join(RESUME_DIR, name)
        if name and os.path.isfile(path):
            files[name] = path
            resume["datei_im_export"] = f"lebenslaeufe/{name}"
    positions = rows.pop("job_positions")
    for row in rows["match_explanations"] + rows["cover_letters"] + rows["review_requests"]:
        row["stelle"] = positions.get(row["job_id"])
    for resume in rows["resumes"]:
        if resume.get("target_job_id"):
            resume["zielstelle"] = positions.get(resume["target_job_id"])

    failures = db.login_failure_times("account", login_guard.account_key(user["email"]), datetime(1970, 1, 1))
    data = {
        "erstellt": datetime.now().isoformat(timespec="seconds"),
        "konto": user,
        "stellenanbieter": rows["customer"],
        "letzte_aktivitaet": rows["activity"],
        "lebenslaeufe": rows["resumes"],
        "ki_begruendungen": rows["match_explanations"],
        "anschreiben": rows["cover_letters"],
        "assistent_verlauf": _assistant_history(user),
        "assistent_anfragen": rows["assistant_requests"],
        "pruefanfragen": rows["review_requests"],
        "meldungen_stellenanzeigen": rows.get("job_reports", []),
        "protokolle": _own_log_entries(user_id),
        "fehlgeschlagene_anmeldungen": failures,
    }

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("daten.json", json.dumps(data, ensure_ascii=False, indent=2, default=_json_default))
        archive.writestr("LIESMICH.txt", _readme(data, files))
        for name, path in sorted(files.items()):
            archive.write(path, f"lebenslaeufe/{name}")
    _logger.info("Datenexport für Nutzer %s erstellt (%d Dateien).", user_id, len(files))
    return buffer.getvalue()
