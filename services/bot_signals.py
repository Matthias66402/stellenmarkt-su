"""Bot-Signale für den öffentlichen KI-Assistenten (siehe services/assistant_guard.py).

Bewusst als reine Funktionen auf Header-/Session-Werten, damit sie ohne
laufenden Server testbar sind. TLS-Daten liefert nur der HAProxy-Container
(proxy/haproxy.cfg) - und auch nur dann werden sie ausgewertet, wenn die
Anfrage nachweislich über ihn kam (X-Proxy-Secret). Direkt an Flask (:5003)
geschickte X-TLS-*/X-Forwarded-For-Header werden ignoriert.
"""
import hmac
import os
import re

_FINGERPRINT_RE = re.compile(r"^[0-9a-f]{64}$")
_CHROMIUM_VERSION_RE = re.compile(r"(?:Chrome|Chromium|Edg|OPR)/(\d+)")
_NONBROWSER_UA_RE = re.compile(
    r"curl|wget|python|httpx|aiohttp|go-http-client|java/|okhttp|libwww|node-fetch|axios|"
    r"postman|insomnia|scrapy|headless|phantomjs|bot|spider|crawler",
    re.IGNORECASE,
)

# TLS-Extension 28 = record_size_limit: schickt Firefox seit v65 immer mit,
# OpenSSL-basierte Clients (Python, curl) standardmäßig nicht.
_EXT_RECORD_SIZE_LIMIT = 28
_FIREFOX_MIN_EXTENSIONS = 12


def _proxy_secret():
    return os.environ.get("PROXY_SHARED_SECRET", "")


def via_trusted_proxy(headers):
    """True, wenn die Anfrage über den eigenen TLS-Proxy kam (geteiltes Geheimnis)."""
    secret = _proxy_secret()
    sent = headers.get("X-Proxy-Secret", "")
    return bool(secret) and hmac.compare_digest(sent.encode(), secret.encode())


def client_ip(headers, remote_addr):
    """Echte Client-IP: hinter dem eigenen Proxy der letzte X-Forwarded-For-
    Eintrag (den hat HAProxy selbst angehängt - alles davor kann der Client
    frei erfinden), sonst die Gegenstelle der TCP-Verbindung."""
    if via_trusted_proxy(headers):
        forwarded = [part.strip() for part in headers.get("X-Forwarded-For", "").split(",") if part.strip()]
        if forwarded:
            return forwarded[-1]
    return remote_addr or "unknown"


def ua_family(user_agent):
    """Grobe Browser-Familie laut User-Agent: chromium, firefox, safari, nonbrowser, other."""
    ua = user_agent or ""
    if not ua or _NONBROWSER_UA_RE.search(ua) or not ua.startswith("Mozilla/"):
        return "nonbrowser"
    if "Firefox/" in ua:
        return "firefox"
    if _CHROMIUM_VERSION_RE.search(ua):
        return "chromium"
    if "Safari/" in ua and "Version/" in ua:
        return "safari"
    return "other"


def _parse_dec_list(value):
    """'4865-4866-4867' -> [4865, 4866, 4867] (HAProxy be2dec-Format)."""
    result = []
    for part in (value or "").split("-"):
        part = part.strip()
        if part.isdigit():
            result.append(int(part))
    return result


def _is_grease(value):
    # GREASE-Werte (RFC 8701): 0x0a0a, 0x1a1a, ..., 0xfafa.
    return (value & 0x0F0F) == 0x0A0A and (value >> 8) == (value & 0xFF)


def tls_mismatch(family, headers):
    """Prüft den vom Proxy gelieferten ClientHello gegen die UA-Familie. Gibt
    eine Kurzbegründung zurück oder None, wenn alles plausibel ist bzw. keine
    TLS-Daten vorliegen."""
    ciphers = _parse_dec_list(headers.get("X-TLS-Ciphers-Raw"))
    extensions = _parse_dec_list(headers.get("X-TLS-Ext-Raw"))
    if not ciphers and not extensions:
        return None
    has_grease = any(_is_grease(v) for v in ciphers + extensions)
    alpn = (headers.get("X-TLS-ALPN") or "").strip()

    if family in ("chromium", "safari") and not has_grease:
        return f"tls_mismatch:{family}_without_grease"
    if family == "chromium" and alpn != "h2":
        return "tls_mismatch:chromium_without_h2"
    if family == "firefox":
        real_extensions = [e for e in extensions if not _is_grease(e)]
        if _EXT_RECORD_SIZE_LIMIT not in real_extensions or len(real_extensions) < _FIREFOX_MIN_EXTENSIONS:
            return "tls_mismatch:firefox_profile"
    return None


def header_mismatch(family, headers, method):
    """Echte Browser schicken bei fetch() bestimmte Header immer mit - fehlen
    mehrere davon, ist der Browser-User-Agent sehr wahrscheinlich vorgetäuscht."""
    if family not in ("chromium", "firefox", "safari"):
        return None
    missing = []
    # Sec-Fetch-* zählt nur einfach: ältere Safari-Versionen (< 16.4) kennen sie noch nicht.
    if not headers.get("Sec-Fetch-Mode") or not headers.get("Sec-Fetch-Site"):
        missing.append("Sec-Fetch-*")
    if not headers.get("Accept-Language"):
        missing.append("Accept-Language")
    if method == "POST" and not headers.get("Origin"):
        missing.append("Origin")
    if family == "chromium":
        match = _CHROMIUM_VERSION_RE.search(headers.get("User-Agent", ""))
        if match and int(match.group(1)) >= 90 and not headers.get("Sec-CH-UA"):
            missing.append("Sec-CH-UA")
    if len(missing) >= 2:
        return "header_mismatch:" + ",".join(missing)
    return None


def valid_fingerprint(value):
    return bool(value) and bool(_FINGERPRINT_RE.match(value))


def evaluate(headers, method, device_id, fingerprint):
    """Liste aller Verdachtsgründe (leer = unauffällig)."""
    reasons = []
    family = ua_family(headers.get("User-Agent"))
    if family == "nonbrowser":
        reasons.append("nonbrowser_ua")
    if via_trusted_proxy(headers):
        mismatch = tls_mismatch(family, headers)
        if mismatch:
            reasons.append(mismatch)
    mismatch = header_mismatch(family, headers, method)
    if mismatch:
        reasons.append(mismatch)
    if not device_id:
        reasons.append("no_device_cookie")
    if not valid_fingerprint(fingerprint):
        reasons.append("no_fingerprint")
    return reasons
