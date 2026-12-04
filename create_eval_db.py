"""Legt die Datenbank für Auswertungen an (services/eval_db.py,
docs/compliance/daten-governance.md): gleiches Schema wie der Betrieb
(db.init_db), dazu eine anonymisierte Kopie der Testdaten aus DB_NAME:
- Stellen und allgemeine Lebensläufe, die nicht gelöscht sind, mit Profil und
  Embedding (die IDs bleiben, eval/matching_labels.json verweist darauf)
- Texte mit services.pii_masking.mask_text: Namen, E-Mail, Telefon, Anschrift,
  Geburtsdatum werden Platzhalter; keine Dateien (document_link leer)
- Personen nur als "Testperson <id>" mit example.invalid-Adresse, ohne
  Passwort, Ort und Firma

Nur im Entwicklungsmodus (FLASK_DEBUG=1): Die Quelle sind die erfundenen
Daten der Testphase. Im Betrieb wird die Auswertungs-DB nie aus der
Betriebsdatenbank befüllt.
    docker compose exec app python create_eval_db.py [--replace]
"""
import argparse
import os
import sys

from dotenv import load_dotenv

load_dotenv()

from psycopg2 import sql  # noqa: E402
from psycopg2.extras import Json, execute_values  # noqa: E402

import db  # noqa: E402
from services import eval_db  # noqa: E402
from services.pii_masking import mask_text  # noqa: E402

PLACEHOLDER_PASSWORD_HASH = "!"  # kein gültiger Hash - Anmeldung unmöglich


def _columns(conn, table):
    with conn.cursor() as cur:
        cur.execute("""SELECT column_name, data_type FROM information_schema.columns
                       WHERE table_schema = current_schema() AND table_name = %s""", (table,))
        return {r["column_name"]: r["data_type"] for r in cur.fetchall()}


def _read_source(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM jobs WHERE NOT deleted ORDER BY id")
        jobs = cur.fetchall()
        cur.execute("SELECT * FROM resumes WHERE NOT deleted AND target_job_id IS NULL ORDER BY id")
        resumes = cur.fetchall()
        cur.execute("SELECT * FROM customers WHERE id = ANY(%s) ORDER BY id",
                    (sorted({j["customer_id"] for j in jobs}),))
        customers = cur.fetchall()
        cur.execute("SELECT id, role FROM users WHERE id = ANY(%s) ORDER BY id",
                    (sorted({r["user_id"] for r in resumes}),))
        users = cur.fetchall()
    return jobs, resumes, customers, users


def anonymize(jobs, resumes, customers, users):
    """Ersetzt alles Personenbezogene; mask_text kennt die Namen aus DB_NAME,
    muss also vor dem Umstellen auf die Auswertungs-DB laufen."""
    for row in jobs:
        row["content"] = mask_text(row["content"])
        row["document_link"] = None
    for row in resumes:
        row["content"] = mask_text(row["content"])
        row["document_link"] = None
    for row in customers:
        row.update(company_name=f"Testfirma {row['id']}", street="Teststraße",
                   street_number="1", zip="00000", city="Teststadt")
    persons = [{"id": u["id"], "first_name": "Testperson", "last_name": str(u["id"]),
                "short_name": f"T{u['id']}", "email": f"testperson{u['id']}@example.invalid",
                "password_hash": PLACEHOLDER_PASSWORD_HASH, "role": "user"} for u in users]
    return jobs, resumes, customers, persons


def _insert(conn, table, rows):
    if not rows:
        return
    types = _columns(conn, table)
    cols = [c for c in rows[0] if c in types]
    values = [[Json(r[c]) if types[c] in ("json", "jsonb") and r[c] is not None else r[c] for c in cols]
              for r in rows]
    with conn.cursor() as cur:
        execute_values(cur, sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, cols))).as_string(cur), values)
        cur.execute(sql.SQL("SELECT setval(pg_get_serial_sequence(%s, 'id'), (SELECT max(id) FROM {}))")
                    .format(sql.Identifier(table)), (table,))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--replace", action="store_true", help="vorhandene Auswertungs-DB ersetzen")
    args = parser.parse_args(argv)

    if os.environ.get("FLASK_DEBUG", "0") != "1":
        sys.exit("Nur im Entwicklungsmodus (FLASK_DEBUG=1): Im Betrieb wird die "
                 "Auswertungs-DB nicht aus der Betriebsdatenbank befüllt.")
    source, target = eval_db.live_db_name(), eval_db.eval_db_name()
    if source == target:
        sys.exit(f"EVAL_DB_NAME ({target}) ist gleich DB_NAME.")

    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target,))
            if cur.fetchone():
                if not args.replace:
                    sys.exit(f"{target} existiert schon - mit --replace neu anlegen.")
                cur.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(target)))
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target)))
        rows = anonymize(*_read_source(conn))
    finally:
        conn.close()

    eval_db.use_eval_db()
    db.init_db()
    conn = db.get_connection()
    try:
        jobs, resumes, customers, persons = rows
        for table, data in (("customers", customers), ("users", persons), ("jobs", jobs), ("resumes", resumes)):
            _insert(conn, table, data)
            print(f"{table}: {len(data)}")
        with conn.cursor() as cur:
            cur.execute("INSERT INTO user_activity (user_id) SELECT id FROM users ON CONFLICT (user_id) DO NOTHING")
    finally:
        conn.close()
    print(f"Auswertungs-DB {target} angelegt (Quelle {source}, anonymisiert).")


if __name__ == "__main__":
    main()
