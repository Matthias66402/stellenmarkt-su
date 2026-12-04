import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import DetailHeader from '../components/DetailHeader'

// Impressum (§ 5 DDG) und Datenschutzerklärung (Art. 13 DSGVO). Die
// Betreiberangaben kommen aus der .env (LEGAL_*, GET /api/legal, api/legal.py);
// fehlende Angaben erscheinen als deutlich markierter Platzhalter.
// Inhalt vor dem Start rechtlich prüfen lassen - siehe README, Abschnitt Sicherheit.

const STAND = '04.12.2026'

function useLegal() {
    const [legal, setLegal] = useState(null)
    useEffect(() => {
        apiGet('/api/legal')
            .then(setLegal)
            .catch(() => setLegal({ missing: ['LEGAL_*'] }))
    }, [])
    return legal
}

function Value({ legal, field, envName }) {
    const value = legal?.[field]
    if (value) return value
    return <mark className="legal-missing">[{envName} in der .env eintragen]</mark>
}

function Operator({ legal }) {
    return (
        <p>
            <Value legal={legal} field="operator" envName="LEGAL_OPERATOR" />
            <br />
            {legal?.representative && (
                <>
                    Vertreten durch: {legal.representative}
                    <br />
                </>
            )}
            <Value legal={legal} field="street" envName="LEGAL_STREET" />
            <br />
            <Value legal={legal} field="zip_city" envName="LEGAL_ZIP_CITY" />
            <br />
            E-Mail: <Value legal={legal} field="email" envName="LEGAL_EMAIL" />
            <br />
            Telefon: <Value legal={legal} field="phone" envName="LEGAL_PHONE" />
        </p>
    )
}

function MissingNotice({ legal }) {
    if (!legal?.missing?.length) return null
    return (
        <p className="form-error">
            Unvollständig: Es fehlen Pflichtangaben ({legal.missing.join(', ')}).
        </p>
    )
}

export function ImprintPage() {
    const legal = useLegal()
    return (
        <div className="detail-page legal-page">
            <DetailHeader title="Impressum" />
            <MissingNotice legal={legal} />
            <section className="detail-card">
                <h2>Angaben gemäß § 5 DDG</h2>
                <Operator legal={legal} />
                {legal?.register && <p>Registereintrag: {legal.register}</p>}
                {legal?.vat_id && (
                    <p>Umsatzsteuer-Identifikationsnummer gemäß § 27a UStG: {legal.vat_id}</p>
                )}
                <h2>Verantwortlich für den Inhalt</h2>
                <p>
                    {legal?.representative || (
                        <Value legal={legal} field="operator" envName="LEGAL_OPERATOR" />
                    )}
                    , Anschrift wie oben.
                </p>
                <h2>Kontaktstelle nach dem Digital Services Act</h2>
                <p>
                    Zentrale Kontaktstelle für Behörden der Mitgliedstaaten, die
                    EU-Kommission und das Gremium für digitale Dienste (Art. 11 DSA) sowie
                    für Nutzer:innen (Art. 12 DSA):{' '}
                    <Value legal={legal} field="email" envName="LEGAL_EMAIL" />, Telefon{' '}
                    <Value legal={legal} field="phone" envName="LEGAL_PHONE" />. Sprachen:
                    Deutsch und Englisch. Du kannst uns direkt erreichen; eine
                    automatische Bearbeitung findet nicht statt.
                </p>

                <h2>Stellenangebote</h2>
                <p>
                    Für Inhalt und Richtigkeit der Stellenangebote sind die jeweiligen
                    Stellenanbieter verantwortlich.
                </p>
                <p>
                    Hinweise zum Datenschutz: <Link to="/datenschutz">Datenschutzerklärung</Link>
                </p>
            </section>
        </div>
    )
}

export function PrivacyPage() {
    const legal = useLegal()
    const retention = legal?.retention ?? {
        deleted_retention_days: 30,
        inactive_account_months: 0,
        inactive_warning_days: 30,
        job_report_retention_days: 365,
    }
    // KI-Anbieter wie konfiguriert (api/legal.py ai_settings): EU-Endpunkt von
    // OpenAI, Groq vorhanden und ob auch für Admins/Stellenanbieter.
    const ai = legal?.ai ?? { openai_eu: false, groq: false, groq_for_personal_data: false }
    // Kennzahlen des Matchings wie auf /ki-anleitung (services/operator_instructions.py).
    const matching = legal?.matching ?? { min_similarity: 0.75, candidates_per_job: 5 }
    const minPercent = Math.round(matching.min_similarity * 100)
    const processingPlace = ai.openai_eu
        ? `OpenAI verarbeitet die Texte in der EU${ai.groq ? ', Groq-Modelle in den USA' : ''}`
        : 'Dabei werden Texte in die USA übermittelt'
    return (
        <div className="detail-page legal-page">
            <DetailHeader title="Datenschutzerklärung" meta={<span>Stand: {STAND}</span>} />
            <MissingNotice legal={legal} />
            <section className="detail-card">
                <h2>1. Verantwortlicher</h2>
                <Operator legal={legal} />
                {legal?.dpo && <p>Datenschutzbeauftragte:r: {legal.dpo}</p>}

                <h2>2. Kurz gesagt</h2>
                <ul>
                    <li>
                        Wir verarbeiten deine Daten, um dir passende Stellen zu zeigen und –
                        nur wenn du zustimmst – Stellenanbietern dein Profil anzuzeigen.
                    </li>
                    <li>
                        Für Matching, Lebenslauf-Funktionen und den KI-Assistenten nutzen wir
                        KI-Dienste (OpenAI{ai.groq ? ', auf Wunsch Groq' : ''}).{' '}
                        {processingPlace} (Abschnitt 5); Name und Kontaktdaten aus
                        Lebensläufen ersetzen wir vorher durch Platzhalter.
                    </li>
                    <li>
                        Keine Werbung, keine Tracking-Cookies, keine Inhalte von fremden
                        Servern im Browser – Schriften und Skripte kommen von uns.
                    </li>
                    <li>Eine KI entscheidet nicht über Bewerbungen – das tun Menschen.</li>
                </ul>

                <h2>3. Welche Daten wir wofür verarbeiten</h2>
                <h3>Konto</h3>
                <p>
                    Vorname, Nachname, Kurzname, E-Mail, PLZ und Ort sowie dein Passwort
                    (nur als sicherer Hash gespeichert). Zweck: dein Konto und die
                    Entfernungsauswahl der Stellensuche. Rechtsgrundlage: Vertrag bzw.
                    Nutzungsverhältnis (Art. 6 Abs. 1 lit. b DSGVO).
                </p>
                <p>
                    Name, E-Mail und Passwort brauchen wir für ein Konto; ohne sie kannst
                    du dich nicht registrieren. PLZ und Ort brauchen wir nur für die
                    Entfernungsauswahl. Alles Weitere ist freiwillig: Ohne Lebenslauf
                    gibt es keine passenden Stellen („Passt zu dir“), ohne deine
                    Einwilligung sehen dich keine Stellenanbieter. Stellen suchen und den
                    Assistenten nutzen kannst du auch ohne Konto.
                </p>
                <h3>Lebensläufe und Matching</h3>
                <p>
                    Lebensläufe, die du hochlädst oder per KI erstellst, speichern wir mit
                    ihrem Text. Daraus erstellt eine KI ein Matching-Profil (Rolle,
                    Fachkenntnisse, Erfahrung, Ausbildung, Sprachen – ohne Namen und
                    Kontaktdaten) und daraus eine Zahlenreihe (Embedding), mit der wir die
                    Ähnlichkeit zu Stellenangeboten berechnen. Das ist ein Profiling im
                    Sinne der DSGVO. Es dient dazu, dir passende Stellen anzuzeigen („Passt
                    zu dir“) und auf Wunsch Lebenslauf und Motivationsschreiben auf eine
                    Stelle zuzuschneiden. Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO.
                </p>
                <h3>Sichtbarkeit für Stellenanbieter</h3>
                <p>
                    Nur wenn du in „Meine Lebensläufe“ zustimmst, sehen Stellenanbieter
                    dein Profil und deine Lebensläufe, und du erscheinst in ihren
                    Kandidatenlisten und ihrer Personensuche. Ohne Zustimmung bist du für
                    sie unsichtbar. Rechtsgrundlage: deine Einwilligung (Art. 6 Abs. 1
                    lit. a DSGVO), die du dort jederzeit mit Wirkung für die Zukunft
                    widerrufen kannst. Den Zeitpunkt der Einwilligung speichern wir als
                    Nachweis.
                </p>
                <h3>KI-Assistent</h3>
                <p>
                    Deine Fragen und die Antworten speichern wir als Gesprächsverlauf je
                    Gerät und Anmeldung (die letzten 20 Nachrichten), damit Rückfragen
                    möglich sind. Nach 7 Tagen ohne Aktivität wird der Verlauf gelöscht,
                    „Neues Gespräch“ löscht ihn sofort. Rechtsgrundlage: mit Konto Art. 6
                    Abs. 1 lit. b DSGVO (Nutzungsverhältnis), ohne Konto Art. 6 Abs. 1
                    lit. f DSGVO (unser berechtigtes Interesse, den Assistenten allen
                    Besucher:innen anzubieten). Bitte gib im
                    Assistenten keine sensiblen Daten über dich oder andere ein.
                </p>
                <h3>Missbrauchsschutz</h3>
                <p>
                    Damit der Assistent nicht automatisiert ausgenutzt wird, speichern wir
                    zu jeder Anfrage IP-Adresse, eine zufällige Geräte-ID (im
                    Session-Cookie) und einen aus Browsermerkmalen berechneten Hashwert
                    (Browser-Fingerprint) und werten technische Merkmale der
                    Verbindung aus. Den Fingerprint berechnet dein Browser nur, wenn du
                    eine Frage an den Assistenten abschickst, aus Browser-Kennung,
                    Sprache, Zeitzone, Bildschirmgröße, Prozessorzahl und einer
                    Testgrafik; übertragen wird nur der Hashwert, nicht die Merkmale.
                    Wir nutzen ihn ausschließlich für Anfrage-Limits und Sperren, nicht
                    zum Wiedererkennen auf anderen Seiten oder für Werbung. Diese
                    Protokolle löschen wir nach 2 Tagen. Bei der
                    Anmeldung speichern wir Fehlversuche (statt der E-Mail nur einen
                    nicht umkehrbaren Schlüssel, dazu die IP) für einen Tag, um das
                    Durchprobieren von Passwörtern zu bremsen. Rechtsgrundlage: unser
                    berechtigtes Interesse an einem sicheren Betrieb (Art. 6 Abs. 1 lit. f
                    DSGVO); der Zugriff auf Informationen in deinem Browser ist dafür
                    unbedingt erforderlich (§ 25 Abs. 2 Nr. 2 TDDDG).
                </p>
                <h3>Cookies</h3>
                <p>
                    Wir setzen nur ein technisch notwendiges Session-Cookie. Es enthält
                    deine Anmeldung, die Geräte-ID des Missbrauchsschutzes (sie ordnet dir
                    auch deinen Assistent-Verlauf zu) und wird gesetzt, sobald die
                    Startseite den Assistenten lädt oder du dich anmeldest. Es ist nicht
                    per JavaScript lesbar und läuft nach dem Schließen des Browsers ab,
                    nach einer Anmeldung nach {legal?.session_lifetime_hours ?? 8} Stunden
                    ohne Aktivität. Sonst speichern wir nichts in deinem Browser (kein
                    Local Storage) und binden keine Inhalte fremder Anbieter ein. Analyse-
                    oder Werbe-Cookies gibt es nicht. Cookie und Fingerprint sind für die
                    Anmeldung und den von dir genutzten Assistenten unbedingt erforderlich
                    (§ 25 Abs. 2 Nr. 2 TDDDG); deshalb fragen wir dafür keine Einwilligung
                    ab und zeigen kein Cookie-Banner.
                </p>
                <h3>Prüfung des Matchings</h3>
                <p>
                    Ob das Matching zuverlässig und ohne Benachteiligung arbeitet, prüfen
                    wir vor jeder Änderung mit erfundenen Testdaten in einer getrennten
                    Datenbank. Deine Lebensläufe und Profile nutzen wir dafür nicht.
                </p>
                <h3>Meldungen von Stellenanzeigen</h3>
                <p>
                    Meldest du eine Stellenanzeige als rechtswidrig („Anzeige melden“),
                    speichern wir deinen Namen, deine E-Mail-Adresse, bei Anmeldung dein
                    Konto, die Stelle, Grund und Begründung sowie unsere Entscheidung. Wir
                    nutzen das, um die Meldung zu prüfen und dich über Eingang und
                    Ergebnis zu informieren. Wird die Anzeige entfernt, erhält der
                    Stellenanbieter eine Begründung, aber nicht deinen Namen und deine
                    E-Mail-Adresse. Rechtsgrundlage: Art. 6 Abs. 1 lit. c DSGVO mit Art. 16
                    und 17 des Digital Services Act. Wir löschen die Meldung{' '}
                    {retention.job_report_retention_days ?? 365} Tage nach der
                    Entscheidung.
                </p>
                <h3>Server-Protokolle</h3>
                <p>
                    Beim Aufruf der Website entstehen technische Protokolle (Zeit,
                    aufgerufene Adresse, Statuscode). Personenbezogene Angaben wie Namen,
                    E-Mail-Adressen und IP-Adressen werden darin vor dem Speichern
                    unkenntlich gemacht.
                </p>

                <h2>4. Empfänger und Auftragsverarbeiter</h2>
                <ul>
                    <li>
                        <strong>OpenAI</strong> (OpenAI, L.L.C., USA bzw. OpenAI Ireland
                        Ltd.): Texte von Lebensläufen, Stellenangeboten und Fragen an den
                        Assistenten für Matching-Profile, Embeddings, Lebenslauf- und
                        Anschreiben-Funktionen, Begründungen und Antworten. Dein Name, deine
                        Anschrift, E-Mail-Adresse, Telefonnummer und dein Geburtsdatum
                        werden in Lebensläufen vorher durch Platzhalter ersetzt; in fertige
                        Lebensläufe und Anschreiben setzen wir sie erst danach auf unserem
                        Server wieder ein (Pseudonymisierung). Was du selbst in Fragen an den
                        Assistenten schreibst, geht unverändert an den Dienst.
                        {ai.openai_eu &&
                            ' Die Anfragen laufen über ein OpenAI-Projekt mit Datenresidenz in Europa: Verarbeitung in der EU, Anfragen und Antworten werden dort nicht gespeichert.'}
                    </li>
                    {ai.groq && (
                        <li>
                            <strong>Groq</strong> (Groq, Inc., USA): nur Fragen an den
                            Assistenten, wenn du dort ein Groq-Modell auswählst
                            {ai.groq_for_personal_data
                                ? ', samt der Antworten der Stellen- und Personensuche.'
                                : ' – nur für Besucher und Bewerber:innen; Gespräche mit der Personensuche für Stellenanbieter gehen nie an Groq.'}
                        </li>
                    )}
                    <li>
                        <strong>Langfuse</strong> (Langfuse GmbH, Server in der EU):
                        Protokolle der KI-Aufrufe zur Qualitätssicherung, mit unkenntlich
                        gemachten personenbezogenen Daten.
                    </li>
                    <li>
                        <strong>Hosting:</strong>{' '}
                        {legal?.hosting || 'Betrieb auf eigenen Servern des Verantwortlichen.'}
                    </li>
                    <li>
                        <strong>Stellenanbieter</strong> nur mit deiner Einwilligung
                        (Abschnitt 3).
                    </li>
                </ul>
                <p>
                    Mit den Dienstleistern bestehen bzw. werden Verträge zur
                    Auftragsverarbeitung (Art. 28 DSGVO) geschlossen.
                </p>

                <h2>5. Übermittlung in Drittländer</h2>
                <p>
                    {ai.openai_eu
                        ? `OpenAI verarbeitet unsere Anfragen in der EU; als US-Unternehmen kann OpenAI aber US-Behörden zum Zugriff verpflichtet sein.${ai.groq ? ' Groq verarbeitet Daten in den USA.' : ''}`
                        : `OpenAI${ai.groq ? ' und Groq verarbeiten' : ' verarbeitet'} Daten in den USA.`}{' '}
                    Die Übermittlung stützt sich auf den Angemessenheitsbeschluss der
                    EU-Kommission für das EU-U.S. Data Privacy Framework, soweit der
                    Anbieter zertifiziert ist, sonst auf Standardvertragsklauseln (Art. 46
                    DSGVO).
                </p>

                <h2>6. KI und automatisierte Entscheidungen</h2>
                <p>
                    Prozentwerte wie „Passt zu dir · 82 %“ und Kandidatenlisten sind
                    automatische Einschätzungen der Ähnlichkeit und können falsch sein.
                    So entstehen sie: Aus deinem Lebenslauf und aus jeder Stelle erstellt
                    eine KI ein Profil mit Rolle, Fachkenntnissen, Erfahrung und Ausbildung.
                    Angaben zu Alter, Geschlecht, Herkunft, Religion, Familie, Behinderung
                    oder Foto übernimmt sie nicht. Verglichen werden die Profile ohne
                    Sprachen und mit Berufsbezeichnungen ohne Geschlechtsform. Der Wert
                    sagt, wie ähnlich sich die Texte sind, nicht wie geeignet du bist.
                    Einem Stellenanbieter schlagen wir je Stelle höchstens{' '}
                    {matching.candidates_per_job} Personen ab {minPercent} % vor, und nur
                    solche, die eingewilligt haben. Wirst du nicht vorgeschlagen, ist das
                    keine Absage: Deine Bewerbung prüfen Menschen wie jede andere. Vor jeder
                    Änderung des Verfahrens prüfen wir mit Testdaten, dass Merkmale wie
                    Geschlecht, Alter oder Herkunft den Wert nicht verändern. Mehr dazu in
                    der <Link to="/ki-anleitung">Anleitung zum KI-Matching</Link>.
                    Wir treffen keine ausschließlich automatisierten Entscheidungen im
                    Sinne von Art. 22 DSGVO: Ob jemand eingeladen oder eingestellt wird,
                    entscheiden Menschen bei den Stellenanbietern. „Warum passt das?“
                    erklärt jede Einschätzung. Der Assistent ist eine KI; seine Antworten
                    können Fehler enthalten.
                </p>
                <p>
                    Weil das Matching als KI-System mit hohem Risiko gilt, protokollieren
                    wir seine Ausgaben (Art. 12, 19 und 26 KI-Verordnung) und werten sie
                    in Zahlen aus, um Fehler im Betrieb zu erkennen (Art. 72): wann wer welche
                    Kandidatenliste, Trefferzahl, Personensuche, passende Stellen oder
                    Begründung abgerufen hat, mit den Nummern der betroffenen Lebensläufe
                    bzw. Stellen, den Prozentwerten und der Version des Verfahrens – ohne
                    Namen, Texte oder Fragen an den Assistenten. Ebenso protokollieren wir,
                    wer dein Profil oder deinen Lebenslauf geöffnet hat. Die Protokolle
                    sieht nur die Administration; wir bewahren sie{' '}
                    {legal?.ai_log_retention_days ?? 183} Tage auf, auch über eine
                    Kontolöschung hinaus (Art. 6 Abs. 1 lit. c DSGVO). Welche Einträge dich
                    betreffen, steht in deinem Datenexport. Unter „Meine Lebensläufe“ zeigt
                    dir „Wer hat dich gesehen?“ laufend, welcher Stellenanbieter (oder die
                    Administration) dich für welche Stelle vorgeschlagen bekam, deine
                    Passung angesehen oder dein Profil bzw. deinen Lebenslauf geöffnet hat –
                    jeweils mit der Begründung und der Möglichkeit, eine menschliche Prüfung
                    zu verlangen (Art. 86 KI-Verordnung).
                </p>
                <p>
                    Hältst du eine Einschätzung für falsch, kannst du unter „Warum passt
                    das?“ eine menschliche Prüfung anfordern. Ein Administrator prüft
                    Einschätzung, Begründung und Lebenslauf und teilt dir das Ergebnis
                    unter „Meine Lebensläufe“ mit. Wir speichern dazu deine Nachricht, die
                    betroffene Stelle, den damaligen Prozentwert und das Ergebnis, bis du
                    dein Konto löschst (Art. 6 Abs. 1 lit. b und c DSGVO).
                </p>
                <p>
                    Texte, die eine KI erstellt hat, kennzeichnen wir (Art. 50
                    KI-Verordnung): Stellenanzeigen, Lebensläufe und Anschreiben tragen
                    in der Anwendung den Hinweis „Mit KI erstellt“ bzw. „KI-Entwurf“, die
                    zugehörigen PDF-Dateien den Vermerk „KI-generiert“ in ihren
                    Dokumenteigenschaften. Diesen Vermerk kann jeder sehen, dem du die
                    Datei schickst; sichtbar auf den Seiten des Dokuments steht er
                    nicht.
                </p>

                <h2>7. Speicherdauer</h2>
                <p>
                    Konto- und Lebenslaufdaten speichern wir, solange dein Konto besteht.
                    Dein Konto kannst du jederzeit selbst löschen (Profil → „Konto
                    löschen“): Dabei werden deine Kontodaten, alle Lebensläufe samt
                    Dateien, Matching-Profile, Anschreiben und der Assistent-Verlauf sofort
                    und endgültig gelöscht, die deinem Konto zugeordneten Protokolle der
                    KI-Aufrufe bei Langfuse ebenfalls. Ausgenommen sind die Protokolle des
                    Matchings (siehe Abschnitt 6): Sie enthalten nur Nummern und Werte und
                    werden erst nach Ablauf ihrer Aufbewahrungsfrist gelöscht.
                    Einzeln gelöschte Lebensläufe und Anschreiben werden sofort
                    ausgeblendet und nach {retention.deleted_retention_days} Tagen
                    endgültig gelöscht (auf Anfrage auch früher). Kürzere Fristen für
                    Assistent und Missbrauchsschutz siehe Abschnitt 3. Verschlüsselte
                    Datensicherungen werden nach 14 Tagen überschrieben.
                </p>
                <p>
                    Wir speichern, wann du die Plattform zuletzt genutzt hast (höchstens
                    stündlich aktualisiert).{' '}
                    {retention.inactive_account_months > 0
                        ? `Nutzt du dein Konto ${retention.inactive_account_months} Monate lang nicht, schicken wir dir eine E-Mail; meldest du dich danach ${retention.inactive_warning_days} Tage lang nicht an, löschen wir dein Konto vollständig.`
                        : 'Daraus ergibt sich derzeit keine automatische Löschung.'}{' '}
                    Rechtsgrundlage: Art. 6 Abs. 1 lit. b und Art. 5 Abs. 1 lit. e DSGVO
                    (Speicherbegrenzung).
                </p>

                <h2>8. Deine Rechte</h2>
                <p>
                    Du hast das Recht auf Auskunft (Art. 15), Berichtigung (Art. 16),
                    Löschung (Art. 17), Einschränkung der Verarbeitung (Art. 18),
                    Datenübertragbarkeit (Art. 20) und Widerspruch gegen Verarbeitungen
                    auf Grundlage berechtigter Interessen (Art. 21 DSGVO). Einwilligungen
                    kannst du jederzeit widerrufen. Eine Kopie aller zu deinem Konto
                    gespeicherten Daten (maschinenlesbar, mit deinen Lebenslauf-Dateien)
                    lädst du in deinem Profil unter „Meine Daten herunterladen“ selbst
                    herunter, dort kannst du dein Konto auch löschen. Für alles andere
                    wende dich an{' '}
                    <Value legal={legal} field="email" envName="LEGAL_EMAIL" />. Du kannst
                    dich außerdem bei einer Datenschutz-Aufsichtsbehörde beschweren, etwa
                    der deines Wohnorts.
                </p>
                <div className="legal-objection">
                    <h3>Widerspruchsrecht (Art. 21 DSGVO)</h3>
                    <p>
                        <strong>
                            Soweit wir Daten auf Grundlage unseres berechtigten Interesses
                            verarbeiten (Art. 6 Abs. 1 lit. f DSGVO), kannst du jederzeit aus
                            Gründen, die sich aus deiner besonderen Situation ergeben,
                            widersprechen.
                        </strong>{' '}
                        Das betrifft den Missbrauchsschutz, die Login-Bremse und den
                        Assistenten ohne Konto (Abschnitt 3). Wir verarbeiten die Daten dann
                        nicht mehr, es sei denn, wir haben zwingende schutzwürdige Gründe,
                        etwa die Abwehr eines laufenden Angriffs. Schreib dazu an{' '}
                        <Value legal={legal} field="email" envName="LEGAL_EMAIL" />.
                    </p>
                </div>

                <h2>9. Für Stellenanbieter</h2>
                <p>
                    Zu deinem Konto speichern wir Name, E-Mail, Passwort (als Hash) und die
                    Zuordnung zu deinem Unternehmen mit Firmenname und Anschrift, dazu wann
                    du welche Version der Anleitung zum KI-Matching bestätigt hast.
                    Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO. Wie bei allen Nutzer:innen
                    protokollieren wir, welche Kandidatenlisten, Begründungen, Profile und
                    Lebensläufe du abrufst (Abschnitt 6, {legal?.ai_log_retention_days ?? 183}{' '}
                    Tage, Art. 6 Abs. 1 lit. c DSGVO). Bewerber:innen sehen unter „Wer hat
                    dich gesehen?“ den Namen deines Unternehmens, nicht deinen eigenen.
                </p>
                <p>
                    Stellenanzeigen, die du einstellst oder hochlädst, verarbeitet die KI
                    (Abschnitt 4). Nennt eine Anzeige Ansprechpersonen mit Namen
                    oder Kontaktdaten, gehen diese Angaben mit an den KI-Dienst. Bitte
                    informiere diese Personen darüber oder nenne in der Anzeige eine
                    allgemeine Kontaktadresse.
                </p>
            </section>
        </div>
    )
}
