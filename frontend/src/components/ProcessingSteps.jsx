import LanguageBadge from './LanguageBadge'

// Each step maps 1:1 to a `stage_start` event from the backend verify pipeline.
const steps = [
  { stage: 'language_detection', label: 'Language Detection', ne: 'भाषा पहिचान', icon: '🌐', active: 'Detecting Nepali, English, Roman, or Mixed text…' },
  { stage: 'web_search', label: 'Bilingual Web Search', ne: 'द्विभाषी खोज', icon: '🔍', active: 'Searching Nepali + English sources and fetching pages…' },
  { stage: 'bias_analysis', label: 'Bias Analysis', ne: 'पूर्वाग्रह विश्लेषण', icon: '⚖️', active: 'Checking the claim for emotional and vague language…' },
  { stage: 'source_scoring', label: 'Source Credibility', ne: 'स्रोत विश्वसनीयता', icon: '🏛️', active: 'Scoring how trustworthy each retrieved source is…' },
  { stage: 'prompt_building', label: 'Context Building', ne: 'सन्दर्भ निर्माण', icon: '🧩', active: 'Assembling the evidence into the AI prompt…' },
  { stage: 'ai_verification', label: 'AI Verification', ne: 'जाँच', icon: '🤖', active: 'Reading the evidence and forming a verdict…' },
  { stage: 'final_scoring', label: 'Final Verdict', ne: 'अन्तिम निर्णय', icon: '✅', active: 'Combining AI, source and bias scores…' },
]

const stageOrder = steps.map((step) => step.stage)

function liveDetail(stage, live, results) {
  switch (stage) {
    case 'language_detection': {
      const language = results?.detected_language || live.language
      if (!language) return null
      return (
        <div className="pstep-live">
          <LanguageBadge language={language} />
          {live.entities?.length > 0 && (
            <div className="chip-row">
              {live.entities.slice(0, 5).map((e) => <span className="mini-chip" key={e}>{e}</span>)}
            </div>
          )}
        </div>
      )
    }
    case 'web_search': {
      const ranked = results?.evidence_used?.length ?? live.evidenceCount
      if (!ranked && !live.foundCount) return null
      return <span className="mini-text">{ranked || live.foundCount} sources ready{live.mergedCount ? ` · ${live.mergedCount} found` : ''}</span>
    }
    case 'bias_analysis': {
      const bias = results?.breakdown?.bias_score ?? live.biasScore
      if (bias === null || bias === undefined) return null
      return (
        <div className="mini-bar">
          <span style={{ width: `${Math.min(bias * 100, 100)}%` }} />
          <b>{Math.round(bias * 100)}% bias</b>
        </div>
      )
    }
    case 'source_scoring': {
      const avg = results?.breakdown?.source_score ?? live.sourceAvg
      if (avg === null || avg === undefined) return null
      return <span className="mini-text">Average credibility {Math.round(avg * 100)}%</span>
    }
    case 'prompt_building': {
      if (!live.promptChars) return null
      return <span className="mini-text">{live.promptChars.toLocaleString()} characters of context</span>
    }
    case 'ai_verification': {
      if (results) return <span className="mini-text">AI analysis complete</span>
      if (live.aiText) return <p className="ai-stream">{live.aiText.slice(-260)}</p>
      if (live.modelName) return <span className="mini-text">Querying {live.modelName}…</span>
      return null
    }
    case 'final_scoring': {
      const verdict = results?.verdict || live.verdict
      if (!verdict) return null
      return <span className="verdict-mini">{verdict}</span>
    }
    default:
      return null
  }
}

function ProcessingSteps({ activeStage, live = {}, results }) {
  const done = Boolean(results)
  const activeIndex = done ? steps.length : stageOrder.indexOf(activeStage)

  return (
    <section className="panel pipeline">
      <div className="pipeline-head">
        <div>
          <h3>Verification Pipeline</h3>
          <p>
            {done
              ? 'Complete — the verdict is ready below.'
              : activeIndex >= 0
                ? `Step ${activeIndex + 1} of ${steps.length} · ${steps[activeIndex]?.label}`
                : 'Starting…'}
          </p>
        </div>
        <span className={done ? 'pipeline-status is-done' : 'pipeline-status'}>
          {done ? '✓' : <span className="spinner" />}
        </span>
      </div>

      <ol className="pipeline-steps">
        {steps.map((step, index) => {
          const status = done || index < activeIndex ? 'complete' : index === activeIndex ? 'active' : 'waiting'
          const detail = liveDetail(step.stage, live, results)
          return (
            <li className={`pstep pstep-${status}`} key={step.stage}>
              <div className="pstep-rail">
                <span className="pstep-dot">
                  {status === 'complete' ? '✓' : status === 'active' ? step.icon : index + 1}
                </span>
                {index < steps.length - 1 && <span className="pstep-line" />}
              </div>

              <div className="pstep-body">
                <div className="pstep-title">
                  <span className="pstep-label">{step.label}</span>
                  <span className="pstep-ne">{step.ne}</span>
                  {status === 'active' && <span className="pstep-badge">running</span>}
                </div>
                {status === 'active' && <p className="pstep-desc">{step.active}</p>}
                {(status === 'active' || status === 'complete') && detail && (
                  <div className="pstep-detail">{detail}</div>
                )}
              </div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

export default ProcessingSteps
