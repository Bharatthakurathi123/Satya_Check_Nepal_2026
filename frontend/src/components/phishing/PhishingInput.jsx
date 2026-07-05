function PhishingInput({ url, setUrl, isLoading, onSubmit, onClear, error }) {
  return (
    <section className="panel input-panel phishing-panel">
      <form onSubmit={onSubmit}>
        <div className="section-heading">
          <span>Phishing Detection</span>
          <small>Score a website URL using ML + rule-based signals</small>
        </div>

        <div className="input-topline">
          <label htmlFor="phishing-url">Website URL</label>
          <span className="counter">{url.length}/2048 chars</span>
        </div>

        <input
          id="phishing-url"
          className="text-input"
          type="text"
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          placeholder="https://example.com/login or example.com"
          disabled={isLoading}
          maxLength={2048}
        />

        <div className="phishing-hints">
          <span>HTTPS</span>
          <span>Domain structure</span>
          <span>Shorteners & lookalikes</span>
        </div>

        {error && <div className="error-message">{error}</div>}

        <div className="actions">
          <button className="primary-button" type="submit" disabled={isLoading || !url.trim()}>
            {isLoading && <span className="spinner" />}
            {isLoading ? 'Scanning...' : 'Check URL / जाँच गर्नुहोस्'}
          </button>
          <button className="ghost-button" type="button" onClick={onClear} disabled={isLoading && !url}>
            Clear
          </button>
        </div>
      </form>
    </section>
  )
}

export default PhishingInput
