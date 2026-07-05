import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'

function formatWhen(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString()
}

function ratingText(isCorrect) {
  if (isCorrect === true) return '👍 Marked correct'
  if (isCorrect === false) return '👎 Reported wrong'
  return null
}

function Account() {
  const { user, isAdmin } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const [feedback, setFeedback] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    apiFetch('/api/feedback/mine')
      .then((rows) => active && setFeedback(Array.isArray(rows) ? rows : []))
      .catch(() => active && setFeedback([]))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="tool-page">
      <header className="page-head">
        <h1>Account</h1>
        <p>Your profile, preferences, and feedback.</p>
      </header>

      <section className="panel input-panel">
        <div className="account-row"><span>Name</span><strong>{user?.name || '—'}</strong></div>
        <div className="account-row"><span>Email</span><strong>{user?.email}</strong></div>
        <div className="account-row"><span>Role</span><strong>{isAdmin ? 'Administrator' : 'User'}</strong></div>
        <div className="account-row">
          <span>Theme</span>
          <button type="button" className="ghost-button" onClick={toggleTheme}>
            {theme === 'light' ? '🌙 Switch to dark' : '☀️ Switch to light'}
          </button>
        </div>
      </section>

      <section className="panel">
        <div className="section-heading"><span>My feedback</span>{feedback.length > 0 && <small>{feedback.length} submitted</small>}</div>
        {loading ? (
          <p className="empty-note">Loading…</p>
        ) : feedback.length === 0 ? (
          <p className="empty-note">You haven’t sent any feedback yet. Use the 👍 / 👎 buttons on a result to help us improve.</p>
        ) : (
          <ul className="my-feedback-list">
            {feedback.map((f) => (
              <li className="my-feedback-item" key={f.id}>
                <div className="my-feedback-top">
                  <span className={`type-pill type-${f.target_type}`}>{f.target_type}</span>
                  {ratingText(f.is_correct) && <span className="my-feedback-rating">{ratingText(f.is_correct)}</span>}
                  <small className="my-feedback-when">{formatWhen(f.created_at)}</small>
                </div>
                {f.target_text && <p className="my-feedback-target cell-clip">{f.target_text}</p>}
                {f.reason && <p className="my-feedback-reason">“{f.reason}”</p>}
                {f.admin_reply ? (
                  <div className="my-feedback-reply">
                    <span className="reply-label">✓ Reply from the team</span>
                    <p>{f.admin_reply}</p>
                    <small>{formatWhen(f.replied_at)}</small>
                  </div>
                ) : (
                  <small className="my-feedback-pending">Awaiting a response…</small>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

export default Account
