import { useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

function Register() {
  const { register, isAuthenticated, loading } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = params.get('next') || '/'

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (!loading && isAuthenticated) return <Navigate to={next} replace />

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError(null)
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setBusy(true)
    try {
      await register(email.trim(), password, name.trim())
      navigate(next, { replace: true })
    } catch (err) {
      setError(err.message || 'Registration failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card panel">
        <h1>Create your account</h1>
        <p className="auth-sub">Save your checks and help improve results with feedback.</p>
        <form onSubmit={handleSubmit} className="auth-form">
          <label className="auth-field">
            <span>Name <em>(optional)</em></span>
            <input className="text-input" type="text" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" disabled={busy} />
          </label>
          <label className="auth-field">
            <span>Email</span>
            <input className="text-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" required disabled={busy} />
          </label>
          <label className="auth-field">
            <span>Password</span>
            <input className="text-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" required disabled={busy} />
          </label>
          {error && <div className="error-message">{error}</div>}
          <button className="primary-button auth-submit" type="submit" disabled={busy}>
            {busy && <span className="spinner" />}
            Create account
          </button>
        </form>
        <p className="auth-switch">
          Already have an account? <Link to={`/login${next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`}>Log in</Link>
        </p>
      </div>
    </div>
  )
}

export default Register
