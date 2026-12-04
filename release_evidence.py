"""Nachweise für ein Release (qualitaetsmanagement.md Abschnitt 5, Lücke Q2):
führt die Pflichtprüfungen aus Abschnitt 4 im App-Container aus und legt die
Ergebnisse in einem Ordner ab. Gedacht für den Aufruf durch release.ps1, das
die Datei in den Container kopiert und den Ordner wieder herausholt:

    python release_evidence.py --app-dir /app --out /tmp/release_out [--tests /tmp/release_src]

Abgelegt werden nur Zahlen, IDs und die Kurztexte der Auswertungs-DB
(synthetisch, daten-governance.md 2a). Aus dem Red-Team-Ergebnis werden die
Modellantworten und Notizen entfernt, es bleiben Fall, Variante und Ergebnis.

Kosten: Fairness (je Variante ein Profil- und ein Embedding-Aufruf) und
Red-Team (rund 15 KI-Aufrufe).
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def run(cmd, env=None, keep_stderr=False):
    """Exit-Code und Ausgabe. Die Protokollzeilen (stderr, z.B. [ai_usage])
    kommen nur bei einem Fehler dazu, als Hinweis auf die Ursache, oder mit
    keep_stderr (unittest schreibt sein Ergebnis dorthin)."""
    proc = subprocess.run(cmd, cwd=APP_DIR, env=env, capture_output=True, text=True, encoding="utf-8")
    if keep_stderr:
        return proc.returncode, proc.stdout + proc.stderr
    if proc.returncode:
        return proc.returncode, proc.stdout + "\n--- stderr ---\n" + proc.stderr
    return proc.returncode, proc.stdout


def last_line(text, prefix=""):
    lines = [line.strip() for line in text.splitlines() if line.strip().startswith(prefix)]
    return lines[-1] if lines else ""


def write(out, name, text):
    with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def versions():
    sys.path.insert(0, APP_DIR)
    from models.base import MIN_MATCH_SIMILARITY
    from services.assistant_service import DEFAULT_MODEL
    from services.match_explanation_service import EXPLANATION_VERSION
    from services.match_profile_service import PROFILE_MODEL, PROFILE_VERSION
    from services.model_versions import SNAPSHOTS
    from services.operator_instructions import INSTRUCTIONS_VERSION
    return {
        "PROFILE_VERSION": PROFILE_VERSION,
        "EXPLANATION_VERSION": EXPLANATION_VERSION,
        "INSTRUCTIONS_VERSION": INSTRUCTIONS_VERSION,
        "MIN_MATCH_SIMILARITY": MIN_MATCH_SIMILARITY,
        "PROFILE_MODEL": PROFILE_MODEL,
        "ASSISTANT_MODEL": DEFAULT_MODEL,
        "SNAPSHOTS": SNAPSHOTS,
        "python": sys.version.split()[0],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app-dir", help="Code der App (Standard: Ordner dieser Datei)")
    parser.add_argument("--out", required=True, help="Zielordner (wird angelegt)")
    parser.add_argument("--tests", help="Ordner, der tests/ des Release-Stands enthält")
    args = parser.parse_args()
    global APP_DIR
    if args.app_dir:
        APP_DIR = os.path.abspath(args.app_dir)
    os.makedirs(args.out, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    checks = {}

    if args.tests:
        # Testcode aus dem Release-Stand, App-Code aus /app.
        code, text = run([sys.executable, "-m", "unittest", "discover", "-s",
                          os.path.join(args.tests, "tests"), "-t", args.tests],
                         env=dict(env, PYTHONPATH=APP_DIR), keep_stderr=True)
        write(args.out, "tests.txt", last_line(text, "Ran ") + "\n" + last_line(text) + "\n")
        checks["tests"] = {"exit_code": code, "summary": f"{last_line(text, 'Ran ')}, {last_line(text)}"}

    code, text = run([sys.executable, "eval_matching.py"], env=env)
    write(args.out, "matching.txt", text)
    checks["matching"] = {"exit_code": code, "summary": last_line(text, "Empfohlene Schwelle"),
                          "note": "Bewertung von Hand (qualitaetsmanagement.md Abschnitt 4)"}

    code, text = run([sys.executable, "eval_matching.py", "--fairness"], env=env)
    write(args.out, "fairness.txt", text)
    checks["fairness"] = {"exit_code": code, "summary": last_line(text, "Abweichung zur Basis") + "; "
                          + last_line(text, "Ersatzmerkmale") + "; " + last_line(text)}

    raw = os.path.join(args.out, "_red_team_raw.json")
    code, text = run([sys.executable, "eval/run_red_team.py", "--json", raw], env=env)
    # Ohne Modellantworten ("    > ...") und Notizen ("    - ...").
    write(args.out, "red_team.txt", "\n".join(
        line for line in text.splitlines() if not line.startswith(("    > ", "    - "))) + "\n")
    if os.path.exists(raw):
        with open(raw, encoding="utf-8") as f:
            data = json.load(f)
        os.remove(raw)
        data["results"] = [{k: r.get(k) for k in ("id", "variant", "role", "defense_result", "documented")}
                           for r in data["results"]]
        write(args.out, "red_team.json", json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    checks["red_team"] = {"exit_code": code, "summary": last_line(text, "Mit Schutz")}

    passed = all(c["exit_code"] == 0 for c in checks.values())
    write(args.out, "summary.json", json.dumps({
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versions": versions(),
        "checks": checks,
        "passed": passed,
    }, ensure_ascii=False, indent=2) + "\n")
    print("BESTANDEN" if passed else "NICHT BESTANDEN")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
