// KI-Kennzeichnung (Art. 50 KI-Verordnung): markiert Stellenanzeigen,
// Lebensläufe und Anschreiben, deren Text die KI erzeugt hat (Feld
// ai_generated bzw. bei Anschreiben immer). Die PDFs tragen den Vermerk
// zusätzlich in den Metadaten (services/pdf_service.py).
export default function AiBadge({ label = 'Mit KI erstellt', title }) {
    return (
        <span
            className="status-chip ai-badge"
            title={
                title ||
                'Dieser Text wurde von einer KI erstellt bzw. aus einem Dokument zusammengefasst und kann Fehler enthalten.'
            }
        >
            <i className="fa-solid fa-wand-magic-sparkles" /> {label}
        </span>
    )
}

// Hinweis über KI-Entwürfen (Anschreiben, zugeschnittener Lebenslauf).
export function AiDraftNotice({ children }) {
    return (
        <p className="ai-notice">
            <i className="fa-solid fa-wand-magic-sparkles" />{' '}
            {children ||
                'KI-Entwurf: Bitte prüfe alle Angaben, bevor du ihn verwendest. Er kann Fehler oder nicht zutreffende Aussagen enthalten.'}
        </p>
    )
}
