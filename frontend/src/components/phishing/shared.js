// Shared phishing config, helpers, and live-scan constants.

export const emptyPhishingLive = {
  normalizedUrl: null,
  domain: null,
  trusted: null,
  fetchOk: null,
  fetchStatus: null,
  redirectCount: null,
  featureCount: 0,
  signalCount: 0,
  categories: {},
  modelLabel: null,
  mlProb: null,
  signalProb: null,
  finalProb: null,
  verdict: null,
}

// Phishing scan stages, in the order the backend emits their events
// (backend/modules/phishing_detector.py -> predict_url).
export const phishingSteps = [
  { key: 'normalize', icon: '🔗', label: 'URL Normalization', active: 'Parsing the URL and domain...' },
  { key: 'fetch', icon: '📥', label: 'Page Fetch', active: 'Fetching live page content...' },
  { key: 'features', icon: '🧬', label: 'Feature Extraction', active: 'Extracting URL & HTML features...' },
  { key: 'analysis', icon: '🔬', label: 'Signal Analysis', active: 'Inspecting URL, brand, content & hosting...' },
  { key: 'model', icon: '🤖', label: 'ML Classifier', active: 'Scoring with the trained model...' },
  { key: 'verdict', icon: '✅', label: 'Final Verdict', active: 'Resolving the final risk score...' },
]

// Maps a phishing SSE event type to the scan step it belongs to.
export const phishingEventStep = {
  url_normalized: 0,
  allowlist_check: 0,
  page_fetched: 1,
  feature_extracted: 2,
  rule_signals: 2,
  analysis_category: 3,
  ml_prediction: 4,
  signal_score: 4,
  final_blend: 4,
  verdict_computed: 5,
}

const phishingVerdictConfig = {
  SAFE: { color: 'var(--verdict-green)', soft: 'var(--verdict-green-soft)', label: 'SAFE', className: 'verdict-green' },
  LOW_RISK: { color: 'var(--verdict-green)', soft: 'var(--verdict-green-soft)', label: 'LOW RISK', className: 'verdict-green' },
  SUSPICIOUS: { color: 'var(--verdict-yellow)', soft: 'var(--verdict-yellow-soft)', label: 'SUSPICIOUS', className: 'verdict-yellow' },
  LIKELY_PHISHING: { color: 'var(--verdict-orange)', soft: 'var(--verdict-orange-soft)', label: 'LIKELY PHISHING', className: 'verdict-orange', isHighRisk: true },
  PHISHING: { color: 'var(--verdict-red)', soft: 'var(--verdict-red-soft)', label: 'PHISHING', className: 'verdict-red', isHighRisk: true },
}

export function getPhishingVerdictStyle(verdict) {
  return phishingVerdictConfig[verdict] || phishingVerdictConfig.SUSPICIOUS
}

export function getPhishingAssessmentLabel(score) {
  if (score >= 80) return 'Phishing website pattern'
  if (score >= 60) return 'Likely phishing pattern'
  if (score >= 45) return 'Suspicious website pattern'
  if (score >= 25) return 'Low-risk website pattern'
  return 'Safe website pattern'
}

export function formatModelName(modelLabel, modelName) {
  return (
    modelLabel ||
    modelName?.replace(/_/g, ' ').replace(/\b\w/g, (character) => character.toUpperCase()) ||
    'Random Forest'
  )
}

export function formatMetricValue(value) {
  if (value === null || value === undefined || value === '') return 'N/A'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : value.toFixed(2)
  if (typeof value === 'object') {
    return Object.entries(value)
      .map(([key, val]) => `${key.replace(/_/g, ' ')}: ${formatMetricValue(val)}`)
      .join(', ')
  }
  return String(value)
}
