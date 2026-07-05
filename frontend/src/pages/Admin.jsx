import { useState } from 'react'
import DashboardOverview from '../components/admin/DashboardOverview'
import FeedbackAdmin from '../components/admin/FeedbackAdmin'
import UsersAdmin from '../components/admin/UsersAdmin'

const TABS = [
  { key: 'overview', label: 'Overview' },
  { key: 'feedback', label: 'Feedback' },
  { key: 'users', label: 'Users' },
]

function Admin() {
  const [tab, setTab] = useState('overview')

  return (
    <div className="tool-page admin-page">
      <header className="page-head">
        <h1>Admin Dashboard</h1>
        <p>Monitor activity, respond to user feedback, and manage accounts.</p>
      </header>

      <nav className="admin-tabs" aria-label="Admin sections">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            className={`admin-tab ${tab === t.key ? 'admin-tab-active' : ''}`}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </button>
        ))}
      </nav>

      {tab === 'overview' && <DashboardOverview />}
      {tab === 'feedback' && <FeedbackAdmin />}
      {tab === 'users' && <UsersAdmin />}
    </div>
  )
}

export default Admin
