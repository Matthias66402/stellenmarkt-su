import { formatDate } from './JobTable'

// Stand der Anleitung zum KI-Matching bei Stellenanbieter-Konten, für Admins
// und im eigenen Profil (instructions_current liefert die API nur ihnen). Seit
// Version 3 heißt "bestätigt" auch: Selbsttest bestanden und prüfende
// Personen bestätigt (docs/compliance/ki-kompetenz.md S1).
export default function InstructionsStatus({ user }) {
    if (user.role !== 'customer' || !('instructions_current' in user)) return null
    const version = user.instructions_ack_version
    if (user.instructions_current) {
        return (
            <span className="status-chip active" title="Selbsttest bestanden, Bedingungen akzeptiert">
                Version {version} am {formatDate(user.instructions_ack_at)}
            </span>
        )
    }
    return (
        <span
            className="status-chip expiring"
            title="Sieht keine Vorschläge, Trefferzahlen oder Werte, bis die aktuelle Version bestätigt ist"
        >
            offen{version ? ` (bestätigt: Version ${version})` : ' (nie bestätigt)'}
        </span>
    )
}
