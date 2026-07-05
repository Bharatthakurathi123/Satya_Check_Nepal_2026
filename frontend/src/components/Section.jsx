// Always-expanded panel with a header (for content that should never be hidden).
function Section({ title, summary, children }) {
  return (
    <section className="panel static-section">
      <div className="static-section-head">
        <span className="static-section-title">{title}</span>
        {summary && <span className="static-section-summary">{summary}</span>}
      </div>
      <div className="static-section-body">{children}</div>
    </section>
  )
}

export default Section
