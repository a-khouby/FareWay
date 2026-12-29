// The top-level component. Everything you see on the page starts here.
// For now it's a placeholder home page; real screens get added in later steps.

const sections = [
  { title: 'Trips', text: 'Plan and book work trips.' },
  { title: 'Expenses', text: 'Receipts, cards, and rides in one place.' },
  { title: 'Reports', text: 'Submit reports and track approvals.' },
]

function App() {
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

      <footer>In development</footer>
    </main>
  )
}

export default App
