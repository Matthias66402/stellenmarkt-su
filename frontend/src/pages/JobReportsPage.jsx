import { useCallback, useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiGet, apiPatch } from '../api/client'
import DetailHeader from '../components/DetailHeader'

// Meldungen rechtswidriger Stellenanzeigen (nur Admins, api/job_reports.py,
// Digital Services Act Art. 16, 17). Der Admin liest die Anzeige, entscheidet
// "entfernen" oder "bestehen lassen" und begründet. Ohne SMTP zeigt die Seite
// danach die Texte für die meldende Person und den Stellenanbieter zum
// Verschicken von Hand.
function formatDateTime(iso) {
    if (!iso) return ''
    const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
    return date.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
}

const DECISION_LABELS = { removed: 'Anzeige entfernt', kept: 'Anzeige bleibt' }

function ManualNotice({ result, item }) {
    if (!result || result.mail) return null
    return (
        <div className="job-report-manual">
            <p>
                <strong>Kein E-Mail-Versand eingerichtet.</strong> Bitte diese
                Texte selbst verschicken:
            </p>
            <p>
                An <a href={`mailto:${item.reporter_email}`}>{item.reporter_email}</a>:
            </p>
            <pre>{result.reporter_text}</pre>
            {result.customer_text && (
                <>
                    <p>
                        An den Stellenanbieter
                        {result.customer_emails?.length
                            ? ` (${result.customer_emails.join(', ')})`
                            : ' (kein Konto mit E-Mail hinterlegt)'}
                        :
                    </p>
                    <pre>{result.customer_text}</pre>
                </>
            )}
        </div>
    )
}

function ReportItem({ item, onSaved }) {
    const [reason, setReason] = useState('')
    const [saving, setSaving] = useState(false)
    const [error, setError] = useState('')
    const done = item.status === 'done'

    async function decide(decision) {
        setSaving(true)
        setError('')
        try {
            const result = await apiPatch(`/api/job-reports/${item.id}`, { decision, reason })
            onSaved(result, item)
        } catch (err) {
            setError(err.message)
        } finally {
            setSaving(false)
        }
    }

    return (
        <li className="review-item">
            <div className="review-item-head">
                <strong>
                    Nr. {item.id} ·{' '}
                    {item.job_id && !done ? (
                        <Link to={`/jobs/${item.job_id}/edit`}>{item.job_position}</Link>
                    ) : (
                        item.job_position
                    )}
                    {item.customer_name && ` · ${item.customer_name}`}
                </strong>
                <span className={`status-chip ${done ? 'active' : 'expiring'}`}>
                    {done ? DECISION_LABELS[item.decision] : 'Offen'}
                </span>
            </div>
            <div className="review-item-meta">
                {formatDateTime(item.created_at)} · {item.reason_label} ·{' '}
                {item.reporter_name},{' '}
                <a href={`mailto:${item.reporter_email}`}>{item.reporter_email}</a>
            </div>
            <p className="review-item-message">{item.message}</p>
            {done ? (
                <>
                    <p className="review-item-note">
                        <i className="fa-solid fa-user-check" /> {item.decision_reason}
                    </p>
                    <div className="review-item-meta">
                        Entschieden am {formatDateTime(item.handled_at)} · Meldende Person{' '}
                        {item.reporter_notified ? 'per E-Mail informiert' : 'nicht per E-Mail informiert'}
                        {item.decision === 'removed' &&
                            ` · Stellenanbieter ${item.customer_notified ? 'per E-Mail informiert' : 'nicht per E-Mail informiert'}`}
                    </div>
                </>
            ) : (
                <>
                    <label htmlFor={`decision-${item.id}`}>
                        Begründung (geht an die meldende Person und bei Entfernung an den
                        Stellenanbieter)
                    </label>
                    <textarea
                        id={`decision-${item.id}`}
                        rows={3}
                        value={reason}
                        maxLength={2000}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="z.B. Die Anzeige verlangt ein Höchstalter von 35 Jahren. Das benachteiligt ältere Bewerber:innen und verstößt gegen § 11 AGG."
                    />
                    <div className="form-actions">
                        <button
                            className="danger-btn"
                            type="button"
                            onClick={() => decide('removed')}
                            disabled={saving || reason.trim().length < 10}
                        >
                            Anzeige entfernen
                        </button>
                        <button
                            className="subtle-btn"
                            type="button"
                            onClick={() => decide('kept')}
                            disabled={saving || reason.trim().length < 10}
                        >
                            Anzeige bleibt
                        </button>
                    </div>
                </>
            )}
            {error && <p className="form-error">{error}</p>}
        </li>
    )
}

export default function JobReportsPage() {
    const { user } = useOutletContext()
    const [status, setStatus] = useState('open')
    const [data, setData] = useState(null)
    const [error, setError] = useState('')
    // Texte der letzten Entscheidung, wenn kein E-Mail-Versand eingerichtet ist
    const [manual, setManual] = useState(null)

    const load = useCallback(() => {
        apiGet(`/api/job-reports?status=${status}`)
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
                title="Meldungen"
                meta={
                    <span>
                        Gemeldete Stellenanzeigen (Digital Services Act)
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
                        <option value="done">Entschieden</option>
                        <option value="">Alle</option>
                    </select>
                }
            />
            {error && <p className="form-error">{error}</p>}
            {manual && <ManualNotice result={manual.result} item={manual.item} />}
            {data &&
                (data.job_reports.length > 0 ? (
                    <ul className="review-list">
                        {data.job_reports.map((item) => (
                            <ReportItem
                                key={item.id}
                                item={item}
                                onSaved={(result, decided) => {
                                    setManual(result.mail ? null : { result, item: decided })
                                    load()
                                }}
                            />
                        ))}
                    </ul>
                ) : (
                    <p className="side-empty">Keine Meldungen.</p>
                ))}
        </div>
    )
}
