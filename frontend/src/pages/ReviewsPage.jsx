import { useCallback, useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiGet, apiPatch } from '../api/client'
import DetailHeader from '../components/DetailHeader'

// Anfragen auf menschliche Prüfung einer Matching-Einschätzung (nur Admins,
// api/review_requests.py). Der Admin öffnet die Person mit ?job=<id> (dort
// stehen Einschätzung, Begründung und Lebenslauf), prüft und hält das
// Ergebnis fest (feste Auswahl + Begründung) - die Person sieht beides unter
// "Meine Lebensläufe".
function formatDateTime(iso) {
    if (!iso) return ''
    const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
    return date.toLocaleString('de-DE', {
        dateStyle: 'medium',
        timeStyle: 'short',
    })
}

function ReviewItem({ item, outcomes, onSaved }) {
    const [note, setNote] = useState(item.admin_note || '')
    const [outcome, setOutcome] = useState(item.outcome || '')
    const [saving, setSaving] = useState(false)
    const [error, setError] = useState('')
    const done = item.status === 'done'

    async function save(status) {
        setSaving(true)
        setError('')
        try {
            await apiPatch(`/api/review-requests/${item.id}`, {
                status,
                outcome: outcome || null,
                admin_note: note,
            })
            onSaved()
        } catch (err) {
            setError(err.message)
        } finally {
            setSaving(false)
        }
    }

    const personLink = item.job_id
        ? `/users/${item.user_id}/edit?job=${item.job_id}`
        : `/users/${item.user_id}/edit`
    return (
        <li className="review-item">
            <div className="review-item-head">
                <strong>
                    <Link to={personLink}>{item.user_name}</Link>
                    {item.job_position && (
                        <>
                            {' · '}
                            <Link to={`/jobs/${item.job_id}/edit`}>
                                {item.job_position}
                            </Link>
                        </>
                    )}
                </strong>
                <span className={`status-chip ${done ? 'active' : 'expiring'}`}>
                    {done ? 'Erledigt' : 'Offen'}
                </span>
            </div>
            <div className="review-item-meta">
                {formatDateTime(item.created_at)}
                {item.similarity && ` · Einschätzung damals ${item.similarity} %`}
                {' · '}
                <a href={`mailto:${item.user_email}`}>{item.user_email}</a>
            </div>
            <p className="review-item-message">{item.message}</p>
            {done ? (
                <>
                    <p className="review-item-note">
                        <i className="fa-solid fa-user-check" />{' '}
                        {item.outcome_label && (
                            <strong>{item.outcome_label}: </strong>
                        )}
                        {item.admin_note}
                    </p>
                    <div className="review-item-meta">
                        Erledigt am {formatDateTime(item.handled_at)}{' '}
                        <button
                            type="button"
                            className="link-button"
                            onClick={() => save('open')}
                            disabled={saving}
                        >
                            Wieder öffnen
                        </button>
                    </div>
                </>
            ) : (
                <>
                    <fieldset className="review-outcome">
                        <legend>Ergebnis der Prüfung (sieht die Person)</legend>
                        {Object.entries(outcomes).map(([value, label]) => (
                            <label key={value}>
                                <input
                                    type="radio"
                                    name={`outcome-${item.id}`}
                                    value={value}
                                    checked={outcome === value}
                                    onChange={() => setOutcome(value)}
                                />{' '}
                                {label}
                            </label>
                        ))}
                    </fieldset>
                    <label htmlFor={`note-${item.id}`}>
                        Begründung (sieht die Person)
                    </label>
                    <textarea
                        id={`note-${item.id}`}
                        rows={3}
                        value={note}
                        maxLength={2000}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="z.B. Geprüft: Die Lohnbuchhaltung ist berücksichtigt, die Stelle verlangt aber Bilanzierung nach HGB."
                    />
                    <button
                        className="subtle-btn"
                        type="button"
                        onClick={() => save('done')}
                        disabled={saving || !outcome || !note.trim()}
                    >
                        Als erledigt markieren
                    </button>
                </>
            )}
            {error && <p className="form-error">{error}</p>}
        </li>
    )
}

export default function ReviewsPage() {
    const { user } = useOutletContext()
    const [status, setStatus] = useState('open')
    const [data, setData] = useState(null)
    const [error, setError] = useState('')

    const load = useCallback(() => {
        apiGet(`/api/review-requests?status=${status}`)
            .then(setData)
            .catch((err) => setError(err.message))
    }, [status])

    useEffect(() => {
        if (user?.role === 'admin') load()
    }, [user, load])

    if (user?.role !== 'admin') {
        return <p className="form-error">Nur für Admins.</p>
    }
    return (
        <div className="detail-page">
            <DetailHeader
                title="Prüfanfragen"
                meta={
                    <span>
                        Bitten um menschliche Prüfung einer
                        Matching-Einschätzung
                        {data ? ` · ${data.open_count} offen` : ''}
                    </span>
                }
                actions={
                    <select
                        value={status}
                        onChange={(e) => setStatus(e.target.value)}
                        aria-label="Status"
                    >
                        <option value="open">Offen</option>
                        <option value="done">Erledigt</option>
                        <option value="">Alle</option>
                    </select>
                }
            />
            {error && <p className="form-error">{error}</p>}
            {data &&
                (data.review_requests.length > 0 ? (
                    <ul className="review-list">
                        {data.review_requests.map((item) => (
                            <ReviewItem
                                key={item.id}
                                item={item}
                                outcomes={data.outcomes || {}}
                                onSaved={load}
                            />
                        ))}
                    </ul>
                ) : (
                    <p className="side-empty">Keine Anfragen.</p>
                ))}
        </div>
    )
}
