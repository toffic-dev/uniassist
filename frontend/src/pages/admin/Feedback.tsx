// UC-11 Review feedback
import { useCallback, useEffect, useState } from 'react'
import type { FeedbackItem } from '../../api'
import RichText from '../../components/RichText'
import { ErrorNote, fmtDate } from './AdminLayout'
import { useAdminApi } from './auth'

export default function Feedback() {
  const api = useAdminApi()
  const [rating, setRating] = useState<number | undefined>(-1)
  const [reviewed, setReviewed] = useState<boolean | undefined>(false)
  const [items, setItems] = useState<FeedbackItem[] | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => api.feedback({ rating, reviewed }).then(setItems).catch(e => setError(e.message)),
    [api, rating, reviewed])
  useEffect(() => { setItems(null); load() }, [load])

  async function mark(id: string, value: boolean) {
    try { await api.reviewFeedback(id, value); await load() } catch (e) { setError((e as Error).message) }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Feedback</h1>
      <div className="flex flex-wrap gap-2 text-sm">
        <select value={rating ?? ''} onChange={e => setRating(e.target.value ? Number(e.target.value) : undefined)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5">
          <option value="-1">Not helpful</option>
          <option value="1">Helpful</option>
          <option value="">All ratings</option>
        </select>
        <select value={reviewed === undefined ? '' : String(reviewed)}
                onChange={e => setReviewed(e.target.value === '' ? undefined : e.target.value === 'true')}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5">
          <option value="false">To review</option>
          <option value="true">Reviewed</option>
          <option value="">All</option>
        </select>
      </div>
      <ErrorNote error={error} />
      {items === null ? <p className="text-slate-500">Loading…</p> : items.length === 0 ? (
        <p className="rounded-2xl bg-white p-8 text-center text-slate-500 ring-1 ring-slate-200">Nothing to review.</p>
      ) : (
        <ul className="space-y-3">
          {items.map(f => (
            <li key={f.feedback_id} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <span className={`rounded-full px-2 py-0.5 font-medium ${f.rating === 1 ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>
                  {f.rating === 1 ? '👍 Helpful' : '👎 Not helpful'}
                </span>
                <span>{f.abstained && 'Referred · '}{fmtDate(f.created_at)}</span>
              </div>
              <p className="mt-3 text-sm font-medium text-slate-900">Q: {f.question ?? '—'}</p>
              <div className="mt-2 rounded-xl bg-slate-50 p-3 text-sm text-slate-700"><RichText text={f.answer} /></div>
              {f.comment && <p className="mt-2 text-sm italic text-slate-600">“{f.comment}”</p>}
              <button onClick={() => mark(f.feedback_id, !f.reviewed)}
                      className="mt-3 rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50">
                {f.reviewed ? 'Mark as not reviewed' : 'Mark as reviewed'}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
