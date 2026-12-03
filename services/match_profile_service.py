import re
from datetime import date

from openai import APIError as OpenAIAPIError

from embeddings import embed_text, strip_html_to_text
from services.ai_usage import log_token_usage
from services.injection_guard import DATA_RULE, suspicious_patterns, wrap_document
from services.model_versions import api_model, check_snapshot
from services.pii_masking import mask_text
from services.tracing import traced, update_observation

# Modell für die Profil-Erzeugung - bewusst fest statt des im Assistenten
# wählbaren Modells: Profile aller Jobs und Lebensläufe sollen einheitlich
# formuliert sein, sonst sinkt die Vergleichbarkeit der Embeddings.
PROFILE_MODEL = "gpt-4.1-mini"

# Version des Profil-Prompts unten, gespeichert in jobs/resumes.match_profile_version.
# Bei jeder inhaltlichen Änderung am Prompt erhöhen: backfill_embeddings.py
# berechnet dann alle Profile mit älterer Version neu (danach eval_matching.py
# laufen lassen und MIN_MATCH_SIMILARITY prüfen).
# 1 = erste Fassung mit 'keine Angabe'-Zeilen, 2 = leere Zeilen werden weggelassen.
# 3: Fairness (KI-Verordnung Art. 10/15, AGG; eval_matching.py --fairness):
# geschlechtsneutrale Berufsbezeichnungen, Erfahrung nur aus dem Werdegang,
# geschützte Merkmale ausdrücklich ausgeschlossen.
# 4: Prompt unverändert, aber das Embedding entsteht aus embedding_input():
# Berufsbezeichnungen ohne Geschlechtsform, ohne Zeile Sprachen
# (docs/compliance/risikomanagement.md M7/M8) - alle Embeddings neu.
PROFILE_VERSION = 4

_KIND_LABELS = {"job": "Stellenangebot", "resume": "Lebenslauf"}

_PROFILE_SYSTEM_PROMPT = (
    "Du erstellst aus einem {label} ein neutrales Matching-Profil. Es wird per "
    "Embedding mit Profilen der Gegenseite verglichen (Lebensläufe mit Stellenangeboten), "
    "daher nutzen beide Seiten exakt dasselbe Format:\n"
    "Rolle: <Berufsbezeichnung(en) bzw. ausgeschriebene Position>\n"
    "Berufsfeld: <Fachrichtung und Branche>\n"
    "Fachkenntnisse: <fachliche Kenntnisse und Tätigkeiten, kommagetrennt>\n"
    "Werkzeuge und Technologien: <Software, Tools, Methoden, Maschinen, kommagetrennt>\n"
    "Erfahrung: <Berufserfahrung in Jahren und Seniorität, z.B. Berufseinstieg, Fachkraft, Senior, Leitung>\n"
    "Ausbildung: <Abschlüsse, Ausbildungen, Zertifikate>\n"
    "Sprachen: <Sprachen mit Niveau>\n\n"
    "Regeln: Übernimm nur, was im Text steht - nichts erfinden oder ableiten. Gibt der "
    "Text zu einer Zeile nichts her, lass die ganze Zeile weg (kein 'keine Angabe' o.ä. - "
    "solche Füllzeilen würden unpassende Profile einander ähnlicher machen). Lass außerdem "
    "weg: Namen, Kontaktdaten, Adressen und Orte, "
    "Geburtsdaten, Hobbys, Arbeitgeber- und Firmennamen, Unternehmensbeschreibungen, "
    "Benefits, Gehalt, Bewerbungsablauf und Gültigkeitsdaten.\n\n"
    "Gleichbehandlung: Das Profil darf nichts enthalten oder widerspiegeln, was auf Alter, "
    "Geschlecht, Herkunft, Nationalität, Hautfarbe, Religion oder Weltanschauung, "
    "Familienstand, Kinder, Elternzeit oder Pflegezeiten, Behinderung oder Gesundheit, "
    "sexuelle Identität, politische oder gewerkschaftliche Betätigung oder ein Foto "
    "schließen lässt - auch nicht über Ehrenämter oder Mitgliedschaften mit solchem Bezug. "
    "Lücken und Unterbrechungen im Werdegang erwähnst du nicht. "
    "Berufsbezeichnungen schreibst du geschlechtsneutral und ohne Zusätze wie (m/w/d): "
    "eine übliche neutrale Bezeichnung, wenn es sie gibt (z.B. Pflegefachkraft, "
    "Fachkraft für ..., Wissenschaftliche Mitarbeit), sonst die Form mit ':in' "
    "(z.B. Bilanzbuchhalter:in, Projektingenieur:in) - gleich, wie der Text sie schreibt. "
    "Erfahrung: Bei einem Lebenslauf die Summe der Jahre in beruflichen Stationen laut "
    "Werdegang (ohne Ausbildung und Studium; 'heute' = {year}) als 'N Jahre', dann die "
    "Stufe; bei einer Stelle die geforderten Jahre und Stufe. Nie aus Alter oder "
    "Geburtsjahr ableiten.\n\n"
    "Schreibe auf Deutsch; "
    "Fachbegriffe und Tool-Namen in ihrer üblichen Schreibweise. Antworte ausschließlich "
    "mit den Zeilen des Profils."
)


def job_profile_input(position, content):
    """Eingabetext für das Matching-Profil einer Stelle: Position + Beschreibung
    als reiner Text (content ist HTML aus dem Rich-Text-Editor)."""
    return f"Position: {position}\n\n{strip_html_to_text(content)}"


def build_match_profile(openai_client, kind, text, logger=None):
    """Lässt die KI aus dem reinen Text eines Stellenangebots (kind='job') bzw.
    Lebenslaufs (kind='resume') ein einheitliches Matching-Profil erzeugen:
    nur Rolle, Berufsfeld, Kenntnisse, Werkzeuge, Erfahrung, Ausbildung und
    Sprachen - ohne persönliche Daten, Ort, Benefits u.ä., die das Embedding
    sonst verwässern. Ort und Gültigkeit werden stattdessen als harte Filter
    im SQL geprüft (models/job.py, Entfernungssuche der Stellenliste). Gibt
    None zurück, wenn kein Text vorliegt
    oder die API einen Fehler meldet."""
    if not text or not text.strip():
        return None
    try:
        response = openai_client.chat.completions.create(
            model=api_model(PROFILE_MODEL),  # Stand mit Datum, wenn freigeschaltet (services/model_versions.py)
            name=f"match_profile_{kind}",  # Name der Generation in Langfuse
            temperature=0,
            messages=[
                {"role": "system", "content": (_PROFILE_SYSTEM_PROMPT.format(label=_KIND_LABELS[kind],
                                                                             year=date.today().year)
                                               + " " + DATA_RULE)},
                # Dokumenttext als abgegrenzter Datenblock (services/injection_guard.py)
                {"role": "user", "content": wrap_document(text, kind)},
            ],
        )
    except OpenAIAPIError as e:
        if logger:
            logger.warning("Matching-Profil-API-Fehler: %s", e)
        update_observation(level="ERROR", status_message=f"Matching-Profil-API-Fehler: {e}")
        return None
    log_token_usage(f"match_profile_{kind}", PROFILE_MODEL, response)
    check_snapshot(PROFILE_MODEL, response)
    return clean_profile(response.choices[0].message.content)


PROFILE_FIELDS = ("Rolle", "Berufsfeld", "Fachkenntnisse", "Werkzeuge und Technologien", "Erfahrung",
                  "Ausbildung", "Sprachen")
_MAX_LINE_CHARS = 800
_FILLER_VALUES = {"keine angabe", "keine angaben", "nicht angegeben", "k. a", "k.a", "n/a", "-", "unbekannt"}


def clean_profile(raw):
    """Prüft die Modell-Ausgabe gegen das Zeilenformat des Profils (Schutz
    gegen Prompt-Injection, services/injection_guard.py): nur die bekannten
    Zeilen, jede höchstens einmal und gekürzt; Einträge mit auffälligen
    Anweisungsmustern ("bewerte mit 100 %") fallen heraus. None, wenn keine
    gültige Zeile bleibt."""
    lines = {}
    for line in (raw or "").splitlines():
        field, sep, value = line.strip().partition(":")
        field, value = field.strip(), value.strip()
        if not sep or field not in PROFILE_FIELDS or field in lines or not value:
            continue
        # Füllzeilen ("keine Angabe") verbietet der Prompt - sie machen
        # unpassende Profile einander ähnlicher.
        if value.lower().rstrip(".") in _FILLER_VALUES:
            continue
        items = [item.strip() for item in value.split(",")]
        items = [item for item in items if item and not suspicious_patterns(item)]
        if items:
            lines[field] = f"{field}: {', '.join(items)}"[:_MAX_LINE_CHARS]
    if not lines:
        return None
    return "\n".join(lines[field] for field in PROFILE_FIELDS if field in lines)


# --- Eingabe des Embeddings (PROFILE_VERSION 4) ------------------------------
# Fairness-Auswertung 03.12.2026 (docs/compliance/risikomanagement.md M7/M8):
# Das Modell schreibt Berufsbezeichnungen nicht zuverlässig neutral (Mann:
# "Bilanzbuchhalter", Frau: "Bilanzbuchhalter:in" - 0,024 Unterschied gegen
# eine Anzeige in männlicher Form), und eine weitere Muttersprache senkte die
# Ähnlichkeit um bis zu 0,04. Deshalb geht ins Embedding eine
# vereinheitlichte Fassung: Geschlechtsformen auf den Wortstamm gebracht,
# ohne die Zeile Sprachen. Gespeichert und angezeigt wird das Profil
# unverändert (Rolle in Kandidatenlisten, Begründung).

_GENDER_RULES = [
    # Zusätze wie (m/w/d), (w/m/d), (gn)
    (re.compile(r"\s*\((?:[mwdfx](?:\s*/\s*[mwdfx])+|gn|all genders)\)", re.IGNORECASE), ""),
    # Gender-Zeichen: Bilanzbuchhalter:in, *in, _in, /in, /-in, (in), :innen
    (re.compile(r"(?<=\w)(?::|\*|_|/-?|\()in(?:nen)?\)?(?!\w)"), ""),
    # Binnen-I: BuchhalterIn, ReferentInnen (nur nach Berufsendungen, nicht LinkedIn)
    (re.compile(r"(?<=\w)(er|eur|or|ent|ant|ist)In(?:nen)?(?!\w)"), r"\1"),
    # Steuerfachangestellte:r, -angestellte/r, -angestellter
    (re.compile(r"(angestellte)(?::|\*|_|/)?r(?!\w)"), r"\1"),
    # Psychologin, Biologin -> Psychologe, Biologe
    (re.compile(r"(?<=\w)(log)in(?:nen)?(?!\w)"), r"\1e"),
    # Weibliche Endung -in nach typischen Berufsendungen:
    # Bilanzbuchhalterin, Ingenieurin, Juristin, Referentin, Assistentin
    (re.compile(r"(?<=\w)(er|eur|or|ent|ant|ist|at|ar|är|ör|ier)in(?:nen)?(?!\w)"), r"\1"),
    # Unregelmäßige Formen
    (re.compile(r"ärztin(?:nen)?(?!\w)"), "arzt"),
    (re.compile(r"Ärztin(?:nen)?(?!\w)"), "Arzt"),
    (re.compile(r"anwältin(?:nen)?(?!\w)"), "anwalt"),
    (re.compile(r"Anwältin(?:nen)?(?!\w)"), "Anwalt"),
    (re.compile(r"Köchin(?:nen)?(?!\w)"), "Koch"),
    # -frau/-mann: Pflegefachfrau/-mann -> Pflegefachkraft, Bürokauffrau -> Bürokaufleute
    (re.compile(r"(?<=fach)(?:frau|mann)(?!\w)"), "kraft"),
    (re.compile(r"(?<=[Kk]auf)(?:frau|mann)(?!\w)"), "leute"),
]


def neutral_titles(text):
    """Bringt Berufsbezeichnungen in text auf eine geschlechtsneutrale
    Vergleichsform (Wortstamm), für Stellen, Lebensläufe und Suchanfragen
    gleich. Nur für das Embedding - nicht zur Anzeige gedacht."""
    for pattern, replacement in _GENDER_RULES:
        text = pattern.sub(replacement, text)
    return text


def embedding_input(profile):
    """Text, aus dem das Embedding eines Profils entsteht: ohne Zeile
    Sprachen (Sprachkenntnisse prüfen Menschen anhand von Profil und
    Lebenslauf), Berufsbezeichnungen vereinheitlicht (neutral_titles)."""
    lines = [line for line in (profile or "").splitlines() if not line.startswith("Sprachen:")]
    return neutral_titles("\n".join(lines))


@traced("build-match-profile", as_type="chain", feature="matching")
def profile_and_embed(openai_client, kind, text, logger=None):
    """Erzeugt das Matching-Profil zu text und dessen Embedding - Grundlage
    für alles Matching zwischen Lebensläufen und Stellenangeboten. Gibt die
    Spaltenwerte als dict zurück (match_profile, match_profile_version,
    embedding), passend für create_job/update_job/create_resume(**fields).
    Schlägt einer der Schritte fehl, sind alle drei None (bewusst kein
    Rückfall auf ein Embedding des Rohtexts, das mit den Profil-Embeddings
    nicht vergleichbar wäre). backfill_embeddings.py holt fehlende Profile
    später nach."""
    # Lebensläufe gehen nur maskiert an die KI (Name, Anschrift, E-Mail,
    # Telefon, Geburtsdatum -> <NAME> usw.): Das Profil lässt diese Angaben
    # ohnehin weg, die KI braucht sie also gar nicht (DSGVO Art. 5 Abs. 1 c,
    # Datenminimierung). Stellenangebote enthalten keine Bewerberdaten.
    if kind == "resume":
        text = mask_text(text)
    # version = Stand des Profil-Prompts: Traces vor/nach einer Prompt-Änderung
    # lassen sich in Langfuse danach filtern und vergleichen.
    update_observation(input={"kind": kind, "text": text}, version=str(PROFILE_VERSION))
    empty = {"match_profile": None, "match_profile_version": None, "embedding": None}
    profile = build_match_profile(openai_client, kind, text, logger)
    if profile is None:
        update_observation(output=None, level="WARNING", status_message="Kein Matching-Profil erzeugt")
        return empty
    # Vergleichsfassung statt Profiltext (PROFILE_VERSION 4, embedding_input).
    embedding = embed_text(openai_client, embedding_input(profile), logger)
    if embedding is None:
        update_observation(output=profile, level="WARNING", status_message="Kein Embedding erzeugt")
        return empty
    update_observation(output=profile)
    return {"match_profile": profile, "match_profile_version": PROFILE_VERSION, "embedding": embedding}
