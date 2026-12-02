import { useEffect, useState } from 'react'
import { apiPut } from '../api/client'
import { formatDate } from './JobTable'

// Einwilligung, für Stellenanbieter sichtbar zu sein (Standard nein,
// PUT /api/users/me/visibility, jederzeit widerrufbar - Art. 7 DSGVO).
// Verwendet in "Meine Lebensläufe" und im eigenen Profil (Rolle 'user').
export default function VisibilityConsent({ visible, consentAt, onChange }) {
    const [checked, setChecked] = useState(Boolean(visible))
    const [since, setSince] = useState(consentAt ?? null)
    const [saving, setSaving] = useState(false)
    const [message, setMessage] = useState('')
    const [error, setError] = useState('')

    useEffect(() => {
        setChecked(Boolean(visible))
        setSince(consentAt ?? null)
    }, [visible, consentAt])

    async function handleChange(e) {
        const next = e.target.checked
        setSaving(true)
        setError('')
        setMessage('')
        try {
            const data = await apiPut('/api/users/me/visibility', {
                visible: next,
            })
            setChecked(data.visible_to_employers)
            setSince(data.visible_consent_at)
            setMessage(
                data.visible_to_employers
                    ? 'Stellenanbieter können dein Profil und deine Lebensläufe jetzt sehen.'
                    : 'Dein Profil ist für Stellenanbieter nicht mehr sichtbar.',
            )
            onChange?.(data.visible_to_employers)
        } catch (err) {
            setError(err.message)
        } finally {
            setSaving(false)
        }
    }

    return (
        <section className="detail-card">
            <h2>Sichtbarkeit für Stellenanbieter</h2>
            <label className="consent-toggle">
                <input
                    type="checkbox"
                    checked={checked}
                    disabled={saving}
                    onChange={handleChange}
                />{' '}
                Stellenanbieter dürfen mein Profil und meine Lebensläufe sehen
            </label>
            {checked && since && (
                <p className="side-empty">
                    Einwilligung erteilt am {formatDate(since)}.
                </p>
            )}
            <p className="side-empty">
                Freiwillig und jederzeit widerrufbar. Ohne dein Häkchen
                erscheinst du nicht in den Kandidatenlisten, der Personensuche
                oder der Nutzerliste der Stellenanbieter. Passende Stellen
                siehst du in jedem Fall.
            </p>
            {message && <p className="detail-message">{message}</p>}
            {error && <p className="form-error">{error}</p>}
        </section>
    )
}
