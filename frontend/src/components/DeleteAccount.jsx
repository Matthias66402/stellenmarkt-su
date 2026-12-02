import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiDelete } from '../api/client'
import { useConfirm } from './ConfirmProvider'
import PasswordInput from './PasswordInput'

// Eigenes Konto endgültig löschen (DSGVO Art. 17), DELETE /api/users/me mit
// Passwortbestätigung. Danach ist die Sitzung beendet.
export default function DeleteAccount({ refreshUser }) {
    const confirm = useConfirm()
    const navigate = useNavigate()
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [deleting, setDeleting] = useState(false)

    async function handleSubmit(e) {
        e.preventDefault()
        setError('')
        if (
            !(await confirm(
                'Konto wirklich endgültig löschen? Alle Lebensläufe, Anschreiben und der Assistent-Verlauf werden gelöscht. Das lässt sich nicht rückgängig machen.',
            ))
        )
            return
        setDeleting(true)
        try {
            await apiDelete('/api/users/me', { password })
            await refreshUser()
            navigate('/', { replace: true })
        } catch (err) {
            setError(err.message)
            setDeleting(false)
        }
    }

    return (
        <section className="detail-card delete-account">
            <h2>Konto löschen</h2>
            <p className="side-empty">
                Löscht dein Konto endgültig: deine Daten, alle Lebensläufe (auch
                die Dateien), Matching-Profile, Anschreiben und den Verlauf des
                Assistenten. Verschlüsselte Sicherungskopien werden nach
                spätestens 14 Tagen überschrieben.
            </p>
            <form onSubmit={handleSubmit}>
                <div>
                    <label htmlFor="delete_password">
                        Zur Bestätigung dein Passwort
                    </label>
                    <PasswordInput
                        id="delete_password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        autoComplete="current-password"
                        required
                    />
                </div>
                {error && <p className="form-error">{error}</p>}
                <button
                    type="submit"
                    className="danger-btn"
                    disabled={deleting || !password}
                >
                    <i className="fa-solid fa-trash" /> Konto endgültig löschen
                </button>
            </form>
        </section>
    )
}
