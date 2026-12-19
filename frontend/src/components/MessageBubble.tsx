import { useState } from 'react'
import type { Referral, SourceRef } from '../api'
import { CrestTile, LinkIcon, MailIcon, PhoneIcon, PinIcon, ThumbDownIcon, ThumbUpIcon } from './Brand'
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
      <div className="animate-rise flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-3xl rounded-br-md bg-gradient-to-br from-brand-600 to-brand-700 px-4 py-2.5 text-white shadow-sm">
          {msg.content}
        </div>
      </div>
    )
  }

  const canRate = msg.status === 'answered' || msg.status === 'referred'
  return (
    <div className="animate-rise flex gap-3">
      <div className="mt-0.5"><CrestTile size="sm" /></div>
      <div className="min-w-0 max-w-[88%] space-y-2">
        <div className={`rounded-3xl rounded-tl-md px-4 py-3 shadow-sm ring-1 ${msg.status === 'error'
          ? 'bg-red-50 text-red-800 ring-red-200' : 'bg-white ring-slate-200'}`}>
          <RichText text={msg.content} />

          {msg.sources.length > 0 && (
            <div className="mt-3 border-t border-slate-100 pt-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Sources</p>
              <ul className="flex flex-wrap gap-2">
                {msg.sources.map(s => {
                  const isMap = s.url.includes('google.com/maps')
                  return (
                    <li key={s.url} className="min-w-0">
                      <a href={s.url} target="_blank" rel="noreferrer" title={s.section ? `${s.title} — ${s.section}` : s.title}
                         className={`inline-flex max-w-full items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition ${isMap
                           ? 'bg-green-knust text-white hover:brightness-110'
                           : 'bg-brand-50 text-brand-700 ring-1 ring-brand-100 hover:bg-brand-100'}`}>
                        {isMap ? <PinIcon width={14} height={14} /> : <LinkIcon width={14} height={14} />}
                        <span className="truncate">{s.title}</span>
                      </a>
                    </li>
                  )
                })}
              </ul>
            </div>
          )}

          {msg.referral && (
            <div className="mt-3 rounded-2xl bg-accent-100/70 p-4 text-sm ring-1 ring-accent-300">
              <p className="font-semibold text-slate-900 first-letter:uppercase">{msg.referral.office}</p>
              <div className="mt-2 space-y-1 text-slate-700">
                {msg.referral.email && (
                  <p className="flex items-center gap-2"><MailIcon width={15} height={15} className="text-accent-600" />
                    <a className="underline decoration-accent-500 underline-offset-2" href={`mailto:${msg.referral.email}`}>{msg.referral.email}</a></p>
                )}
                {msg.referral.phone && (
                  <p className="flex items-center gap-2"><PhoneIcon width={15} height={15} className="text-accent-600" />{msg.referral.phone}</p>
                )}
                <p className="flex items-center gap-2"><LinkIcon width={15} height={15} className="text-accent-600" />
                  <a className="underline decoration-accent-500 underline-offset-2" href={msg.referral.url} target="_blank" rel="noreferrer">Official contact page</a></p>
              </div>
              <button onClick={onEnquiry}
                      className="mt-3 inline-flex items-center gap-2 rounded-full bg-brand-600 px-4 py-2 font-medium text-white shadow-sm hover:bg-brand-700">
                <MailIcon width={16} height={16} /> Send my question to KNUST staff
              </button>
            </div>
          )}
        </div>

        {msg.suggestions && msg.suggestions.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {msg.suggestions.map(s => (
              <button key={s} onClick={() => onSuggestion(s)}
                      className="rounded-full bg-white px-3.5 py-1.5 text-left text-sm text-brand-700 shadow-sm ring-1 ring-brand-200 transition hover:bg-brand-50">
                {s}
              </button>
            ))}
          </div>
        )}

        {canRate && (
          <div className="flex items-center gap-1 pl-1 text-xs text-slate-500">
            {msg.rating ? (
              <span>{msg.rating === 1 ? 'Thanks for your feedback!' : 'Thanks — we will use this to improve.'}</span>
            ) : askComment ? (
              <form className="flex w-full gap-2" onSubmit={e => { e.preventDefault(); onRate(msg, -1, comment); setAskComment(false) }}>
                <input autoFocus value={comment} onChange={e => setComment(e.target.value)} maxLength={1000}
                       placeholder="What was wrong? (optional)"
                       className="min-w-0 flex-1 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-brand-400 focus:outline-none" />
                <button className="rounded-full bg-slate-800 px-4 py-1.5 text-sm text-white hover:bg-slate-900">Send</button>
              </form>
            ) : (
              <>
                <span className="mr-1">Was this helpful?</span>
                <button onClick={() => onRate(msg, 1)} aria-label="Helpful" className="rounded-full p-1.5 hover:bg-green-knust/10 hover:text-green-knust"><ThumbUpIcon width={15} height={15} /></button>
                <button onClick={() => setAskComment(true)} aria-label="Not helpful" className="rounded-full p-1.5 hover:bg-brand-50 hover:text-brand-600"><ThumbDownIcon width={15} height={15} /></button>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
