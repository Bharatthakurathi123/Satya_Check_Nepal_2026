import { useEffect, useState } from 'react'
import { apiFetch } from '../../lib/api'
import { formatWhen, initialsOf, ratingLabel } from './shared'

// Slide-over drawer showing one feedback report in full, with a reply box.
// `item` is the row from the list; `onUpdated` receives the refreshed row.
// The parent remounts this via `key={item.id}`, so form state can initialise
// straight from props instead of syncing through an effect.
function FeedbackDetail({ item, onClose, onUpdated }) {
  const [message, setMessage] = useState(item?.admin_reply || '')
  const [resolved, setResolved] = useState(item ? item.status !== 'new' || !item.admin_reply : true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  // Close on Escape for keyboard users.
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  if (!item) return null

  const rating = ratingLabel(item.is_correct)
  const who = item.user_name || item.user_email || `User #${item.user_id ?? '—'}`

  const sendReply = async () => {
    if (!message.trim()) return
    setBusy(true)
    setError(null)
    try {
      const updated = await apiFetch(`/api/admin/feedback/${item.id}/reply`, {
        method: 'POST',
        body: { message: message.trim(), resolved },
      })
      onUpdated(updated)
    } catch (err) {
      setError(err.message || 'Could not send reply.')
    } finally {
      setBusy(false)
    }
  }

  const toggleStatus = async () => {
    setBusy(true)
    setError(null)
    try {
      const nextResolved = item.status === 'new'
      const updated = await apiFetch(`/api/admin/feedback/${item.id}?resolved=${nextResolved}`, {
        method: 'PATCH',
      })
      onUpdated(updated)
    } catch (err) {
      setError(err.message || 'Could not update status.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="drawer-overlay" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Feedback detail">
        <header className="drawer-head">
          <div className="fb-reporter">
            <span className="avatar avatar-sm">{initialsOf(item.user_name || item.user_email)}</span>
            <div>
              <strong>{who}</strong>
              {item.user_email && item.user_name && <span className="fb-email">{item.user_email}</span>}
            </div>
          </div>
          <button type="button" className="drawer-close" onClick={onClose} aria-label="Close">✕</button>
        </header>

        <div className="drawer-body">
          <div className="fb-meta-row">
            <span className={`status-pill status-${item.status}`}>{item.status === 'resolved' ? 'Resolved' : 'New'}</span>
            <span className={rating.cls}>{rating.text}</span>
            <small>{formatWhen(item.created_at)}</small>
          </div>

          <div className="fb-field">
            <span className="fb-field-label">{item.target_type === 'phishing' ? 'Scanned URL' : 'Claim checked'}</span>
            <p className="fb-target-text">{item.target_text || `#${item.target_id ?? '—'}`}</p>
            {item.target_verdict && (
              <span className="fb-verdict">Our verdict: <strong>{item.target_verdict}</strong></span>
            )}
          </div>

          <div className="fb-field">
            <span className="fb-field-label">What the user said</span>
            <p className="fb-reason">{item.reason || <em>No details provided.</em>}</p>
          </div>

          {item.admin_reply && (
            <div className="fb-field fb-existing-reply">
              <span className="fb-field-label">Your reply</span>
              <p className="fb-reason">{item.admin_reply}</p>
              <small>{item.replied_by ? `${item.replied_by} · ` : ''}{formatWhen(item.replied_at)}</small>
            </div>
          )}

          <div className="fb-field">
            <span className="fb-field-label">{item.admin_reply ? 'Edit reply' : 'Reply to user'}</span>
            <textarea
              className="text-input"
              rows={5}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Write a response the user will see on their account…"
              maxLength={2000}
              disabled={busy}
            />
            <label className="fb-resolve-check">
              <input type="checkbox" checked={resolved} onChange={(e) => setResolved(e.target.checked)} disabled={busy} />
              Mark this report as resolved
            </label>
          </div>

          {error && <div className="error-message">{error}</div>}
        </div>

        <footer className="drawer-foot">
          <button type="button" className="ghost-button" onClick={toggleStatus} disabled={busy}>
            {item.status === 'new' ? 'Mark resolved' : 'Reopen'}
          </button>
          <button type="button" className="primary-button" onClick={sendReply} disabled={busy || !message.trim()}>
            {busy && <span className="spinner" />}
            {item.admin_reply ? 'Update reply' : 'Send reply'}
          </button>
        </footer>
      </aside>
    </div>
  )
}

export default FeedbackDetail
