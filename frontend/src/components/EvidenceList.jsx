import Section from './Section'

function getCitationUrls(result) {
  const citations = Array.isArray(result.citations) ? result.citations : []
  const evidenceUrls = Array.isArray(result.evidence_used)
    ? result.evidence_used.map((item) => item.url).filter(Boolean)
    : []

  return [...new Set([...citations, ...evidenceUrls])]
}

// Split a URL into a bold hostname and a de-emphasised path so each citation
// row shows the domain (what matters for verification) up front, with the
// long path truncated instead of overflowing the container.
function splitUrl(url) {
  try {
    const parsed = new URL(url)
    const host = parsed.hostname.replace(/^www\./, '')
    const path = `${parsed.pathname}${parsed.search}${parsed.hash}`
    return { host, path: path === '/' ? '' : path }
  } catch {
    return { host: url, path: '' }
  }
}

function EvidenceList({ result }) {
  const evidence = result.evidence_used || []
  const citationUrls = getCitationUrls(result)

  return (
    <Section
      title="Evidence Sources"
      summary={`${evidence.length} source${evidence.length === 1 ? '' : 's'} retrieved · ${citationUrls.length} citation${citationUrls.length === 1 ? '' : 's'}`}
    >
      <div className="citations">
        <h3>Citations</h3>
        <ol className="citation-list">
          {citationUrls.length > 0 ? (
            citationUrls.map((url, index) => {
              const { host, path } = splitUrl(url)
              return (
                <li className="citation-row" key={url}>
                  <span className="citation-index" aria-hidden="true">
                    {index + 1}
                  </span>
                  <a
                    className="citation-link"
                    href={url}
                    target="_blank"
                    rel="noreferrer"
                    title={url}
                  >
                    <span className="citation-host">{host}</span>
                    {path && <span className="citation-path">{path}</span>}
                  </a>
                  <span className="citation-open" aria-hidden="true">
                    ↗
                  </span>
                </li>
              )
            })
          ) : (
            <li className="empty-note">No citations or evidence URLs returned</li>
          )}
        </ol>
      </div>

      <div className="evidence-grid">
        {evidence.length > 0 ? (
          evidence.map((item) => (
            <article className="evidence-card" key={item.url}>
              <div className="evidence-meta">
                <span className={`evidence-lang ${item.language === 'NE' ? 'tag-ne' : 'tag-en'}`}>
                  {item.language}
                </span>
                <strong>{item.source}</strong>
              </div>
              <h3>{item.title}</h3>
              <p>{(item.snippet || '').slice(0, 150)}{item.snippet?.length > 150 ? '...' : ''}</p>
              <a className="evidence-source-link" href={item.url} target="_blank" rel="noreferrer">
                View Source →
              </a>
            </article>
          ))
        ) : (
          <div className="empty-state">No evidence cards were returned for this claim.</div>
        )}
      </div>
    </Section>
  )
}

export default EvidenceList
