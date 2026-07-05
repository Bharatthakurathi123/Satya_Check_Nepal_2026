import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiFetch } from '../lib/api'

function Home() {
  const [stats, setStats] = useState(null)

  useEffect(() => {
    let active = true
    apiFetch('/api/dataset-stats', { auth: false })
      .then((d) => active && setStats(d))
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])

  const sources = stats?.sources?.total
  const bestF1 = stats?.phishing_model?.best_f1_score

  return (
    <div className="home">
      <section className="hero">
        <span className="hero-eyebrow">सत्य जाँच · Verify the Truth</span>
        <h1 className="hero-title">
          Bilingual fact-checking &amp; phishing detection for <span className="grad">Nepal</span>
        </h1>
        <p className="hero-lede">
          Check a claim in Nepali or English against live web evidence, or scan a suspicious link for
          phishing — with transparent, explainable scoring.
        </p>
        <div className="hero-cta">
          <Link to="/verify" className="primary-button hero-btn">Verify a Claim →</Link>
          <Link to="/phishing" className="ghost-button hero-btn">Scan a URL</Link>
        </div>
      </section>

      <section className="home-cards">
        <Link to="/verify" className="home-card">
          <span className="home-card-icon">🔍</span>
          <h3>Claim Verification</h3>
          <p>Language detection → bilingual evidence retrieval → source &amp; bias scoring → AI verdict with citations.</p>
          <span className="home-card-link">Open verifier →</span>
        </Link>
        <Link to="/phishing" className="home-card">
          <span className="home-card-icon">🛡️</span>
          <h3>Phishing Detection</h3>
          <p>A trained ML classifier plus rule-based URL, brand, content &amp; hosting analysis — catches payment-brand lookalikes.</p>
          <span className="home-card-link">Scan a URL →</span>
        </Link>
        <Link to="/dataset" className="home-card">
          <span className="home-card-icon">📊</span>
          <h3>Dataset &amp; Models</h3>
          <p>See the models behind the scanner, their accuracy, and the curated source-credibility dataset.</p>
          <span className="home-card-link">View stats →</span>
        </Link>
      </section>

      <section className="home-stats">
        <div className="home-stat"><strong>2</strong><span>Languages (NE · EN)</span></div>
        <div className="home-stat"><strong>{bestF1 ? `${Math.round(bestF1 * 100)}%` : '—'}</strong><span>Best model F1</span></div>
        <div className="home-stat"><strong>{sources ?? '—'}</strong><span>Curated sources</span></div>
        <div className="home-stat"><strong>Live</strong><span>Web evidence</span></div>
      </section>

      <section className="home-steps panel">
        <div className="section-heading"><span>How it works</span></div>
        <ol className="how-steps">
          <li><strong>Enter</strong> a claim or a URL.</li>
          <li><strong>Watch</strong> the live pipeline retrieve evidence / extract signals in real time.</li>
          <li><strong>Get</strong> a transparent verdict with a full score breakdown you can export or give feedback on.</li>
        </ol>
      </section>
    </div>
  )
}

export default Home
