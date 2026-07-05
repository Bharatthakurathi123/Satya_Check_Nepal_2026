import { useState } from 'react'
import PhishingInput from '../components/phishing/PhishingInput'
import PhishingSteps from '../components/phishing/PhishingSteps'
import PhishingResultCard from '../components/phishing/PhishingResultCard'
import { emptyPhishingLive, phishingEventStep } from '../components/phishing/shared'
import FeedbackButtons from '../components/FeedbackButtons'
import ExportButton from '../components/ExportButton'
import { streamEvents } from '../lib/sseClient'

function Phishing() {
  const [phishingUrl, setPhishingUrl] = useState('')
  const [phishingLoading, setPhishingLoading] = useState(false)
  const [phishingStep, setPhishingStep] = useState(-1)
  const [phishingLive, setPhishingLive] = useState(emptyPhishingLive)
  const [phishingResult, setPhishingResult] = useState(null)
  const [phishingError, setPhishingError] = useState(null)

  const handleSubmit = async (event) => {
    event.preventDefault()
    const cleanUrl = phishingUrl.trim()
    if (cleanUrl.length < 4 || cleanUrl.length > 2048) {
      setPhishingError('URL must be between 4 and 2048 characters.')
      return
    }

    setPhishingError(null)
    setPhishingResult(null)
    setPhishingLive(emptyPhishingLive)
    setPhishingStep(0)
    setPhishingLoading(true)

    try {
      for await (const evt of streamEvents('/api/phishing-check/stream', { url: cleanUrl })) {
        const step = phishingEventStep[evt.type]
        if (step !== undefined) setPhishingStep((prev) => Math.max(prev, step))

        switch (evt.type) {
          case 'url_normalized':
            setPhishingLive((prev) => ({ ...prev, normalizedUrl: evt.normalized_url, domain: evt.domain }))
            break
          case 'allowlist_check':
            setPhishingLive((prev) => ({ ...prev, trusted: evt.is_trusted }))
            break
          case 'page_fetched':
            setPhishingLive((prev) => ({ ...prev, fetchOk: evt.fetch_ok, fetchStatus: evt.fetch_status, redirectCount: evt.redirect_count }))
            break
          case 'feature_extracted':
            setPhishingLive((prev) => ({ ...prev, featureCount: prev.featureCount + 1 }))
            break
          case 'rule_signals':
            setPhishingLive((prev) => ({ ...prev, signalCount: evt.signals?.length || 0 }))
            break
          case 'analysis_category':
            setPhishingLive((prev) => ({ ...prev, categories: { ...prev.categories, [evt.category]: evt.signals?.length || 0 } }))
            break
          case 'ml_prediction':
            setPhishingLive((prev) => ({ ...prev, modelLabel: evt.model_label, mlProb: evt.phishing_probability }))
            break
          case 'signal_score':
            setPhishingLive((prev) => ({ ...prev, signalProb: evt.signal_probability }))
            break
          case 'final_blend':
            setPhishingLive((prev) => ({ ...prev, finalProb: evt.final_probability }))
            break
          case 'verdict_computed':
            setPhishingLive((prev) => ({ ...prev, verdict: evt.verdict, finalProb: prev.finalProb }))
            break
          case 'done':
            setPhishingResult(evt.result)
            break
          case 'error':
            throw new Error(evt.message)
          default:
            break
        }
      }
      setPhishingLoading(false)
    } catch (err) {
      setPhishingError(err.message || 'Phishing scan failed.')
      setPhishingLoading(false)
      setPhishingStep(-1)
    }
  }

  const handleClear = () => {
    setPhishingUrl('')
    setPhishingLoading(false)
    setPhishingStep(-1)
    setPhishingLive(emptyPhishingLive)
    setPhishingResult(null)
    setPhishingError(null)
  }

  return (
    <div className="tool-page">
      <header className="page-head">
        <h1>Phishing Detection</h1>
        <p>Scan a URL with a trained classifier plus rule-based signal analysis — including Nepali payment-brand lookalikes.</p>
      </header>

      <PhishingInput
        url={phishingUrl}
        setUrl={setPhishingUrl}
        isLoading={phishingLoading}
        onSubmit={handleSubmit}
        onClear={handleClear}
        error={phishingError}
      />

      {phishingLoading && !phishingResult && <PhishingSteps activeStep={phishingStep} live={phishingLive} />}

      {phishingResult && (
        <>
          <PhishingResultCard result={phishingResult} />
          <ExportButton type="phishing" result={phishingResult} />
          <FeedbackButtons targetType="phishing" targetId={phishingResult.id} />
        </>
      )}
    </div>
  )
}

export default Phishing
