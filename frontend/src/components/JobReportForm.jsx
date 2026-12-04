import { useState } from 'react'
import { Link } from 'react-router-dom'
import { apiPost } from '../api/client'

// "Anzeige melden" (Digital Services Act Art. 16, api/job_reports.py): jede
// Person, auch ohne Konto. Name und E-Mail sind Pflicht (Art. 16 Abs. 2 c);
// angemeldet nimmt das Backend sie aus dem Konto.
const REASONS = [
    ['diskriminierung', 'Diskriminierung (z.B. Alter, Geschlecht, Herkunft, Religion, Behinderung)'],
    ['betrug', 'Betrug oder Täuschung (z.B. erfundene Stelle, Datenabgriff, Vorabzahlung)'],
    ['persoenlichkeitsrecht', 'Verletzung von Persönlichkeitsrechten oder Datenschutz'],
    ['sonstiges', 'Sonstiger rechtswidriger Inhalt'],
]

export default function JobReportForm({ jobId, user }) {
    const [open, setOpen] = useState(false)
    const [reason, setReason] = useState('')
    const [message, setMessage] = useState('')
    const [name, setName] = useState('')
    const [email, setEmail] = useState('')
    const loggedIn = Boolean(user)
    const [goodFaith, setGoodFaith] = useState(false)
    const [sending, setSending] = useState(false)
    const [result, setResult] = useState(null)
    const [error, setError] = useState('')

    async function handleSubmit(e) {
        e.preventDefault()
        setSending(true)
        setError('')
        try {
            const data = await apiPost('/api/job-reports', {
                job_id: jobId,
                reason,
                message,
                name,
                email,
                good_faith: goodFaith,
            })
            setResult(data)
        } catch (err) {
            setError(err.message)
        } finally {
            setSending(false)
        }
    }

    if (result) {
        return (
            <p className="tailor-ok">
                <i className="fa-solid fa-circle-check" /> Danke, deine Meldung
                Nr. {result.id} ist eingegangen. Ein Mensch prüft sie
                {result.confirmation_mail
                    ? '; eine Bestätigung ist an deine E-Mail-Adresse unterwegs.'
                    : '.'}{' '}
                Über das Ergebnis informieren wir dich per E-Mail.
            </p>
        )
    }
    if (!open) {
        return (
            <button
                type="button"
                className="link-button job-report-toggle"
                onClick={() => setOpen(true)}
            >
                <i className="fa-regular fa-flag" /> Anzeige melden
            </button>
        )
    }
    return (
        <form className="review-request-form job-report-form" onSubmit={handleSubmit}>
            <p className="job-report-intro">
                Hältst du diese Anzeige für rechtswidrig? Ein Mensch prüft
                deine Meldung und entscheidet, ob sie entfernt wird.
            </p>
            <label htmlFor={`report-reason-${jobId}`}>Grund</label>
            <select
                id={`report-reason-${jobId}`}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                required
            >
                <option value="">Bitte auswählen</option>
                {REASONS.map(([value, label]) => (
                    <option key={value} value={value}>
                        {label}
                    </option>
                ))}
            </select>
            <label htmlFor={`report-message-${jobId}`}>
                Was genau ist rechtswidrig?
            </label>
            <textarea
                id={`report-message-${jobId}`}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={3}
                minLength={10}
                maxLength={2000}
                required
                placeholder="z.B. Die Anzeige sucht ausdrücklich Bewerber:innen „bis 35 Jahre“."
            />
            {loggedIn ? (
                <p className="job-report-intro">
                    Name und E-Mail-Adresse nehmen wir aus deinem Konto.
                </p>
            ) : (
                <>
                    <label htmlFor={`report-name-${jobId}`}>Dein Name</label>
                    <input
                        id={`report-name-${jobId}`}
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        maxLength={200}
                        required
                    />
                    <label htmlFor={`report-email-${jobId}`}>Deine E-Mail-Adresse</label>
                    <input
                        id={`report-email-${jobId}`}
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        maxLength={255}
                        required
                    />
                </>
            )}
            <label className="consent-toggle">
                <input
                    type="checkbox"
                    checked={goodFaith}
                    onChange={(e) => setGoodFaith(e.target.checked)}
                    required
                />
                <span>
                    Ich bin nach bestem Wissen überzeugt, dass meine Angaben
                    richtig und vollständig sind.
                </span>
            </label>
            <p className="job-report-intro">
                Name und E-Mail nutzen wir nur für diese Meldung (
                <Link to="/datenschutz">Datenschutzerklärung</Link>). Der
                Stellenanbieter erfährt sie nicht.
            </p>
            {error && <p className="form-error">{error}</p>}
            <div className="form-actions">
                <button
                    className="subtle-btn"
                    type="submit"
                    disabled={sending || !reason || message.trim().length < 10 || !goodFaith}
                >
                    Meldung senden
                </button>
                <button
                    className="link-button"
                    type="button"
                    onClick={() => setOpen(false)}
                    disabled={sending}
                >
                    Abbrechen
                </button>
            </div>
        </form>
    )
}
