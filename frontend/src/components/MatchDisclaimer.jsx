// Hinweis an Trefferlisten (KI-Verordnung Art. 14, DSGVO Art. 22): Die
// Prozentwerte sind automatische Einschätzungen, entscheiden müssen Menschen.
// audience: 'employer' (Kandidatenlisten) oder 'applicant' (passende Stellen).
export default function MatchDisclaimer({ audience = 'applicant' }) {
    return (
        <p className="match-disclaimer">
            <i className="fa-solid fa-scale-balanced" />{' '}
            {audience === 'employer' ? (
                <>
                    Automatische Einschätzung der Ähnlichkeit, kein Urteil über
                    die Eignung. Bitte prüfe Lebenslauf und „Warum passt das?“
                    selbst; die Entscheidung triffst du. Wer nicht in der Liste
                    steht, ist nicht abgelehnt - die Liste zeigt nur
                    Vorschläge oberhalb einer Mindestähnlichkeit.
                </>
            ) : (
                <>
                    Automatische Einschätzung der Ähnlichkeit, kein Urteil über
                    deine Eignung; über Bewerbungen entscheiden Menschen. Hältst
                    du eine Einschätzung für falsch, kannst du unter „Warum
                    passt das?“ eine menschliche Prüfung anfordern.
                </>
            )}
        </p>
    )
}
