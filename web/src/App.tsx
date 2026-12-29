// The top-level component. Everything you see on the page starts here.
// For now it's a placeholder home page; real screens get added in later steps.

import { useEffect, useState } from 'react'

type Health = { api: string; database: string }

const sections = [
  { title: 'Trips', text: 'Plan and book work trips.' },
  { title: 'Expenses', text: 'Receipts, cards, and rides in one place.' },
  { title: 'Reports', text: 'Submit reports and track approvals.' },
]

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

  let status = 'Checking connection...'
  if (health === 'error') status = 'API: not reachable'
  else if (health) status = `API: ${health.api} · Database: ${health.database}`

  return (
    <main className="page">
      <header>
        <h1>FareWay</h1>
        <p className="tagline">Travel planning and expense reporting for people who travel for work.</p>
      </header>

      <section className="cards">
        {sections.map((s) => (
          <div className="card" key={s.title}>
            <h2>{s.title}</h2>
            <p>{s.text}</p>
          </div>
        ))}
      </section>

      <footer>{status}</footer>
    </main>
  )
}

export default App
