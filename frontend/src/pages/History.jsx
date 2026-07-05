import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../lib/api'

function formatWhen(iso) {
  if (!iso) return ''
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString()
}

function History() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    apiFetch('/api/history')
      .then((d) => active && setData(d))
      .catch((err) => active && setError(err.message || 'Could not load history.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  const verifications = data?.verifications || []
  const phishingChecks = data?.phishing_checks || []

  return (
    <div className="tool-page">
      <header className="page-head">
        <h1>My History</h1>
        <p>Click any item to reopen its full result.</p>
      </header>

      {loading && <p className="empty-note">Loading your history…</p>}
      {error && <div className="error-message">{error}</div>}

      {!loading && !error && (
        <>
          <section className="panel">
            <div className="section-heading"><span>Claim Verifications</span><small>{verifications.length} saved</small></div>
            {verifications.length === 0 ? (
              <p className="empty-note">No saved verifications yet.</p>
            ) : (
              <div className="history-list">
                {verifications.map((item) => (
                  <Link className="history-row history-link" to={`/history/verify/${item.id}`} key={`v-${item.id}`}>
                    <div className="history-main">
                      <strong>{item.verdict || 'Unknown'}</strong>
                      <p>{item.claim}</p>
                    </div>
                    <div className="history-meta">
                      <span>{item.detected_language || '—'}</span>
                      <span>{item.final_score != null ? `${Math.round(item.final_score * 100)}%` : '—'}</span>
                      <small>{formatWhen(item.created_at)}</small>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="panel">
            <div className="section-heading"><span>Phishing Scans</span><small>{phishingChecks.length} saved</small></div>
            {phishingChecks.length === 0 ? (
              <p className="empty-note">No saved phishing scans yet.</p>
            ) : (
              <div className="history-list">
                {phishingChecks.map((item) => (
                  <Link className="history-row history-link" to={`/history/phishing/${item.id}`} key={`p-${item.id}`}>
                    <div className="history-main">
                      <strong>{item.verdict || 'Unknown'}</strong>
                      <p className="phishing-url">{item.url}</p>
                    </div>
                    <div className="history-meta">
                      <span>{item.domain || '—'}</span>
                      <span>{item.risk_score != null ? `${Math.round(item.risk_score)}%` : '—'}</span>
                      <small>{formatWhen(item.created_at)}</small>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

export default History
