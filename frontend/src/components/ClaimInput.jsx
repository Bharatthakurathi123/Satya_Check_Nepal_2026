function ClaimInput({ claim, setClaim, isLoading, onSubmit, onClear, error }) {
  return (
    <section className="panel input-panel">
      <form onSubmit={onSubmit}>
        <div className="input-topline">
          <label htmlFor="claim">Claim to verify</label>
          <span className={claim.length > 1000 ? 'counter counter-danger' : 'counter'}>
            {claim.length}/1000 chars
          </span>
        </div>
        <textarea
          id="claim"
          value={claim}
          onChange={(event) => setClaim(event.target.value)}
          placeholder={'यहाँ दावी लेख्नुहोस् वा Type your claim here...\n(Nepali · English · Roman Nepali · Mixed)'}
          disabled={isLoading}
          maxLength={1200}
        />
        {error && <div className="error-message">{error}</div>}
        <div className="actions">
          <button className="primary-button" type="submit" disabled={isLoading || !claim.trim()}>
            {isLoading && <span className="spinner" />}
            {isLoading ? 'Processing...' : 'जाँच गर्नुहोस् / Verify'}
          </button>
          <button className="ghost-button" type="button" onClick={onClear} disabled={isLoading && !claim}>
            Clear
          </button>
        </div>
      </form>
    </section>
  )
}

export default ClaimInput
