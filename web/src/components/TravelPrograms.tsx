// Settings card for TSA PreCheck, CLEAR, and frequent flyer numbers.
// Numbers are encrypted on the server; this page only ever sees the last 4 characters.

import { useEffect, useState } from 'react'
import { BadgeCheck, Lock, Trash2 } from 'lucide-react'
import { api, type TravelPrograms as Programs } from '../api'

export default function TravelPrograms() {
  const [data, setData] = useState<Programs | null>(null)
  const [ktn, setKtn] = useState('')
  const [ffProgram, setFfProgram] = useState('united')
  const [ffNumber, setFfNumber] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.travelPrograms().then(setData).catch(() => setError("Couldn't load travel programs."))
  }, [])

  async function run(action: () => Promise<Programs>, after?: () => void) {
    setBusy(true)
    setError(null)
    try {
      setData(await action())
      after?.()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  if (!data) return error ? <div className="card notice">{error}</div> : null

  return (
    <section className="card settings">
      <div className="settings-head">
        <span className="icon-chip">
          <BadgeCheck size={16} />
        </span>
        <div>
          <h2>Travel programs</h2>
          <p className="muted small">Saved now and added to your bookings in a later update.</p>
        </div>
      </div>

      <div className="program-block">
        <div className="toggle-text">
          <span className="toggle-title">TSA PreCheck</span>
          <span className="muted small">Your Known Traveler Number, from your TSA PreCheck or Global Entry card.</span>
        </div>
        {data.known_traveler ? (
          <div className="saved-number">
            <Lock size={14} /> •••• {data.known_traveler.last4}
            <button className="icon-btn" disabled={busy} onClick={() => run(api.removeKnownTraveler)} aria-label="Remove Known Traveler Number">
              <Trash2 size={15} />
            </button>
          </div>
        ) : (
          <form
            className="inline-form"
            onSubmit={(e) => {
              e.preventDefault()
              run(() => api.saveKnownTraveler(ktn), () => setKtn(''))
            }}
          >
            <input
              className="text-input"
              value={ktn}
              onChange={(e) => setKtn(e.target.value)}
              placeholder="Known Traveler Number"
              autoComplete="off"
              spellCheck={false}
              maxLength={20}
              aria-label="Known Traveler Number"
            />
            <button className="btn btn-secondary btn-sm" disabled={busy || !ktn.trim()}>
              Save
            </button>
          </form>
        )}
      </div>

      <label className="toggle-row">
        <span className="toggle-text">
          <span className="toggle-title">CLEAR member</span>
          <span className="muted small">Lets FareWay plan shorter airport arrival times at airports with CLEAR.</span>
        </span>
        <input
          type="checkbox"
          role="switch"
          className="switch"
          checked={data.has_clear}
          disabled={busy}
          onChange={(e) => run(() => api.setClear(e.target.checked))}
        />
      </label>

      <div className="program-block column">
        <div className="toggle-text">
          <span className="toggle-title">Frequent flyer numbers</span>
          <span className="muted small">Used so you earn miles on trips FareWay books.</span>
        </div>
        {data.frequent_flyer.length > 0 && (
          <ul className="ff-list">
            {data.frequent_flyer.map((ff) => (
              <li key={ff.id}>
                <span>{ff.program_name}</span>
                <span className="saved-number">
                  <Lock size={14} /> •••• {ff.last4}
                  <button
                    className="icon-btn"
                    disabled={busy}
                    onClick={() => run(() => api.removeFrequentFlyer(ff.id))}
                    aria-label={`Remove ${ff.program_name} number`}
                  >
                    <Trash2 size={15} />
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
        <form
          className="inline-form"
          onSubmit={(e) => {
            e.preventDefault()
            run(() => api.addFrequentFlyer(ffProgram, ffNumber), () => setFfNumber(''))
          }}
        >
          <select className="text-input" value={ffProgram} onChange={(e) => setFfProgram(e.target.value)} aria-label="Airline program">
            {Object.entries(data.programs).map(([key, name]) => (
              <option key={key} value={key}>
                {name}
              </option>
            ))}
          </select>
          <input
            className="text-input"
            value={ffNumber}
            onChange={(e) => setFfNumber(e.target.value)}
            placeholder="Member number"
            autoComplete="off"
            spellCheck={false}
            maxLength={30}
            aria-label="Frequent flyer number"
          />
          <button className="btn btn-secondary btn-sm" disabled={busy || !ffNumber.trim()}>
            Add
          </button>
        </form>
      </div>

      {error && (
        <p className="save-error" role="alert">
          {error}
        </p>
      )}
      <p className="privacy-note muted small">
        <Lock size={13} /> Numbers are encrypted when saved. Only the last 4 characters are ever shown.
      </p>
    </section>
  )
}
