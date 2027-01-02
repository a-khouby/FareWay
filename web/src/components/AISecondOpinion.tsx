// "Ask AI" panel shown on flagged expenses that need a judgment call.
// The AI only suggests; the manager still decides.

import { useState } from 'react'
import { Sparkles } from 'lucide-react'
import { api, type AIReview, type AIStatus } from '../api'

const VERDICT_LABELS: Record<AIReview['verdict'], string> = {
  likely_business: 'Looks like a business expense',
  likely_personal: 'Looks personal',
  needs_more_info: 'Needs more information',
}

export default function AISecondOpinion({ expenseId, status }: { expenseId: number; status: AIStatus | null }) {
  const [review, setReview] = useState<AIReview | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (status && !status.enabled) {
    return (
      <div className="ai-box ai-off">
        <Sparkles size={15} /> AI second opinion is off. Add an Anthropic API key to turn it on.
      </div>
    )
  }

  async function ask() {
    setLoading(true)
    setError(null)
    try {
      setReview(await api.aiReview(expenseId))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  if (!review) {
    return (
      <div className="ai-box">
        <button className="btn btn-secondary btn-sm" onClick={ask} disabled={loading || !status}>
          <Sparkles size={15} /> {loading ? 'Asking AI…' : 'Ask AI for a second opinion'}
        </button>
        {error && (
          <span className="ai-error" role="alert">
            {error}
          </span>
        )}
      </div>
    )
  }

  return (
    <div className={`ai-box ai-result ai-${review.verdict}`} aria-live="polite">
      <div className="ai-head">
        <Sparkles size={15} />
        <strong>{VERDICT_LABELS[review.verdict]}</strong>
        <span className="ai-confidence">{review.confidence} confidence</span>
      </div>
      <p>{review.reason}</p>
      <small>AI suggestion from {review.model}. You make the final call.</small>
    </div>
  )
}
