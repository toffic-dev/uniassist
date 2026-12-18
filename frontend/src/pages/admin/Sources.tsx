// UC-08 Manage sources and UC-09 Re-index knowledge base
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { CATEGORIES, type Source } from '../../api'
import { Card, ErrorNote, fmtDate } from './AdminLayout'
import { useAdminApi } from './auth'

const STATUS_STYLE: Record<Source['status'], string> = {
  active: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  disabled: 'bg-slate-100 text-slate-600 ring-slate-200',
  failed: 'bg-red-50 text-red-700 ring-red-200',
  indexing: 'bg-amber-50 text-amber-700 ring-amber-200',
}

export default function Sources() {
  const api = useAdminApi()
  const [sources, setSources] = useState<Source[]>([])
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [showAdd, setShowAdd] = useState(false)
  const [form, setForm] = useState({ title: '', url: '', doc_type: 'html', category: 'admission_requirements' })

  const load = useCallback(() => api.sources().then(setSources).catch(e => setError(e.message)), [api])
  useEffect(() => { load() }, [load])

  // Poll while any source is being indexed
  const indexing = sources.some(s => s.status === 'indexing')
  useEffect(() => {
    if (!indexing) return
    const t = setInterval(load, 3000)
    return () => clearInterval(t)
  }, [indexing, load])

  async function act(p: Promise<unknown>) {
    setError('')
    try { await p; await load() } catch (e) { setError((e as Error).message) }
  }

  async function add(e: FormEvent) {
    e.preventDefault()
    await act(api.addSource(form))
    setForm(f => ({ ...f, title: '', url: '' }))
    setShowAdd(false)
  }

  const shown = sources.filter(s => !filter || s.title.toLowerCase().includes(filter.toLowerCase()) ||
    s.category === filter || s.status === filter)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">Sources <span className="text-base font-normal text-slate-400">({sources.length})</span></h1>
        <div className="flex gap-2">
          <button onClick={() => confirm('Re-download and re-index every source? This can take several minutes.') && act(api.reindexAll())}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-50">Re-index all</button>
          <button onClick={() => setShowAdd(s => !s)} className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm text-white hover:bg-brand-700">
            {showAdd ? 'Cancel' : 'Add source'}
          </button>
        </div>
      </div>
      <ErrorNote error={error} />

      {showAdd && (
        <Card title="Add an official KNUST source">
          <form onSubmit={add} className="grid gap-3 sm:grid-cols-2">
            <label className="block sm:col-span-2">
              <span className="text-sm font-medium">URL</span>
              <input required type="url" value={form.url} onChange={e => setForm({ ...form, url: e.target.value })}
                     placeholder="https://www.knust.edu.gh/…" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <label className="block sm:col-span-2">
              <span className="text-sm font-medium">Title</span>
              <input required maxLength={255} value={form.title} onChange={e => setForm({ ...form, title: e.target.value })}
                     className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <label className="block">
              <span className="text-sm font-medium">Category</span>
              <select value={form.category} onChange={e => setForm({ ...form, category: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2">
                {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="text-sm font-medium">Type</span>
              <select value={form.doc_type} onChange={e => setForm({ ...form, doc_type: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2">
                <option value="html">Web page</option>
                <option value="pdf">PDF document</option>
              </select>
            </label>
            <div className="sm:col-span-2">
              <button className="rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700">Add and index</button>
            </div>
          </form>
        </Card>
      )}

      <div className="flex flex-wrap gap-2">
        <input value={filter} onChange={e => setFilter(e.target.value)} placeholder="Search titles…"
               className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm" />
        <select value={filter} onChange={e => setFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm">
          <option value="">All</option>
          <optgroup label="Status">
            {['active', 'failed', 'disabled', 'indexing'].map(s => <option key={s} value={s}>{s}</option>)}
          </optgroup>
          <optgroup label="Category">
            {Object.entries(CATEGORIES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </optgroup>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2.5">Source</th>
              <th className="px-4 py-2.5">Category</th>
              <th className="px-4 py-2.5">Status</th>
              <th className="px-4 py-2.5 text-right">Passages</th>
              <th className="px-4 py-2.5">Retrieved</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {shown.map(s => (
              <tr key={s.source_id} className="align-top">
                <td className="max-w-xs px-4 py-2.5">
                  <a href={s.url} target="_blank" rel="noreferrer" className="font-medium text-slate-800 hover:text-brand-700 hover:underline">{s.title}</a>
                  <span className="ml-1.5 rounded bg-slate-100 px-1 text-[10px] uppercase text-slate-500">{s.doc_type}</span>
                </td>
                <td className="px-4 py-2.5 text-slate-600">{CATEGORIES[s.category] ?? s.category}</td>
                <td className="px-4 py-2.5">
                  <span className={`rounded-full px-2 py-0.5 text-xs ring-1 ${STATUS_STYLE[s.status]}`}>{s.status}</span>
                </td>
                <td className="px-4 py-2.5 text-right tabular-nums">{s.passage_count}</td>
                <td className="whitespace-nowrap px-4 py-2.5 text-slate-500">{fmtDate(s.retrieved_at)}</td>
                <td className="whitespace-nowrap px-4 py-2.5 text-right">
                  <button disabled={s.status === 'indexing'} onClick={() => act(api.reindex(s.source_id))}
                          className="rounded px-2 py-1 text-brand-700 hover:bg-brand-50 disabled:opacity-40">Re-index</button>
                  {s.status === 'disabled' ? (
                    <button disabled={!s.passage_count} onClick={() => act(api.updateSource(s.source_id, { status: 'active' }))}
                            className="rounded px-2 py-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40">Enable</button>
                  ) : (
                    <button disabled={s.status === 'indexing'} onClick={() => act(api.updateSource(s.source_id, { status: 'disabled' }))}
                            className="rounded px-2 py-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40">Disable</button>
                  )}
                </td>
              </tr>
            ))}
            {shown.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No sources.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  )
}
