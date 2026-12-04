import { Link } from 'react-router-dom'
import { formatDate } from './JobTable'
import InstructionsStatus from './InstructionsStatus'

// Spalten "Zuletzt aktiv" und "KI-Anleitung" (nur Admins bekommen
// last_seen_at und bei Stellenanbietern instructions_current).
export default function UserTable({ users }) {
    const showLastSeen = users.some((u) => 'last_seen_at' in u)
    return (
        <table className="user-table">
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Kurzname</th>
                    <th>E-Mail</th>
                    <th>Rolle</th>
                    {showLastSeen && <th>Zuletzt aktiv</th>}
                    {showLastSeen && <th>KI-Anleitung</th>}
                    <th></th>
                </tr>
            </thead>
            <tbody>
                {users.length === 0 && (
                    <tr>
                        <td colSpan={showLastSeen ? 7 : 5}>
                            Noch keine Nutzer angelegt.
                        </td>
                    </tr>
                )}
                {users.map((user) => (
                    <tr key={user.id} className="clickable-row">
                        <td>
                            {user.first_name} {user.last_name}
                        </td>
                        <td>{user.short_name}</td>
                        <td>{user.email}</td>
                        <td>{user.role}</td>
                        {showLastSeen && (
                            <td>{formatDate(user.last_seen_at)}</td>
                        )}
                        {showLastSeen && (
                            <td>
                                <InstructionsStatus user={user} />
                            </td>
                        )}
                        <td>
                            <Link
                                className="row-link"
                                to={`/users/${user.id}/edit`}
                            >
                                <i className="fa-solid fa-pen"></i> Bearbeiten
                            </Link>
                        </td>
                    </tr>
                ))}
            </tbody>
        </table>
    )
}
