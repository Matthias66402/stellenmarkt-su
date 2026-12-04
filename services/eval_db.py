"""Eigene Datenbank für Auswertungen (docs/compliance/daten-governance.md,
datenschutzerklaerung.md P5, Entscheidung 04.12.2026): eval_matching.py und
backfill_embeddings.py --eval lesen und schreiben nur dort, nie in der
Datenbank des Betriebs. Sie enthält eine anonymisierte Kopie der erfundenen
Testdaten der Testphase (create_eval_db.py) und künftig weitere synthetische
Texte.

Name: EVAL_DB_NAME, sonst <DB_NAME>_eval. db.get_connection() liest DB_NAME
bei jedem Aufruf, deshalb genügt es, die Variable für diesen Prozess
umzustellen."""
import os

_live_db_name = None


def live_db_name():
    """Name der Betriebsdatenbank, auch nachdem use_eval_db() umgestellt hat."""
    return _live_db_name or os.environ["DB_NAME"]


def eval_db_name():
    name = (os.environ.get("EVAL_DB_NAME") or "").strip()
    return name or f"{live_db_name()}_eval"


def use_eval_db():
    """Stellt db.get_connection() dieses Prozesses auf die Auswertungs-DB um.
    Mehrfacher Aufruf ist unschädlich. Bricht ab, wenn beide Namen gleich sind -
    dann liefe die Auswertung auf den Daten des Betriebs."""
    global _live_db_name
    if _live_db_name is None:
        _live_db_name = os.environ["DB_NAME"]
    name = eval_db_name()
    if name == _live_db_name:
        raise SystemExit(f"EVAL_DB_NAME ({name}) ist die Datenbank des Betriebs - "
                         "Auswertungen laufen nur auf einer eigenen Datenbank.")
    os.environ["DB_NAME"] = name
    return name
