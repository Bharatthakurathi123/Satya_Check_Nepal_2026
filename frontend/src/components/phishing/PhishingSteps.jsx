import { getPhishingVerdictStyle, phishingSteps } from './shared'

function phishingLiveResult(key, live) {
  switch (key) {
    case 'normalize': {
      if (!live.normalizedUrl) return null
      return (
        <div className="step-live">
          <span className="mini-text phishing-url">{live.normalizedUrl}</span>
          <div className="chip-row">
            {live.domain && <span className="mini-chip">{live.domain}</span>}
            {live.trusted && <span className="mini-chip mini-chip-good">Trusted allowlist</span>}
          </div>
        </div>
      )
    }
    case 'fetch': {
      if (live.fetchOk === null || live.fetchOk === undefined) return null
      return (
        <span className="mini-text">
          {live.fetchOk ? 'Page fetched' : 'URL-only scan'}
          {live.fetchStatus ? ` · ${live.fetchStatus}` : ''}
          {live.redirectCount ? ` · ${live.redirectCount} redirects` : ''}
        </span>
      )
    }
    case 'features': {
      if (!live.featureCount) return null
      return (
        <span className="mini-text">
          {live.featureCount} features
          {live.signalCount ? ` · ${live.signalCount} signals` : ''}
        </span>
      )
    }
    case 'analysis': {
      const entries = Object.entries(live.categories || {})
      if (entries.length === 0) return null
      return (
        <div className="chip-row">
          {entries.map(([category, count]) => (
            <span className="mini-chip" key={category}>
              {category.replace(/_/g, ' ')}: {count}
            </span>
          ))}
        </div>
      )
    }
    case 'model': {
      if (live.mlProb === null || live.mlProb === undefined) return null
      return (
        <span className="mini-text">
          {live.modelLabel || 'Model'} · {Math.round(live.mlProb * 100)}% phishing
        </span>
      )
    }
    case 'verdict': {
      if (!live.verdict) return null
      return (
        <span className="verdict-mini">
          {getPhishingVerdictStyle(live.verdict).label}
          {live.finalProb !== null && live.finalProb !== undefined ? ` · ${Math.round(live.finalProb * 100)}%` : ''}
        </span>
      )
    }
    default:
      return null
  }
}

function PhishingSteps({ activeStep, live }) {
  return (
    <section className="panel steps-panel">
      <div className="section-heading">
        <span>Live Scan</span>
        <small>Watch the URL move through each detection layer</small>
      </div>
      <div className="steps-timeline">
        {phishingSteps.map((step, index) => {
          const status = index < activeStep ? 'complete' : index === activeStep ? 'active' : 'waiting'
          return (
            <div className={`step-item step-${status}`} key={step.key}>
              <div className="step-track">
                <div className="step-circle">
                  {status === 'complete' ? <span className="checkmark">✓</span> : step.icon}
                </div>
                {index < phishingSteps.length - 1 && <div className="connector" />}
              </div>
              <div className="step-copy">
                <h3>{step.label}</h3>
                <p>{status === 'active' ? step.active : status === 'complete' ? 'Complete' : 'Pending'}</p>
                <div className="step-result">{phishingLiveResult(step.key, live)}</div>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default PhishingSteps
