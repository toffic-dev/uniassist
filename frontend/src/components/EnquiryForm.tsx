// UC-05 Submit an enquiry: a modal form with a privacy notice.
import { useState, type FormEvent } from 'react'
import { api, ApiError } from '../api'
import { CrestTile } from './Brand'

interface Props {
  sessionId: string | null
  initialQuestion: string
  onClose: () => void
}

export default function EnquiryForm({ sessionId, initialQuestion, onClose }: Props) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [question, setQuestion] = useState(initialQuestion)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return setError('Please enter a valid email address.')
    if (question.trim().length < 5) return setError('Please describe your question.')
    setBusy(true)
    try {
      await api.enquiry({ session_id: sessionId, name: name.trim(), email: email.trim(), question: question.trim() })
      setDone(true)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not send your enquiry.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-900/50 backdrop-blur-sm p-0 sm:p-4"
         role="dialog" aria-modal="true" aria-labelledby="enquiry-title" onClick={onClose}>
      <div className="w-full sm:max-w-lg bg-white rounded-t-3xl sm:rounded-3xl shadow-2xl p-6 max-h-[92vh] overflow-y-auto"
           onClick={e => e.stopPropagation()}>
        {done ? (
          <div className="text-center py-6">
            <div className="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-full bg-brand-100 text-brand-700 text-2xl">✓</div>
            <h2 id="enquiry-title" className="text-lg font-semibold">Your question has been sent</h2>
            <p className="mt-2 text-sm text-slate-600">KNUST staff will reply to <b>{email}</b>. We've also sent you a confirmation email.</p>
            <button onClick={onClose} className="mt-6 rounded-full bg-brand-600 px-5 py-2 text-white hover:bg-brand-700">Close</button>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <CrestTile />
                <h2 id="enquiry-title" className="text-lg font-bold">Ask KNUST staff</h2>
              </div>
              <button type="button" onClick={onClose} aria-label="Close" className="text-slate-400 hover:text-slate-600 text-xl leading-none">×</button>
            </div>
            <p className="text-sm text-slate-600">Your question will be passed to KNUST staff, who will reply by email.</p>
            <label className="block">
              <span className="text-sm font-medium">Name</span>
              <input required maxLength={100} value={name} onChange={e => setName(e.target.value)}
                     className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
            </label>
            <label className="block">
              <span className="text-sm font-medium">Email address</span>
              <input required type="email" maxLength={120} value={email} onChange={e => setEmail(e.target.value)}
                     className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
            </label>
            <label className="block">
              <span className="text-sm font-medium">Your question</span>
              <textarea required rows={4} maxLength={2000} value={question} onChange={e => setQuestion(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
            </label>
            <p className="rounded-xl bg-stone-50 p-3 text-xs ring-1 ring-stone-200 text-slate-500">
              <b>Privacy:</b> your name and email are used only to reply to this question. Only authorised staff can see
              them, and enquiries are deleted after one academic year. Do not include passwords, application numbers,
              financial or health details.
            </p>
            {error && <p className="text-sm text-red-600" role="alert">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={onClose} className="rounded-full px-4 py-2 text-slate-600 hover:bg-slate-100">Cancel</button>
              <button disabled={busy} className="rounded-full bg-brand-600 px-5 py-2 text-white hover:bg-brand-700 disabled:opacity-60">
                {busy ? 'Sending…' : 'Send question'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
