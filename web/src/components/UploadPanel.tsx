// Bulk upload: drop in receipt photos or a spreadsheet, then check each draft and confirm it.

import { useEffect, useRef, useState, type DragEvent } from 'react'
import { Check, CheckCheck, Download, FileSpreadsheet, Image as ImageIcon, Trash2, Upload, X, ZoomIn } from 'lucide-react'
import { api, CATEGORY_LABELS, type ConfirmDraft, type Draft } from '../api'

const FLAG_LABELS: Record<string, string> = {
  duplicate: 'Possible duplicate',
  blurry: 'Blurry photo',
  unreadable: "Couldn't read",
  unread: "Couldn't read",
  manual: 'Fill in details',
  incomplete: 'Missing details',
  multi_page: 'Several pages',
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

function DraftCard(props: {
  draft: Draft
  form: Form
  setForm: (f: Form) => void
  busyAll: boolean
  onDone: (id: number) => void
  onPreview: (d: Draft) => void
}) {
  const { draft, form, setForm, busyAll, onDone, onPreview } = props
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
      {draft.has_photo ? (
        <button className="draft-thumb" onClick={() => onPreview(draft)} aria-label={`Preview ${draft.original_name}`}>
          <img src={`/api/drafts/${draft.id}/photo`} alt="" loading="lazy" />
          <span className="thumb-zoom">
            <ZoomIn size={14} />
          </span>
          {draft.file_type === 'application/pdf' && <span className="thumb-badge">PDF</span>}
        </button>
      ) : (
        <div className="draft-thumb">
          <FileSpreadsheet size={22} />
        </div>
      )}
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
          <button className="btn btn-primary btn-sm" disabled={!ready || busy || busyAll} onClick={() => ready && act(() => api.confirmDraft(draft.id, ready))}>
            <Check size={15} /> Add expense
          </button>
          <button className="btn btn-secondary btn-sm" disabled={busy || busyAll} onClick={() => act(() => api.discardDraft(draft.id))}>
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
  const [forms, setForms] = useState<Record<number, Form>>({})
  const [addingAll, setAddingAll] = useState(false)
  const [allResult, setAllResult] = useState<string | null>(null)
  const [preview, setPreview] = useState<Draft | null>(null)
  const previewOpen = useRef(false)
  previewOpen.current = preview !== null
  const [skipped, setSkipped] = useState<string[]>([])
  const [aiOff, setAiOff] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.drafts().then(addDrafts).catch(() => setError("Couldn't load drafts."))
    // Escape closes the receipt preview first, then the panel.
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !previewOpen.current && onClose()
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
      addDrafts(result.drafts)
      setSkipped(result.skipped)
      if (tab === 'photos') setAiOff(!result.ai_reading)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Upload failed.')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  // Each draft's editable fields live here, so "Add all" can see every edit.
  function addDrafts(list: Draft[]) {
    setDrafts((d) => [...d, ...list])
    setForms((f) => ({ ...f, ...Object.fromEntries(list.map((d) => [d.id, toForm(d)])) }))
  }

  // Drafts that have every field filled in. Possible duplicates are left for a person to check.
  const readyIds = drafts
    .filter((d) => !d.flags.includes('duplicate') && forms[d.id] && toConfirm(forms[d.id]))
    .map((d) => d.id)
  const heldDuplicates = drafts.filter((d) => d.flags.includes('duplicate')).length
  const incomplete = drafts.length - readyIds.length - heldDuplicates

  async function addAll() {
    setAddingAll(true)
    setAllResult(null)
    let added = 0
    let failed = 0
    for (const id of readyIds) {
      const body = toConfirm(forms[id])
      if (!body) continue
      try {
        await api.confirmDraft(id, body)
        setDrafts((d) => d.filter((x) => x.id !== id))
        added++
      } catch {
        failed++
      }
    }
    setAddingAll(false)
    if (added) onAdded()
    const parts = [`Added ${added} expense${added === 1 ? '' : 's'}.`]
    if (failed) parts.push(`${failed} couldn't be added. Try them one at a time.`)
    if (heldDuplicates) parts.push(`${heldDuplicates} possible duplicate${heldDuplicates === 1 ? ' was' : 's were'} left for you to check.`)
    if (incomplete) parts.push(`${incomplete} still need${incomplete === 1 ? 's' : ''} details.`)
    setAllResult(parts.join(' '))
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
          <strong>{busy ? 'Uploading…' : tab === 'photos' ? 'Drop receipt photos or PDFs here' : 'Drop a spreadsheet here'}</strong>
          <span className="muted small">
            {tab === 'photos'
              ? 'or click to choose. JPEG, PNG, HEIC, WebP, or PDF, up to 25 at a time.'
              : 'or click to choose. CSV or Excel with Date, Merchant, and Amount columns.'}
          </span>
          <input
            ref={input}
            type="file"
            hidden
            multiple={tab === 'photos'}
            accept={tab === 'photos' ? 'image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif,application/pdf,.pdf' : '.csv,.xlsx'}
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

        <div className="drafts-bar">
          <h3 className="drafts-title">
            {drafts.length ? `${drafts.length} to review` : 'Nothing to review yet'}
          </h3>
          {drafts.length > 0 && (
            <button className="btn btn-primary btn-sm" disabled={!readyIds.length || addingAll || busy} onClick={addAll}>
              <CheckCheck size={15} />
              {addingAll ? 'Adding…' : `Add all ready (${readyIds.length})`}
            </button>
          )}
        </div>
        {allResult && (
          <p className="all-result small" role="status">
            {allResult}
          </p>
        )}
        <ul className="draft-list">
          {drafts.map((d) => (
            <DraftCard
              key={d.id}
              draft={d}
              form={forms[d.id] ?? toForm(d)}
              setForm={(f) => setForms((all) => ({ ...all, [d.id]: f }))}
              busyAll={addingAll}
              onDone={done}
              onPreview={setPreview}
            />
          ))}
        </ul>
      </div>
      {preview && <ReceiptPreview draft={preview} onClose={() => setPreview(null)} />}
    </div>
  )
}

// Full-size view of a receipt. Click the image to zoom in; Escape or the X closes it.
function ReceiptPreview({ draft, onClose }: { draft: Draft; onClose: () => void }) {
  const [zoomed, setZoomed] = useState(false)
  const closeBtn = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeBtn.current?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        onClose()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const isPdf = draft.file_type === 'application/pdf'
  return (
    <div
      className="lightbox"
      role="dialog"
      aria-modal="true"
      aria-label={`Receipt ${draft.original_name}`}
      onClick={(e) => {
        e.stopPropagation()
        onClose()
      }}
    >
      <div className="lightbox-bar" onClick={(e) => e.stopPropagation()}>
        <span className="lightbox-name">
          {draft.original_name}
          {isPdf && <span className="muted small"> · first page shown</span>}
        </span>
        <a className="btn btn-secondary btn-sm" href={`/api/drafts/${draft.id}/original`} download>
          <Download size={15} /> {isPdf ? 'Download PDF' : 'Download original'}
        </a>
        <button ref={closeBtn} className="icon-btn" onClick={onClose} aria-label="Close preview">
          <X size={16} />
        </button>
      </div>
      <div
        className={zoomed ? 'lightbox-stage zoomed' : 'lightbox-stage'}
        onClick={(e) => {
          e.stopPropagation()
          if (e.target === e.currentTarget) onClose()
        }}
      >
        <img
          src={`/api/drafts/${draft.id}/photo`}
          alt={`Receipt ${draft.original_name}`}
          onClick={() => setZoomed(!zoomed)}
          title={zoomed ? 'Click to fit' : 'Click to zoom'}
        />
      </div>
    </div>
  )
}
