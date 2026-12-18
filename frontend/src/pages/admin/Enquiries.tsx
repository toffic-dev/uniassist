// UC-10 Respond to enquiries
import { useCallback, useEffect, useState } from 'react'
import type { Enquiry } from '../../api'
import { ErrorNote, fmtDate } from './AdminLayout'
import { useAdminApi } from './auth'

const TABS = [
  { value: 'open', label: 'Open' },
  { value: 'answered', label: 'Answered' },
  { value: 'closed', label: 'Closed' },
  { value: '', label: 'All' },
]

function EnquiryCard({ e, onReply, onStatus }: {
  e: Enquiry
  onReply: (id: string, reply: string) => Promise<void>
  onStatus: (id: string, status: string) => Promise<void>
}) {
  const [reply, setReply] = useState('')
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)

  return (
    <li className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-medium">{e.name} <span className="font-normal text-slate-500">· {e.email}</span></p>
        <span className="text-xs text-slate-400">{fmtDate(e.created_at)}</span>
      </div>
      <p className="mt-2 whitespace-pre-wrap text-slate-800">{e.question}</p>

      {e.reply && (
        <div className="mt-3 rounded-xl bg-brand-50 p-3 text-sm">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-brand-700">Reply · {fmtDate(e.replied_at)}</p>
          <p className="whitespace-pre-wrap">{e.reply}</p>
        </div>
      )}

      {open ? (
        <form className="mt-3 space-y-2" onSubmit={async ev => {
          ev.preventDefault(); setBusy(true)
          try { await onReply(e.enquiry_id, reply); setOpen(false); setReply('') } finally { setBusy(false) }
        }}>
          <textarea required autoFocus rows={4} maxLength={5000} value={reply} onChange={ev => setReply(ev.target.value)}
                    placeholder="Your reply will be emailed to the student…"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none" />
          <div className="flex gap-2">
            <button disabled={busy} className="rounded-lg bg-brand-600 px-4 py-1.5 text-sm text-white hover:bg-brand-700 disabled:opacity-60">
              {busy ? 'Sending…' : 'Send reply'}
            </button>
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-100">Cancel</button>
          </div>
        </form>
      ) : (
        <div className="mt-3 flex gap-2 text-sm">
          {e.status !== 'closed' && (
            <button onClick={() => setOpen(true)} className="rounded-lg bg-brand-600 px-3 py-1.5 text-white hover:bg-brand-700">
              {e.reply ? 'Reply again' : 'Reply'}
            </button>
          )}
          {e.status !== 'closed'
            ? <button onClick={() => onStatus(e.enquiry_id, 'closed')} className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-slate-100">Close</button>
            : <button onClick={() => onStatus(e.enquiry_id, 'open')} className="rounded-lg px-3 py-1.5 text-slate-600 hover:bg-slate-100">Reopen</button>}
        </div>
      )}
    </li>
  )
}

export default function Enquiries() {
  const api = useAdminApi()
  const [tab, setTab] = useState('open')
  const [items, setItems] = useState<Enquiry[] | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => api.enquiries(tab || undefined).then(setItems).catch(e => setError(e.message)), [api, tab])
  useEffect(() => { setItems(null); load() }, [load])

  async function run(p: Promise<unknown>) {
    setError('')
    try { await p; await load() } catch (e) { setError((e as Error).message); throw e }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Enquiries</h1>
      <div className="inline-flex rounded-xl bg-slate-200/60 p-1">
        {TABS.map(t => (
          <button key={t.value} onClick={() => setTab(t.value)}
                  className={`rounded-lg px-3 py-1.5 text-sm ${tab === t.value ? 'bg-white font-medium shadow-sm' : 'text-slate-600'}`}>
            {t.label}
          </button>
        ))}
      </div>
      <ErrorNote error={error} />
      {items === null ? <p className="text-slate-500">Loading…</p> : items.length === 0 ? (
        <p className="rounded-2xl bg-white p-8 text-center text-slate-500 ring-1 ring-slate-200">No enquiries here.</p>
      ) : (
        <ul className="space-y-3">
          {items.map(e => (
            <EnquiryCard key={e.enquiry_id} e={e}
                         onReply={(id, reply) => run(api.updateEnquiry(id, { reply }))}
                         onStatus={(id, status) => run(api.updateEnquiry(id, { status }))} />
          ))}
        </ul>
      )}
    </div>
  )
}
