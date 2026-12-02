"""Maskierung personenbezogener Daten für Langfuse-Traces und App-Logs.

Die KI-Anbieter bekommen weiterhin den Klartext (Anschreiben und Lebensläufe
brauchen den echten Namen) - maskiert wird nur, was die App selbst
protokolliert: Span-Attribute vor dem Export an Langfuse (services/tracing.py)
und jede Log-Zeile (install_log_masking(), aufgerufen in app.py).

Erkennung ohne NER, bewusst deterministisch:
- Namen der registrierten Nutzer (Tabelle users) als Ersetzungsliste,
  "Vorname Nachname", "Nachname, Vorname" und der Nachname allein.
  Namen, die dort nicht stehen (z.B. Ansprechpartner in Stellenanzeigen),
  werden NICHT erkannt.
- Regex für E-Mail, Telefon, Straße + Hausnummer (samt direkt folgender
  PLZ/Ort), gekennzeichnete Geburtsdaten, IBAN und IP-Adressen.
Bewusst erhalten bleiben short_name (Pseudonym), Firmennamen, Stellenorte
("12345 Berlin" ohne Straße davor), Jahreszahlen und Daten im Werdegang.
"""
import ipaddress
import json
import logging
import re
import threading
import time

# --- Regex-Regeln -----------------------------------------------------------

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# Telefonnummer = beginnt mit + oder 0, mindestens 7 Ziffern insgesamt, Gruppen
# durch Leerzeichen, / oder - getrennt (z.B. "+49 30 1234567", "0171/1234567",
# "030-123 45 67"). Postleitzahlen, Jahreszahlen und Daten fallen nicht darunter.
_PHONE_RE = re.compile(r"(?<![\w.+])(?:\+\d{1,3}[ /-]?(?:\(0\)[ ]?)?|0)\d{2,5}(?:[ /-]?\d{2,}){1,4}(?!\w|\.\d)")

# IBAN vor Telefon prüfen - Ziffernblöcke einer IBAN sähen sonst wie eine
# Telefonnummer aus.
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")

# Straße + Hausnummer: zusammengeschrieben ("Hauptstraße 5", "Max-Planck-Str. 3a")
# (auch nach Bindestrich groß: "Max-Planck-Straße") oder als eigenes Wort nach
# einem großgeschriebenen Wort ("Berliner Straße 12").
# "ring" nur nach Konsonant, damit "Monitoring 24/7" oder "Engineering 3" nicht
# als Adresse gelten. Eine direkt folgende PLZ + Ort (auch nach Komma oder <br>)
# wird mit ersetzt - eine allein stehende PLZ + Ort (Stellenort) dagegen nicht.
_STREET_SUFFIX = r"(?:[Ss]tra(?:ße|sse)|[Ss]tr\.|[Ww]eg|[Aa]llee|[Pp]latz|[Gg]asse|(?<![aeiouy])[Rr]ing|[Dd]amm|[Uu]fer|[Cc]haussee)"
_STREET_WORD = r"(?:Stra(?:ße|sse)|Str\.|Weg|Allee|Platz|Gasse|Ring|Damm|Ufer|Chaussee)"
_SEP = r"(?:\s*(?:,|<br\s*/?>)\s*|\s+)"
_ADDRESS_RE = re.compile(
    r"(?<![\w-])(?:[A-ZÄÖÜ][\w-]*?" + _STREET_SUFFIX + r"|[A-ZÄÖÜ][\w-]*\s" + _STREET_WORD + r")"
    r"\s+\d{1,4}\s?[a-zA-Z]?(?:\s?[-/]\s?\d{1,4}[a-zA-Z]?)?(?![\w])"
    r"(?:" + _SEP + r"(?:D-)?\d{5}\s+[A-ZÄÖÜ][\w.-]*(?:\s(?:an der|am|im|a\.\s?d\.|bei)\s[A-ZÄÖÜ][\w.-]*)?)?"
)

# Geburtsdatum nur mit Kennzeichnung - ungekennzeichnete Daten (Werdegang)
# bleiben stehen. Zwischen Kennzeichnung und Datum sind HTML-Tags erlaubt
# ("<strong>Geburtsdatum:</strong> 01.02.1985").
_BIRTHDATE_RE = re.compile(
    r"(?i)(\b(?:geb\.|geboren(?:\s+am)?|geburtsdatum|geburtstag)(?:\s|:|</?\w+>)*)"
    r"(\d{1,2}\.\s?\d{1,2}\.\s?\d{2,4}|\d{1,2}\.\s?[a-zäöü]+\s\d{4}|\d{4}-\d{2}-\d{2})"
)

# IPv4: letztes Oktett auf 0 (Missbrauchsanalyse auf Netzebene bleibt möglich).
_OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
_IPV4_RE = re.compile(r"(?<![\d.])((?:" + _OCTET + r"\.){3})" + _OCTET + r"(?![\d.])")
# IPv6: Kandidaten grob finden, per ipaddress prüfen (Uhrzeiten wie 12:34:56
# sind keine gültige Adresse) und auf das /48-Präfix kürzen.
_IPV6_CANDIDATE_RE = re.compile(r"(?<![\w:.])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])")


def _mask_phone(match):
    return "<TELEFON>" if sum(c.isdigit() for c in match.group(0)) >= 7 else match.group(0)


def _is_public_ip(text):
    """Nur öffentliche Adressen sind personenbezogen - Loopback und interne Netze
    (Docker, Startbanner "Running on http://127.0.0.1:5003") bleiben lesbar."""
    try:
        return ipaddress.ip_address(text).is_global
    except ValueError:
        return False


def _mask_ipv4(match):
    return f"{match.group(1)}0" if _is_public_ip(match.group(0)) else match.group(0)


def _mask_ipv6(match):
    candidate = match.group(0)
    if not _is_public_ip(candidate):
        return candidate
    network = ipaddress.IPv6Network(f"{candidate}/48", strict=False)
    return f"{network.network_address}/48"


# --- Bekannte Namen aus der DB ------------------------------------------------

_NAMES_TTL_SECONDS = 300
_NAMES_RETRY_SECONDS = 30
_names_lock = threading.Lock()
_names_loading = threading.local()
_names_re = None
_names_loaded_at = 0.0


def _build_names_re(rows):
    """Eine kombinierte Regex aus allen Nutzernamen, längste Begriffe zuerst
    (sonst ersetzt der Nachname allein schon den Teil von "Vorname Nachname")."""
    terms = set()
    for first, last in rows:
        first, last = (first or "").strip(), (last or "").strip()
        if not last:
            continue
        if first:
            terms.add(f"{first} {last}")
            terms.add(f"{last}, {first}")
        if len(last) >= 3:
            terms.add(last)
    if not terms:
        return None
    alternatives = "|".join(re.escape(t).replace(r"\ ", r"\s+") for t in sorted(terms, key=len, reverse=True))
    return re.compile(r"(?<![\w-])(?:" + alternatives + r")(?![\w-])")


def _known_names_re():
    """Kompilierte Namens-Regex aus dem Cache, nach Ablauf der TTL neu aus der
    DB geladen. Ein Fehler dabei lässt die alte Liste stehen. Loggt die
    DB-Abfrage selbst (-> mask_text), liefert der Aufruf im selben Thread nur
    den Cache statt erneut zu laden."""
    global _names_re, _names_loaded_at
    if getattr(_names_loading, "active", False):
        return _names_re
    if time.monotonic() - _names_loaded_at < _NAMES_TTL_SECONDS:
        return _names_re
    with _names_lock:
        if time.monotonic() - _names_loaded_at < _NAMES_TTL_SECONDS:
            return _names_re
        _names_loading.active = True
        try:
            import db  # spät importieren: db -> models -> Engine braucht die geladene .env
            _names_re = _build_names_re(db.list_user_names())
            _names_loaded_at = time.monotonic()
        except Exception:  # noqa: BLE001 - Masking darf nie werfen
            # Nicht bei jedem Span/jeder Log-Zeile neu versuchen, aber deutlich
            # früher als nach der vollen TTL (z.B. DB beim Start noch nicht bereit).
            _names_loaded_at = time.monotonic() - _NAMES_TTL_SECONDS + _NAMES_RETRY_SECONDS
        finally:
            _names_loading.active = False
    return _names_re


def invalidate_known_names():
    """Nach Anlegen/Ändern eines Nutzers aufrufen, damit der neue Name sofort
    maskiert wird (nicht erst nach Ablauf der TTL)."""
    global _names_loaded_at
    _names_loaded_at = 0.0


# --- Öffentliche Funktionen ---------------------------------------------------

def mask_text(text, names=True):
    """Ersetzt personenbezogene Daten in text durch Platzhalter wie <NAME>.
    names=False lässt Namen stehen (z.B. Antworten des Assistenten auf eine
    erlaubte Personensuche, in denen der Name gerade die Antwort ist) und
    maskiert nur Kontaktdaten, Anschriften, Geburtsdaten usw."""
    if not text:
        return text
    names_re = _known_names_re() if names else None
    if names_re is not None:
        text = names_re.sub("<NAME>", text)
    text = _EMAIL_RE.sub("<E-MAIL>", text)
    text = _IBAN_RE.sub("<IBAN>", text)
    text = _ADDRESS_RE.sub("<ADRESSE>", text)
    text = _BIRTHDATE_RE.sub(r"\1<GEBURTSDATUM>", text)
    text = _IPV4_RE.sub(_mask_ipv4, text)
    text = _IPV6_CANDIDATE_RE.sub(_mask_ipv6, text)
    return _PHONE_RE.sub(_mask_phone, text)


def _mask_structure(value):
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, list):
        return [_mask_structure(v) for v in value]
    if isinstance(value, dict):
        return {k: _mask_structure(v) for k, v in value.items()}
    return value


def mask_value(value):
    """Maskiert einen Span-Attributwert: str, list/tuple von str. Strings mit
    JSON (so serialisiert Langfuse Input/Output, mit ensure_ascii=True - aus
    "Müller" wird dort M\\u00fcller, was keine Regex auf dem Rohtext findet)
    werden geparst, rekursiv maskiert und neu serialisiert."""
    if isinstance(value, (list, tuple)):
        return type(value)(mask_value(v) for v in value)
    if not isinstance(value, str):
        return value
    if value[:1] in ("{", "[", '"'):
        try:
            parsed = json.loads(value)
        except ValueError:
            pass
        else:
            masked = _mask_structure(parsed)
            return value if masked == parsed else json.dumps(masked, ensure_ascii=False)
    return mask_text(value)


_log_masking_installed = False


def install_log_masking():
    """Maskiert jede Log-Zeile aller Logger (auch werkzeug-Access-Logs und
    Bibliotheken) über die LogRecordFactory - unabhängig davon, wann welcher
    Handler angelegt wird. Nachricht wird dafür beim Erzeugen fertig
    formatiert (msg = Ergebnis, args = None). Tracebacks bleiben unverändert."""
    global _log_masking_installed
    if _log_masking_installed:
        return
    base_factory = logging.getLogRecordFactory()

    def factory(*args, **kwargs):
        record = base_factory(*args, **kwargs)
        try:
            record.msg = mask_text(record.getMessage())
            record.args = None
        except Exception:  # noqa: BLE001 - Logging darf nie an der Maskierung scheitern
            pass
        return record

    logging.setLogRecordFactory(factory)
    _log_masking_installed = True
