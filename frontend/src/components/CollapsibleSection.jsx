import { useState } from 'react'

function CollapsibleSection({ title, summary, defaultOpen = false, children }) {
  const [isOpen, setIsOpen] = useState(defaultOpen)

  return (
    <section className={`panel collapsible-section${isOpen ? ' collapsible-open' : ''}`}>
      <button
        type="button"
        className="collapsible-trigger"
        onClick={() => setIsOpen((open) => !open)}
        aria-expanded={isOpen}
      >
        <span className="collapsible-title">{title}</span>
        {summary && <span className="collapsible-summary">{summary}</span>}
        <span className="collapsible-chevron" aria-hidden="true" />
      </button>
      {isOpen && <div className="collapsible-body">{children}</div>}
    </section>
  )
}

export default CollapsibleSection
