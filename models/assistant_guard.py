from datetime import timedelta

from sqlalchemy import Boolean, Column, DateTime, Integer, String, delete, func, select

from models.base import Base, get_session


class AssistantRequest(Base):
    """Protokoll aller Anfragen an den KI-Assistenten (auch abgelehnter), Grundlage
    für Burst-/Tageslimits und Bot-Erkennung, siehe services/assistant_guard.py."""
    __tablename__ = "assistant_requests"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    ip = Column(String(64), nullable=False)
    device_id = Column(String(64))
    fingerprint = Column(String(64))
    user_id = Column(Integer)
    allowed = Column(Boolean, nullable=False, default=False)
    reason = Column(String(200))


class AssistantBan(Base):
    """Temporäre Sperre eines Schlüssels (z.B. 'ip:1.2.3.4', 'dev:<id>', 'fp:<hash>')."""
    __tablename__ = "assistant_bans"

    key = Column(String(100), primary_key=True)
    until = Column(DateTime, nullable=False)
    reason = Column(String(200))


# Schlüsselname -> Spalte in assistant_requests.
_KEY_COLUMNS = {
    "ip": AssistantRequest.ip,
    "dev": AssistantRequest.device_id,
    "fp": AssistantRequest.fingerprint,
    "user": AssistantRequest.user_id,
}


def log_assistant_request(ip, device_id, fingerprint, user_id, allowed=False, reason=None):
    with get_session() as session:
        entry = AssistantRequest(
            ip=ip, device_id=device_id, fingerprint=fingerprint, user_id=user_id,
            allowed=allowed, reason=reason,
        )
        session.add(entry)
        session.flush()
        return entry.id


def update_assistant_request(request_id, allowed, reason=None):
    with get_session() as session:
        entry = session.get(AssistantRequest, request_id)
        if entry is not None:
            entry.allowed = allowed
            entry.reason = reason


def assistant_request_times(kind, value, since, allowed=None, reason_prefix=None):
    """Zeitstempel (aufsteigend) der Anfragen eines Schlüssels seit `since`.
    allowed=None zählt alle, True/False nur erlaubte bzw. abgelehnte."""
    query = select(AssistantRequest.created_at).where(AssistantRequest.created_at >= since)
    if kind == "anon_ip":
        # Nur Anfragen dieser IP ganz ohne Geräte-ID und Fingerprint - so
        # teilen sich geräte-lose Clients (Bots) ein Kontingent, ohne echte
        # Browser hinter derselben IP (NAT, Docker-Gateway) mitzuzählen.
        query = query.where(
            AssistantRequest.ip == value,
            AssistantRequest.device_id.is_(None),
            AssistantRequest.fingerprint.is_(None),
        )
    else:
        query = query.where(_KEY_COLUMNS[kind] == value)
    if allowed is not None:
        query = query.where(AssistantRequest.allowed == allowed)
    if reason_prefix is not None:
        query = query.where(AssistantRequest.reason.like(f"{reason_prefix}%"))
    with get_session() as session:
        return list(session.scalars(query.order_by(AssistantRequest.created_at)))


def active_assistant_ban(keys, now):
    """Spätest auslaufende aktive Sperre unter den Schlüsseln als (until, reason) oder None."""
    with get_session() as session:
        ban = session.scalars(
            select(AssistantBan)
            .where(AssistantBan.key.in_(keys), AssistantBan.until > now)
            .order_by(AssistantBan.until.desc())
        ).first()
        return (ban.until, ban.reason) if ban else None


def create_assistant_bans(keys, until, reason):
    with get_session() as session:
        for key in keys:
            ban = session.get(AssistantBan, key)
            if ban is None:
                session.add(AssistantBan(key=key, until=until, reason=reason))
            elif ban.until < until:
                ban.until = until
                ban.reason = reason


# Aufbewahrung der Anfrage-Protokolle (IP, Geräte-ID, Fingerprint) - so in der
# Datenschutzerklärung genannt; muss über dem längsten Zählfenster (24 h) liegen.
GUARD_LOG_RETENTION = timedelta(days=2)


def purge_assistant_guard_data(now, keep=GUARD_LOG_RETENTION):
    """Alte Anfrage-Protokolle und abgelaufene Sperren löschen; gibt die Zahl
    gelöschter Protokolle zurück. Läuft nebenbei in check() und täglich aus
    services/retention.py (sonst blieben Protokolle liegen, solange niemand
    den Assistenten nutzt)."""
    with get_session() as session:
        deleted = session.execute(delete(AssistantRequest).where(AssistantRequest.created_at < now - keep)).rowcount
        session.execute(delete(AssistantBan).where(AssistantBan.until < now))
        return deleted


def db_now():
    """Aktuelle DB-Zeit ohne Zeitzone - dieselbe Uhr/Darstellung wie der
    server_default von created_at (TIMESTAMP-Spalte), damit Zeitfenster nicht
    von App- vs. DB-Uhr abhängen."""
    with get_session() as session:
        return session.scalar(select(func.localtimestamp()))
