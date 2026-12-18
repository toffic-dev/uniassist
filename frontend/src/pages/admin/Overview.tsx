// UC-11 Review analytics
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Summary } from '../../api'
import { Card, ErrorNote, fmtDate } from './AdminLayout'
import { useAdminApi } from './auth'

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
    </div>
  )
}

export default function Overview() {
  const api = useAdminApi()
  const [days, setDays] = useState(30)
  const [data, setData] = useState<Summary | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.summary(days).then(setData).catch(e => setError(e.message))
  }, [api, days])

  if (!data) return <><ErrorNote error={error} /><p className="text-slate-500">Loading…</p></>

  const maxDay = Math.max(1, ...data.questions_by_day.map(d => d.count))
  const maxIntent = Math.max(1, ...data.top_intents.map(i => i.count))
  const rated = data.ratings.helpful + data.ratings.not_helpful

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">Overview</h1>
        <select value={days} onChange={e => setDays(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm">
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>
      <ErrorNote error={error} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Questions" value={data.questions} />
        <Stat label="Abstention rate" value={`${Math.round(data.abstention_rate * 100)}%`} hint="referred to staff" />
        <Stat label="Helpful ratings" value={rated ? `${Math.round((data.ratings.helpful / rated) * 100)}%` : '—'}
              hint={`${rated} ratings`} />
        <Stat label="Avg. response" value={data.avg_latency_ms == null ? '—' : data.avg_latency_ms < 1000 ? `${data.avg_latency_ms} ms` : `${(data.avg_latency_ms / 1000).toFixed(1)} s`} />
        <Link to="/admin/enquiries" className="contents">
          <Stat label="Open enquiries" value={data.open_enquiries} hint="click to answer" />
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Questions per day">
          {data.questions_by_day.length === 0 ? <p className="text-sm text-slate-500">No questions yet.</p> : (
            <div className="flex h-44 items-end justify-center gap-1" role="img" aria-label="Bar chart of questions per day">
              {data.questions_by_day.map(d => (
                <div key={d.date} className="group relative max-w-10 flex-1">
                  <div className="rounded-t bg-brand-500 transition group-hover:bg-brand-700"
                       style={{ height: `${(d.count / maxDay) * 160}px`, minHeight: 2 }} />
                  <span className="pointer-events-none absolute -top-7 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded bg-slate-800 px-1.5 py-0.5 text-xs text-white group-hover:block">
                    {d.date}: {d.count}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Top intents">
          {data.top_intents.length === 0 ? <p className="text-sm text-slate-500">No questions yet.</p> : (
            <ul className="space-y-2">
              {data.top_intents.map(i => (
                <li key={i.intent ?? 'none'} className="text-sm">
                  <div className="mb-0.5 flex justify-between"><span>{i.label}</span><span className="tabular-nums text-slate-500">{i.count}</span></div>
                  <div className="h-2 rounded-full bg-slate-100">
                    <div className="h-2 rounded-full bg-accent-500" style={{ width: `${(i.count / maxIntent) * 100}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Recent unanswered questions" action={<span className="text-xs text-slate-400">Use these to find gaps in the knowledge base</span>}>
        {data.unanswered.length === 0 ? <p className="text-sm text-slate-500">None — every question was answered.</p> : (
          <ul className="divide-y divide-slate-100">
            {data.unanswered.map((u, i) => (
              <li key={i} className="flex flex-wrap items-baseline justify-between gap-2 py-2 text-sm">
                <span className="text-slate-800">{u.question}</span>
                <span className="text-xs text-slate-400">{u.intent ?? 'unknown'} · {fmtDate(u.at)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <p className="text-xs text-slate-400">
        Knowledge base: {data.passages_indexed} passages from {data.sources.active ?? 0} active sources
        {data.sources.failed ? `, ${data.sources.failed} failed` : ''}.
      </p>
    </div>
  )
}
