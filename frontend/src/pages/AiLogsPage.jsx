import { useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiGet } from '../api/client'
import DetailHeader from '../components/DetailHeader'

// KI- und Zugriffsprotokolle des Matchings (nur Admins, api/ai_logs.py;
// KI-Verordnung Art. 12/19/26). Einträge enthalten nur IDs und Werte.
const FUNCTION_LABELS = {
    matching_resumes: 'Kandidatenliste einer Stelle',
    match_count: 'Trefferzahlen (Stellenliste)',
    search_resumes: 'Personensuche (Assistent)',
    matching_jobs: 'Passende Stellen einer Person',
    match_score: 'Einzelwert Person/Stelle',
    match_explanation: 'KI-Begründung',
    injection_suspected: 'Verdacht auf Prompt-Injection',
}
const ACTION_LABELS = {
    profile_view: 'Profil geöffnet',
    resume_file: 'Lebenslauf-Datei geöffnet',
}

function formatDateTime(iso) {
    const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
    return date.toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'medium' })
}

function Actor({ row }) {
    if (!row.actor_user_id) return <span>nicht angemeldet</span>
    return (
        <Link to={`/users/${row.actor_user_id}/edit`}>
            #{row.actor_user_id} ({row.actor_role}
            {row.actor_customer_id ? `, Anbieter ${row.actor_customer_id}` : ''})
        </Link>
    )
}

function Results({ results }) {
    if (!results?.length) return <span>-</span>
    return (
        <span className="log-results">
            {results.map((r, i) => (
                <span key={i}>
                    {r.user_id != null && (
                        <Link to={`/users/${r.user_id}/edit`}>Person #{r.user_id}</Link>
                    )}
                    {r.job_id != null && r.user_id == null && (
                        <Link to={`/jobs/${r.job_id}/edit`}>Stelle #{r.job_id}</Link>
                    )}
                    {r.resume_id != null && ` (LL ${r.resume_id})`}
                    {r.score != null && ` ${(r.score * 100).toFixed(1)} %`}
                    {r.count != null && `: ${r.count}`}
                    {r.patterns && `${r.kind}: ${r.patterns.join(', ')}`}
                    {i < results.length - 1 ? '; ' : ''}
                </span>
            ))}
        </span>
    )
}

export default function AiLogsPage() {
    const { user } = useOutletContext()
    const [kind, setKind] = useState('decisions')
    const [fn, setFn] = useState('')
    const [userId, setUserId] = useState('')
    const [page, setPage] = useState(1)
    const [data, setData] = useState(null)
    const [error, setError] = useState('')

    useEffect(() => {
        if (user?.role !== 'admin') return
        const params = new URLSearchParams({ page: String(page) })
        if (userId.trim()) params.set('user_id', userId.trim())
        if (kind === 'decisions' && fn) params.set('function', fn)
        setError('')
        apiGet(`/api/ai-logs/${kind}?${params}`)
            .then(setData)
            .catch((err) => setError(err.message))
    }, [user, kind, fn, userId, page])

    if (user?.role !== 'admin') {
        return <p className="form-error">Nur für Admins.</p>
    }
    const pages = data ? Math.max(1, Math.ceil(data.total / data.per_page)) : 1
    return (
        <div className="detail-page">
            <DetailHeader
                title="KI-Protokolle"
                meta={
                    <span>
                        Ausgaben des Matchings und Zugriffe auf Profile
                        (Aufbewahrung mindestens 6 Monate)
                        {data ? ` · ${data.total} Einträge` : ''}
                    </span>
                }
            />
            <div className="log-filters">
                <select
                    value={kind}
                    onChange={(e) => {
                        setKind(e.target.value)
                        setPage(1)
                        setData(null)
                    }}
                    aria-label="Protokoll"
                >
                    <option value="decisions">KI-Ausgaben</option>
                    <option value="access">Zugriffe</option>
                </select>
                {kind === 'decisions' && (
                    <select
                        value={fn}
                        onChange={(e) => {
                            setFn(e.target.value)
                            setPage(1)
                        }}
                        aria-label="Funktion"
                    >
                        <option value="">Alle Funktionen</option>
                        {Object.entries(FUNCTION_LABELS).map(([key, label]) => (
                            <option key={key} value={key}>
                                {label}
                            </option>
                        ))}
                    </select>
                )}
                <input
                    type="number"
                    min="1"
                    placeholder="Nutzer-ID"
                    value={userId}
                    onChange={(e) => {
                        setUserId(e.target.value)
                        setPage(1)
                    }}
                    aria-label="Nutzer-ID"
                />
            </div>
            {error && <p className="form-error">{error}</p>}
            {data && (
                <div className="table-wrap">
                    <table className="log-table">
                        <thead>
                            {kind === 'decisions' ? (
                                <tr>
                                    <th>Zeit</th>
                                    <th>Funktion</th>
                                    <th>Angefragt von</th>
                                    <th>Bezug</th>
                                    <th>Ergebnis</th>
                                    <th>Profil/Modell</th>
                                </tr>
                            ) : (
                                <tr>
                                    <th>Zeit</th>
                                    <th>Aktion</th>
                                    <th>Von</th>
                                    <th>Betroffene Person</th>
                                    <th>Bezug</th>
                                </tr>
                            )}
                        </thead>
                        <tbody>
                            {data.entries.map((row) =>
                                kind === 'decisions' ? (
                                    <tr key={row.id}>
                                        <td>{formatDateTime(row.created_at)}</td>
                                        <td>{FUNCTION_LABELS[row.function] || row.function}</td>
                                        <td>
                                            <Actor row={row} />
                                        </td>
                                        <td>
                                            {row.job_id && (
                                                <Link to={`/jobs/${row.job_id}/edit`}>
                                                    Stelle #{row.job_id}
                                                </Link>
                                            )}
                                            {row.resume_id && ` LL ${row.resume_id}`}
                                            {row.detail && (
                                                <div className="log-detail">{row.detail}</div>
                                            )}
                                        </td>
                                        <td>
                                            <Results results={row.results} />
                                        </td>
                                        <td className="log-detail">
                                            v{row.profile_version} · {row.model}
                                        </td>
                                    </tr>
                                ) : (
                                    <tr key={row.id}>
                                        <td>{formatDateTime(row.created_at)}</td>
                                        <td>{ACTION_LABELS[row.action] || row.action}</td>
                                        <td>
                                            <Actor row={row} />
                                        </td>
                                        <td>
                                            <Link to={`/users/${row.subject_user_id}/edit`}>
                                                Person #{row.subject_user_id}
                                            </Link>
                                            {row.resume_id && ` (LL ${row.resume_id})`}
                                        </td>
                                        <td>
                                            {row.job_id && (
                                                <Link to={`/jobs/${row.job_id}/edit`}>
                                                    Stelle #{row.job_id}
                                                </Link>
                                            )}
                                        </td>
                                    </tr>
                                ),
                            )}
                        </tbody>
                    </table>
                    {data.entries.length === 0 && <p className="side-empty">Keine Einträge.</p>}
                </div>
            )}
            {data && pages > 1 && (
                <div className="log-pager">
                    <button
                        type="button"
                        className="subtle-btn"
                        disabled={page <= 1}
                        onClick={() => setPage(page - 1)}
                    >
                        Zurück
                    </button>
                    <span>
                        Seite {page} / {pages}
                    </span>
                    <button
                        type="button"
                        className="subtle-btn"
                        disabled={page >= pages}
                        onClick={() => setPage(page + 1)}
                    >
                        Weiter
                    </button>
                </div>
            )}
        </div>
    )
}
