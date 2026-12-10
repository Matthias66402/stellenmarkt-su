import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiGet } from '../api/client'

// Eigene Anfragen auf menschliche Prüfung mit Status und Ergebnis
// (GET /api/review-requests/mine). Ohne Anfragen wird nichts angezeigt.
export default function MyReviewRequests() {
    const [items, setItems] = useState(null)

    useEffect(() => {
        apiGet('/api/review-requests/mine')
            .then((data) => setItems(data.review_requests))
            .catch(() => setItems([]))
    }, [])

    if (!items || items.length === 0) return null
    return (
        <section className="match-panel">
            <div className="match-panel-head">
                <span className="icon-circle">
                    <i className="fa-solid fa-scale-balanced" />
                </span>
                <div>
                    <h2>Deine Prüfanfragen</h2>
                    <div className="match-panel-hint">
                        Menschliche Prüfung von Einschätzungen
                    </div>
                </div>
            </div>
            <ul className="review-list review-list-scroll">
                {items.map((item) => (
                    <li key={item.id} className="review-item">
                        <div className="review-item-head">
                            <strong>
                                {item.job_id && item.job_position ? (
                                    <Link to={`/jobs/${item.job_id}/edit`}>
                                        {item.job_position}
                                    </Link>
                                ) : (
                                    'Allgemein'
                                )}
                            </strong>
                            <span
                                className={`status-chip ${item.status === 'done' ? 'active' : 'expiring'}`}
                            >
                                {item.status === 'done' ? 'Geprüft' : 'In Prüfung'}
                            </span>
                        </div>
                        <p className="review-item-message">{item.message}</p>
                        {item.admin_note && (
                            <p className="review-item-note">
                                <i className="fa-solid fa-user-check" />{' '}
                                {item.outcome_label && (
                                    <strong>{item.outcome_label}: </strong>
                                )}
                                {item.admin_note}
                            </p>
                        )}
                    </li>
                ))}
            </ul>
        </section>
    )
}
