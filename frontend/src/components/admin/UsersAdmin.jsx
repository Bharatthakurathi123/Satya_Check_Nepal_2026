import { useEffect, useState } from 'react'
import { apiFetch } from '../../lib/api'
import { formatWhen, initialsOf } from './shared'

function UsersAdmin() {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [actionError, setActionError] = useState(null)

  useEffect(() => {
    let active = true
    apiFetch('/api/admin/users?limit=500')
      .then((rows) => active && setUsers(Array.isArray(rows) ? rows : []))
      .catch((err) => active && setError(err.message || 'Could not load users.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  const patchUser = async (user, body) => {
    setBusyId(user.id)
    setActionError(null)
    try {
      const updated = await apiFetch(`/api/admin/users/${user.id}`, { method: 'PATCH', body })
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? { ...u, ...updated } : u)))
    } catch (err) {
      setActionError(err.message || 'Could not update user.')
    } finally {
      setBusyId(null)
    }
  }

  if (loading) return <p className="empty-note">Loading users…</p>
  if (error) return <div className="error-message">{error}</div>

  return (
    <section className="panel">
      <div className="section-heading"><span>Users</span><small>{users.length} total</small></div>
      {actionError && <div className="error-message">{actionError}</div>}

      <div className="admin-table users-table">
        <div className="admin-table-head">
          <span>User</span><span>Role</span><span>Status</span><span>Activity</span><span>Joined</span><span>Actions</span>
        </div>
        {users.map((u) => {
          const busy = busyId === u.id
          return (
            <div className="admin-table-row user-row" key={u.id}>
              <span className="user-cell">
                <span className="avatar avatar-sm">{initialsOf(u.name || u.email)}</span>
                <span className="user-id">
                  <strong className="cell-clip">{u.name || '—'}</strong>
                  <small className="cell-clip">{u.email}{u.is_self ? ' · you' : ''}</small>
                </span>
              </span>
              <span>
                <span className={`role-pill role-${u.role}`}>{u.role}</span>
              </span>
              <span>
                <span className={`status-pill ${u.is_active ? 'status-resolved' : 'status-disabled'}`}>
                  {u.is_active ? 'Active' : 'Disabled'}
                </span>
              </span>
              <small className="user-activity">
                {u.verifications ?? 0} verify · {u.phishing_checks ?? 0} scan · {u.feedback ?? 0} fb
              </small>
              <small>{formatWhen(u.created_at)}</small>
              <span className="user-actions">
                {u.is_self ? (
                  <span className="muted-note">—</span>
                ) : (
                  <>
                    <button
                      type="button"
                      className="mini-button"
                      disabled={busy}
                      onClick={() => patchUser(u, { role: u.role === 'admin' ? 'user' : 'admin' })}
                    >
                      {u.role === 'admin' ? 'Revoke admin' : 'Make admin'}
                    </button>
                    <button
                      type="button"
                      className={`mini-button ${u.is_active ? 'mini-button-danger' : ''}`}
                      disabled={busy}
                      onClick={() => patchUser(u, { is_active: !u.is_active })}
                    >
                      {u.is_active ? 'Disable' : 'Enable'}
                    </button>
                  </>
                )}
              </span>
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default UsersAdmin
