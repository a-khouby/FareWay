// The app's home screen (dashboard), shown at /app.
// It loads the company's spending summary and latest expenses from the API.

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BarChart3,
  CalendarDays,
  CheckCircle2,
  Home,
  Paperclip,
  Plane,
  Plus,
  Receipt,
  Settings,
  Upload,
  Users,
  Wallet,
  type LucideIcon,
} from 'lucide-react'
import Logo from '../components/Logo'
import ExpenseReview from '../components/ExpenseReview'
import SettingsPage from '../components/SettingsPage'
import UploadPanel from '../components/UploadPanel'
import TripPlanner from '../components/TripPlanner'
import { api, CATEGORY_LABELS, money, type ExpenseRow, type Summary } from '../api'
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

const MONTHS = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D']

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

function MonthChart({ summary }: { summary: Summary }) {
  const max = Math.max(...summary.by_month.map((m) => m.amount_cents), 1)
  return (
    <div className="card chart-card">
      <div className="card-head">
        <h2>Spend by month</h2>
        <span className="muted small">{summary.year}</span>
      </div>
      <div className="bars">
        {summary.by_month.map((m) => (
          <div className="bar-col" key={m.month} title={money(m.amount_cents)}>
            <div className="bar-track">
              <div className="bar" style={{ height: `${(m.amount_cents / max) * 100}%` }} />
            </div>
            <span className="bar-label">{MONTHS[m.month - 1]}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function CategoryList({ summary }: { summary: Summary }) {
  return (
    <div className="card">
      <div className="card-head">
        <h2>Where it goes</h2>
      </div>
      <ul className="cat-list">
        {summary.by_category.map((c) => {
          const share = summary.total_cents ? (c.amount_cents / summary.total_cents) * 100 : 0
          return (
            <li key={c.category}>
              <div className="cat-row">
                <span>{CATEGORY_LABELS[c.category] ?? c.category}</span>
                <span className="cat-amount">{money(c.amount_cents, true)}</span>
              </div>
              <div className="cat-track">
                <div className="cat-fill" style={{ width: `${share}%` }} />
              </div>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function ExpenseTable({ rows }: { rows: ExpenseRow[] }) {
  return (
    <div className="card table-card">
      <div className="card-head">
        <h2>Latest expenses</h2>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Person</th>
              <th>Merchant</th>
              <th>Category</th>
              <th>City</th>
              <th className="num">Amount</th>
              <th aria-label="Receipt" />
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="muted">
                  {new Date(r.date + 'T00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                </td>
                <td>{r.employee}</td>
                <td>{r.merchant}</td>
                <td>
                  <span className="tag">{CATEGORY_LABELS[r.category] ?? r.category}</span>
                </td>
                <td className="muted">{r.city}</td>
                <td className="num">{money(r.amount_cents)}</td>
                <td>
                  {r.has_receipt ? (
                    <Paperclip size={15} className="receipt-yes" aria-label="Receipt attached" />
                  ) : (
                    <span className="tag tag-warn">No receipt</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function Dashboard() {
  // null = still loading, 'error' = API unreachable
  const [health, setHealth] = useState<Health | 'error' | null>(null)
  const [summary, setSummary] = useState<Summary | null>(null)
  const [rows, setRows] = useState<ExpenseRow[]>([])
  const [loadError, setLoadError] = useState(false)
  const [active, setActive] = useState('Home')
  const [uploading, setUploading] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  // Runs once when the page loads.
  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data: Health) => setHealth(data))
      .catch(() => setHealth('error'))
  }, [])

  // Load the numbers, and again whenever new expenses are added from an upload.
  useEffect(() => {
    Promise.all([api.summary(), api.expenses()])
      .then(([s, e]) => {
        setSummary(s)
        setRows(e)
      })
      .catch(() => setLoadError(true))
  }, [reloadKey])

  const stats: { label: string; value: string; note: string; icon: LucideIcon }[] = summary
    ? [
        { label: `Spent in ${summary.year}`, value: money(summary.total_cents, true), note: `${summary.expense_count.toLocaleString()} expenses`, icon: Wallet },
        { label: 'Trips taken', value: summary.trip_count.toString(), note: 'Across all travelers', icon: CalendarDays },
        { label: 'Travelers', value: summary.traveler_count.toString(), note: 'People who traveled', icon: Users },
      ]
    : []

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
              onClick={() => {
                setActive(label)
                if (label === 'Expenses') document.getElementById('review')?.focus()
                if (label === 'Home') window.scrollTo(0, 0)
              }}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </nav>
        <StatusPill health={health} />
      </aside>

      <main className="main">
        {active === 'Settings' ? (
          <SettingsPage />
        ) : active === 'Trips' ? (
          <TripPlanner onOpenSettings={() => setActive('Settings')} />
        ) : (
        <>
        <header className="topbar">
          <div>
            <h1>{summary?.company ?? 'Welcome back'}</h1>
            <p className="muted">
              Travel and spending at a glance <span className="demo-badge">Demo data</span>
            </p>
          </div>
          <div className="topbar-buttons">
            <button className="btn btn-secondary" onClick={() => setUploading(true)}>
              <Upload size={16} /> Upload receipts
            </button>
            <button className="btn btn-primary" onClick={() => setActive('Trips')}>
              <Plus size={16} /> New trip
            </button>
          </div>
        </header>

        {loadError && (
          <div className="card notice">
            Couldn't load data. Make sure the API is running and you've loaded the demo company with{' '}
            <code>python -m app.seed</code>.
          </div>
        )}

        {!summary && !loadError && <div className="muted">Loading…</div>}

        {summary && (
          <>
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

            <ExpenseReview key={reloadKey} />

            <section className="split">
              <MonthChart summary={summary} />
              <CategoryList summary={summary} />
            </section>

            <ExpenseTable rows={rows} />
          </>
        )}
        </>
        )}
      </main>
      {uploading && <UploadPanel onClose={() => setUploading(false)} onAdded={() => setReloadKey((k) => k + 1)} />}
    </div>
  )
}
