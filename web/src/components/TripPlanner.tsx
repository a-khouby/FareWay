// Trips: describe a trip in words (AI fills in the form) or fill the form yourself,
// then FareWay builds a plan with regular code. Booking comes in a later step.

import { useEffect, useState } from 'react'
import { CheckCircle2, ChevronDown, Hotel, Info, Plane, Plus, Sparkles, Car, Trash2 } from 'lucide-react'
import { api, money, type Booking, type PlanItem, type TripPlan, type TripRequestBody, type TripStop } from '../api'

const FARES = [
  { value: 'cheapest', label: 'Cheapest' },
  { value: 'changeable', label: 'Free changes' },
  { value: 'refundable', label: 'Refundable' },
]

function iso(d: Date) {
  return d.toISOString().slice(0, 10)
}

// Next week's Tuesday/Thursday/Friday, so the example form always has sensible dates.
function exampleTrip(): TripRequestBody {
  const now = new Date()
  const daysToTue = ((2 - now.getDay() + 7) % 7) + 7
  const tue = new Date(now.getFullYear(), now.getMonth(), now.getDate() + daysToTue)
  const add = (n: number) => iso(new Date(tue.getFullYear(), tue.getMonth(), tue.getDate() + n))
  return {
    home: 'San Francisco',
    stops: [
      { city: 'Denver', meeting_date: add(0) },
      { city: 'Phoenix', meeting_date: add(2) },
    ],
    return_date: add(3),
  }
}

const ICONS: Record<string, typeof Plane> = { flights: Plane, hotel: Hotel, rides: Car }

function PlanRow({ item }: { item: PlanItem }) {
  const [open, setOpen] = useState(false)
  const Icon = ICONS[item.kind] ?? Plane
  return (
    <div className={open ? 'trip-item open' : 'trip-item'}>
      <button className="trip-row" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="icon-chip">
          <Icon size={16} />
        </span>
        <span className="trip-text">
          <span className="trip-label">{item.label}</span>
          <span className="muted small">{item.detail}</span>
        </span>
        <span className="trip-price">{money(item.price_cents, true)}</span>
        <ChevronDown size={16} className="trip-chevron" />
      </button>
      {open && (
        <dl className="trip-more">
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

export default function TripPlanner({ onOpenSettings }: { onOpenSettings: () => void }) {
  const [cities, setCities] = useState<string[]>([])
  const [aiReading, setAiReading] = useState(false)
  const [text, setText] = useState('Meeting clients in Denver Tuesday and Phoenix Thursday. Back home Friday.')
  const [trip, setTrip] = useState<TripRequestBody>(exampleTrip)
  const [fare, setFare] = useState('cheapest')
  const [plan, setPlan] = useState<TripPlan | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [liveFlights, setLiveFlights] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [booked, setBooked] = useState<Booking[] | null>(null)
  const [needsProfile, setNeedsProfile] = useState(false)

  useEffect(() => {
    api
      .tripSetup()
      .then((s) => {
        setCities(s.cities.filter((c) => c !== 'San Francisco'))
        setAiReading(s.ai_reading)
        setLiveFlights(s.live_flights)
      })
      .catch(() => setError("Couldn't reach the API."))
  }, [])

  async function read() {
    setBusy(true)
    setError(null)
    try {
      const r = await api.parseTrip(text, iso(new Date()))
      setMessage(r.message)
      if (r.request) {
        setTrip(r.request)
        setPlan(null)
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  async function build(fareType = fare) {
    setBusy(true)
    setError(null)
    setBooked(null)
    setConfirming(false)
    try {
      setPlan(await api.planTrip(trip, fareType))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
      setPlan(null)
    } finally {
      setBusy(false)
    }
  }

  async function startBooking() {
    setError(null)
    try {
      const profile = await api.profile()
      setNeedsProfile(!profile.complete)
      setConfirming(profile.complete)
    } catch {
      setError("Couldn't check your traveler details.")
    }
  }

  async function book() {
    if (!plan) return
    setBusy(true)
    setError(null)
    try {
      const legs = plan.legs.map((l) => ({ offer_id: l.offer_id as string, fare_cents: l.fare_cents }))
      const result = await api.bookTrip(trip, legs)
      setBooked(result.bookings)
      setConfirming(false)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Booking failed.')
      setConfirming(false)
    } finally {
      setBusy(false)
    }
  }

  function setStop(i: number, update: Partial<TripStop>) {
    setTrip({ ...trip, stops: trip.stops.map((s, j) => (j === i ? { ...s, ...update } : s)) })
    setPlan(null)
  }

  function addStop() {
    const last = trip.stops[trip.stops.length - 1]
    const next = new Date(last.meeting_date + 'T00:00')
    next.setDate(next.getDate() + 2)
    setTrip({ ...trip, stops: [...trip.stops, { city: cities[0] ?? 'Chicago', meeting_date: iso(next) }] })
    setPlan(null)
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Plan a trip</h1>
          <p className="muted">
            Tell FareWay where you need to be. It plans flights, hotels, and rides around your meetings.{' '}
            <span className="demo-badge">{liveFlights ? 'Live test flights (Duffel)' : 'Test inventory'}</span>
          </p>
        </div>
      </header>

      <section className="card trip-card">
        <label className="field-label" htmlFor="trip-text">
          <Sparkles size={15} /> Describe your trip
        </label>
        <div className="trip-ask">
          <textarea
            id="trip-text"
            className="text-input"
            rows={2}
            maxLength={600}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button className="btn btn-secondary" disabled={!aiReading || busy || text.trim().length < 3} onClick={read}>
            Read my trip
          </button>
        </div>
        {!aiReading && (
          <p className="muted small">
            Reading typed trips turns on with an Anthropic API key. Until then, use the form below.
          </p>
        )}
        {message && <p className="all-result small">{message}</p>}

        <div className="trip-form">
          <div className="trip-form-head">
            <span className="field-label">Stops</span>
            <span className="muted small">From {trip.home}. FareWay flies you in the day before each meeting.</span>
          </div>
          {trip.stops.map((s, i) => (
            <div className="stop-row" key={i}>
              <span className="stop-num">{i + 1}</span>
              <select className="text-input" value={s.city} onChange={(e) => setStop(i, { city: e.target.value })} aria-label={`Stop ${i + 1} city`}>
                {cities.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <label className="stop-date">
                <span className="muted small">Meeting</span>
                <input className="text-input" type="date" value={s.meeting_date} onChange={(e) => setStop(i, { meeting_date: e.target.value })} aria-label={`Stop ${i + 1} meeting date`} />
              </label>
              <button
                className="icon-btn"
                disabled={trip.stops.length === 1}
                onClick={() => {
                  setTrip({ ...trip, stops: trip.stops.filter((_, j) => j !== i) })
                  setPlan(null)
                }}
                aria-label={`Remove stop ${i + 1}`}
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
          <div className="stop-row">
            <button className="btn btn-secondary btn-sm" disabled={trip.stops.length >= 4} onClick={addStop}>
              <Plus size={15} /> Add stop
            </button>
            <label className="stop-date">
              <span className="muted small">Home by</span>
              <input
                className="text-input"
                type="date"
                value={trip.return_date ?? ''}
                onChange={(e) => {
                  setTrip({ ...trip, return_date: e.target.value || null })
                  setPlan(null)
                }}
                aria-label="Return date"
              />
            </label>
          </div>
        </div>

        <div className="trip-actions">
          <div className="tabs" role="radiogroup" aria-label="Fare type">
            {FARES.map((f) => (
              <button
                key={f.value}
                role="radio"
                aria-checked={fare === f.value}
                className={fare === f.value ? 'tab active' : 'tab'}
                onClick={() => {
                  setFare(f.value)
                  if (plan) build(f.value)
                }}
              >
                {f.label}
              </button>
            ))}
          </div>
          <button className="btn btn-primary" disabled={busy} onClick={() => build()}>
            {busy ? 'Planning…' : 'Build plan'}
          </button>
        </div>
        {error && (
          <p className="save-error" role="alert">
            {error}
          </p>
        )}
      </section>

      {plan && (
        <section className="card trip-card">
          <div className="card-head">
            <h2>Your plan</h2>
            <span className="muted small">
              Seats: {plan.preferences.seat.replace('_', ' ')}
              {plan.preferences.avoid_middle && ', no middle seats'}
              {plan.preferences.loyalty_airlines.length > 0 && ` · earning miles on ${plan.preferences.loyalty_airlines.join(', ')}`}
            </span>
          </div>
          <div className="trip-items">
            {plan.items.map((item) => (
              <PlanRow key={item.label} item={item} />
            ))}
            <div className="trip-total">
              <span>Trip total</span>
              <span>{money(plan.total_cents, true)}</span>
            </div>
          </div>
          {plan.notes.length > 0 && (
            <div className="trip-notes">
              <span className="field-label">
                <Info size={15} /> Why these picks
              </span>
              <ul>
                {plan.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </div>
          )}
          {plan.currency_note && <p className="muted small">{plan.currency_note}</p>}
          {booked ? (
            <div className="booked" role="status">
              <CheckCircle2 size={20} />
              <div>
                <strong>Booked in Duffel test mode.</strong> Each flight is on your expense report with its booking.
                <ul>
                  {booked.map((b) => (
                    <li key={b.booking_reference}>
                      {b.route} · {b.airline} · {b.day} · booking <strong>{b.booking_reference}</strong> ·{' '}
                      {b.currency === 'USD' ? money(b.amount_cents) : `${(b.amount_cents / 100).toFixed(2)} ${b.currency}`}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : confirming ? (
            <div className="confirm-box">
              <p>
                <strong>Book these {plan.legs.length} flights for {money(plan.legs.reduce((a, l) => a + l.fare_cents, 0))}?</strong>{' '}
                This places test bookings with Duffel. Hotels and rides are estimates and aren't booked yet.
              </p>
              <ul className="muted small">
                {plan.legs.map((l) => (
                  <li key={l.label + l.day}>
                    {l.day} · {l.label} · {l.flight} · seat {l.seat}
                  </li>
                ))}
              </ul>
              <div className="trip-actions">
                <button className="btn btn-secondary" onClick={() => setConfirming(false)} disabled={busy}>
                  Cancel
                </button>
                <button className="btn btn-primary" onClick={book} disabled={busy}>
                  {busy ? 'Booking…' : 'Yes, book it'}
                </button>
              </div>
            </div>
          ) : (
            <div className="trip-actions">
              <span className="muted small">
                Flights from {plan.flight_source}.{' '}
                {plan.bookable ? 'Nothing is booked until you confirm.' : 'Add a Duffel test token to book these.'}
              </span>
              <button className="btn btn-primary" disabled={!plan.bookable || busy} onClick={startBooking}>
                Book trip
              </button>
            </div>
          )}
          {needsProfile && !confirming && !booked && (
            <p className="all-result small">
              Airlines need your name, date of birth, and phone to issue a ticket.{' '}
              <button className="link-btn" onClick={onOpenSettings}>
                Add your traveler details in Settings
              </button>
            </p>
          )}
        </section>
      )}
    </>
  )
}
