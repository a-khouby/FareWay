// Settings card: the details airlines need to issue a ticket, exactly as on the traveler's ID.

import { useEffect, useState } from 'react'
import { Check, Lock, UserRound } from 'lucide-react'
import { api, type Profile, type ProfileIn } from '../api'

const EMPTY: ProfileIn = { title: 'mr', given_name: '', family_name: '', gender: 'm', born_on: '', phone_number: '', email: '' }

export default function TravelerProfile() {
  const [saved, setSaved] = useState<Profile | null>(null)
  const [form, setForm] = useState<ProfileIn>(EMPTY)
  const [editing, setEditing] = useState(false)
  const [status, setStatus] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .profile()
      .then((p) => {
        setSaved(p)
        setEditing(!p.complete)
        if (p.complete) setForm({ ...EMPTY, title: p.title, given_name: p.given_name, family_name: p.family_name, gender: p.gender, email: p.email })
      })
      .catch(() => setError("Couldn't load your traveler details."))
  }, [])

  const set = (k: keyof ProfileIn) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const ready = form.given_name.trim() && form.family_name.trim() && form.born_on && form.phone_number.trim() && form.email.trim()

  async function save() {
    setStatus('saving')
    setError(null)
    try {
      const p = await api.saveProfile(form)
      setSaved(p)
      setEditing(false)
      setStatus('saved')
      setForm({ ...form, born_on: '', phone_number: '' })
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save.")
      setStatus('idle')
    }
  }

  return (
    <section className="card settings">
      <div className="settings-head">
        <span className="icon-chip">
          <UserRound size={16} />
        </span>
        <div>
          <h2>Traveler details</h2>
          <p className="muted small">Airlines need these to issue a ticket. Use your name exactly as it appears on your ID.</p>
        </div>
      </div>

      {saved?.complete && !editing ? (
        <div className="program-block">
          <div className="toggle-text">
            <span className="toggle-title">
              {saved.title[0].toUpperCase() + saved.title.slice(1)}. {saved.given_name} {saved.family_name}
            </span>
            <span className="muted small">
              {saved.email} · phone •••• {saved.phone_last4} · date of birth saved
            </span>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => setEditing(true)}>
            Edit
          </button>
        </div>
      ) : (
        <div className="profile-grid">
          <label>
            <span className="muted small">Title</span>
            <select className="text-input" value={form.title} onChange={set('title')}>
              {['mr', 'ms', 'mrs', 'miss', 'dr'].map((t) => (
                <option key={t} value={t}>
                  {t[0].toUpperCase() + t.slice(1)}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span className="muted small">First name</span>
            <input className="text-input" value={form.given_name} onChange={set('given_name')} autoComplete="given-name" />
          </label>
          <label>
            <span className="muted small">Last name</span>
            <input className="text-input" value={form.family_name} onChange={set('family_name')} autoComplete="family-name" />
          </label>
          <label>
            <span className="muted small">Gender (as on ID)</span>
            <select className="text-input" value={form.gender} onChange={set('gender')}>
              <option value="m">Male</option>
              <option value="f">Female</option>
            </select>
          </label>
          <label>
            <span className="muted small">Date of birth</span>
            <input className="text-input" type="date" value={form.born_on} onChange={set('born_on')} autoComplete="bday" />
          </label>
          <label>
            <span className="muted small">Mobile phone</span>
            <input className="text-input" value={form.phone_number} onChange={set('phone_number')} placeholder="+1 415 555 0123" autoComplete="tel" />
          </label>
          <label className="wide">
            <span className="muted small">Email for booking confirmations</span>
            <input className="text-input" value={form.email} onChange={set('email')} autoComplete="email" />
          </label>
          <div className="settings-actions wide">
            <button className="btn btn-primary" disabled={!ready || status === 'saving'} onClick={save}>
              {status === 'saving' ? 'Saving…' : 'Save details'}
            </button>
            {saved?.complete && (
              <button className="btn btn-secondary" onClick={() => setEditing(false)}>
                Cancel
              </button>
            )}
          </div>
        </div>
      )}
      {status === 'saved' && (
        <span className="saved" role="status">
          <Check size={16} /> Saved
        </span>
      )}
      {error && (
        <p className="save-error" role="alert">
          {error}
        </p>
      )}
      <p className="privacy-note muted small">
        <Lock size={13} /> Date of birth and phone are encrypted, and only sent to the airline when you book.
      </p>
    </section>
  )
}
