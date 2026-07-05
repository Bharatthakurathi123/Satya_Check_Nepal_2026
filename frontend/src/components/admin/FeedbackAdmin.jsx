import { useEffect, useMemo, useState } from 'react'
import { apiFetch } from '../../lib/api'
import FeedbackDetail from './FeedbackDetail'
import { formatWhen, initialsOf, ratingLabel } from './shared'

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'new', label: 'New' },
  { key: 'resolved', label: 'Resolved' },
]

function FeedbackAdmin() {
  const [items, setItems] = useState([])
  const [filter, setFilter] = useState('all')
  const [selectedId, setSelectedId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true
    apiFetch('/api/admin/feedback?limit=200')
      .then((rows) => active && setItems(Array.isArray(rows) ? rows : []))
      .catch((err) => active && setError(err.message || 'Could not load feedback.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  const visible = useMemo(
    () => (filter === 'all' ? items : items.filter((i) => i.status === filter)),
    [items, filter],
  )
  const newCount = useMemo(() => items.filter((i) => i.status === 'new').length, [items])

  const selected = items.find((i) => i.id === selectedId) || null

  const applyUpdate = (updated) => {
    setItems((prev) => prev.map((i) => (i.id === updated.id ? updated : i)))
  }

  if (loading) return <p className="empty-note">Loading feedback…</p>
  if (error) return <div className="error-message">{error}</div>

  return (
    <section className="panel fb-panel">
      <div className="fb-toolbar">
        <div className="section-heading fb-heading">
          <span>Feedback inbox</span>
          {newCount > 0 && <span className="badge-count">{newCount} new</span>}
        </div>
        <div className="fb-filters">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              className={`chip ${filter === f.key ? 'chip-active' : ''}`}
              onClick={() => setFilter(f.key)}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {visible.length === 0 ? (
        <p className="empty-note">No feedback in this view.</p>
      ) : (
        <ul className="fb-list">
          {visible.map((item) => {
            const rating = ratingLabel(item.is_correct)
            return (
              <li key={item.id}>
                <button type="button" className="fb-card" onClick={() => setSelectedId(item.id)}>
                  <span className="avatar avatar-sm">{initialsOf(item.user_name || item.user_email)}</span>
                  <div className="fb-card-main">
                    <div className="fb-card-top">
                      <strong className="cell-clip">{item.user_name || item.user_email || `User #${item.user_id ?? '—'}`}</strong>
                      <span className={`type-pill type-${item.target_type}`}>{item.target_type}</span>
                      <span className={rating.cls}>{rating.text}</span>
                    </div>
                    <p className="fb-card-target cell-clip">{item.target_text || `#${item.target_id ?? '—'}`}</p>
                    {item.reason && <p className="fb-card-reason cell-clip">“{item.reason}”</p>}
                  </div>
                  <div className="fb-card-side">
                    <span className={`status-pill status-${item.status}`}>{item.status === 'resolved' ? 'Resolved' : 'New'}</span>
                    <small>{formatWhen(item.created_at)}</small>
                    {item.admin_reply && <small className="fb-replied">↩ replied</small>}
                  </div>
                </button>
              </li>
            )
          })}
        </ul>
      )}

      <FeedbackDetail key={selectedId ?? 'none'} item={selected} onClose={() => setSelectedId(null)} onUpdated={applyUpdate} />
    </section>
  )
}

export default FeedbackAdmin
