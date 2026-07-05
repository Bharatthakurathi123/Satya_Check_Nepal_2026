import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiFetch, getToken, setToken } from '../lib/api'

const AuthContext = createContext(null)

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  return useContext(AuthContext)
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))

  // Restore the session from a stored token on first load.
  // (loading starts false when there is no token, so nothing to set here.)
  useEffect(() => {
    if (!getToken()) return undefined
    let active = true
    apiFetch('/api/auth/me')
      .then((u) => active && setUser(u))
      .catch(() => {
        setToken(null)
        if (active) setUser(null)
      })
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (email, password) => {
    const data = await apiFetch('/api/auth/login', {
      method: 'POST',
      body: { email, password },
      auth: false,
    })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const register = useCallback(async (email, password, name) => {
    const data = await apiFetch('/api/auth/register', {
      method: 'POST',
      body: { email, password, name: name || null },
      auth: false,
    })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  const value = {
    user,
    loading,
    isAuthenticated: Boolean(user),
    isAdmin: user?.role === 'admin',
    login,
    register,
    logout,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
