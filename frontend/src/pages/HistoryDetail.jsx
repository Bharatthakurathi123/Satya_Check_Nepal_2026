import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { apiFetch } from '../lib/api'
import VerdictCard from '../components/VerdictCard'
import ScoreBreakdown from '../components/ScoreBreakdown'
import EvidenceList from '../components/EvidenceList'
import ExportButton from '../components/ExportButton'
import PhishingResultCard from '../components/phishing/PhishingResultCard'

function HistoryDetail() {
  const { type, id } = useParams()
  // Single state object updated only inside async callbacks (keeps the
  // data-loading effect free of synchronous setState).
  const [state, setState] = useState({ loading: true, result: null, error: null })

  useEffect(() => {
    let active = true
    apiFetch(`/api/history/${type}/${id}`)
      .then((d) => active && setState({ loading: false, result: d.result || d, error: null }))
      .catch((err) => active && setState({ loading: false, result: null, error: err.message || 'Could not load this item.' }))
    return () => {
      active = false
    }
  }, [type, id])

  const { loading, result, error } = state
  const isPhishing = type === 'phishing'

  return (
    <div className="tool-page">
      <header className="page-head page-head-row">
        <div>
          <h1>{isPhishing ? 'Saved Phishing Scan' : 'Saved Verification'}</h1>
          <p>Reopened from your history.</p>
        </div>
        <Link to="/history" className="ghost-button">← Back to history</Link>
      </header>

      {loading && <p className="empty-note">Loading…</p>}
      {error && <div className="error-message">{error}</div>}

      {!loading && !error && result && (
        isPhishing ? (
          <>
            <PhishingResultCard result={result} />
            <ExportButton type="phishing" result={result} />
          </>
        ) : (
          <>
            <VerdictCard result={result} />
            <ScoreBreakdown result={result} />
            <EvidenceList result={result} />
            <ExportButton type="verify" result={result} />
          </>
        )
      )}

      {!loading && !error && !result && (
        <p className="empty-note">No saved data was found for this item.</p>
      )}
    </div>
  )
}

export default HistoryDetail
