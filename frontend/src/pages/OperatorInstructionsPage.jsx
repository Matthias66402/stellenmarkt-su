import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useOutletContext } from 'react-router-dom'
import { apiGet, apiPost } from '../api/client'
import DetailHeader from '../components/DetailHeader'

// Gebrauchsanweisung des Matchings für Stellenanbieter (KI-Verordnung Art. 13,
// Phase 2, Schritt 5). Stellenanbieter bestätigen sie einmal je Version
// (POST /api/users/me/instructions-ack), vorher zeigt die App ihnen keine
// Ausgaben des Matchings. Kennzahlen und Selbsttest (Abschnitt 8, Fragen und
// Lösungen in services/operator_instructions.py SELF_TEST) aus /api/legal
// (matching). Bestätigen geht erst mit bestandenem Selbsttest und der
// Bestätigung, dass die prüfenden Personen die Anleitung kennen (KI-Verordnung
// Art. 4, 26 Abs. 2; docs/compliance/ki-kompetenz.md S1).
// Inhaltliche Änderung: INSTRUCTIONS_VERSION in services/operator_instructions.py
// erhöhen und STAND anpassen.
const STAND = '04.12.2026'

function percent(value) {
    return `${Math.round(value * 100)} %`
}

export default function OperatorInstructionsPage() {
    const { user, refreshUser } = useOutletContext()
    const navigate = useNavigate()
    const location = useLocation()
    const [facts, setFacts] = useState(null)
    const [checked, setChecked] = useState(false)
    const [staffTrained, setStaffTrained] = useState(false)
    const [answers, setAnswers] = useState({})
    const [error, setError] = useState('')
    const [saving, setSaving] = useState(false)

    // Oben beginnen (Zurück-Knopf sichtbar), auch wenn die vorige Seite gescrollt war.
    useEffect(() => {
        window.scrollTo(0, 0)
    }, [])

    useEffect(() => {
        apiGet('/api/legal')
            .then((legal) => setFacts(legal.matching))
            .catch(() => setFacts(null))
    }, [])

    const m = facts ?? {
        instructions_version: null,
        paused: false,
        min_similarity: 0.75,
        candidates_per_job: 5,
        profile_version: '?',
        profile_model: '?',
        embedding_model: '?',
        self_test: [],
    }
    const mustConfirm = user?.role === 'customer' && user?.instructions_required
    const selfTest = m.self_test ?? []
    const correctCount = selfTest.filter((q, i) => answers[i] === q.correct).length
    const testPassed = selfTest.length > 0 && correctCount === selfTest.length

    // Zurück zur vorigen Seite der App; direkt aufgerufen (kein Verlauf in der
    // App, location.key "default") zur Startseite.
    function goBack() {
        if (location.key !== 'default') navigate(-1)
        else navigate('/')
    }

    async function confirm() {
        setSaving(true)
        setError('')
        try {
            await apiPost('/api/users/me/instructions-ack', {
                version: m.instructions_version,
                answers: selfTest.map((_, i) => answers[i] ?? null),
                staff_trained: staffTrained,
            })
            await refreshUser()
            navigate('/jobs')
        } catch (err) {
            setError(err.message)
        } finally {
            setSaving(false)
        }
    }

    return (
        <div className="detail-page legal-page">
            <DetailHeader
                onBack={goBack}
                backLabel="Zurück"
                title="Anleitung zum KI-Matching"
                meta={
                    <span>
                        Für Stellenanbieter · Version {m.instructions_version ?? '?'} · Stand:{' '}
                        {STAND}
                    </span>
                }
            />
            {m.paused && (
                <p className="match-disclaimer">
                    <i className="fa-solid fa-circle-pause" /> Das Matching ist zurzeit
                    angehalten (siehe Abschnitt 7). Es werden keine Vorschläge, Trefferzahlen
                    oder Werte angezeigt.
                </p>
            )}
            {mustConfirm && (
                <p className="match-disclaimer">
                    <i className="fa-solid fa-circle-info" /> Bitte lies diese Anleitung und
                    bestätige sie unten. Erst danach zeigen wir dir passende Kandidat:innen,
                    Trefferzahlen und die Personensuche im Assistenten.
                </p>
            )}
            <section className="detail-card">
                <h2>1. Wofür das Matching da ist</h2>
                <p>
                    Das Matching schlägt dir zu deinen eigenen Stellen Personen vor, deren
                    Lebenslauf fachlich ähnlich ist, und zählt sie in der Stellenliste. Der
                    KI-Assistent kann Personen zu einer Beschreibung suchen. Das System gilt
                    nach der KI-Verordnung als Hochrisiko-KI (Anhang III Nr. 4: Auswahl von
                    Bewerber:innen). Du setzt es als Betreiber ein und bist für seinen Einsatz
                    in deinem Auswahlverfahren verantwortlich (Art. 26 KI-Verordnung).
                    Anbieter des Systems ist der Betreiber dieser Plattform; Name und Kontakt
                    stehen im <Link to="/impressum">Impressum</Link>.
                </p>
                <p>
                    Es ist eine <strong>Vorauswahl-Hilfe</strong>, keine Bewertung von
                    Personen. Es sagt nichts über Eignung, Leistung, Persönlichkeit oder
                    Zuverlässigkeit aus.
                </p>

                <h2>2. So funktioniert es</h2>
                <ol>
                    <li>
                        Aus jeder Stelle und jedem Lebenslauf erstellt ein Sprachmodell (
                        {m.profile_model}, Profil-Version {m.profile_version}) ein einheitliches
                        Profil: Rolle, Berufsfeld, Fachkenntnisse, Werkzeuge, Erfahrung,
                        Ausbildung, Sprachen. Namen, Kontaktdaten, Orte, Alter, Arbeitgeber und
                        Hobbys werden dabei weggelassen. Für den Vergleich bringen wir
                        Berufsbezeichnungen in eine Form ohne Geschlecht („Bilanzbuchhalterin“
                        und „Bilanzbuchhalter:in“ zählen gleich) und lassen die Sprachen weg.
                    </li>
                    <li>
                        Beide Profile werden in Zahlenvektoren umgerechnet ({m.embedding_model})
                        und verglichen. Ergebnis ist ein Ähnlichkeitswert zwischen 0 und 100 %.
                    </li>
                    <li>
                        Vorgeschlagen werden je Stelle höchstens {m.candidates_per_job} Personen
                        ab {percent(m.min_similarity)} Ähnlichkeit, je Person ihre am besten
                        passende Lebenslauf-Version.
                    </li>
                    <li>
                        „Warum passt das?“ erzeugt auf Anfrage eine kurze KI-Begründung aus
                        beiden Profilen (Passt/Fehlt).
                    </li>
                </ol>

                <h2>3. Was die Prozentwerte bedeuten</h2>
                <ul>
                    <li>
                        Der Wert misst, wie ähnlich sich die <em>Texte</em> der Profile sind –
                        nicht, wie gut jemand die Stelle ausfüllen würde.
                    </li>
                    <li>
                        In unseren Testdaten (Stand 03.12.2026) lagen fachlich passende Paare
                        bei 73–88 %, Paare aus verwandten Berufen bei 53–80 % und unpassende
                        bei 43–75 %. Bei der Schwelle von {percent(m.min_similarity)} wurden
                        51 von 52 passenden Paaren erkannt, 1 von 334 unpassenden lag darüber.
                        Die Bereiche überlappen, einzelne unpassende Vorschläge und fehlende
                        passende Personen sind also möglich. Unterschiede von wenigen
                        Prozentpunkten sind bedeutungslos; sortiere Personen nicht allein nach
                        dem Wert.
                    </li>
                    <li>
                        Wer nicht in der Liste steht, ist <strong>nicht abgelehnt</strong>. Die
                        Liste ist auf {m.candidates_per_job} Vorschläge begrenzt und zeigt nur
                        Personen, die zugestimmt haben, für Stellenanbieter sichtbar zu sein.
                    </li>
                </ul>

                <h2>4. Grenzen und bekannte Fehlerquellen</h2>
                <ul>
                    <li>
                        Das Profil enthält nur, was im Text steht. Knapp oder unüblich
                        formulierte Lebensläufe, Quereinstiege, übertragbare Fähigkeiten und
                        Lücken werden unterschätzt; ausführliche Lebensläufe mit vielen
                        Schlagworten können überschätzt werden.
                    </li>
                    <li>
                        Das Sprachmodell kann beim Erstellen des Profils Angaben übersehen oder
                        falsch zuordnen. Die KI-Begründung kann ebenfalls Fehler enthalten.
                    </li>
                    <li>
                        Verwandte Berufe trennt der Wert schlecht: Ähnliche Fachbegriffe
                        (z. B. „Analyse“, „Labor“, „Bilanz“) heben auch unpassende Paare an.
                        Die Personensuche im Assistenten liefert immer die ähnlichsten
                        Personen, auch wenn keine wirklich passt.
                    </li>
                    <li>
                        Lebensläufe aus Bildern oder gescannten PDFs ohne Text, solche in
                        anderen Sprachen und solche ohne fertiges Profil werden schlechter oder
                        gar nicht berücksichtigt.
                    </li>
                    <li>
                        <strong>Sprachkenntnisse zählen nicht für den Wert.</strong> Verlangt
                        deine Stelle eine Sprache oder ein Sprachniveau, prüfe es selbst im
                        Profil oder Lebenslauf.
                    </li>
                    <li>
                        Formale Voraussetzungen (z. B. Arbeitserlaubnis, Führerschein,
                        Verfügbarkeit, Gehalt, Ort) prüft das Matching nicht.
                    </li>
                    <li>
                        Vor jeder Änderung prüfen wir mit Test-Lebensläufen, die sich nur in
                        Name, Geschlecht, Alter, Herkunft, Religion, Familie, Behinderung,
                        Foto oder Merkmalen wie Muttersprache, Teilzeit oder ausländischem
                        Abschluss unterscheiden, dass sich der Wert um höchstens 2
                        Prozentpunkte ändert. Die Testdaten sind klein und synthetisch,
                        mittelbare Benachteiligung ist damit nicht ausgeschlossen.
                    </li>
                    <li>
                        Bewerber:innen können ihren Lebenslauf mit KI auf deine Stelle
                        zuschneiden lassen. Diese Version ist inhaltlich gleich, aber in der
                        Sprache deiner Anzeige formuliert und erreicht deshalb oft höhere Werte.
                    </li>
                </ul>

                <h2>5. Deine Pflichten bei der Nutzung</h2>
                <ul>
                    <li>
                        <strong>Menschliche Prüfung:</strong> Lies Lebenslauf und Begründung
                        selbst. Entscheide über Einladungen, Absagen oder Auswahl nie allein
                        aufgrund des Prozentwerts oder der Reihenfolge (Art. 14 und 26
                        KI-Verordnung, Art. 22 DSGVO).
                    </li>
                    <li>
                        Die Prüfung muss eine Person mit Fachkenntnis der Stelle vornehmen, die
                        befugt ist, vom Vorschlag abzuweichen.
                    </li>
                    <li>
                        Nutze die Vorschläge nur für die Stelle, zu der sie gehören, und nicht,
                        um Personen nach Merkmalen wie Alter, Geschlecht, Herkunft,
                        Behinderung oder Religion zu filtern (AGG).
                    </li>
                    <li>
                        Sprich Personen nur zu einer konkreten Stelle an; ihre Daten darfst du
                        nicht für andere Zwecke speichern oder weitergeben.
                    </li>
                    <li>
                        Wenn du in deinem Unternehmen über den Einsatz informieren musst
                        (z. B. Betriebsrat, Art. 26 Abs. 7 KI-Verordnung), tu das, bevor du
                        das Matching nutzt.
                    </li>
                    <li>
                        Melde uns auffällige oder offensichtlich falsche Vorschläge über die
                        Kontaktadresse im <Link to="/impressum">Impressum</Link>. Deuten
                        Vorschläge auf eine Benachteiligung von Personen hin, nutze das
                        Matching bis zu unserer Antwort nicht weiter (Art. 26 Abs. 5
                        KI-Verordnung).
                    </li>
                </ul>

                <h2>6. Transparenz gegenüber Bewerber:innen</h2>
                <p>
                    Wir protokollieren jede Ausgabe des Matchings und jeden Aufruf eines
                    Profils oder Lebenslaufs (mindestens 6 Monate). Bewerber:innen sehen unter
                    „Wer hat dich gesehen?“, welcher Stellenanbieter sie zu welcher Stelle
                    vorgeschlagen bekam oder ihr Profil geöffnet hat – mit deinem
                    Firmennamen. Sie können die Begründung lesen und eine menschliche Prüfung
                    anfordern. Mehr dazu in der <Link to="/datenschutz">Datenschutzerklärung</Link>.
                </p>
                <p>
                    Die Protokolle bewahren wir auch für dich auf (Art. 26 Abs. 6
                    KI-Verordnung). Brauchst du sie, etwa für eine Anfrage einer Behörde oder
                    einer Bewerberin, schicken wir dir auf Anfrage einen Auszug zu deinen
                    Stellen.
                </p>

                <h2>7. Anhalten, Wartung und Änderungen</h2>
                <ul>
                    <li>
                        Du kannst jederzeit ohne das Matching arbeiten; deine Stellen bleiben
                        für Bewerber:innen sichtbar.
                    </li>
                    <li>
                        Bei einem Fehler oder Verdacht auf Benachteiligung halten wir das
                        Matching für alle an. Dann siehst du keine Vorschläge, Trefferzahlen
                        oder Werte, bis der Fehler behoben und erneut geprüft ist.
                    </li>
                    <li>
                        Das System läuft auf unseren Servern; du brauchst keine eigene Technik.
                        Wir überwachen den Stand des Sprachmodells. Ändern wir Profil, Schwelle
                        oder Modell, prüfen wir Genauigkeit und Fairness neu. Ändert sich
                        diese Anleitung dadurch, bitten wir dich, sie erneut zu bestätigen.
                    </li>
                </ul>

                {selfTest.length > 0 && (
                    <>
                        <h2>8. Selbsttest</h2>
                        <p>
                            Prüfe, ob die wichtigsten Punkte sitzen. Nach jeder Antwort siehst du
                            die Erklärung. Du kannst die Fragen auch für die Schulung der
                            Personen nutzen, die bei dir Vorschläge prüfen. Wir speichern deine
                            Antworten nicht.
                        </p>
                        <ol className="self-test">
                            {selfTest.map((q, i) => {
                                const chosen = answers[i]
                                const answered = chosen !== undefined
                                const right = chosen === q.correct
                                return (
                                    <li key={i} className="self-test-question">
                                        <p className="self-test-text">{q.question}</p>
                                        {q.options.map((option, j) => (
                                            <label key={j} className="self-test-option">
                                                <input
                                                    type="radio"
                                                    name={`self-test-${i}`}
                                                    checked={chosen === j}
                                                    onChange={() =>
                                                        setAnswers((prev) => ({ ...prev, [i]: j }))
                                                    }
                                                />{' '}
                                                {option}
                                            </label>
                                        ))}
                                        {answered && (
                                            <p
                                                className={`self-test-feedback ${right ? 'right' : 'wrong'}`}
                                            >
                                                <i
                                                    className={`fa-solid ${right ? 'fa-circle-check' : 'fa-circle-xmark'}`}
                                                />{' '}
                                                {right ? 'Richtig. ' : 'Nicht ganz. '}
                                                {q.explanation}
                                            </p>
                                        )}
                                    </li>
                                )
                            })}
                        </ol>
                        <p className="self-test-score">
                            {correctCount} von {selfTest.length} Fragen richtig beantwortet
                            {testPassed ? ' – bestanden.' : '.'}
                        </p>
                    </>
                )}
            </section>

            {mustConfirm && (
                <section className="detail-card">
                    <label className="consent-toggle">
                        <input
                            type="checkbox"
                            checked={checked}
                            onChange={(e) => setChecked(e.target.checked)}
                        />{' '}
                        Ich habe die Anleitung gelesen. Ich nutze die Vorschläge nur als
                        Hilfe und prüfe jede Person selbst, bevor ich entscheide.
                    </label>
                    <label className="consent-toggle">
                        <input
                            type="checkbox"
                            checked={staffTrained}
                            onChange={(e) => setStaffTrained(e.target.checked)}
                        />{' '}
                        Die Personen, die bei uns Vorschläge prüfen, kennen diese Anleitung, haben
                        die nötige Fachkenntnis und dürfen vom Vorschlag abweichen (Art. 4 und 26
                        Abs. 2 KI-Verordnung).
                    </label>
                    {!testPassed && (
                        <p className="side-empty">
                            Bestätigen kannst du, sobald du alle Fragen des Selbsttests (Abschnitt
                            8) richtig beantwortet hast.
                        </p>
                    )}
                    {error && <p className="form-error">{error}</p>}
                    <button
                        type="button"
                        className="subtle-btn"
                        disabled={
                            !checked || !staffTrained || !testPassed || saving || !m.instructions_version
                        }
                        onClick={confirm}
                    >
                        Bestätigen
                    </button>
                </section>
            )}
            {user?.role === 'customer' && !user?.instructions_required && (
                <p className="side-empty">Du hast diese Version der Anleitung bestätigt.</p>
            )}
            <button type="button" className="detail-back legal-back-bottom" onClick={goBack}>
                <i className="fa-solid fa-chevron-left" /> Zurück
            </button>
        </div>
    )
}
