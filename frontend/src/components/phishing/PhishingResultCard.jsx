import CollapsibleSection from '../CollapsibleSection'
import {
  formatMetricValue,
  formatModelName,
  getPhishingAssessmentLabel,
  getPhishingVerdictStyle,
} from './shared'

function ScoreGrid({ scores }) {
  const entries = scores || []
  if (entries.length === 0) {
    return <span className="empty-note">No scoring breakdown was returned.</span>
  }
  return (
    <div className="score-grid">
      {entries.map((item) => (
        <div className={`score-card ${item.emphasis ? 'score-card-emphasis' : ''}`} key={item.label}>
          <span>{item.label}</span>
          <strong>{Math.round((Number(item.value) || 0) * 100)}%</strong>
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${Math.min((Number(item.value) || 0) * 100, 100)}%` }} />
          </div>
          {item.note && <small>{item.note}</small>}
        </div>
      ))}
    </div>
  )
}

function MetricsGrid({ metrics }) {
  const entries = Object.entries(metrics || {})
  if (entries.length === 0) {
    return <span className="empty-note">No fetch telemetry was returned.</span>
  }
  return (
    <div className="metrics-grid">
      {entries.map(([label, value]) => (
        <div className="metric-card" key={label}>
          <span>{label.replace(/_/g, ' ')}</span>
          <strong>{formatMetricValue(value)}</strong>
        </div>
      ))}
    </div>
  )
}

function SignalList({ signals }) {
  if (!signals || signals.length === 0) {
    return <span className="empty-note">No strong phishing signals were detected.</span>
  }
  return (
    <div className="signal-grid">
      {signals.map((signal) => (
        <span className="signal-chip" key={signal}>
          {signal}
        </span>
      ))}
    </div>
  )
}

function AnalysisCategoryGrid({ analysis }) {
  const labels = {
    url_domain: 'URL & Domain',
    brand_impersonation: 'Brand Match',
    page_content: 'Page Content',
    ssl: 'SSL & Hosting',
  }
  const entries = Object.entries(analysis?.signals_by_category || {})
  if (entries.length === 0) return null
  return (
    <div className="analysis-grid">
      {entries.map(([key, signals]) => (
        <div className="analysis-card" key={key}>
          <div className="analysis-card-topline">
            <span>{labels[key] || key.replace(/_/g, ' ')}</span>
            <strong>{signals.length}</strong>
          </div>
          {signals.length > 0 ? (
            <ul>
              {signals.slice(0, 4).map((signal) => (
                <li key={signal}>{signal}</li>
              ))}
            </ul>
          ) : (
            <p>No major signals in this category.</p>
          )}
        </div>
      ))}
    </div>
  )
}

function PhishingResultCard({ result }) {
  const style = getPhishingVerdictStyle(result.verdict)
  const score = Math.round(result.risk_score || 0)
  const confidence = Math.round((result.confidence || 0) * 100)
  const finalRisk = Math.round((result.final_probability || 0) * 100)
  const modelLabel = formatModelName(result.model_label, result.model_name)
  const fetchStatus = result.page_fetch_status === 'trusted_allowlist'
    ? 'Trusted allowlist'
    : result.page_fetch_status === 'fetched'
      ? 'Page content fetched'
      : 'URL-only scan'
  const modelPhishingProbability = result.class_probabilities?.['-1'] ?? result.breakdown?.probability
  const scoreCards = [
    { label: 'ML-only phishing estimate', value: modelPhishingProbability, note: 'From the trained classifier only' },
    { label: 'Rule signal risk', value: result.signal_probability, note: 'URL, hosting, content, and brand signals' },
    { label: 'Final risk', value: result.final_probability, note: 'Decision score after conflict resolution', emphasis: true },
  ]

  const fetchMetrics = { 'Fetch status': result.page_fetch_status, ...(result.fetch_metrics || {}) }
  const signalCount = result.signals?.length || 0
  const categoryCount = Object.keys(result.analysis?.signals_by_category || {}).length

  return (
    <>
      <section className="panel phishing-hero">
        <div className="verdict-main">
          <div>
            <span
              className={`verdict-badge ${style.className}${style.isHighRisk ? ' verdict-badge-alert' : ''}`}
              style={style.isHighRisk ? { '--badge-glow': style.soft } : undefined}
            >
              {style.label}
            </span>
            <h2>{getPhishingAssessmentLabel(score)}</h2>
            <p className="claim-echo phishing-url">{result.normalized_url}</p>
            <div className="model-chip">Model: {modelLabel}</div>
          </div>

          <div
            className="score-ring phishing-ring"
            title="Higher scores mean a stronger phishing pattern"
            style={{ '--score': `${score * 3.6}deg`, '--ring-color': style.color }}
          >
            <div>
              <strong>{score}%</strong>
              <span>Phishing Risk Score</span>
            </div>
          </div>
        </div>

        <div className="hero-meta">
          <div className="hero-meta-item"><span>Domain</span><strong>{result.domain || 'Unknown'}</strong></div>
          <div className="hero-meta-item"><span>Confidence</span><strong>{confidence}%</strong></div>
          <div className="hero-meta-item"><span>Data used</span><strong>{fetchStatus}</strong></div>
        </div>

        <div className="reasoning-box">
          <h3>Why this score?</h3>
          <p>{result.reasoning}</p>
        </div>

        {result.page_fetch_status === 'unavailable' && (
          <div className="warning-box">
            The page could not be fetched, so the model used URL-based signals only.
          </div>
        )}

        <div className="recommendation">
          <span>💡</span>
          <p>{result.recommendation}</p>
        </div>
      </section>

      <CollapsibleSection title="Score Breakdown & Explanation" summary={`Final risk ${finalRisk}%`}>
        <div className="formula-box">
          <span>Risk scoring</span>
          <code>ML-only phishing probability is only one input; the final risk can override it when rule signals are stronger.</code>
        </div>
        <ScoreGrid scores={scoreCards} />

        <div className="explainer">
          <h4>How is this risk calculated?</h4>
          <ul className="explainer-list">
            <li>
              <strong>ML estimate ({Math.round((modelPhishingProbability || 0) * 100)}%)</strong> — the trained{' '}
              {modelLabel} classifier's phishing probability from {Object.keys(result.feature_values || {}).length} URL/page features.
            </li>
            <li>
              <strong>Rule-signal risk ({Math.round((result.signal_probability || 0) * 100)}%)</strong> — heuristic
              score from {signalCount} triggered signal{signalCount === 1 ? '' : 's'} across URL, brand, content and hosting checks.
            </li>
            <li>
              <strong>Final risk ({finalRisk}%)</strong> — the decision score after conflict resolution: strong rule
              signals can raise the risk even when the model alone is unsure.
            </li>
          </ul>
          <p className="explainer-note">
            <strong>Confidence ({confidence}%)</strong> reflects how far the final probability sits from the
            50/50 decision boundary — closer to 0% or 100% means a more confident call.
          </p>
        </div>
      </CollapsibleSection>

      <CollapsibleSection
        title="Signals & Analysis"
        summary={`${signalCount} signal${signalCount === 1 ? '' : 's'} across ${categoryCount} categories`}
      >
        <SignalList signals={result.signals || []} />
        <div className="formula-box">
          <span>Analysis dimensions</span>
          <code>Rule-based inspection across URL structure, brand impersonation, page content, and SSL/hosting metadata</code>
        </div>
        <AnalysisCategoryGrid analysis={result.analysis} />
      </CollapsibleSection>

      <CollapsibleSection title="Technical Details" summary={`${result.processing_ms} ms · ${fetchStatus}`}>
        <div className="formula-box">
          <span>Fetch metrics</span>
          <code>Real page retrieval stats and HTML features captured from the response</code>
        </div>
        <MetricsGrid metrics={fetchMetrics} />
      </CollapsibleSection>
    </>
  )
}

export default PhishingResultCard
