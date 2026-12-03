import { useState } from 'react'
import { apiPostBlob, saveBlob } from '../api/client'
import PasswordInput from './PasswordInput'

// Eigene Daten als ZIP herunterladen (DSGVO Art. 15/20),
// POST /api/users/me/export mit Passwortbestätigung.
export default function DataExport() {
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(false)

    async function handleSubmit(e) {
        e.preventDefault()
        setError('')
        setLoading(true)
        try {
            const { blob, filename } = await apiPostBlob('/api/users/me/export', {
                password,
            })
            saveBlob(blob, filename)
            setPassword('')
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    return (
        <section className="detail-card data-export">
            <h2>Meine Daten herunterladen</h2>
            <p className="side-empty">
                ZIP-Archiv mit allem, was zu deinem Konto gespeichert ist: Kontodaten,
                alle Lebenslauf-Versionen mit Text, Matching-Profil und Datei,
                KI-Begründungen, Anschreiben und der Verlauf des Assistenten, dazu eine
                Erklärung zu Zwecken, Empfängern und Speicherdauer.
            </p>
            <form onSubmit={handleSubmit}>
                <div>
                    <label htmlFor="export_password">
                        Zur Bestätigung dein Passwort
                    </label>
                    <PasswordInput
                        id="export_password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        autoComplete="current-password"
                        required
                    />
                </div>
                {error && <p className="form-error">{error}</p>}
                <button
                    type="submit"
                    className="subtle-btn"
                    disabled={loading || !password}
                >
                    <i className="fa-solid fa-download" />{' '}
                    {loading ? 'Wird erstellt …' : 'Daten herunterladen'}
                </button>
            </form>
        </section>
    )
}
