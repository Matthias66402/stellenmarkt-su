"""Quotas und Bot-Schutz für den KI-Assistenten auf der Startseite.

Der Assistent ist ohne Login erreichbar und kostet pro Anfrage ein Embedding
plus einen Chat-Call. Gezählt wird pro "Nutzergerät", d.h. getrennt je
Geräte-Schlüssel - Geräte-ID (im signierten Flask-Session-Cookie, gesetzt von
GET /api/assistant), Browser-Fingerprint (Header X-Client-Fingerprint) und bei
eingeloggten Nutzern zusätzlich die user_id. Es gilt jeweils der strengste
Schlüssel: Wer Cookies löscht, hängt weiter am Fingerprint fest.

Die IP ist bewusst KEIN Geräte-Schlüssel: Hinter NAT (Firma, Mobilfunk,
Docker-Desktop-Gateway) teilen sich viele Nutzer eine IP, ein Limit oder eine
Sperre auf der IP würde sie alle treffen. Die IP hat daher nur ein großzügiges
Sammellimit (Kostendeckel gegen Bots, die Cookies und Fingerprint ständig
wechseln) und wird nie gesperrt. Clients ganz ohne Geräte-ID und Fingerprint
(Bots) teilen sich pro IP ein eigenes, gedrosseltes Kontingent ("anon_ip").

Ablauf siehe check(). Alle Anfragen (auch abgelehnte) landen in der Tabelle
assistant_requests, Sperren in assistant_bans (models/assistant_guard.py).
"""
import math
import random
from dataclasses import dataclass
from datetime import timedelta

import db
from services import bot_signals

BURST_WINDOW = timedelta(minutes=1)
BURST_ANON = 3
BURST_USER = 10
DAILY_WINDOW = timedelta(hours=24)
DAILY_LIMIT = 100

# Sammellimit je IP über alle Geräte - nur Kostendeckel, muss deutlich über dem
# liegen, was mehrere echte Nutzer hinter einer IP gemeinsam erreichen.
IP_BURST = 30
IP_DAILY = 1000

# Verdächtige Clients (siehe services/bot_signals.py): harte Drossel.
SUSPICIOUS_BURST = 1
SUSPICIOUS_REJECT_WINDOW = timedelta(minutes=10)
SUSPICIOUS_REJECTS_FOR_BAN = 5

# "Hämmern": mehr als HAMMER_LIMIT Anfragen (inkl. abgelehnter) in HAMMER_WINDOW
# von einem Gerät -> Sperre dieses Geräts.
HAMMER_WINDOW = timedelta(seconds=10)
HAMMER_LIMIT = 10

BAN_DURATION = timedelta(hours=1)

# Anteil der Anfragen, die nebenbei alte Protokollzeilen/abgelaufene Sperren aufräumen.
_PURGE_PROBABILITY = 0.01

MSG_LIMIT = "Limit erreicht, bitte später erneut versuchen."
MSG_BANNED = "Zugriff vorübergehend gesperrt. Bitte später erneut versuchen."


@dataclass
class Decision:
    allowed: bool
    status: int = 200
    reason: str | None = None
    retry_after: int = 0
    message: str | None = None
    suspicious: tuple = ()


def _seconds(delta):
    return max(1, math.ceil(delta.total_seconds()))


def _limit_retry_after(keys, now, window, limit):
    """Prüft für jeden Schlüssel die erlaubten Anfragen im Fenster. Liegt
    mindestens ein Schlüssel am Limit, wird die längste Wartezeit (Sekunden,
    bis genug Anfragen aus dem Fenster gefallen sind) zurückgegeben, sonst None."""
    retry = None
    for kind, value in keys:
        times = db.assistant_request_times(kind, value, now - window, allowed=True)
        if len(times) >= limit:
            # Die (len - limit + 1)-älteste Anfrage muss aus dem Fenster fallen.
            wait = _seconds(times[len(times) - limit] + window - now)
            retry = wait if retry is None else max(retry, wait)
    return retry


def _ban(ban_keys, now, reason):
    db.create_assistant_bans(ban_keys, now + BAN_DURATION, reason)
    return _seconds(BAN_DURATION)


def _limit_message(reason, retry_after):
    if reason == "daily":
        return f"{MSG_LIMIT} Das Tageskontingent ist ausgeschöpft."
    minutes = math.ceil(retry_after / 60)
    if minutes <= 1:
        return f"{MSG_LIMIT} Nächste Anfrage in ca. {retry_after} Sekunden möglich."
    return f"{MSG_LIMIT} Nächste Anfrage in ca. {minutes} Minuten möglich."


def check(headers, method, remote_addr, session, logger=None):
    """Entscheidet, ob eine Assistenten-Anfrage an die KI weitergereicht wird.

    Reihenfolge: aktive Sperre des Geräts -> Hämmern (Sperre) -> Bot-Signale
    (harte Drossel, wiederholt -> Sperre) -> Burst-Limit -> Tagesquota ->
    IP-Sammellimit."""
    ip = bot_signals.client_ip(headers, remote_addr)
    device_id = session.get("device_id")
    fingerprint = headers.get("X-Client-Fingerprint", "").strip().lower()
    if not bot_signals.valid_fingerprint(fingerprint):
        fingerprint = None
    user_id = session.get("user_id")

    device_keys = []
    if device_id:
        device_keys.append(("dev", device_id))
    if fingerprint:
        device_keys.append(("fp", fingerprint))
    if user_id:
        device_keys.append(("user", user_id))
    # Ohne jeden Geräte-Schlüssel (kein Cookie, kein Fingerprint) zählt das
    # gemeinsame Kontingent aller geräte-losen Clients dieser IP.
    limit_keys = device_keys or [("anon_ip", ip)]
    # Gesperrt werden nur Geräte, nie IPs. Geräte-lose Clients werden nicht
    # gesperrt, sondern bleiben dauerhaft auf der Verdachts-Drossel.
    ban_keys = [f"{kind}:{value}" for kind, value in device_keys]

    now = db.db_now()
    if random.random() < _PURGE_PROBABILITY:
        db.purge_assistant_guard_data(now)

    def reject(request_id, status, reason, retry_after, message, suspicious=()):
        reason = reason[:200]
        if request_id is None:
            db.log_assistant_request(ip, device_id, fingerprint, user_id, allowed=False, reason=reason)
        else:
            db.update_assistant_request(request_id, allowed=False, reason=reason)
        if logger:
            logger.warning("KI-Assistent abgelehnt: %s (ip=%s, device=%s, user=%s)", reason, ip, device_id, user_id)
        return Decision(False, status, reason.split(":")[0], retry_after, message, tuple(suspicious))

    # 1. Aktive Sperre auf Gerät, Fingerprint oder Nutzer.
    ban = db.active_assistant_ban(ban_keys, now) if ban_keys else None
    if ban:
        until, ban_reason = ban
        return reject(None, 403, f"banned:{ban_reason}", _seconds(until - now), MSG_BANNED)

    request_id = db.log_assistant_request(ip, device_id, fingerprint, user_id, allowed=False, reason="pending")

    # 2. Hämmern: zählt alle Anfragen (auch abgelehnte) inkl. der aktuellen.
    if ban_keys:
        for kind, value in device_keys:
            if len(db.assistant_request_times(kind, value, now - HAMMER_WINDOW)) > HAMMER_LIMIT:
                retry_after = _ban(ban_keys, now, "hammer")
                return reject(request_id, 403, "hammer", retry_after, MSG_BANNED)

    # 3. Bot-Signale -> harte Drossel, bei wiederholtem Überschreiten Sperre.
    suspicious = bot_signals.evaluate(headers, method, device_id, fingerprint)
    if suspicious:
        retry_after = _limit_retry_after(limit_keys, now, BURST_WINDOW, SUSPICIOUS_BURST)
        if retry_after is not None:
            reason = "suspicious:" + ";".join(suspicious)
            if ban_keys:
                rejects = max(
                    len(db.assistant_request_times(kind, value, now - SUSPICIOUS_REJECT_WINDOW,
                                                   allowed=False, reason_prefix="suspicious"))
                    for kind, value in device_keys
                )
                # +1: die aktuelle Anfrage ist noch als "pending" protokolliert.
                if rejects + 1 >= SUSPICIOUS_REJECTS_FOR_BAN:
                    retry_after = _ban(ban_keys, now, reason)
                    return reject(request_id, 403, reason, retry_after, MSG_BANNED, suspicious)
            return reject(request_id, 429, reason, retry_after, _limit_message("suspicious", retry_after), suspicious)

    # 4. Burst-Limit pro Gerät.
    burst_limit = BURST_USER if user_id else BURST_ANON
    retry_after = _limit_retry_after(limit_keys, now, BURST_WINDOW, burst_limit)
    if retry_after is not None:
        return reject(request_id, 429, "burst", retry_after, _limit_message("burst", retry_after), suspicious)

    # 5. Tagesquota pro Gerät (rollierende 24 Stunden).
    retry_after = _limit_retry_after(limit_keys, now, DAILY_WINDOW, DAILY_LIMIT)
    if retry_after is not None:
        return reject(request_id, 429, "daily", retry_after, _limit_message("daily", retry_after), suspicious)

    # 6. Sammellimit der IP (Kostendeckel).
    for window, limit, reason in ((BURST_WINDOW, IP_BURST, "ip_burst"), (DAILY_WINDOW, IP_DAILY, "ip_daily")):
        retry_after = _limit_retry_after([("ip", ip)], now, window, limit)
        if retry_after is not None:
            message = _limit_message("daily" if reason == "ip_daily" else "burst", retry_after)
            return reject(request_id, 429, reason, retry_after, message, suspicious)

    note = ("suspicious_allowed:" + ";".join(suspicious))[:200] if suspicious else None
    db.update_assistant_request(request_id, allowed=True, reason=note)
    if suspicious and logger:
        logger.info("KI-Assistent verdächtig, aber im Drossel-Limit: %s (ip=%s)", ";".join(suspicious), ip)
    return Decision(True, suspicious=tuple(suspicious))
