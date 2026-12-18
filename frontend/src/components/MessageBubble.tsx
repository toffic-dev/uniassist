import { useState } from 'react'
import type { Referral, SourceRef } from '../api'
import RichText from './RichText'

export interface UIMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  status?: 'answered' | 'referred' | 'greeting' | 'error'
  sources: SourceRef[]
  referral?: Referral | null
  suggestions?: string[]
  rating?: number | null
}

interface Props {
  msg: UIMessage
  onRate: (msg: UIMessage, rating: 1 | -1, comment?: string) => void
  onEnquiry: () => void
  onSuggestion: (q: string) => void
}

export default function MessageBubble({ msg, onRate, onEnquiry, onSuggestion }: Props) {
  const [askComment, setAskComment] = useState(false)
  const [comment, setComment] = useState('')

  if (msg.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand-600 px-4 py-2.5 text-white whitespace-pre-wrap break-words">
          {msg.content}
        </div>
      </div>
    )
  }

  const canRate = msg.status === 'answered' || msg.status === 'referred'
  return (
    <div className="flex gap-3">
      <div className="mt-1 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-700" aria-hidden>U</div>
      <div className="min-w-0 max-w-[85%] space-y-2">
        <div className={`rounded-2xl rounded-tl-sm border px-4 py-3 ${msg.status === 'error' ? 'border-red-200 bg-red-50 text-red-800' : 'border-slate-200 bg-white'}`}>
          <RichText text={msg.content} />

          {msg.sources.length > 0 && (
            <div className="mt-3 border-t border-slate-100 pt-2">
              <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Sources</p>
              <ul className="space-y-1">
                {msg.sources.map(s => (
                  <li key={s.url}>
                    <a href={s.url} target="_blank" rel="noreferrer" className="group inline-flex items-start gap-1.5 text-sm text-brand-700 hover:underline">
                      <span aria-hidden className="mt-0.5">↗</span>
                      <span>{s.title}{s.section ? <span className="text-slate-500"> — {s.section}</span> : null}</span>
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {msg.referral && (
            <div className="mt-3 rounded-xl bg-amber-50 p-3 text-sm ring-1 ring-amber-200">
              <p className="font-semibold text-amber-900 first-letter:uppercase">{msg.referral.office}</p>
              <div className="mt-1 space-y-0.5 text-amber-900/90">
                {msg.referral.email && <p>Email: <a className="underline" href={`mailto:${msg.referral.email}`}>{msg.referral.email}</a></p>}
                {msg.referral.phone && <p>Phone: {msg.referral.phone}</p>}
                <p><a className="underline" href={msg.referral.url} target="_blank" rel="noreferrer">Official contact page</a></p>
              </div>
              <button onClick={onEnquiry} className="mt-3 rounded-lg bg-amber-500 px-3 py-1.5 font-medium text-white hover:bg-amber-600">
                Send my question to KNUST staff
              </button>
            </div>
          )}
        </div>

        {msg.suggestions && msg.suggestions.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {msg.suggestions.map(s => (
              <button key={s} onClick={() => onSuggestion(s)}
                      className="rounded-full border border-brand-200 bg-white px-3 py-1.5 text-left text-sm text-brand-700 hover:bg-brand-50">
                {s}
              </button>
            ))}
          </div>
        )}

        {canRate && (
          <div className="flex items-center gap-1 text-sm text-slate-500">
            {msg.rating ? (
              <span>{msg.rating === 1 ? 'Thanks for your feedback!' : 'Thanks — we will use this to improve.'}</span>
            ) : askComment ? (
              <form className="flex w-full gap-2" onSubmit={e => { e.preventDefault(); onRate(msg, -1, comment); setAskComment(false) }}>
                <input autoFocus value={comment} onChange={e => setComment(e.target.value)} maxLength={1000}
                       placeholder="What was wrong? (optional)"
                       className="min-w-0 flex-1 rounded-lg border border-slate-300 px-2 py-1 text-sm focus:border-brand-500 focus:outline-none" />
                <button className="rounded-lg bg-slate-700 px-3 py-1 text-white">Send</button>
              </form>
            ) : (
              <>
                <span className="mr-1">Was this helpful?</span>
                <button onClick={() => onRate(msg, 1)} aria-label="Helpful" className="rounded-md px-2 py-1 hover:bg-slate-200">👍</button>
                <button onClick={() => setAskComment(true)} aria-label="Not helpful" className="rounded-md px-2 py-1 hover:bg-slate-200">👎</button>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
