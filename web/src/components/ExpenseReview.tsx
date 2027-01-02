import { useEffect, useState } from 'react'
import { api, CATEGORY_LABELS, money, type AIStatus, type FlaggedExpense, type Metrics } from '../api'
import AISecondOpinion from './AISecondOpinion'

const size = 5
const labels: Record<string, string> = {
  duplicate: 'Possible duplicate', meal_over_cap: 'Meal limit', hotel_over_cap: 'Hotel limit',
  missing_receipt: 'Missing receipt', outside_trip: 'Outside trip dates', personal: 'Possible personal use',
}

function DemoScore() {
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [status, setStatus] = useState('Demo scorecard')
  async function load() {
    setStatus('Checking…')
    try {
      setMetrics((await api.scorecard()).overall)
    } catch {
      setStatus('Retry scorecard')
    }
  }
  if (!metrics) return <button disabled={status === 'Checking…'} onClick={load}>{status}</button>
  return (
    <div className="review-score" aria-live="polite">
      <span>Demo results</span>
      {(['precision', 'recall', 'f1'] as const).map(key => {
        const value = metrics[key]
        return <span key={key}>{key === 'f1' ? 'F1' : key} <strong>{value == null ? '—' : (100 * value).toFixed(1) + '%'}</strong></span>
      })}
    </div>
  )
}

export default function ExpenseReview() {
  const [page, setPage] = useState(0)
  const [attempt, setAttempt] = useState(0)
  const [rows, setRows] = useState<FlaggedExpense[] | null>(null)
  const [error, setError] = useState(false)
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null)

  // Ask once whether the AI second opinion is switched on.
  useEffect(() => {
    api.aiStatus().then(setAiStatus).catch(() => setAiStatus({ enabled: false, model: null }))
  }, [])
  function navigate(next: number) {
    setError(false)
    setRows(null)
    setPage(next)
    if (next === page) setAttempt(attempt + 1)
  }

  useEffect(() => {
    let current = true
    api.flagged(size + 1, size * page)
      .then(items => { if (current) setRows(items) })
      .catch(() => { if (current) setError(true) })
    return () => { current = false }
  }, [page, attempt])

  return (
    <section id="review" tabIndex={-1} className="card review" aria-label="Flagged expenses">
      <div className="card-head">
        <h2>Flagged expenses</h2>
        <DemoScore />
      </div>
      {error ? <p role="alert">Couldn’t load flagged expenses. <button onClick={() => navigate(page)}>Retry</button></p>
        : !rows ? <p role="status">Checking expenses…</p>
        : rows.length === 0 && <p>No flagged expenses on this page.</p>}
      {rows?.slice(0, size).map(row => (
        <details key={row.id}>
          <summary>
            <span><strong>{row.merchant}</strong>
              <small>{row.date} · {CATEGORY_LABELS[row.category] ?? row.category} · #{row.id}</small>
            </span>
            <span className="tag tag-warn">{labels[row.findings[0].issue_type] ?? 'Review'}
              {row.findings.length > 1 && ' +' + (row.findings.length - 1)}</span>
            <strong className="num">{money(row.amount_cents)}</strong>
          </summary>
          {row.findings.map(f => (
            <p key={f.issue_type}>{f.message}
              {f.possible_meal_total_cents != null && f.limit_cents != null &&
                ` If all submitted meals are valid, the day totals ${money(f.possible_meal_total_cents)} against a ${money(f.limit_cents)} limit.`}
              {f.actual_cents != null && f.limit_cents != null && f.issue_type !== 'missing_receipt' &&
                ` ${money(f.actual_cents)} against a ${money(f.limit_cents)} limit.`}
            </p>
          ))}
          {row.findings.some(f => f.issue_type === 'personal') && (
            <AISecondOpinion expenseId={row.id} status={aiStatus} />
          )}
        </details>
      ))}
      <footer>
        <span aria-live="polite">Page {page + 1}</span>
        <button disabled={!page || (!rows && !error)} onClick={() => navigate(page - 1)}>Previous</button>
        <button disabled={!rows || rows.length <= size} onClick={() => navigate(page + 1)}>Next</button>
      </footer>
    </section>
  )
}
