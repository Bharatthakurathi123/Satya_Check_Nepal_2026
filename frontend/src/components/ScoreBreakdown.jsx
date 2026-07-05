import Section from './Section'

function percent(value) {
  if (value === null || value === undefined) return null
  return Math.round((Number(value) || 0) * 100)
}

function ScoreRow({ label, value, note, large }) {
  const amount = percent(value)
  return (
    <div className={large ? 'score-row score-row-large' : 'score-row'}>
      <div className="score-label">
        <span>{label}</span>
        <strong>{amount === null ? 'N/A' : `${amount}%`}</strong>
      </div>
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${amount === null ? 0 : Math.min(amount, 100)}%` }} />
      </div>
      {note && <small>{note}</small>}
    </div>
  )
}

function contribution(value, weight) {
  if (value === null || value === undefined) return null
  return Math.round((Number(value) || 0) * weight * 100)
}

function ScoreBreakdown({ result }) {
  const breakdown = result.breakdown || {}
  const flags = breakdown.bias_flags || []
  const finalScore = percent(result.final_score)

  const weights = breakdown.weights || { rag: 0.5, source: 0.3, bias: 0.2 }
  const ragPct = percent(breakdown.rag_confidence)
  const sourcePct = percent(breakdown.source_score)
  const biasPct = percent(breakdown.bias_score)
  const ragContribution = contribution(breakdown.rag_confidence, weights.rag)
  const sourceContribution = contribution(breakdown.source_score, weights.source)
  const lowBiasContribution =
    biasPct === null ? null : Math.round((1 - (Number(breakdown.bias_score) || 0)) * weights.bias * 100)

  return (
    <Section
      title="Score Breakdown & Explanation"
      summary={`Final score ${finalScore === null ? 'N/A' : `${finalScore}%`} · why this verdict`}
    >
      <div className="score-table">
        <ScoreRow label="RAG Confidence / RAG विश्वास" value={breakdown.rag_confidence} />
        <ScoreRow label="Source Credibility / स्रोत विश्वसनीयता" value={breakdown.source_score} />
        <ScoreRow label="Bias Score / पूर्वाग्रह स्कोर" value={breakdown.bias_score} note="Lower is better for bias." />
        <ScoreRow label="Credibility Assessment Score / विश्वसनीयता मूल्याङ्कन स्कोर" value={result.final_score} large />
      </div>

      <div className="formula-box">
        <span>Final Score</span>
        <code>
          (AI Confidence × {Math.round(weights.rag * 100)}%) + (Source Credibility ×{' '}
          {Math.round(weights.source * 100)}%) + (Low-bias bonus × {Math.round(weights.bias * 100)}%)
        </code>
      </div>

      <div className="explainer">
        <h4>How is this score calculated? / यो स्कोर कसरी गणना भयो?</h4>
        <ul className="explainer-list">
          <li>
            <strong>AI confidence{ragPct === null ? '' : ` (${ragPct}%)`}</strong> — how decisive the AI's
            judgement was given the retrieved evidence.
            {ragContribution === null
              ? ' Unavailable for this result, so the score relies on sources and bias only.'
              : ` Weighted ${Math.round(weights.rag * 100)}% → contributes ~${ragContribution} pts.`}
          </li>
          <li>
            <strong>Source credibility{sourcePct === null ? '' : ` (${sourcePct}%)`}</strong> — average
            trustworthiness of the cited sources (government / established outlets score higher).
            {sourceContribution === null ? '' : ` Weighted ${Math.round(weights.source * 100)}% → ~${sourceContribution} pts.`}
          </li>
          <li>
            <strong>Writing bias{biasPct === null ? '' : ` (${biasPct}%)`}</strong> — emotional or vague
            language detected in the claim and evidence; <em>lower is better</em>.
            {lowBiasContribution === null ? '' : ` A low-bias bonus is weighted ${Math.round(weights.bias * 100)}% → ~${lowBiasContribution} pts.`}
          </li>
        </ul>
        <p className="explainer-note">
          <strong>Confidence</strong> is the AI's own certainty in its verdict. The{' '}
          <strong>{finalScore === null ? 'final' : `${finalScore}%`}</strong> assessment is the weighted blend
          above — higher means stronger evidence from more credible, less biased sources.
        </p>
      </div>

      {flags.length > 0 && (
        <div className="bias-flags">
          {flags.map((flag) => (
            <span key={flag}>{flag}</span>
          ))}
        </div>
      )}
    </Section>
  )
}

export default ScoreBreakdown
