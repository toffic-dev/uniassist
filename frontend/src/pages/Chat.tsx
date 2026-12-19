// Public chat application (UC-01 to UC-06).
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, type UserType } from '../api'
import { ArrowIcon, CrestTile, MailIcon, PlusIcon, SendIcon } from '../components/Brand'
import EnquiryForm from '../components/EnquiryForm'
import MessageBubble, { type UIMessage } from '../components/MessageBubble'

const SESSION_KEY = 'uniassist.session'
const USER_TYPE_KEY = 'uniassist.userType'
const MAX_LEN = 500

const STARTERS: Record<UserType, string[]> = {
  prospective: [
    'What are the entry requirements for Computer Science?',
    'How do I apply for undergraduate admission?',
    'How much is the application voucher?',
    'What scholarships are available for first-year students?',
  ],
  admitted: [
    'How do I check my admission status?',
    'How much are the fees for regular freshers?',
    'When should freshers report to campus?',
    'How do I get accommodation on campus?',
  ],
  current: [
    'How do I activate my student email?',
    'When does the semester start?',
    'Where can I get counselling on campus?',
    'Where is the University Hospital?',
  ],
}
const USER_TYPES: { value: UserType; label: string }[] = [
  { value: 'prospective', label: 'Applying to KNUST' },
  { value: 'admitted', label: 'Newly admitted' },
  { value: 'current', label: 'Current student' },
]

const RESTORED_REFERRAL = {
  office: 'KNUST offices', url: 'https://www.knust.edu.gh/about/contacts', enquiry_form: true,
}

function readStorage(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
function writeStorage(key: string, value: string | null) {
  try { if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value) } catch { /* private mode */ }
}

export default function Chat() {
  const [sessionId, setSessionId] = useState<string | null>(() => readStorage(SESSION_KEY))
  const [userType, setUserType] = useState<UserType>(() => (readStorage(USER_TYPE_KEY) as UserType) || 'prospective')
  const [messages, setMessages] = useState<UIMessage[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [enquiryFor, setEnquiryFor] = useState<string | null>(null)
  const endRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // Restore the current conversation (UC-02 relies on server-side history)
  useEffect(() => {
    if (!sessionId) return
    api.history(sessionId).then(list => {
      setMessages(list.map(m => ({
        id: m.message_id, role: m.role, content: m.content, sources: m.sources, rating: m.rating,
        status: m.role === 'assistant' ? (m.abstained ? 'referred' : 'answered') : undefined,
        referral: m.role === 'assistant' && m.abstained ? RESTORED_REFERRAL : null,
      })))
    }).catch(() => { /* start fresh if the session cannot be loaded */ })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (messages.length || busy) endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, busy])

  // Grow the input with its text, up to max-h-40
  useEffect(() => {
    const el = inputRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [input])

  function chooseUserType(t: UserType) {
    setUserType(t)
    writeStorage(USER_TYPE_KEY, t)
  }

  async function send(text: string) {
    const question = text.trim()
    if (!question || busy) return
    if (question.length > MAX_LEN) return
    setInput('')
    setMessages(m => [...m, { id: `local-${Date.now()}`, role: 'user', content: question, sources: [] }])
    setBusy(true)
    try {
      const r = await api.chat(question, sessionId, userType)
      if (r.session_id !== sessionId) { setSessionId(r.session_id); writeStorage(SESSION_KEY, r.session_id) }
      setMessages(m => [...m, {
        id: r.message_id, role: 'assistant', content: r.answer, status: r.status, sources: r.sources,
        referral: r.referral, suggestions: r.suggestions,
      }])
    } catch (err) {
      setMessages(m => [...m, {
        id: `err-${Date.now()}`, role: 'assistant', status: 'error', sources: [],
        content: err instanceof ApiError ? err.message : 'Something went wrong. Please try again.',
      }])
    } finally {
      setBusy(false)
      inputRef.current?.focus()
    }
  }

  async function rate(msg: UIMessage, rating: 1 | -1, comment?: string) {
    if (!sessionId) return
    setMessages(m => m.map(x => (x.id === msg.id ? { ...x, rating } : x)))
    try { await api.feedback(msg.id, sessionId, rating, comment) } catch {
      setMessages(m => m.map(x => (x.id === msg.id ? { ...x, rating: null } : x)))
    }
  }

  async function clearConversation() {
    if (!confirm('Delete this conversation and start again?')) return
    if (sessionId) await api.clear(sessionId).catch(() => undefined)
    setSessionId(null)
    writeStorage(SESSION_KEY, null)
    setMessages([])
  }

  function lastQuestionBefore(id: string): string {
    const idx = messages.findIndex(m => m.id === id)
    for (let i = idx - 1; i >= 0; i--) if (messages[i].role === 'user') return messages[i].content
    return ''
  }

  function onSubmit(e: FormEvent) { e.preventDefault(); send(input) }
  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(input) }
  }

  return (
    <div className="chat-backdrop flex h-full flex-col">
      {/* Header */}
      <header className="bg-gradient-to-r from-brand-800 via-brand-700 to-brand-600 text-white shadow-md">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex min-w-0 items-center gap-3">
            <CrestTile />
            <div className="min-w-0">
              <h1 className="text-lg font-bold leading-tight tracking-tight">UniAssist</h1>
              <p className="truncate text-xs text-white/75">KNUST admissions &amp; student support</p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button onClick={() => setEnquiryFor('')}
                    className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-medium text-white/90 hover:bg-white/10">
              <MailIcon /> <span className="hidden sm:inline">Ask staff</span>
            </button>
            {messages.length > 0 && (
              <button onClick={clearConversation} title="Clear conversation"
                      className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-2 text-sm font-medium ring-1 ring-white/20 hover:bg-white/20">
                <PlusIcon /> <span className="hidden sm:inline">New chat</span>
              </button>
            )}
          </div>
        </div>
        <div className="knust-band-dark" />
      </header>

      {/* Conversation */}
      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
          {messages.length === 0 && (
            <section className="animate-rise pt-4 text-center">
              <div className="mx-auto w-fit"><CrestTile size="lg" /></div>
              <p className="mt-5 text-sm font-semibold uppercase tracking-[0.2em] text-brand-600">Akwaaba!</p>
              <h2 className="mt-1 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">How can I help you today?</h2>
              <p className="mx-auto mt-3 max-w-lg text-slate-600">
                Ask about entry requirements, applications, fees, accommodation, ICT services, student support or
                where to find places on campus. Answers come from official KNUST sources.
              </p>

              <div className="mt-7 inline-flex max-w-full rounded-full bg-white p-1 shadow-sm ring-1 ring-slate-200" role="tablist" aria-label="I am">
                {USER_TYPES.map(t => (
                  <button key={t.value} role="tab" aria-selected={userType === t.value} onClick={() => chooseUserType(t.value)}
                          className={`whitespace-nowrap rounded-full px-2.5 py-2 text-xs font-medium transition sm:px-4 sm:text-sm ${userType === t.value
                            ? 'bg-brand-600 text-white shadow' : 'text-slate-600 hover:text-brand-700'}`}>
                    {t.label}
                  </button>
                ))}
              </div>

              <div className="mx-auto mt-6 grid max-w-2xl gap-3 sm:grid-cols-2">
                {STARTERS[userType].map(q => (
                  <button key={q} onClick={() => send(q)}
                          className="group flex items-start justify-between gap-3 rounded-2xl bg-white p-4 text-left text-sm font-medium text-slate-700 shadow-sm ring-1 ring-slate-200 transition hover:-translate-y-0.5 hover:shadow-md hover:ring-brand-300">
                    <span>{q}</span>
                    <ArrowIcon className="mt-0.5 shrink-0 text-slate-300 transition group-hover:text-brand-600" />
                  </button>
                ))}
              </div>
            </section>
          )}

          {messages.map(m => (
            <MessageBubble key={m.id} msg={m} onRate={rate} onSuggestion={send}
                           onEnquiry={() => setEnquiryFor(lastQuestionBefore(m.id))} />
          ))}

          {busy && (
            <div className="flex gap-3" aria-live="polite" aria-label="UniAssist is typing">
              <CrestTile size="sm" />
              <div className="flex items-center gap-1.5 rounded-2xl rounded-tl-md bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200">
                <span className="typing-dot h-2 w-2 rounded-full bg-brand-600" />
                <span className="typing-dot h-2 w-2 rounded-full bg-accent-500" />
                <span className="typing-dot h-2 w-2 rounded-full bg-green-knust" />
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </main>

      {/* Composer */}
      <footer className="px-4 pb-3">
        <form onSubmit={onSubmit}
              className="mx-auto flex max-w-3xl items-end gap-2 rounded-3xl bg-white p-2 pl-5 shadow-lg ring-1 ring-slate-200 focus-within:ring-2 focus-within:ring-brand-300">
          <label htmlFor="question" className="sr-only">Your question</label>
          <textarea id="question" ref={inputRef} rows={1} value={input} maxLength={MAX_LEN} disabled={busy}
                    onChange={e => setInput(e.target.value)} onKeyDown={onKeyDown}
                    placeholder="Ask UniAssist anything about KNUST…"
                    className="max-h-40 min-h-[40px] flex-1 resize-none bg-transparent py-2.5 text-[15px] placeholder:text-slate-400 focus:outline-none disabled:opacity-60" />
          {input.length > MAX_LEN - 50 && <span className="self-center text-xs tabular-nums text-slate-400">{input.length}/{MAX_LEN}</span>}
          <button disabled={busy || !input.trim()} aria-label="Send"
                  className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-600 text-white shadow transition hover:bg-brand-700 disabled:bg-slate-200 disabled:text-slate-400 disabled:shadow-none">
            <SendIcon />
          </button>
        </form>
        <p className="mx-auto mt-2 flex max-w-3xl items-start justify-between gap-4 px-2 text-[11px] leading-snug text-slate-500">
          <span>
            UniAssist is a student project, not an official KNUST office. Confirm dates, fees and deadlines on the linked
            official page, and don't share passwords, application numbers, financial or health details.
          </span>
          <Link to="/admin" className="shrink-0 text-slate-400 hover:text-brand-700">Staff</Link>
        </p>
      </footer>

      {enquiryFor !== null && (
        <EnquiryForm sessionId={sessionId} initialQuestion={enquiryFor} onClose={() => setEnquiryFor(null)} />
      )}
    </div>
  )
}
