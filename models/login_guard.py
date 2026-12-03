from datetime import timedelta

from sqlalchemy import Column, DateTime, Integer, String, delete, func, select

from models.base import Base, get_session

# Fehlversuche werden nur so lange aufbewahrt (Datensparsamkeit, die IP ist
# personenbezogen) - deutlich länger als das Zählfenster der Login-Bremse.
LOGIN_FAILURE_RETENTION = timedelta(days=1)


class LoginFailure(Base):
    """Fehlgeschlagene Anmeldung, Grundlage der Login-Bremse
    (services/login_guard.py). Statt der E-Mail steht ein HMAC darin."""
    __tablename__ = "login_failures"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    account_key = Column(String(64), nullable=False)
    ip = Column(String(64), nullable=False)


_KEY_COLUMNS = {"account": LoginFailure.account_key, "ip": LoginFailure.ip}


def _delete_expired(session):
    return session.execute(delete(LoginFailure).where(
        LoginFailure.created_at < func.localtimestamp() - LOGIN_FAILURE_RETENTION)).rowcount


def record_login_failure(account_key, ip):
    """Fehlversuch speichern und dabei alte Einträge löschen."""
    with get_session() as session:
        session.add(LoginFailure(account_key=account_key, ip=ip))
        _delete_expired(session)


def purge_login_failures():
    """Abgelaufene Fehlversuche löschen - täglich aus services/retention.py,
    damit die Frist auch gilt, wenn niemand mehr falsch einloggt."""
    with get_session() as session:
        return _delete_expired(session)


def login_failure_times(kind, value, since):
    """Zeitpunkte der Fehlversuche für einen Schlüssel ('account' oder 'ip')
    seit since, aufsteigend sortiert."""
    column = _KEY_COLUMNS[kind]
    with get_session() as session:
        stmt = (select(LoginFailure.created_at)
                .where(column == value, LoginFailure.created_at >= since)
                .order_by(LoginFailure.created_at))
        return list(session.scalars(stmt).all())


def clear_login_failures(account_key):
    """Nach erfolgreicher Anmeldung: Fehlversuche dieses Kontos verwerfen."""
    with get_session() as session:
        session.execute(delete(LoginFailure).where(LoginFailure.account_key == account_key))
