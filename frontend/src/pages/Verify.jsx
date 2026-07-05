import { useState } from 'react'
import ClaimInput from '../components/ClaimInput'
import ProcessingSteps from '../components/ProcessingSteps'
import VerdictCard from '../components/VerdictCard'
import EvidenceList from '../components/EvidenceList'
import ScoreBreakdown from '../components/ScoreBreakdown'
import FeedbackButtons from '../components/FeedbackButtons'
import ExportButton from '../components/ExportButton'
import { streamEvents } from '../lib/sseClient'

const emptyVerifyLive = {
  language: null,
  entities: [],
  foundCount: 0,
  mergedCount: 0,
  evidenceCount: 0,
  biasScore: null,
  sourceAvg: null,
  promptChars: null,
  modelName: null,
  aiText: '',
  verdict: null,
}

function Verify() {
  const [claim, setClaim] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [activeStage, setActiveStage] = useState(null)
  const [verifyLive, setVerifyLive] = useState(emptyVerifyLive)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const handleSubmit = async (event) => {
    event.preventDefault()
    const cleanClaim = claim.trim()
    if (cleanClaim.length < 5 || cleanClaim.length > 1000) {
      setError('Claim must be between 5 and 1000 characters.')
      return
    }

    setError(null)
    setResult(null)
    setVerifyLive(emptyVerifyLive)
    setActiveStage('language_detection')
    setIsLoading(true)

    try {
      for await (const evt of streamEvents('/api/verify/stream', { claim: cleanClaim })) {
        switch (evt.type) {
          case 'stage_start':
            setActiveStage(evt.stage)
            break
          case 'language_detected':
            setVerifyLive((prev) => ({ ...prev, language: evt.detected_language, entities: evt.entities || [] }))
            break
          case 'search_result':
            setVerifyLive((prev) => ({ ...prev, foundCount: prev.foundCount + (evt.items?.length || 0) }))
            break
          case 'evidence_merged':
            setVerifyLive((prev) => ({ ...prev, mergedCount: evt.count }))
            break
          case 'evidence_ranked':
            setVerifyLive((prev) => ({ ...prev, evidenceCount: evt.items?.length || 0 }))
            break
          case 'bias_score':
            setVerifyLive((prev) => ({ ...prev, biasScore: evt.combined_score }))
            break
          case 'source_score_avg':
            setVerifyLive((prev) => ({ ...prev, sourceAvg: evt.average }))
            break
          case 'prompt_built':
            setVerifyLive((prev) => ({ ...prev, promptChars: evt.total_chars }))
            break
          case 'ai_model_trying':
            setVerifyLive((prev) => ({ ...prev, modelName: evt.model_name }))
            break
          case 'ai_chunk':
            setVerifyLive((prev) => ({ ...prev, aiText: prev.aiText + (evt.text || '') }))
            break
          case 'ai_result':
            setVerifyLive((prev) => ({ ...prev, verdict: evt.verdict }))
            break
          case 'done':
            setResult(evt.result)
            break
          case 'error':
            throw new Error(evt.message)
          default:
            break
        }
      }
      setIsLoading(false)
    } catch (err) {
      setError(err.message || 'Verification failed.')
      setIsLoading(false)
      setActiveStage(null)
    }
  }

  const handleClear = () => {
    setClaim('')
    setIsLoading(false)
    setActiveStage(null)
    setVerifyLive(emptyVerifyLive)
    setResult(null)
    setError(null)
  }

  return (
    <div className="tool-page">
      <header className="page-head">
        <h1>Claim Verification</h1>
        <p>Detect the language, retrieve bilingual web evidence, and get an AI verdict with citations.</p>
      </header>

      <ClaimInput
        claim={claim}
        setClaim={setClaim}
        isLoading={isLoading}
        onSubmit={handleSubmit}
        onClear={handleClear}
        error={error}
      />

      {(isLoading || result) && (
        <ProcessingSteps activeStage={activeStage} live={verifyLive} results={result} />
      )}

      {result && (
        <>
          <VerdictCard result={result} />
          <ScoreBreakdown result={result} />
          <EvidenceList result={result} />
          <ExportButton type="verify" result={result} />
          <FeedbackButtons targetType="verify" targetId={result.id} />
        </>
      )}
    </div>
  )
}

export default Verify
