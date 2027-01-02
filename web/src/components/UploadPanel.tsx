// Bulk upload: drop in receipt photos or a spreadsheet, then check each draft and confirm it.

import { useEffect, useRef, useState, type DragEvent } from 'react'
import { Check, FileSpreadsheet, Image as ImageIcon, Trash2, Upload, X } from 'lucide-react'
import { api, CATEGORY_LABELS, type ConfirmDraft, type Draft } from '../api'

const FLAG_LABELS: Record<string, string> = {
  duplicate: 'Possible duplicate',
  blurry: 'Blurry photo',
  unreadable: "Couldn't read",
  unread: "Couldn't read",
  manual: 'Fill in details',
  incomplete: 'Missing details',
}

const TEMPLATE = 'Date,Merchant,Amount,Category,City,Memo\n2026-03-02,Hertz,204.50,car rental,Denver,Rental for client visits\n'

type Form = { merchant: string; date: string; amount: string; category: string; city: string; memo: string }

function toForm(d: Draft): Form {
  return {
    merchant: d.merchant,
    date: d.date ?? '',
    amount: d.amount_cents != null ? (d.amount_cents / 100).toFixed(2) : '',
    category: d.category,
    city: d.city,
    memo: d.memo,
  }
}

function toConfirm(f: Form): ConfirmDraft | null {
  const cents = Math.round(parseFloat(f.amount.replace(/[$,]/g, '')) * 100)
  if (!f.merchant.trim() || !f.date || !f.category || !Number.isFinite(cents) || cents <= 0) return null
  return { merchant: f.merchant.trim(), date: f.date, amount_cents: cents, category: f.category, city: f.city, memo: f.memo }
}

function DraftCard({ draft, onDone }: { draft: Draft; onDone: (id: number) => void }) {
  const [form, setForm] = useState<Form>(() => toForm(draft))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const ready = toConfirm(form)
  const set = (k: keyof Form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })

  async function act(action: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      onDone(draft.id)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
      setBusy(false)
    }
  }

  return (
    <li className="draft" data-draft-id={draft.id}>
      <div className="draft-thumb">
        {draft.has_photo ? (
          <img src={`/api/drafts/${draft.id}/photo`} alt={`Receipt ${draft.original_name}`} loading="lazy" />
        ) : (
          <FileSpreadsheet size={22} />
        )}
      </div>
      <div className="draft-body">
        <div className="draft-head">
          <span className="draft-name">{draft.original_name}</span>
          {draft.flags.map((f) => (
            <span key={f} className={f === 'duplicate' || f === 'blurry' ? 'tag tag-warn' : 'tag'}>
              {FLAG_LABELS[f] ?? f}
            </span>
          ))}
        </div>
        {draft.flag_note && <p className="draft-note">{draft.flag_note}</p>}
        <div className="draft-fields">
          <input className="text-input" placeholder="Merchant" value={form.merchant} onChange={set('merchant')} aria-label="Merchant" />
          <input className="text-input" type="date" value={form.date} onChange={set('date')} aria-label="Date" />
          <input className="text-input" inputMode="decimal" placeholder="$0.00" value={form.amount} onChange={set('amount')} aria-label="Amount" />
          <select className="text-input" value={form.category} onChange={set('category')} aria-label="Category">
            <option value="">Category…</option>
            {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <input className="text-input" placeholder="City" value={form.city} onChange={set('city')} aria-label="City" />
          <input className="text-input" placeholder="Memo (what it was for)" value={form.memo} onChange={set('memo')} aria-label="Memo" />
        </div>
        <div className="draft-actions">
          <button className="btn btn-primary btn-sm" disabled={!ready || busy} onClick={() => ready && act(() => api.confirmDraft(draft.id, ready))}>
            <Check size={15} /> Add expense
          </button>
          <button className="btn btn-secondary btn-sm" disabled={busy} onClick={() => act(() => api.discardDraft(draft.id))}>
            <Trash2 size={15} /> Discard
          </button>
          {error && (
            <span className="save-error" role="alert">
              {error}
            </span>
          )}
        </div>
      </div>
    </li>
  )
}

export default function UploadPanel({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const [tab, setTab] = useState<'photos' | 'sheet'>('photos')
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [skipped, setSkipped] = useState<string[]>([])
  const [aiOff, setAiOff] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.drafts().then(setDrafts).catch(() => setError("Couldn't load drafts."))
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  async function handle(files: File[]) {
    if (!files.length) return
    setBusy(true)
    setError(null)
    setSkipped([])
    try {
      const result = tab === 'photos' ? await api.uploadPhotos(files) : await api.uploadSpreadsheet(files[0])
      setDrafts((d) => [...d, ...result.drafts])
      setSkipped(result.skipped)
      if (tab === 'photos') setAiOff(!result.ai_reading)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Upload failed.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    handle(Array.from(e.dataTransfer.files))
  }

  function done(id: number) {
    setDrafts((d) => d.filter((x) => x.id !== id))
    onAdded()
  }

  const templateUrl = 'data:text/csv;charset=utf-8,' + encodeURIComponent(TEMPLATE)

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-label="Upload receipts" onClick={onClose}>
      <div className="panel" onClick={(e) => e.stopPropagation()}>
        <header className="panel-head">
          <h2>Upload receipts</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </header>

        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === 'photos'} className={tab === 'photos' ? 'tab active' : 'tab'} onClick={() => setTab('photos')}>
            <ImageIcon size={15} /> Photos
          </button>
          <button role="tab" aria-selected={tab === 'sheet'} className={tab === 'sheet' ? 'tab active' : 'tab'} onClick={() => setTab('sheet')}>
            <FileSpreadsheet size={15} /> Spreadsheet
          </button>
        </div>

        <div
          className={dragging ? 'dropzone dragging' : 'dropzone'}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => input.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
        >
          <Upload size={22} />
          <strong>{busy ? 'Uploading…' : tab === 'photos' ? 'Drop receipt photos here' : 'Drop a spreadsheet here'}</strong>
          <span className="muted small">
            {tab === 'photos'
              ? 'or click to choose. JPEG, PNG, or WebP, up to 25 at a time.'
              : 'or click to choose. CSV or Excel with Date, Merchant, and Amount columns.'}
          </span>
          <input
            ref={input}
            type="file"
            hidden
            multiple={tab === 'photos'}
            accept={tab === 'photos' ? 'image/jpeg,image/png,image/webp' : '.csv,.xlsx'}
            onChange={(e) => handle(Array.from(e.target.files ?? []))}
          />
        </div>
        {tab === 'sheet' && (
          <a className="template-link small" href={templateUrl} download="fareway-expenses-template.csv">
            Download a template
          </a>
        )}

        {error && (
          <p className="save-error" role="alert">
            {error}
          </p>
        )}
        {aiOff && tab === 'photos' && (
          <p className="muted small">Automatic receipt reading is off (no Anthropic API key), so fill in each draft by hand.</p>
        )}
        {skipped.length > 0 && (
          <ul className="skipped small">
            {skipped.map((s) => (
              <li key={s}>Skipped {s}</li>
            ))}
          </ul>
        )}

        <h3 className="drafts-title">
          {drafts.length ? `${drafts.length} to review` : 'Nothing to review yet'}
        </h3>
        <ul className="draft-list">
          {drafts.map((d) => (
            <DraftCard key={d.id} draft={d} onDone={done} />
          ))}
        </ul>
      </div>
    </div>
  )
}
