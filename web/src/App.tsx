// The top-level component. Everything you see on the page starts here.
// It lays out the app shell (sidebar + main area) and a placeholder home screen.
// Real data replaces the placeholder numbers in later steps.

import { useEffect, useState } from 'react'

type Health = { api: string; database: string }

const navItems = ['Home', 'Trips', 'Expenses', 'Reports', 'Approvals', 'Settings']

const stats = [
  { label: 'Spent this month', value: '$0', note: 'No expenses yet' },
  { label: 'Upcoming trips', value: '0', note: 'Nothing booked' },
  { label: 'Reports pending', value: '0', note: 'All caught up' },
]

const actions = [
  { icon: '✈', title: 'Plan a trip', text: 'Flights, hotel, and ground transport in one plan.' },
  { icon: '🧾', title: 'Upload receipts', text: 'Drop in photos and they become draft expenses.' },
  { icon: '📄', title: 'Start a report', text: 'Bundle expenses and send them for approval.' },
]

function StatusDot({ health }: { health: Health | 'error' | null }) {
  if (health === null) return <span className="status">Checking connection…</span>
  const ok = health !== 'error' && health.api === 'ok' && health.database === 'ok'
  return (
    <span className="status">
      <span className={ok ? 'dot dot-ok' : 'dot dot-bad'} />
      {ok ? 'All systems connected' : 'Connection problem'}
    </span>
  )
}

function App() {
  // null = still checking, 'error' = API unreachable
  const [health, setHealth] = useState<Health | 'error' | null>(null)

  // Runs once when the page loads: ask the API if it and the database are up.
  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data: Health) => setHealth(data))
      .catch(() => setHealth('error'))
  }, [])

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="logo">
          Fare<span>Way</span>
        </div>
        <nav>
          {navItems.map((item) => (
            <a key={item} href="#" className={item === 'Home' ? 'nav-item active' : 'nav-item'}>
              {item}
            </a>
          ))}
        </nav>
        <StatusDot health={health} />
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h1>Welcome back</h1>
            <p className="muted">Here's your travel and spending at a glance.</p>
          </div>
          <button className="btn-primary">+ New trip</button>
        </header>

        <section className="stats">
          {stats.map((s) => (
            <div className="stat" key={s.label}>
              <div className="stat-label">{s.label}</div>
              <div className="stat-value">{s.value}</div>
              <div className="muted small">{s.note}</div>
            </div>
          ))}
        </section>

        <h2 className="section-title">Get started</h2>
        <section className="actions">
          {actions.map((a) => (
            <button className="action" key={a.title}>
              <span className="action-icon">{a.icon}</span>
              <span className="action-title">{a.title}</span>
              <span className="muted small">{a.text}</span>
            </button>
          ))}
        </section>
      </main>
    </div>
  )
}

export default App
