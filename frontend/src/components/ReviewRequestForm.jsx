import { useState } from 'react'
import { apiPost } from '../api/client'

// "Menschliche Prüfung anfordern" unter einer Matching-Begründung
// (POST /api/review-requests, api/review_requests.py) - nur für
// Bewerber:innen zu eigenen Lebensläufen.
export default function ReviewRequestForm({ jobId, resumeId }) {
    const [open, setOpen] = useState(false)
    const [message, setMessage] = useState('')
    const [sending, setSending] = useState(false)
    const [sent, setSent] = useState(false)
    const [error, setError] = useState('')

    async function handleSubmit(e) {
        e.preventDefault()
        setSending(true)
        setError('')
        try {
            await apiPost('/api/review-requests', {
                message,
                job_id: jobId,
                resume_id: resumeId,
            })
            setSent(true)
        } catch (err) {
            setError(err.message)
        } finally {
            setSending(false)
        }
    }

    if (sent) {
        return (
            <p className="tailor-ok review-request-sent">
                <i className="fa-solid fa-circle-check" /> Danke - ein Mensch
                prüft die Einschätzung. Das Ergebnis siehst du unter „Meine
                Lebensläufe“ bei deinen Prüfanfragen.
            </p>
        )
    }
    if (!open) {
        return (
            <button
                type="button"
                className="link-button review-request-toggle"
                onClick={() => setOpen(true)}
            >
                <i className="fa-regular fa-user" /> Einschätzung falsch?
                Menschliche Prüfung anfordern
            </button>
        )
    }
    return (
        <form className="review-request-form" onSubmit={handleSubmit}>
            <label htmlFor={`review-${jobId}-${resumeId}`}>
                Was ist aus deiner Sicht falsch eingeschätzt?
            </label>
            <textarea
                id={`review-${jobId}-${resumeId}`}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={3}
                minLength={10}
                maxLength={2000}
                required
                placeholder="z.B. Meine Erfahrung in der Lohnbuchhaltung wurde nicht berücksichtigt."
            />
            {error && <p className="form-error">{error}</p>}
            <div className="form-actions">
                <button
                    className="subtle-btn"
                    type="submit"
                    disabled={sending || message.trim().length < 10}
                >
                    Anfrage senden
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
