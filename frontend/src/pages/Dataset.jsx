import DatasetStats from '../components/DatasetStats'

function Dataset() {
  return (
    <div className="tool-page">
      <header className="page-head">
        <h1>Dataset &amp; Model Statistics</h1>
        <p>The trained phishing classifiers, their metrics, and the curated source-credibility dataset.</p>
      </header>
      <DatasetStats />
    </div>
  )
}

export default Dataset
