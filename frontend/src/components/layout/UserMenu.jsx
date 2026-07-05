import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

function initials(user) {
  const base = user?.name || user?.email || '?'
  return base.trim().slice(0, 2).toUpperCase()
}

function UserMenu() {
  const { user, isAdmin, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  const navigate = useNavigate()

  useEffect(() => {
    const onClick = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const handleLogout = () => {
    setOpen(false)
    logout()
    navigate('/')
  }

  return (
    <div className="user-menu" ref={ref}>
      <button type="button" className="avatar-button" onClick={() => setOpen((v) => !v)} aria-haspopup="menu" aria-expanded={open}>
        <span className="avatar">{initials(user)}</span>
        {isAdmin && <span className="role-dot" title="Admin" />}
      </button>
      {open && (
        <div className="menu-dropdown" role="menu">
          <div className="menu-head">
            <strong>{user.name || 'Account'}</strong>
            <span>{user.email}</span>
            {isAdmin && <span className="menu-badge">admin</span>}
          </div>
          <Link className="menu-item" to="/history" role="menuitem" onClick={() => setOpen(false)}>My history</Link>
          {isAdmin && <Link className="menu-item" to="/admin" role="menuitem" onClick={() => setOpen(false)}>Dashboard</Link>}
          <Link className="menu-item" to="/account" role="menuitem" onClick={() => setOpen(false)}>Account</Link>
          <button type="button" className="menu-item menu-item-danger" role="menuitem" onClick={handleLogout}>Log out</button>
        </div>
      )}
    </div>
  )
}

export default UserMenu
