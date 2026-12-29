// The app's home screen (dashboard), shown at /app.
// The numbers are placeholders until real data arrives in later steps.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart3,
  CalendarDays,
  CheckCircle2,
  Clock,
  FileText,
  Home,
  Plane,
  Plus,
  Receipt,
  Settings,
  Upload,
  Wallet,
  type LucideIcon,
} from 'lucide-react'
import Logo from '../components/Logo'
import './Dashboard.css'

type Health = { api: string; database: string }

const navItems: { label: string; icon: LucideIcon }[] = [
  { label: 'Home', icon: Home },
  { label: 'Trips', icon: Plane },
  { label: 'Expenses', icon: Receipt },
  { label: 'Reports', icon: BarChart3 },
  { label: 'Approvals', icon: CheckCircle2 },
  { label: 'Settings', icon: Settings },
]

const stats: { label: string; value: string; note: string; icon: LucideIcon }[] = [
  { label: 'Spent this month', value: '$0', note: 'No expenses yet', icon: Wallet },
  { label: 'Upcoming trips', value: '0', note: 'Nothing booked', icon: CalendarDays },
  { label: 'Reports pending', value: '0', note: 'All caught up', icon: Clock },
]

const actions: { title: string; text: string; icon: LucideIcon }[] = [
  { title: 'Plan a trip', text: 'Flights, hotel, and ground transport in one plan.', icon: Plane },
  { title: 'Upload receipts', text: 'Drop in photos and they become draft expenses.', icon: Upload },
  { title: 'Start a report', text: 'Bundle expenses and send them for approval.', icon: FileText },
]

function StatusPill({ health }: { health: Health | 'error' | null }) {
  if (health === null) return <span className="status-pill">Checking…</span>
  const ok = health !== 'error' && health.api === 'ok' && health.database === 'ok'
  return (
    <span className={ok ? 'status-pill ok' : 'status-pill bad'}>
      <span className="dot" />
      {ok ? 'Connected' : 'Connection problem'}
    </span>
  )
}

export default function Dashboard() {
  // null = still checking, 'error' = API unreachable
  const [health, setHealth] = useState<Health | 'error' | null>(null)
  const [active, setActive] = useState('Home')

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
        <Link to="/" className="sidebar-logo">
          <Logo />
        </Link>
        <nav>
          {navItems.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={label === active ? 'nav-item active' : 'nav-item'}
              onClick={() => setActive(label)}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </nav>
        <StatusPill health={health} />
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h1>Welcome back</h1>
            <p className="muted">Here's your travel and spending at a glance.</p>
          </div>
          <div className="topbar-buttons">
            <button className="btn btn-secondary">
              <Upload size={16} /> Upload receipts
            </button>
            <button className="btn btn-primary">
              <Plus size={16} /> New trip
            </button>
          </div>
        </header>

        <section className="stats">
          {stats.map(({ label, value, note, icon: Icon }) => (
            <div className="card" key={label}>
              <div className="stat-head">
                <span className="stat-label">{label}</span>
                <span className="icon-chip">
                  <Icon size={16} />
                </span>
              </div>
              <div className="stat-value">{value}</div>
              <div className="muted small">{note}</div>
            </div>
          ))}
        </section>

        <h2 className="section-title">Get started</h2>
        <section className="actions">
          {actions.map(({ title, text, icon: Icon }) => (
            <button className="card action" key={title}>
              <span className="icon-chip large">
                <Icon size={20} />
              </span>
              <span className="action-title">{title}</span>
              <span className="muted small">{text}</span>
            </button>
          ))}
        </section>
      </main>
    </div>
  )
}
