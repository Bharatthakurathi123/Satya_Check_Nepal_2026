import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useTheme } from '../../context/ThemeContext'
import UserMenu from './UserMenu'

function Navbar() {
  const { user } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const [menuOpen, setMenuOpen] = useState(false)

  const links = [
    { to: '/verify', label: 'Verify' },
    { to: '/phishing', label: 'Phishing' },
    { to: '/dataset', label: 'Dataset' },
  ]
  if (user) links.push({ to: '/history', label: 'History' })

  const navClass = ({ isActive }) => (isActive ? 'nav-link nav-link-active' : 'nav-link')

  return (
    <header className="navbar">
      <div className="nav-inner">
        <Link to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark">✓</span>
          <span className="brand-text">
            SatyaCheck<span className="brand-sub">सत्य जाँच</span>
          </span>
        </Link>

        <nav className={`nav-links ${menuOpen ? 'nav-links-open' : ''}`} aria-label="Primary">
          {links.map((l) => (
            <NavLink key={l.to} to={l.to} className={navClass} onClick={() => setMenuOpen(false)}>
              {l.label}
            </NavLink>
          ))}
        </nav>

        <div className="nav-right">
          <button
            type="button"
            className="theme-toggle"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
            title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
          >
            {theme === 'light' ? '🌙' : '☀️'}
          </button>

          {user ? (
            <UserMenu />
          ) : (
            <div className="nav-auth">
              <Link to="/login" className="ghost-button nav-btn">Log in</Link>
              <Link to="/register" className="primary-button nav-btn">Sign up</Link>
            </div>
          )}

          <button
            type="button"
            className="nav-burger"
            aria-label="Toggle menu"
            onClick={() => setMenuOpen((v) => !v)}
          >
            ☰
          </button>
        </div>
      </div>
    </header>
  )
}

export default Navbar
