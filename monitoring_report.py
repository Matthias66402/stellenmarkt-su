"""Monatlicher Bericht zur Beobachtung des Matchings im Betrieb (KI-Verordnung
Art. 72; docs/compliance/post-market-monitoring.md, risikomanagement.md M4).

Wertet aus:
- KI-Protokoll (ai_decision_log): Nutzung je Funktion und Rolle,
  Kandidatenlisten der Stellenanbieter, Werte der gezeigten Personen,
  Injection-Verdacht
- Zugriffsprotokoll (access_log): Profile und Lebensläufe, die
  Stellenanbieter zu einer Stelle geöffnet haben
- Prüfanträge (review_requests): neue, offene, überfällige, Ergebnisse der im
  Zeitraum erledigten (bestätigt / trifft nicht zu / Fehler im System)

Maßnahme M4 (Automatisierungsgläubigkeit): Je Person, die ein Stellenanbieter
in einer Kandidatenliste gesehen hat, wird gezählt, ob er die Begründung
("Warum passt das?") oder Profil bzw. Lebenslauf geöffnet hat. Ein niedriger
Anteil heißt nicht, dass ungeprüft entschieden wurde (Kontakt und Entscheidung
liegen außerhalb der Plattform) - er ist ein Anlass, nachzufragen.

Nur Zahlen und IDs, keine Namen. Aufruf (Admin, im Container):
    docker compose exec app python monitoring_report.py [--days 30] [--check-model] [--json]
Exit-Code 1, wenn eine Warnschwelle überschritten ist.
"""
import argparse
import json
import os
import statistics
import sys
from collections import Counter
from datetime import datetime, timedelta

from dotenv import load_dotenv

load_dotenv()

import db  # noqa: E402
from models.base import MIN_MATCH_SIMILARITY  # noqa: E402

# Warnschwellen (post-market-monitoring.md Abschnitt 3)
MIN_PAIRS_FOR_RATE = 20          # erst ab so vielen gezeigten Personen ist ein Anteil aussagekräftig
MIN_REVIEW_RATE = 0.25           # Anteil gezeigter Personen mit Begründung oder geöffnetem Profil
REVIEW_REQUEST_DEADLINE_DAYS = 30  # Antwort auf Prüfanträge (vgl. DSGVO Art. 12 Abs. 3)
NEAR_THRESHOLD = 0.03            # "knapp über der Schwelle": Wert < Schwelle + 0,03
MAX_NEAR_THRESHOLD_SHARE = 0.5   # mehr als die Hälfte knapp darüber: Schwelle/Daten prüfen


def summarize(decisions, accesses, reviews, now, since, threshold=MIN_MATCH_SIMILARITY):
    """Kennzahlen und Warnungen aus Protokollzeilen (dicts wie aus der DB).
    decisions/accesses: Einträge ab since; reviews: alle Prüfanträge."""
    usage = Counter((d["function"], d["actor_role"] or "anonym") for d in decisions)

    # Kandidatenlisten der Stellenanbieter: gezeigte Paare (Firma, Stelle, Person)
    shown, scores = {}, []
    customers = set()
    for d in decisions:
        if d["function"] != "matching_resumes" or d["actor_role"] != "customer":
            continue
        customers.add(d["actor_customer_id"])
        for r in d["results"] or []:
            key = (d["actor_customer_id"], d["job_id"], r.get("user_id"))
            if key not in shown:
                shown[key] = r.get("score")
                if r.get("score") is not None:
                    scores.append(float(r["score"]))
    explained = {(d["actor_customer_id"], d["job_id"], r.get("user_id"))
                 for d in decisions if d["function"] == "match_explanation" and d["actor_role"] == "customer"
                 for r in (d["results"] or [])}
    opened = {(a["actor_customer_id"], a["job_id"], a["subject_user_id"])
              for a in accesses if a["actor_role"] == "customer"}
    pairs = len(shown)
    with_explanation = sum(1 for k in shown if k in explained)
    with_profile = sum(1 for k in shown if k in opened)
    reviewed = sum(1 for k in shown if k in explained or k in opened)
    near = sum(1 for s in scores if s < threshold + NEAR_THRESHOLD)

    open_reviews = [r for r in reviews if r["status"] == "open"]
    overdue = [r for r in open_reviews if r["created_at"] < now - timedelta(days=REVIEW_REQUEST_DEADLINE_DAYS)]
    injections = [d for d in decisions if d["function"] == "injection_suspected"]
    handled = [r for r in reviews if r["status"] == "done" and r.get("handled_at") and r["handled_at"] >= since]
    outcomes = Counter(r.get("outcome") or "ohne" for r in handled)

    report = {
        "zeitraum": [since.isoformat(timespec="minutes"), now.isoformat(timespec="minutes")],
        "schwelle": threshold,
        "nutzung": {f"{f} ({role})": n for (f, role), n in sorted(usage.items())},
        "stellenanbieter_mit_kandidatenlisten": len(customers),
        "m4_gezeigte_personen": pairs,
        "m4_mit_begruendung": with_explanation,
        "m4_mit_profil_oder_lebenslauf": with_profile,
        "m4_mit_pruefung": reviewed,
        "m4_anteil_pruefung": round(reviewed / pairs, 3) if pairs else None,
        "werte_median": round(statistics.median(scores), 3) if scores else None,
        "werte_knapp_ueber_schwelle": near,
        "pruefantraege_neu": sum(1 for r in reviews if r["created_at"] >= since),
        "pruefantraege_offen": len(open_reviews),
        "pruefantraege_ueberfaellig": [r["id"] for r in overdue],
        "pruefantraege_ergebnisse": dict(sorted(outcomes.items())),
        "pruefantraege_fehler_im_system": [r["id"] for r in handled if r.get("outcome") == "system_error"],
        "injection_verdacht": len(injections),
        "matching_angehalten": os.environ.get("MATCHING_PAUSED", "0") == "1",
    }

    warnings = []
    if pairs >= MIN_PAIRS_FOR_RATE and reviewed / pairs < MIN_REVIEW_RATE:
        warnings.append(f"M4: nur {reviewed} von {pairs} gezeigten Personen mit Begründung oder geöffnetem Profil "
                        f"(< {MIN_REVIEW_RATE:.0%}) - bei Stellenanbietern nachfragen, Hinweise prüfen")
    if scores and near / len(scores) > MAX_NEAR_THRESHOLD_SHARE:
        warnings.append(f"{near} von {len(scores)} gezeigten Werten knapp über der Schwelle - Schwelle mit "
                        f"eval_matching.py prüfen")
    if overdue:
        warnings.append(f"{len(overdue)} Prüfantrag/-anträge länger als {REVIEW_REQUEST_DEADLINE_DAYS} Tage offen")
    if report["pruefantraege_fehler_im_system"]:
        warnings.append(f"Prüfantrag/-anträge {report['pruefantraege_fehler_im_system']} mit Ergebnis "
                        f"'Fehler im System' - Ursache klären, Matching anhalten erwägen "
                        f"(menschliche-aufsicht.md Abschnitt 3)")
    if injections:
        warnings.append(f"{len(injections)} Verdacht/Verdachtsfälle auf eingeschleuste Anweisungen - "
                        f"Einträge im KI-Protokoll ansehen")
    if report["matching_angehalten"]:
        warnings.append("Matching ist angehalten (MATCHING_PAUSED=1)")
    report["warnungen"] = warnings
    return report


def _load(since):
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT function, actor_role, actor_customer_id, job_id, resume_id, results "
                        "FROM ai_decision_log WHERE created_at >= %s", (since,))
            decisions = cur.fetchall()
            cur.execute("SELECT actor_role, actor_customer_id, job_id, subject_user_id "
                        "FROM access_log WHERE created_at >= %s", (since,))
            accesses = cur.fetchall()
            cur.execute("SELECT id, created_at, status, handled_at, outcome FROM review_requests")
            reviews = cur.fetchall()
        return decisions, accesses, reviews
    finally:
        conn.close()


def _model_check():
    from services.ai_clients import openai_client
    from services.match_profile_service import PROFILE_MODEL
    from services.model_versions import release_check
    return [{"modell": m, "stand": resolved, "abweichung": drift}
            for m, resolved, drift in release_check(openai_client, [PROFILE_MODEL])]


def _print(report):
    print(f"Beobachtung im Betrieb, {report['zeitraum'][0]} bis {report['zeitraum'][1]} "
          f"(Schwelle {report['schwelle']})\n")
    print("Nutzung (Einträge im KI-Protokoll):")
    for key, n in report["nutzung"].items():
        print(f"  {key:40} {n}")
    print(f"\nStellenanbieter mit Kandidatenlisten: {report['stellenanbieter_mit_kandidatenlisten']}")
    rate = report["m4_anteil_pruefung"]
    print(f"M4 gezeigte Personen: {report['m4_gezeigte_personen']}, mit Begründung {report['m4_mit_begruendung']}, "
          f"mit Profil/Lebenslauf {report['m4_mit_profil_oder_lebenslauf']}, geprüft insgesamt "
          f"{report['m4_mit_pruefung']}" + (f" ({rate:.0%})" if rate is not None else ""))
    print(f"Werte gezeigter Personen: Median {report['werte_median']}, knapp über der Schwelle "
          f"{report['werte_knapp_ueber_schwelle']}")
    print(f"Prüfanträge: neu {report['pruefantraege_neu']}, offen {report['pruefantraege_offen']}, "
          f"überfällig {len(report['pruefantraege_ueberfaellig'])}")
    results = ", ".join(f"{k} {n}" for k, n in report["pruefantraege_ergebnisse"].items())
    print(f"Prüfanträge erledigt im Zeitraum: {results or 'keine'}")
    print(f"Injection-Verdacht: {report['injection_verdacht']}")
    for check in report.get("modellstand", []):
        print(f"Modellstand {check['modell']}: {check['stand']}" + ("  ABWEICHUNG" if check["abweichung"] else ""))
    print()
    if report["warnungen"]:
        print("WARNUNGEN:")
        for w in report["warnungen"]:
            print(f"  - {w}")
    else:
        print("Keine Warnungen.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--check-model", action="store_true", help="Modellstand prüfen (1 KI-Aufruf)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    now = datetime.now()
    since = now - timedelta(days=args.days)
    report = summarize(*_load(since), now=now, since=since)
    if args.check_model:
        report["modellstand"] = _model_check()
        for check in report["modellstand"]:
            if check["abweichung"]:
                report["warnungen"].append(f"Modellstand: {check['abweichung']}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print(report)
    return 1 if report["warnungen"] else 0


if __name__ == "__main__":
    sys.exit(main())
