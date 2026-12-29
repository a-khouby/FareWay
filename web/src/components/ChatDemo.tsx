// An example conversation with the FareWay trip bot.
// It's scripted (no real AI call): messages appear one by one, like a real chat.

import { useEffect, useRef, useState } from 'react'
import { Bot, Car, CheckCircle2, Hotel, Plane, RotateCcw } from 'lucide-react'

type PlanItem = { icon: typeof Plane; label: string; detail: string; price: number }

const plan: PlanItem[] = [
  { icon: Plane, label: 'Mon 9:40 AM · SFO → DEN', detail: 'Nonstop · 2h 30m', price: 189 },
  { icon: Hotel, label: 'Denver · 2 nights', detail: '6 min walk to client office', price: 318 },
  { icon: Plane, label: 'Wed 11:15 AM · DEN → PHX', detail: 'Nonstop · 1h 55m', price: 142 },
  { icon: Hotel, label: 'Phoenix · 2 nights + car', detail: 'Cheaper hotel + compact rental', price: 401 },
  { icon: Plane, label: 'Fri 4:05 PM · PHX → SFO', detail: 'Nonstop · 2h 05m', price: 176 },
  { icon: Car, label: 'Rides to and from SFO', detail: 'Estimated', price: 58 },
]

const total = plan.reduce((sum, item) => sum + item.price, 0)
const refundableExtra = 96

// Each step of the script. The demo reveals one more step every ~1.4 seconds.
const STEP_COUNT = 6

export default function ChatDemo() {
  const [shown, setShown] = useState(0)
  const bodyRef = useRef<HTMLDivElement>(null)

  // Keep the newest message in view by scrolling inside the chat box only,
  // so the rest of the page never moves.
  useEffect(() => {
    const body = bodyRef.current
    if (body) body.scrollTo({ top: body.scrollHeight, behavior: 'smooth' })
  }, [shown])

  useEffect(() => {
    if (shown >= STEP_COUNT) return
    const timer = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 400 : 1400)
    return () => clearTimeout(timer)
  }, [shown])

  return (
    <div className="chat">
      <div className="chat-header">
        <span className="chat-avatar">
          <Bot size={16} />
        </span>
        <div>
          <div className="chat-title">FareWay trip assistant</div>
          <div className="chat-status">Example conversation</div>
        </div>
        <button className="chat-replay" onClick={() => setShown(0)} aria-label="Replay example">
          <RotateCcw size={15} />
        </button>
      </div>

      <div className="chat-body" ref={bodyRef}>
        {shown >= 1 && (
          <div className="msg user">
            Meeting clients in Denver Tuesday and Phoenix Thursday. Back home to SF Friday.
          </div>
        )}

        {shown >= 2 && (
          <div className="msg bot">
            <p>Here's the trip I'd book. All flights are nonstop and leave after 9 AM.</p>
            <div className="plan">
              {plan.map(({ icon: Icon, label, detail, price }) => (
                <div className="plan-row" key={label}>
                  <span className="plan-icon">
                    <Icon size={14} />
                  </span>
                  <div className="plan-text">
                    <div className="plan-label">{label}</div>
                    <div className="plan-detail">{detail}</div>
                  </div>
                  <span className="plan-price">${price}</span>
                </div>
              ))}
              <div className="plan-total">
                <span>Trip total</span>
                <span>${total.toLocaleString()}</span>
              </div>
            </div>
            <p className="msg-note">
              I skipped a 6:00 AM flight that was $40 cheaper, per your preferences.
            </p>
          </div>
        )}

        {shown >= 3 && <div className="msg user">Make the flights refundable.</div>}

        {shown >= 4 && (
          <div className="msg bot">
            <p>
              Done. Refundable fares add ${refundableExtra}. New total:{' '}
              <strong>${(total + refundableExtra).toLocaleString()}</strong>. Book it?
            </p>
            <div className="msg-actions">
              <span className="chip chip-primary">Book trip</span>
              <span className="chip">Change something</span>
            </div>
          </div>
        )}

        {shown >= 5 && <div className="msg user">Book it.</div>}

        {shown >= 6 && (
          <div className="msg bot success">
            <CheckCircle2 size={18} />
            <p>Booked. All 6 items were added to your expense report, each with its receipt.</p>
          </div>
        )}

        {shown < STEP_COUNT && shown > 0 && (
          <div className="typing" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        )}
      </div>
    </div>
  )
}
