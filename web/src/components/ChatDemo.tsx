// An example conversation with the FareWay trip bot.
// It's scripted (no real AI call): messages appear one by one, like a real chat.
//
// Every message is on the page from the start but invisible until its turn.
// That way the chat box is already its final size, so nothing on the page
// moves while the conversation plays, and there's nothing to scroll.

import { useEffect, useState, type ReactNode } from 'react'
import { Bot, Car, CheckCircle2, ChevronDown, Hotel, Plane, RotateCcw } from 'lucide-react'

type PlanItem = {
  icon: typeof Plane
  label: string
  detail: string
  price: number
  more: [string, string][] // extra details shown when the row is expanded
}

// Example data for the demo. Flight numbers, hotel names, addresses, and
// confirmation codes are made up.
const plan: PlanItem[] = [
  {
    icon: Plane,
    label: 'United · SFO → DEN → PHX → SFO',
    detail: '3 nonstops, all after 9 AM',
    price: 507,
    more: [
      ['Mon · SFO → Denver', '9:40 AM SFO → 1:10 PM DEN\nUA 1482 · Seat 12C (aisle)'],
      ['Wed · Denver → Phoenix', '11:15 AM DEN → 1:10 PM PHX\nUA 2217 · Seat 9C (aisle)'],
      ['Fri · Phoenix → SFO', '4:05 PM PHX → 5:10 PM SFO\nUA 653 · Seat 14C (aisle)'],
      ['Seat preference', 'Aisle, front half, no middle seats (from your settings)'],
      ['Skipped', 'A cheaper 8:05 AM flight with only middle seats left'],
      ['Bags', '1 carry-on included'],
      ['Confirmation', 'KX7Q2M'],
    ],
  },
  {
    icon: Hotel,
    label: 'Blake Street Hotel, Denver · 2 nights',
    detail: '1650 Blake St · 6 min walk to client',
    price: 318,
    more: [
      ['Check-in', 'Mon, 3 PM'],
      ['Check-out', 'Wed, 11 AM'],
      ['Room', '1 king, non-smoking'],
      ['Cancellation', 'Free until 24 hours before check-in'],
      ['Confirmation', 'BSH-48213'],
    ],
  },
  {
    icon: Hotel,
    label: 'Roosevelt Row Suites, Phoenix · 2 nights',
    detail: '215 E Roosevelt St · plus rental car',
    price: 401,
    more: [
      ['Check-in', 'Wed, 3 PM'],
      ['Check-out', 'Fri, 11 AM'],
      ['Rental car', 'Enterprise compact, pick up at PHX Rental Car Center'],
      ['Why this option', '$64 cheaper than downtown, client is a 12 min drive'],
      ['Confirmation', 'RRS-77590 · Car ENT-3312'],
    ],
  },
  {
    icon: Car,
    label: 'Rides to and from SFO',
    detail: 'Estimated',
    price: 58,
    more: [
      ['Mon', 'Home → SFO, pickup 7:45 AM'],
      ['Fri', 'SFO → home, after landing'],
      ['Receipts', 'Added to your report automatically'],
    ],
  },
]

const total = plan.reduce((sum, item) => sum + item.price, 0)
const refundableExtra = 96
const STEP_COUNT = 4

type StepProps = { at: number; shown: number; className: string; children: ReactNode }

// One chat bubble. Before its turn it's invisible but still takes up its space.
// Right before a bot reply appears, "typing" dots show where it will be.
function Step({ at, shown, className, children }: StepProps) {
  const visible = shown >= at
  const typing = !visible && shown === at - 1 && shown > 0 && className.includes('bot')
  const side = className.includes('user') ? 'user' : 'bot'
  return (
    <div className={`slot ${side}`}>
      <div className={`msg ${className}${visible ? ' visible' : ''}`} aria-hidden={!visible}>
        {children}
      </div>
      {typing && (
        <span className="typing" aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
      )}
    </div>
  )
}

// One line of the trip plan. Click it to see the full details.
function PlanRow({ item }: { item: PlanItem }) {
  const [open, setOpen] = useState(false)
  const Icon = item.icon
  return (
    <div className={open ? 'plan-item open' : 'plan-item'}>
      <button className="plan-row" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="plan-icon">
          <Icon size={14} />
        </span>
        <span className="plan-text">
          <span className="plan-label">{item.label}</span>
          <span className="plan-detail">{item.detail}</span>
        </span>
        <span className="plan-price">${item.price}</span>
        <ChevronDown size={15} className="plan-chevron" aria-hidden="true" />
      </button>
      {open && (
        <dl className="plan-more">
          {item.more.map(([k, v]) => (
            <div key={k + v}>
              <dt>{k}</dt>
              <dd>
                {v.split('\n').map((line) => (
                  <span key={line}>{line}</span>
                ))}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}

export default function ChatDemo() {
  const [shown, setShown] = useState(0)

  // Reveal one more message every 1.6 seconds until the conversation is done.
  useEffect(() => {
    if (shown >= STEP_COUNT) return
    const timer = setTimeout(() => setShown((n) => n + 1), shown === 0 ? 400 : 1600)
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

      <div className="chat-body">
        <Step at={1} shown={shown} className="user">
          Meeting clients in Denver Tuesday and Phoenix Thursday. Back home to SF Friday.
        </Step>

        <Step at={2} shown={shown} className="bot">
          <p>Here's the trip I'd book. I skipped a 6 AM flight that was $40 cheaper.</p>
          <div className="plan">
            {plan.map((item) => (
              <PlanRow key={item.label} item={item} />
            ))}
            <div className="plan-total">
              <span>Trip total</span>
              <span>${total.toLocaleString()}</span>
            </div>
          </div>
        </Step>

        <Step at={3} shown={shown} className="user">
          Make the flights refundable and book it.
        </Step>

        <Step at={4} shown={shown} className="bot success">
          <CheckCircle2 size={18} />
          <p>
            Booked with refundable fares (+${refundableExtra}), total{' '}
            <strong>${(total + refundableExtra).toLocaleString()}</strong>. Everything's already in your expense
            report, with receipts.
          </p>
        </Step>
      </div>
    </div>
  )
}
