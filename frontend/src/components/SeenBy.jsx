import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'
import MatchExplanation from './MatchExplanation'

// "Wer hat dich gesehen?" (KI-Verordnung Art. 86): Zugriffe von
// Stellenanbietern/Administration und Matching-Ausgaben, in denen die Person
// vorkam - aus dem Zugriffs- und KI-Protokoll (GET /api/users/me/seen-by).
// Zu Vorschlägen für eine Stelle gibt es die Begründung samt Prüfanfrage.
function formatDate(iso) {
    const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
    return date.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

function pct(score) {
    return score != null ? ` (${(score * 100).toFixed(1)} %)` : ''
}

function JobName({ event }) {
    if (!event.job_position) return 'eine Stelle'
    return (
        <>
            „<Link to={`/jobs/${event.job_id}/edit`}>{event.job_position}</Link>“
        </>
    )
}

function describe(event) {
    const who = event.by === 'admin' ? 'Die Administration' : event.company || 'Ein Stellenanbieter'
    switch (event.kind) {
        case 'suggested':
            return (
                <>
                    {event.by === 'admin' ? 'Der Administration' : event.company || 'Einem Stellenanbieter'}{' '}
                    wurdest du als passend für <JobName event={event} /> vorgeschlagen{pct(event.score)}.
                </>
            )
        case 'score_viewed':
            return (
                <>
                    {who} hat deine Passung zu <JobName event={event} /> angesehen{pct(event.score)}.
                </>
            )
        case 'explained':
            return (
                <>
                    {who} hat die Begründung zu <JobName event={event} /> abgerufen.
                </>
            )
        case 'search':
            return <>{who} hat dich über die Personensuche des KI-Assistenten gefunden{pct(event.score)}.</>
        case 'profile_view':
            return (
                <>
                    {who} hat dein Profil geöffnet
                    {event.job_id ? (
                        <>
                            {' '}
                            (zu <JobName event={event} />)
                        </>
                    ) : null}
                    .
                </>
            )
        case 'resume_file':
            return <>{who} hat deinen Lebenslauf geöffnet.</>
        default:
            return <>{who}: {event.kind}</>
    }
}

export default function SeenBy() {
    const [data, setData] = useState(null)

    useEffect(() => {
        apiGet('/api/users/me/seen-by')
            .then(setData)
            .catch(() => setData({ events: [] }))
    }, [])

    if (!data) return null
    // Begründung je Stelle nur einmal (beim neuesten Vorschlag) anbieten.
    const explained = new Set()
    return (
        <section className="match-panel">
            <div className="match-panel-head">
                <span className="icon-circle">
                    <i className="fa-regular fa-eye" />
                </span>
                <div>
                    <h2>Wer hat dich gesehen?</h2>
                    <div className="match-panel-hint">
                        Stellenanbieter und Administration, letzte {data.retention_days} Tage
                    </div>
                </div>
            </div>
            {data.events.length === 0 ? (
                <p className="side-empty">
                    Bisher hat dich kein Stellenanbieter gesehen.
                </p>
            ) : (
                <ul className="review-list review-list-scroll">
                    {data.events.map((event, i) => {
                        const showExplanation =
                            ['suggested', 'score_viewed'].includes(event.kind) &&
                            event.job_id &&
                            event.resume_id &&
                            !explained.has(event.job_id)
                        if (showExplanation) explained.add(event.job_id)
                        return (
                            <li key={i} className="review-item seen-by-item">
                                <div className="review-item-meta">
                                    {formatDate(event.at)}
                                    {event.count > 1 && ` · ${event.count}×`}
                                </div>
                                <p className="review-item-message">{describe(event)}</p>
                                {showExplanation && (
                                    <MatchExplanation
                                        jobId={event.job_id}
                                        resumeId={event.resume_id}
                                        canRequestReview
                                    />
                                )}
                            </li>
                        )
                    })}
                </ul>
            )}
        </section>
    )
}
