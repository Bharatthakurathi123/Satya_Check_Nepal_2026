import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

// Requires an admin user. Guests → login; logged-in non-admins → home.
function AdminRoute() {
  const { isAuthenticated, isAdmin, loading } = useAuth()
  const location = useLocation()

  if (loading) return <div className="route-loading">Loading…</div>
  if (!isAuthenticated) {
    const next = encodeURIComponent(location.pathname + location.search)
    return <Navigate to={`/login?next=${next}`} replace />
  }
  if (!isAdmin) return <Navigate to="/" replace />
  return <Outlet />
}

export default AdminRoute
