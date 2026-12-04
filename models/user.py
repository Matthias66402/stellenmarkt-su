from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, false, func, select

from models.base import Base, get_session, to_dict

# Erlaubte Werte für users.role. Weitere Rollen können hier einfach ergänzt
# werden; der CHECK-Constraint (db/db_init.py) wird bei jedem Start abgeglichen.
ROLES = ["user", "customer", "admin"]
DEFAULT_ROLE = "user"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    short_name = Column(String(50), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    zip = Column(String(10))
    city = Column(String(100))
    customer_id = Column(Integer, ForeignKey("customers.id"))
    # Einwilligung, für Stellenanbieter sichtbar zu sein (Kandidatenlisten,
    # Personensuche, Nutzerprofil) - Standard nein, siehe visible_candidate_ids().
    visible_to_employers = Column(Boolean, nullable=False, server_default=false())
    visible_consent_at = Column(DateTime)
    # Bestätigte Version der Gebrauchsanweisung (services/operator_instructions.py)
    instructions_ack_version = Column(Integer)
    instructions_ack_at = Column(DateTime)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())


def visible_candidate_ids():
    """Subquery der Nutzer, die Stellenanbietern angezeigt werden dürfen:
    Rolle 'user' mit Einwilligung. Alle Abfragen, die Stellenanbietern
    Personen zeigen oder zählen (find_matching_resumes, job_match_counts,
    count_active_matches, Filter 'mit passenden Kandidat:innen'), schränken
    damit ein - ohne Einwilligung taucht niemand auf, auch nicht für Admins
    im Matching (Datenschutz durch Voreinstellung, DSGVO Art. 25)."""
    return select(User.id).where(User.role == "user", User.visible_to_employers.is_(True))


def set_visible_to_employers(user_id, visible):
    """Einwilligung erteilen (Zeitpunkt wird gespeichert) oder widerrufen."""
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        user.visible_to_employers = bool(visible)
        user.visible_consent_at = func.current_timestamp() if visible else None


def acknowledge_instructions(user_id, version):
    """Bestätigung der Gebrauchsanweisung (Version und Zeitpunkt) speichern."""
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        user.instructions_ack_version = version
        user.instructions_ack_at = func.current_timestamp()


def list_users(visible_candidates_only=False):
    """visible_candidates_only: nur Nutzer aus visible_candidate_ids() (Sicht
    der Stellenanbieter auf die Nutzerliste)."""
    with get_session() as session:
        stmt = select(User).order_by(User.last_name, User.first_name)
        if visible_candidates_only:
            stmt = stmt.where(User.id.in_(visible_candidate_ids()))
        return [to_dict(u) for u in session.scalars(stmt).all()]


def list_customer_accounts(customer_id):
    """Konten (Rolle 'customer') eines Stellenanbieters, für die Admin-Ansicht
    der Firma (Stand der Anleitung zum KI-Matching je Konto)."""
    with get_session() as session:
        stmt = (select(User).where(User.customer_id == customer_id, User.role == "customer")
                .order_by(User.last_name, User.first_name))
        return [to_dict(u) for u in session.scalars(stmt).all()]


def list_user_names():
    """(first_name, last_name) aller Nutzer - Ersetzungsliste für die Maskierung
    personenbezogener Daten (services/pii_masking.py)."""
    with get_session() as session:
        return [tuple(row) for row in session.execute(select(User.first_name, User.last_name)).all()]


def get_user(user_id):
    with get_session() as session:
        return to_dict(session.get(User, user_id))


def get_user_by_email(email):
    with get_session() as session:
        return to_dict(session.scalar(select(User).where(User.email == email)))


def create_user(first_name, last_name, short_name, email, password_hash, role=DEFAULT_ROLE, zip_code=None, city=None, customer_id=None):
    with get_session() as session:
        session.add(User(
            first_name=first_name, last_name=last_name, short_name=short_name, email=email,
            password_hash=password_hash, role=role, zip=zip_code, city=city, customer_id=customer_id,
        ))


def update_user(user_id, first_name, last_name, short_name, email, role, password_hash=None, zip_code=None, city=None, customer_id=None):
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        user.first_name = first_name
        user.last_name = last_name
        user.short_name = short_name
        user.email = email
        user.role = role
        if password_hash:
            user.password_hash = password_hash
        user.zip = zip_code
        user.city = city
        user.customer_id = customer_id


def update_user_role(user_id, role, customer_id=None):
    """Nur Rolle (und die daran hängende Stellenanbieter-Zuordnung) ändern - für
    Admins, die fremde Nutzer bearbeiten; alle übrigen Felder bleiben unberührt."""
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        user.role = role
        user.customer_id = customer_id
