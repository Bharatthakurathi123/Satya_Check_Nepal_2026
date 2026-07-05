import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

function pct(value) {
  return value === null || value === undefined ? '—' : `${(Number(value) * 100).toFixed(1)}%`
}

function CountBars({ data }) {
  const entries = Object.entries(data || {})
  const max = Math.max(1, ...entries.map(([, count]) => count))
  return (
    <div className="stat-bars">
      {entries.map(([label, count]) => (
        <div className="stat-bar-row" key={label}>
          <span className="stat-bar-label">{label}</span>
          <div className="stat-bar-track">
            <div className="stat-bar-fill" style={{ width: `${(count / max) * 100}%` }} />
          </div>
          <strong className="stat-bar-value">{count}</strong>
        </div>
      ))}
    </div>
  )
}

function PhishingModel({ model }) {
  if (!model) return <p className="empty-note">Model metadata is not available.</p>
  return (
    <>
      <div className="stat-metrics">
        <div className="stat-metric"><span>Best model</span><strong>{(model.best_model || '—').replace(/_/g, ' ')}</strong></div>
        <div className="stat-metric"><span>Best F1 score</span><strong>{pct(model.best_f1_score)}</strong></div>
        <div className="stat-metric"><span>Features</span><strong>{model.feature_count}</strong></div>
        {model.test_set && <div className="stat-metric"><span>Test samples</span><strong>{model.test_set.total.toLocaleString()}</strong></div>}
      </div>

      <h4 className="stat-subhead">Model comparison</h4>
      <div className="dtable dtable-models">
        <div className="dtable-head">
          <span>Model</span><span>Accuracy</span><span>F1 score</span><span>Train time</span>
        </div>
        {model.models.map((m) => (
          <div className={`dtable-row${m.name === model.best_model ? ' is-best' : ''}`} key={m.name}>
            <span className="dcell-name">{m.name.replace(/_/g, ' ')}{m.name === model.best_model && <span className="best-tag">best</span>}</span>
            <span>{pct(m.accuracy)}</span>
            <span>{pct(m.f1_score)}</span>
            <span>{m.training_seconds != null ? `${m.training_seconds}s` : '—'}</span>
          </div>
        ))}
      </div>

      {model.test_set && (
        <>
          <h4 className="stat-subhead">Test-set class balance</h4>
          <CountBars data={{ phishing: model.test_set.phishing, legitimate: model.test_set.legitimate }} />
        </>
      )}

      <h4 className="stat-subhead">Features used ({model.feature_count})</h4>
      <div className="chip-row feature-chips">
        {(model.features || []).map((f) => <span className="mini-chip" key={f}>{f}</span>)}
      </div>
    </>
  )
}

function SourceScores({ sources }) {
  if (!sources) return <p className="empty-note">Source dataset is not available.</p>
  return (
    <>
      <div className="stat-metrics">
        <div className="stat-metric"><span>Sources</span><strong>{sources.total}</strong></div>
        <div className="stat-metric"><span>Average score</span><strong>{pct(sources.avg_score)}</strong></div>
        <div className="stat-metric"><span>Categories</span><strong>{Object.keys(sources.by_category || {}).length}</strong></div>
        <div className="stat-metric"><span>Languages</span><strong>{Object.keys(sources.by_language || {}).length}</strong></div>
      </div>

      <div className="stat-two-col">
        <div>
          <h4 className="stat-subhead">By category</h4>
          <CountBars data={sources.by_category} />
        </div>
        <div>
          <h4 className="stat-subhead">By language</h4>
          <CountBars data={sources.by_language} />
        </div>
      </div>

      <h4 className="stat-subhead">Top-scored sources</h4>
      <div className="dtable dtable-sources">
        <div className="dtable-head">
          <span>Domain</span><span>Score</span><span>Category</span><span>Lang</span>
        </div>
        {(sources.top || []).map((s) => (
          <div className="dtable-row" key={s.domain}>
            <span className="dcell-name">{s.domain}</span>
            <span className="dcell-score">{pct(s.score)}</span>
            <span>{s.category}</span>
            <span>{s.language}</span>
          </div>
        ))}
      </div>
    </>
  )
}

function DatasetStats() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState('phishing')

  useEffect(() => {
    let active = true
    apiFetch('/api/dataset-stats', { auth: false })
      .then((d) => active && setData(d))
      .catch((err) => active && setError(err.message || 'Could not load dataset statistics.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  if (loading) return <section className="panel input-panel"><p className="empty-note">Loading statistics…</p></section>
  if (error) return <section className="panel input-panel"><div className="error-message">{error}</div></section>

  return (
    <>
      <div className="seg-tabs" role="tablist">
        <button type="button" role="tab" aria-selected={tab === 'phishing'} className={tab === 'phishing' ? 'seg-tab seg-tab-active' : 'seg-tab'} onClick={() => setTab('phishing')}>
          Phishing Model
        </button>
        <button type="button" role="tab" aria-selected={tab === 'sources'} className={tab === 'sources' ? 'seg-tab seg-tab-active' : 'seg-tab'} onClick={() => setTab('sources')}>
          Source Credibility
        </button>
      </div>

      <section className="panel input-panel">
        <div className="section-heading">
          <span>{tab === 'phishing' ? 'Phishing Model & Dataset' : 'Source Credibility Dataset'}</span>
          <small>{tab === 'phishing' ? 'Trained classifiers, metrics & features' : `${data?.sources?.total ?? 0} curated sources`}</small>
        </div>
        {tab === 'phishing' ? <PhishingModel model={data?.phishing_model} /> : <SourceScores sources={data?.sources} />}
      </section>
    </>
  )
}

export default DatasetStats
