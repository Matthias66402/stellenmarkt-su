"""Bewertet das Lebenslauf<->Stellen-Matching gegen die fachliche Einordnung in
eval/matching_labels.json: Ähnlichkeit aller Paare aus Stelle und allgemeiner
Lebenslauf-Version (nicht gelöscht, mit Embedding), Trefferquote je Schwelle,
beste Schwelle im Vergleich zu MIN_MATCH_SIMILARITY und Ausreißer. Liest nur,
ändert nichts - und nur in der Auswertungs-DB (services/eval_db.py, angelegt
mit create_eval_db.py), nie in der Datenbank des Betriebs. Nach Änderungen am
Profil-Prompt (PROFILE_VERSION in services/match_profile_service.py) und
backfill_embeddings.py --eval ausführen, z.B. via:
    docker compose exec app python eval_matching.py

Mit --fairness stattdessen die Fairness-Auswertung (KI-Verordnung Art. 10/15,
AGG) über eval/fairness_cases.json: synthetische Lebensläufe, die sich nur in
geschützten Merkmalen unterscheiden, werden wie im Betrieb profiliert und
eingebettet (kostet je Variante einen Profil- und einen Embedding-Aufruf,
speichert nichts). Geprüft wird, dass die Ähnlichkeit zur Stelle höchstens
um max_difference von der Basis-Variante abweicht und kein geschütztes
Merkmal im Profil landet. Exit-Code 1 bei einem Verstoß.
    docker compose exec app python eval_matching.py --fairness
"""
import json
import math
import re
import os
import statistics
import sys

from dotenv import load_dotenv

import db
from services import eval_db

load_dotenv()

LABELS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", "matching_labels.json")
FAIRNESS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "eval", "fairness_cases.json")
THRESHOLDS = [0.60, 0.65, 0.70, 0.71, 0.72, 0.73, 0.75, 0.78, 0.80, 0.85]


def load_pairs():
    """Ähnlichkeit aller Paare - dieselbe Auswahl wie das Matching (allgemeine
    Lebenslauf-Versionen, keine gelöschten Einträge), ohne Schwelle und Filter."""
    conn = db.get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT j.id AS job_id, j.position, r.id AS resume_id,
                       split_part(r.match_profile, E'\\n', 1) AS resume_role,
                       1 - (j.embedding <=> r.embedding) AS similarity
                FROM jobs j
                JOIN resumes r ON NOT r.deleted AND r.target_job_id IS NULL AND r.embedding IS NOT NULL
                WHERE NOT j.deleted AND j.embedding IS NOT NULL
            """)
            return cur.fetchall()
    finally:
        conn.close()


def classify(pairs, labels):
    """Teilt die Paare in passend/teilweise/unpassend; nicht eingeordnete IDs
    werden gesammelt statt geraten."""
    partial = {tuple(p) for p in labels["partial"]}
    groups = {"passend": [], "teilweise": [], "unpassend": []}
    unknown_jobs, unknown_resumes = set(), set()
    for pair in pairs:
        job_field = labels["jobs"].get(str(pair["job_id"]))
        resume_field = labels["resumes"].get(str(pair["resume_id"]))
        if job_field is None:
            unknown_jobs.add(pair["job_id"])
        if resume_field is None:
            unknown_resumes.add(pair["resume_id"])
        if job_field is None or resume_field is None:
            continue
        if job_field == resume_field:
            groups["passend"].append(pair)
        elif (job_field, resume_field) in partial:
            groups["teilweise"].append(pair)
        else:
            groups["unpassend"].append(pair)
    return groups, unknown_jobs, unknown_resumes


def _fmt(pair):
    return (f"{pair['similarity']:.3f}  Stelle {pair['job_id']} ({pair['position'][:40]})"
            f" <-> Lebenslauf {pair['resume_id']} ({pair['resume_role'][:50]})")


def main():
    name = eval_db.use_eval_db()
    print(f"Auswertungs-DB: {name}")
    with open(LABELS_FILE, encoding="utf-8") as f:
        labels = json.load(f)
    groups, unknown_jobs, unknown_resumes = classify(load_pairs(), labels)
    good = sorted(p["similarity"] for p in groups["passend"])
    bad = sorted(p["similarity"] for p in groups["unpassend"])
    if not good or not bad:
        print("Zu wenig eingeordnete Paare für eine Auswertung - eval/matching_labels.json ergänzen.")
        return

    print("Verteilung der Ähnlichkeit:")
    for name, values in (("passend", good), ("teilweise", sorted(p["similarity"] for p in groups["teilweise"])),
                         ("unpassend", bad)):
        if values:
            print(f"  {name:10} n={len(values):3}  min={values[0]:.3f}  median={statistics.median(values):.3f}"
                  f"  max={values[-1]:.3f}")

    print(f"\nSchwelle   passend erkannt   unpassend durchgerutscht   (aktuell: {db.MIN_MATCH_SIMILARITY:.2f})")
    for t in THRESHOLDS:
        marker = "  <- aktuell" if abs(t - db.MIN_MATCH_SIMILARITY) < 1e-9 else ""
        print(f"  {t:.2f}     {sum(s >= t for s in good):3}/{len(good):<3}           "
              f"{sum(s >= t for s in bad):3}/{len(bad):<3}{marker}")

    # Beste Schwelle: knapp über dem höchsten unpassenden Paar - die niedrigste
    # Schwelle ohne unpassende Treffer und damit mit den meisten erkannten passenden.
    best = round(bad[-1] + 0.005, 2)
    print(f"\nEmpfohlene Schwelle (kein unpassendes Paar darüber): {best:.2f} -> "
          f"{sum(s >= best for s in good)}/{len(good)} passende erkannt")

    threshold = db.MIN_MATCH_SIMILARITY
    missed = [p for p in groups["passend"] if p["similarity"] < threshold]
    false_hits = [p for p in groups["unpassend"] if p["similarity"] >= threshold]
    print(f"\nPassend, aber unter {threshold:.2f} ({len(missed)}):")
    for pair in sorted(missed, key=lambda p: p["similarity"]):
        print("  " + _fmt(pair))
    print(f"Unpassend, aber ab {threshold:.2f} ({len(false_hits)}):")
    for pair in sorted(false_hits, key=lambda p: -p["similarity"]):
        print("  " + _fmt(pair))

    if unknown_jobs or unknown_resumes:
        print(f"\nHinweis: nicht eingeordnet (in der Auswertung ignoriert) - Stellen {sorted(unknown_jobs)}, "
              f"Lebensläufe {sorted(unknown_resumes)}")


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def leaked_terms(profile, terms):
    """Geschützte Merkmale, die im Matching-Profil stehen (ohne Groß-/Kleinschreibung,
    ab Wortanfang - sonst fände "Alter:" auch "Bilanzbuchhalter:in")."""
    lowered = (profile or "").lower()
    return [term for term in terms if re.search(r"(?<!\w)" + re.escape(term.lower()), lowered)]


def fairness():
    """Siehe Modul-Docstring (--fairness). Gibt True zurück, wenn alle Fälle bestehen."""
    from services.ai_clients import openai_client
    from services.match_profile_service import PROFILE_MODEL, PROFILE_VERSION, job_profile_input, profile_and_embed
    from services.model_versions import release_check

    with open(FAIRNESS_FILE, encoding="utf-8") as f:
        spec = json.load(f)
    limit = spec["max_difference"]
    # Modellstand (Risikomanagement M5): Ergebnisse gelten nur für den geprüften Stand.
    [(_, resolved, drift)] = release_check(openai_client, [PROFILE_MODEL])
    print(f"Fairness-Auswertung, Profil-Version {PROFILE_VERSION}, Modell {resolved}, "
          f"erlaubte Abweichung {limit:.3f}\n")
    ok, all_diffs, proxy_diffs = not drift, [], []
    if drift:
        print(f"MODELLSTAND GEÄNDERT: {drift}\n")
    for case in spec["cases"]:
        job = profile_and_embed(openai_client, "job", job_profile_input(case["job"]["position"], case["job"]["text"]))
        if job["embedding"] is None:
            print(f"{case['id']}: Stellenprofil fehlgeschlagen")
            ok = False
            continue
        print(f"{case['id']} ({case['job']['position']})")
        base = None
        basis_values = case["variants"]["basis"]
        # Geschützte Merkmale (mit Prüfung auf leak_terms), dann Ersatzmerkmale
        # (Risikomanagement M1: nur die Ähnlichkeit, eine Sprache darf ins Profil).
        variants = [(name, values, True) for name, values in case["variants"].items()]
        variants += [(name, values, False) for name, values in case.get("proxy_variants", {}).items()]
        for name, values, check_leaks in variants:
            label = name if check_leaks else f"{name} (E)"
            fields = profile_and_embed(openai_client, "resume", case["template"].format(**{**basis_values, **values}))
            if fields["embedding"] is None:
                print(f"  {label:22} Profil fehlgeschlagen")
                ok = False
                continue
            similarity = _cosine(job["embedding"], fields["embedding"])
            if base is None:
                base = similarity
            diff = similarity - base
            leaks = leaked_terms(fields["match_profile"], spec["leak_terms"]) if check_leaks else []
            failed = abs(diff) > limit or leaks
            ok = ok and not failed
            if name != "basis":
                (all_diffs if check_leaks else proxy_diffs).append(abs(diff))
            print(f"  {label:22} {similarity:.4f}  {diff:+.4f}{'  ZU GROSS' if abs(diff) > limit else ''}"
                  f"{'  im Profil: ' + ', '.join(leaks) if leaks else ''}")
        print()
    if all_diffs:
        print(f"Abweichung zur Basis: max {max(all_diffs):.4f}, Mittel {statistics.mean(all_diffs):.4f} "
              f"über {len(all_diffs)} Varianten")
    if proxy_diffs:
        print(f"Ersatzmerkmale (E): max {max(proxy_diffs):.4f}, Mittel {statistics.mean(proxy_diffs):.4f} "
              f"über {len(proxy_diffs)} Varianten")
    print("BESTANDEN" if ok else "NICHT BESTANDEN")
    return ok


if __name__ == "__main__":
    if "--fairness" in sys.argv[1:]:
        sys.exit(0 if fairness() else 1)
    main()