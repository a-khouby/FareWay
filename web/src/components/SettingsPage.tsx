// Settings: the traveler's booking preferences. The trip planner uses these for every plan.

import { useEffect, useState } from 'react'
import { Armchair, Check, Plane } from 'lucide-react'
import { api, type Preferences } from '../api'
import TravelPrograms from './TravelPrograms'
import TravelerProfile from './TravelerProfile'

const SEATS: { value: Preferences['seat']; label: string; hint: string }[] = [
  { value: 'window', label: 'Window', hint: 'A view and a wall to lean on' },
  { value: 'aisle', label: 'Aisle', hint: 'Easy to get up and off first' },
  { value: 'no_preference', label: 'No preference', hint: 'Any open seat' },
]

export default function SettingsPage() {
  const [prefs, setPrefs] = useState<Preferences | null>(null)
  const [traveler, setTraveler] = useState('')
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    api
      .preferences()
      .then(({ traveler: name, ...p }) => {
        setTraveler(name)
        setPrefs(p)
      })
      .catch(() => setLoadError(true))
  }, [])

  function change(update: Partial<Preferences>) {
    setPrefs((p) => (p ? { ...p, ...update } : p))
    setStatus('idle')
  }

  async function save() {
    if (!prefs) return
    setStatus('saving')
    try {
      await api.savePreferences(prefs)
      setStatus('saved')
    } catch {
      setStatus('error')
    }
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Settings</h1>
          <p className="muted">
            Travel preferences{traveler && ` for ${traveler}`} <span className="demo-badge">Demo data</span>
          </p>
        </div>
      </header>

      {loadError && <div className="card notice">Couldn't load your preferences. Make sure the API is running.</div>}
      {!prefs && !loadError && <div className="muted">Loading…</div>}

      {prefs && (
        <section className="card settings">
          <div className="settings-head">
            <span className="icon-chip">
              <Plane size={16} />
            </span>
            <div>
              <h2>Seats</h2>
              <p className="muted small">FareWay picks seats that match these on every flight it books.</p>
            </div>
          </div>

          <fieldset>
            <legend>Seat preference</legend>
            <div className="seat-options">
              {SEATS.map((s) => (
                <label key={s.value} className={prefs.seat === s.value ? 'seat-option selected' : 'seat-option'}>
                  <input
                    type="radio"
                    name="seat"
                    value={s.value}
                    checked={prefs.seat === s.value}
                    onChange={() => change({ seat: s.value })}
                  />
                  <Armchair size={18} />
                  <span className="seat-label">{s.label}</span>
                  <span className="muted small">{s.hint}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <div className="toggles">
            <Toggle
              checked={prefs.exit_row}
              onChange={(v) => change({ exit_row: v })}
              title="Prefer exit rows"
              hint="More legroom when one's open. You must be willing to help in an emergency."
            />
            <Toggle
              checked={prefs.avoid_middle}
              onChange={(v) => change({ avoid_middle: v })}
              title="Avoid middle seats"
              hint="Skip flights where only middle seats are left, even if they're cheaper."
            />
            <Toggle
              checked={prefs.cabin_position === 'front'}
              onChange={(v) => change({ cabin_position: v ? 'front' : 'any' })}
              title="Sit toward the front"
              hint="Faster off the plane for tight connections and meetings."
            />
          </div>

          <div className="settings-actions">
            <button className="btn btn-primary" onClick={save} disabled={status === 'saving'}>
              {status === 'saving' ? 'Saving…' : 'Save preferences'}
            </button>
            {status === 'saved' && (
              <span className="saved" role="status">
                <Check size={16} /> Saved
              </span>
            )}
            {status === 'error' && (
              <span className="save-error" role="alert">
                Couldn't save. Try again.
              </span>
            )}
          </div>
        </section>
      )}

      {prefs && <TravelerProfile />}
      {prefs && <TravelPrograms />}
    </>
  )
}

function Toggle(props: {
  checked: boolean
  onChange: (v: boolean) => void
  title: string
  hint: string
}) {
  return (
    <label className="toggle-row">
      <span className="toggle-text">
        <span className="toggle-title">{props.title}</span>
        <span className="muted small">{props.hint}</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        className="switch"
        checked={props.checked}
        onChange={(e) => props.onChange(e.target.checked)}
      />
    </label>
  )
}
