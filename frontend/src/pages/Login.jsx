import { useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

// Where to land after login: an explicit ?next wins; otherwise admins go
// straight to their dashboard and everyone else to the home page.
function landingFor(user, next) {
  if (next) return next
  return user?.role === 'admin' ? '/admin' : '/'
}

function Login() {
  const { login, isAuthenticated, isAdmin, loading } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const next = params.get('next')

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (!loading && isAuthenticated) {
    return <Navigate to={next || (isAdmin ? '/admin' : '/')} replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const user = await login(email.trim(), password)
      navigate(landingFor(user, next), { replace: true })
    } catch (err) {
      setError(err.message || 'Login failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card panel">
        <h1>Welcome back</h1>
        <p className="auth-sub">Log in to save history and send feedback.</p>
        <form onSubmit={handleSubmit} className="auth-form">
          <label className="auth-field">
            <span>Email</span>
            <input className="text-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" required disabled={busy} />
          </label>
          <label className="auth-field">
            <span>Password</span>
            <input className="text-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Your password" required disabled={busy} />
          </label>
          {error && <div className="error-message">{error}</div>}
          <button className="primary-button auth-submit" type="submit" disabled={busy}>
            {busy && <span className="spinner" />}
            Log in
          </button>
        </form>
        <p className="auth-switch">
          New here? <Link to={`/register${next ? `?next=${encodeURIComponent(next)}` : ''}`}>Create an account</Link>
        </p>
      </div>
    </div>
  )
}

export default Login
