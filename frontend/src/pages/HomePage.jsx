import { useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { apiDelete, apiGet, apiPost } from '../api/client'
import { getFingerprint } from '../api/fingerprint'
import LoginForm from '../components/LoginForm'
import { AiDraftNotice } from '../components/AiBadge'

function formatDuration(seconds) {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor((seconds % 3600) / 60)
    const s = seconds % 60
    if (h > 0) return `${h} Std. ${m} Min.`
    if (m > 0) return `${m} Min. ${s} Sek.`
    return `${s} Sek.`
}

const WAITING_TEXT = 'Die KI wartet auf deine Frage ...'

// Markdown-Links des Assistenten auf Stellen-Detailseiten und Nutzerprofile, z.B.
// [Buchhalterin](/jobs/2/edit) bzw. [Max Muster](/users/5/edit) (Pfade aus
// job_link()/user_link() in services/assistant_service.py; das Nutzerprofil
// prüft die Rechte selbst). Nur genau diese Muster werden klickbar - andere
// Links/URLs und HTML bleiben reiner Text (React escaped ihn), das Modell kann
// also nichts Fremdes einschleusen.
const JOB_LINK_RE = /\[([^\]\n]+)\]\((\/(?:jobs|users)\/\d+\/edit)\)/g

function renderAnswer(text) {
    const parts = []
    let last = 0
    for (const match of text.matchAll(JOB_LINK_RE)) {
        parts.push(text.slice(last, match.index))
        parts.push(
            <Link key={match.index} to={match[2]}>
                {match[1]}
            </Link>,
        )
        last = match.index + match[0].length
    }
    parts.push(text.slice(last))
    return parts
}

export default function HomePage() {
    const { user } = useOutletContext()
    const [models, setModels] = useState(null)
    const [model, setModel] = useState('')
    const [question, setQuestion] = useState('')
    const [answer, setAnswer] = useState(WAITING_TEXT)
    const [asking, setAsking] = useState(false)
    // Der Assistent merkt sich frühere Fragen (Verlauf je Gerät/Login auf dem
    // Server, services/assistant_memory.py) - "Neues Gespräch" löscht ihn.
    const [hasHistory, setHasHistory] = useState(false)
    const [resetting, setResetting] = useState(false)
    const [error, setError] = useState('')
    // Limit/Sperre vom Server (429/403, services/assistant_guard.py):
    // { message, banned, until } - until = Zeitpunkt (ms), ab dem wieder gefragt werden darf.
    const [limit, setLimit] = useState(null)
    const [now, setNow] = useState(Date.now())

    useEffect(() => {
        apiGet('/api/assistant')
            .then((data) => {
                setModels(data.models)
                setModel(data.default_model)
                setHasHistory(Boolean(data.has_history))
            })
            .catch((err) => setError(err.message))
        // Fingerprint schon vorab berechnen, damit die erste Frage nicht wartet.
        getFingerprint()
    }, [])

    // Sekündlicher Countdown, solange ein Limit aktiv ist.
    useEffect(() => {
        if (!limit) return undefined
        const timer = setInterval(() => {
            const current = Date.now()
            setNow(current)
            if (current >= limit.until) setLimit(null)
        }, 1000)
        return () => clearInterval(timer)
    }, [limit])

    const limitSeconds = limit
        ? Math.max(0, Math.ceil((limit.until - now) / 1000))
        : 0

    async function handleSubmit(e) {
        e.preventDefault()
        setAsking(true)
        setError('')
        setAnswer('')
        try {
            const fingerprint = await getFingerprint()
            const data = await apiPost(
                '/api/assistant/ask',
                { question, model },
                fingerprint ? { 'X-Client-Fingerprint': fingerprint } : {},
            )
            setAnswer(data.answer)
            setModel(data.model)
            setHasHistory(true)
        } catch (err) {
            if (err.status === 429 || err.status === 403) {
                const retryAfter = Number(err.data?.retry_after) || 60
                setNow(Date.now())
                setLimit({
                    message: err.message,
                    banned: err.status === 403,
                    until: Date.now() + retryAfter * 1000,
                })
            } else {
                setError(err.message)
            }
        } finally {
            setAsking(false)
        }
    }

    async function handleNewConversation() {
        setResetting(true)
        setError('')
        try {
            await apiDelete('/api/assistant/history')
            setHasHistory(false)
            setQuestion('')
            setAnswer(WAITING_TEXT)
        } catch (err) {
            setError(err.message)
        } finally {
            setResetting(false)
        }
    }

    return (
        // Ausgeloggt zwei eigenständige Karten nebeneinander (Layout-Regeln wie
        // bei den Detailseiten): links der KI-Assistent, rechts der Login - auf
        // schmalen Bildschirmen rutscht der Login darunter. Eingeloggt bleibt
        // es eine Karte in voller Breite.
        <div className="detail-layout">
            <div
                className="scroll full"
                style={{ flex: '999 1 560px', minWidth: 0 }}
            >
                <h1 id="greetings"><span className="wand">🪄</span> KI-Assistent</h1>
                <p className="subtitle">Wie kann ich Dir helfen?</p>
                {/* Karte in voller Breite wie die übrigen Seiten, das Formular
                    selbst bleibt schmal - eine einzeilige Frage über 1200px
                    liest sich schlecht. */}
                <div style={{ maxWidth: 640 }}>
                    {error && <p className="form-error">{error}</p>}
                    {limit && (
                        <div className="limit-notice" role="alert">
                            <i
                                className={`fa-solid ${limit.banned ? 'fa-ban' : 'fa-hourglass-half'}`}
                            />
                            <div>
                                <strong>
                                    {limit.banned
                                        ? 'Zugriff vorübergehend gesperrt'
                                        : 'Limit erreicht'}
                                </strong>
                                <p>{limit.message}</p>
                                <p className="limit-notice-countdown">
                                    Wieder möglich in{' '}
                                    {formatDuration(limitSeconds)}
                                </p>
                            </div>
                        </div>
                    )}
                    <form onSubmit={handleSubmit}>
                        <div>
                            <label htmlFor="name-input">Deine Frage</label>
                            <input
                                id="name-input"
                                type="text"
                                value={question}
                                onChange={(e) => setQuestion(e.target.value)}
                                placeholder="Was möchtest du wissen?"
                            />
                        </div>
                        <div className="hidden">
                            <label htmlFor="wizard-select">
                                Welches KI-Modell?
                            </label>
                            <select
                                id="wizard-select"
                                value={model}
                                onChange={(e) => setModel(e.target.value)}
                                disabled={!models}
                            >
                                {models &&
                                    Object.entries(models).map(
                                        ([modelId, label]) => (
                                            <option
                                                key={modelId}
                                                value={modelId}
                                            >
                                                {label}
                                            </option>
                                        ),
                                    )}
                            </select>
                        </div>
                        <div className="form-actions">
                            <button
                                id="special-btn"
                                type="submit"
                                style={{ flex: 1 }}
                                disabled={asking || !question.trim() || !!limit}
                            >
                                ✨ Anfrage
                            </button>
                            <button
                                type="button"
                                className="subtle-btn"
                                onClick={handleNewConversation}
                                disabled={!hasHistory || asking || resetting}
                                title="Bisherige Fragen vergessen und von vorn beginnen"
                            >
                                <i className="fa-solid fa-rotate-left" />
                                Neues Gespräch
                            </button>
                        </div>
                    </form>
                    <AiDraftNotice>
                        Du chattest mit einer KI. Antworten können fehlerhaft
                        sein - bitte prüfe wichtige Angaben in der Stelle bzw.
                        im Profil selbst.
                    </AiDraftNotice>
                    <div className="answer-wrap">
                        <p id="answer">{renderAnswer(answer)}</p>
                        <div
                            className={`generating-indicator${asking ? ' visible' : ''}`}
                        >
                            <span className="spinner" />
                        </div>
                    </div>
                </div>
            </div>
            {user === null && (
                <div
                    className="scroll"
                    style={{ flex: '1 1 340px', minWidth: 0 }}
                >
                    <div className="side-panel-head">
                        <span className="icon-circle">
                            <i className="fa-solid fa-right-to-bracket" />
                        </span>
                        <div>
                            <h2>Anmelden</h2>
                            <div className="side-panel-hint">
                                Für Lebenslauf-Matching und eigene
                                Stellenangebote
                            </div>
                        </div>
                    </div>
                    <LoginForm idPrefix="home-login-" />
                    <p className="side-panel-hint">
                        Noch kein Konto?{' '}
                        <Link to="/register">Jetzt registrieren</Link>
                    </p>
                </div>
            )}
        </div>
    )
}
