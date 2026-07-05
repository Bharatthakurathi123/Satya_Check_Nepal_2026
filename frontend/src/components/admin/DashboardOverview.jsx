import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiFetch } from '../../lib/api'

const CHART = ['#3b82f6', '#0d9488', '#22c55e', '#f59e0b', '#ef4444', '#94a3b8', '#a855f7']

function distToData(dist) {
  return Object.entries(dist || {}).map(([name, value]) => ({ name, value }))
}

function Kpi({ label, value }) {
  return (
    <div className="kpi-card">
      <span className="kpi-value">{value}</span>
      <span className="kpi-label">{label}</span>
    </div>
  )
}

function DashboardOverview() {
  const [stats, setStats] = useState(null)
  const [activity, setActivity] = useState([])
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    Promise.all([
      apiFetch('/api/admin/stats'),
      apiFetch('/api/admin/activity?days=30').catch(() => []),
    ])
      .then(([s, a]) => {
        if (!active) return
        setStats(s)
        setActivity(Array.isArray(a) ? a : [])
      })
      .catch((err) => active && setError(err.message || 'Could not load dashboard.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  if (loading) return <p className="empty-note">Loading dashboard…</p>
  if (error) return <div className="error-message">{error}</div>

  const totals = stats?.totals || {}
  const correct = stats?.feedback_correct ?? 0
  const wrong = stats?.feedback_incorrect ?? 0
  const accuracyData = [
    { name: 'Correct', value: correct },
    { name: 'Reported wrong', value: wrong },
  ]
  const accuracyPct = correct + wrong > 0 ? Math.round((correct / (correct + wrong)) * 100) : null

  return (
    <>
      <section className="kpi-grid">
        <Kpi label="Users" value={totals.users ?? 0} />
        <Kpi label="Verifications" value={totals.verifications ?? 0} />
        <Kpi label="Phishing scans" value={totals.phishing_checks ?? 0} />
        <Kpi label="Feedback" value={totals.feedback ?? 0} />
        <Kpi label="Avg AI confidence" value={stats?.avg_verify_confidence != null ? `${Math.round(stats.avg_verify_confidence * 100)}%` : '—'} />
        <Kpi label="Avg phishing risk" value={stats?.avg_phishing_risk != null ? `${Math.round(stats.avg_phishing_risk)}%` : '—'} />
      </section>

      <section className="dash-grid">
        <div className="panel chart-card">
          <div className="section-heading"><span>Feedback accuracy</span><small>{accuracyPct != null ? `${accuracyPct}% rated correct` : 'No feedback yet'}</small></div>
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie data={accuracyData} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
                <Cell fill="#22c55e" />
                <Cell fill="#ef4444" />
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="panel chart-card">
          <div className="section-heading"><span>Verify verdicts</span></div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={distToData(stats?.verify_verdicts)}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {distToData(stats?.verify_verdicts).map((entry, i) => (
                  <Cell key={entry.name} fill={CHART[i % CHART.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="panel chart-card">
          <div className="section-heading"><span>Phishing verdicts</span></div>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={distToData(stats?.phishing_verdicts)}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={50} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {distToData(stats?.phishing_verdicts).map((entry, i) => (
                  <Cell key={entry.name} fill={CHART[(i + 2) % CHART.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="panel chart-card chart-card-wide">
          <div className="section-heading"><span>Activity (last 30 days)</span></div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={activity}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="date" tick={{ fontSize: 10 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="verifications" stroke="#3b82f6" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="phishing_checks" stroke="#0d9488" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
    </>
  )
}

export default DashboardOverview
