import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { apiFetch } from '../lib/api'
import { useAuth } from '../context/AuthContext'

// targetType: 'verify' | 'phishing', targetId: the persisted result id.
function FeedbackButtons({ targetType, targetId }) {
  const { isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [showReason, setShowReason] = useState(false)
  const [reason, setReason] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  if (!targetId) return null

  const goLogin = () => navigate(`/login?next=${encodeURIComponent(location.pathname)}`)

  const send = async (isCorrect, reasonText) => {
    if (!isAuthenticated) return goLogin()
    setBusy(true)
    setError(null)
    try {
      await apiFetch('/api/feedback', {
        method: 'POST',
        body: { target_type: targetType, target_id: targetId, is_correct: isCorrect, reason: reasonText || null },
      })
      setSubmitted(true)
    } catch (err) {
      setError(err.message || 'Could not send feedback.')
    } finally {
      setBusy(false)
    }
  }

  if (submitted) {
    return <div className="feedback-bar feedback-thanks">✓ Thanks for your feedback.</div>
  }

  return (
    <div className="feedback-bar">
      <span className="feedback-label">Was this result accurate?</span>
      <div className="feedback-actions">
        <button type="button" className="feedback-btn feedback-yes" disabled={busy} onClick={() => send(true, null)}>
          👍 Correct
        </button>
        <button
          type="button"
          className="feedback-btn feedback-no"
          disabled={busy}
          onClick={() => (isAuthenticated ? setShowReason((v) => !v) : goLogin())}
        >
          👎 Report wrong result
        </button>
      </div>

      {showReason && (
        <div className="feedback-reason">
          <textarea
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="What was wrong? (optional)"
            maxLength={2000}
            rows={3}
          />
          <button type="button" className="primary-button" disabled={busy} onClick={() => send(false, reason.trim())}>
            {busy && <span className="spinner" />}
            Submit report
          </button>
        </div>
      )}

      {error && <div className="error-message">{error}</div>}
      {!isAuthenticated && <small className="feedback-hint">Log in to send feedback.</small>}
    </div>
  )
}

export default FeedbackButtons
