// Public chat application (UC-01 to UC-06).
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, type UserType } from '../api'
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

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, busy])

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
    <div className="flex h-full flex-col">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-brand-600 text-lg font-bold text-white" aria-hidden>U</div>
            <div>
              <h1 className="text-lg font-semibold leading-tight">UniAssist</h1>
              <p className="text-xs text-slate-500">KNUST admissions &amp; student support assistant</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button onClick={() => setEnquiryFor('')} className="rounded-lg px-3 py-2 text-sm text-slate-600 hover:bg-slate-100">
              Ask staff
            </button>
            {messages.length > 0 && (
              <button onClick={clearConversation} className="rounded-lg px-3 py-2 text-sm text-slate-600 hover:bg-slate-100" title="Clear conversation">
                New chat
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Conversation */}
      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-5 px-4 py-6">
          {messages.length === 0 && (
            <section className="py-6 text-center">
              <h2 className="text-2xl font-semibold text-slate-900">How can I help you today?</h2>
              <p className="mx-auto mt-2 max-w-md text-slate-600">
                Ask about entry requirements, applications, fees, registration, accommodation, ICT services or student support.
                Answers come from official KNUST sources.
              </p>
              <div className="mt-6 inline-flex rounded-xl bg-slate-100 p-1" role="tablist" aria-label="I am">
                {USER_TYPES.map(t => (
                  <button key={t.value} role="tab" aria-selected={userType === t.value} onClick={() => chooseUserType(t.value)}
                          className={`rounded-lg px-3 py-1.5 text-sm transition ${userType === t.value ? 'bg-white font-medium text-brand-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
                    {t.label}
                  </button>
                ))}
              </div>
              <div className="mx-auto mt-5 grid max-w-xl gap-2 sm:grid-cols-2">
                {STARTERS[userType].map(q => (
                  <button key={q} onClick={() => send(q)}
                          className="rounded-xl border border-slate-200 bg-white p-3 text-left text-sm text-slate-700 shadow-sm hover:border-brand-500 hover:text-brand-700">
                    {q}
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
              <div className="grid h-8 w-8 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-700" aria-hidden>U</div>
              <div className="flex items-center gap-1 rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3">
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-400" />
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-400" />
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-400" />
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>
      </main>

      {/* Input */}
      <footer className="border-t border-slate-200 bg-white">
        <form onSubmit={onSubmit} className="mx-auto flex max-w-3xl items-end gap-2 px-4 pt-3">
          <label htmlFor="question" className="sr-only">Your question</label>
          <textarea id="question" ref={inputRef} rows={1} value={input} maxLength={MAX_LEN} disabled={busy}
                    onChange={e => setInput(e.target.value)} onKeyDown={onKeyDown}
                    placeholder="Type your question…"
                    className="max-h-40 min-h-[44px] flex-1 resize-none rounded-xl border border-slate-300 px-4 py-2.5 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100 disabled:bg-slate-50" />
          <button disabled={busy || !input.trim()} aria-label="Send"
                  className="h-11 rounded-xl bg-brand-600 px-5 font-medium text-white hover:bg-brand-700 disabled:opacity-50">
            Send
          </button>
        </form>
        <p className="mx-auto max-w-3xl px-4 pb-3 pt-1.5 text-[11px] leading-snug text-slate-500">
          UniAssist is a student project and not an official KNUST office. Always confirm dates, fees and deadlines on the
          linked official page. Don't share passwords, application numbers, financial or health details.
          {input.length > MAX_LEN - 50 && <span className="ml-1 font-medium">{input.length}/{MAX_LEN}</span>}
          <Link to="/admin" className="float-right text-slate-400 hover:text-slate-600">Staff</Link>
        </p>
      </footer>

      {enquiryFor !== null && (
        <EnquiryForm sessionId={sessionId} initialQuestion={enquiryFor} onClose={() => setEnquiryFor(null)} />
      )}
    </div>
  )
}
