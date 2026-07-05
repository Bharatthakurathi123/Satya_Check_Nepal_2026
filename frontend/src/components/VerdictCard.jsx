const verdictConfig = {
  VERIFIED: { color: '#22c55e', label: 'VERIFIED', className: 'verdict-green' },
  प्रमाणित: { color: '#22c55e', label: 'प्रमाणित', className: 'verdict-green' },
  'LIKELY TRUE': { color: '#14b8a6', label: 'LIKELY TRUE', className: 'verdict-teal' },
  'सम्भवतः सत्य': { color: '#14b8a6', label: 'सम्भवतः सत्य', className: 'verdict-teal' },
  UNCERTAIN: { color: '#eab308', label: 'UNCERTAIN', className: 'verdict-yellow' },
  अनिश्चित: { color: '#eab308', label: 'अनिश्चित', className: 'verdict-yellow' },
  'LIKELY MISLEADING': { color: '#f97316', label: 'LIKELY MISLEADING', className: 'verdict-orange' },
  'भ्रामक हुन सक्छ': { color: '#f97316', label: 'भ्रामक हुन सक्छ', className: 'verdict-orange' },
  FALSE: { color: '#ef4444', label: '❌ FALSE', className: 'verdict-red', isFalse: true },
  गलत: { color: '#ef4444', label: '❌ गलत', className: 'verdict-red', isFalse: true },
  'NOT VERIFIED': { color: '#94a3b8', label: 'NOT VERIFIED', className: 'verdict-neutral' },
  'प्रमाणित छैन': { color: '#94a3b8', label: 'प्रमाणित छैन', className: 'verdict-neutral' },
}

function getVerdictStyle(verdict) {
  return verdictConfig[verdict] || {
    color: '#eab308',
    label: verdict || 'UNCERTAIN',
    className: 'verdict-yellow',
  }
}

function getAssessmentLabel(score) {
  if (score >= 70) return 'Strong Assessment'
  if (score >= 50) return 'Moderate Assessment'
  if (score >= 35) return 'Weak Assessment'
  return 'Insufficient Data'
}

function getReasoningText(result) {
  return (
    result.reasoning ||
    result.error_message ||
    'No reasoning text was returned by the verifier for this result.'
  )
}

function VerdictCard({ result }) {
  if (result.ai_available === false || result.status === 'model_unavailable') {
    return (
      <section className="panel verdict-card">
        <div className="verdict-main">
          <div>
            <span className="verdict-badge verdict-neutral" style={{ background: '#64748b', color: '#fff' }}>
              Verification temporarily unavailable
            </span>
            <h2>AI Verification Paused</h2>
            <p className="claim-echo">{result.claim}</p>
          </div>
        </div>

        <div className="reasoning-box">
          <h3>Reasoning / System Status</h3>
          <p>{getReasoningText(result)}</p>
        </div>

        <div className="recommendation">
          <span>💡</span>
          <p>{result.recommendation || 'Please retry after the model quota resets.'}</p>
        </div>
      </section>
    )
  }

  const style = getVerdictStyle(result.verdict)
  const score = Math.round((result.final_score || 0) * 100)

  return (
    <section className="panel verdict-card">
      <div className="verdict-main">
        <div>
          <span
            className={`verdict-badge ${style.className}`}
            style={{
              background: style.color,
              color: style.isFalse ? '#ffffff' : undefined,
              fontSize: style.isFalse ? '1.15rem' : undefined,
              padding: style.isFalse ? '12px 18px' : undefined,
              boxShadow: style.isFalse ? '0 0 0 4px rgba(239, 68, 68, 0.18)' : undefined,
            }}
          >
            {style.label}
          </span>
          <h2>Final Assessment</h2>
          <p className="claim-echo">{result.claim}</p>
        </div>
        <div
          className="score-ring"
          title="Score combines AI confidence, source credibility, and writing bias"
          style={{
            '--score': `${score * 3.6}deg`,
            '--ring-color': style.color,
          }}
        >
          <div>
            <strong>{score}%</strong>
            <span>Credibility Assessment Score</span>
          </div>
        </div>
      </div>

      <div className="score-caption">
        <strong>{getAssessmentLabel(score)}</strong>
        <span>Higher = stronger evidence and more credible sources</span>
        <small>Score combines AI confidence, source credibility, and writing bias.</small>
      </div>

      <div className="reasoning-box">
        <h3>Reasoning</h3>
        <p>{getReasoningText(result)}</p>
      </div>

      <div className="recommendation">
        <span>💡</span>
        <p>{result.recommendation}</p>
      </div>
    </section>
  )
}

export default VerdictCard
