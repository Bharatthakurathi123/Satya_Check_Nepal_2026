import { exportPhishingReport, exportVerifyReport } from '../lib/exportReport'

// type: 'verify' | 'phishing'
function ExportButton({ type, result }) {
  if (!result) return null

  const handleExport = () => {
    if (type === 'phishing') exportPhishingReport(result)
    else exportVerifyReport(result)
  }

  return (
    <div className="export-row">
      <button type="button" className="ghost-button" onClick={handleExport}>
        ⬇ Download PDF report
      </button>
    </div>
  )
}

export default ExportButton
