// Typed client for the UniAssist REST API (System Design Document, Section 7).

const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = `Bearer ${token}`
  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, { ...options, headers: { ...headers, ...(options.headers as object) } })
  } catch {
    throw new ApiError(0, 'Cannot reach the UniAssist server. Check your connection and try again.')
  }
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    let msg = 'Something went wrong. Please try again.'
    if (res.status === 429) msg = 'You are sending messages too quickly. Please wait a minute and try again.'
    else if (typeof body?.detail === 'string') msg = body.detail
    else if (Array.isArray(body?.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join('; ')
    throw new ApiError(res.status, msg)
  }
  return body as T
}

// ------------------------------------------------------------------ public types
export type UserType = 'prospective' | 'admitted' | 'current'
export interface SourceRef { title: string; url: string; section?: string | null }
export interface Referral { office: string; email?: string | null; phone?: string | null; url: string; enquiry_form: boolean }
export interface ChatResponse {
  session_id: string
  message_id: string
  status: 'answered' | 'referred' | 'greeting' | 'error'
  answer: string
  sources: SourceRef[]
  intent: string | null
  confidence: number | null
  referral: Referral | null
  suggestions: string[]
  standalone_question: string | null
}
export interface StoredMessage {
  message_id: string
  role: 'user' | 'assistant'
  content: string
  abstained: boolean
  created_at: string
  sources: SourceRef[]
  rating: number | null
}

export const api = {
  chat: (message: string, session_id: string | null, user_type: UserType | null) =>
    request<ChatResponse>('/api/chat', { method: 'POST', body: JSON.stringify({ message, session_id, user_type }) }),
  history: (sessionId: string) => request<StoredMessage[]>(`/api/sessions/${sessionId}/messages`),
  clear: (sessionId: string) => request<void>(`/api/sessions/${sessionId}`, { method: 'DELETE' }),
  feedback: (messageId: string, session_id: string, rating: 1 | -1, comment?: string) =>
    request<void>(`/api/messages/${messageId}/feedback`, {
      method: 'POST', body: JSON.stringify({ session_id, rating, comment: comment || null }),
    }),
  enquiry: (data: { session_id: string | null; name: string; email: string; question: string }) =>
    request<{ enquiry_id: string; status: string }>('/api/enquiries', { method: 'POST', body: JSON.stringify(data) }),
}

// ------------------------------------------------------------------ admin types
export interface Source {
  source_id: string; title: string; url: string; doc_type: 'html' | 'pdf'; category: string
  status: 'active' | 'disabled' | 'failed' | 'indexing'; retrieved_at: string | null; passage_count: number
}
export interface Enquiry {
  enquiry_id: string; session_id: string | null; name: string; email: string; question: string
  status: 'open' | 'answered' | 'closed'; reply: string | null; created_at: string; replied_at: string | null
}
export interface FeedbackItem {
  feedback_id: string; message_id: string; rating: number; comment: string | null; reviewed: boolean
  created_at: string; question: string | null; answer: string; abstained: boolean
}
export interface Summary {
  days: number; questions: number; answers: number; abstention_rate: number; avg_latency_ms: number | null
  questions_by_day: { date: string; count: number }[]
  top_intents: { intent: string | null; label: string; count: number }[]
  ratings: { helpful: number; not_helpful: number }
  unanswered: { question: string; intent: string | null; at: string }[]
  open_enquiries: number; sources: Record<string, number>; passages_indexed: number
}
export interface Login { access_token: string; expires_in: number; name: string; role: string }

export const CATEGORIES: Record<string, string> = {
  admission_requirements: 'Admission requirements',
  application_procedure: 'Application procedure',
  programmes: 'Programmes of study',
  fees_payments: 'Fees and payments',
  scholarships_financial_aid: 'Scholarships and financial aid',
  admission_letters_acceptance: 'Admission letters and acceptance',
  registration_orientation: 'Registration and orientation',
  accommodation_halls: 'Accommodation and halls',
  ict_services: 'ICT services',
  academic_calendar: 'Academic calendar',
  student_support: 'Student support',
  contacts_locations: 'Contacts and locations',
}

export const adminApi = (token: string) => ({
  me: () => request<{ name: string; role: string }>('/api/admin/me', {}, token),
  sources: () => request<Source[]>('/api/admin/sources', {}, token),
  addSource: (s: { title: string; url: string; doc_type: string; category: string }) =>
    request<Source>('/api/admin/sources', { method: 'POST', body: JSON.stringify(s) }, token),
  updateSource: (id: string, patch: Partial<Pick<Source, 'title' | 'category' | 'status'>>) =>
    request<Source>(`/api/admin/sources/${id}`, { method: 'PATCH', body: JSON.stringify(patch) }, token),
  reindex: (id: string) => request<Source>(`/api/admin/sources/${id}/reindex`, { method: 'POST' }, token),
  reindexAll: () => request<{ queued: number }>('/api/admin/reindex', { method: 'POST' }, token),
  enquiries: (status?: string) =>
    request<Enquiry[]>(`/api/admin/enquiries${status ? `?status=${status}` : ''}`, {}, token),
  updateEnquiry: (id: string, data: { reply?: string; status?: string }) =>
    request<Enquiry>(`/api/admin/enquiries/${id}`, { method: 'PATCH', body: JSON.stringify(data) }, token),
  feedback: (params: { rating?: number; reviewed?: boolean }) => {
    const q = new URLSearchParams()
    if (params.rating !== undefined) q.set('rating', String(params.rating))
    if (params.reviewed !== undefined) q.set('reviewed', String(params.reviewed))
    return request<FeedbackItem[]>(`/api/admin/feedback?${q}`, {}, token)
  },
  reviewFeedback: (id: string, reviewed: boolean) =>
    request<void>(`/api/admin/feedback/${id}`, { method: 'PATCH', body: JSON.stringify({ reviewed }) }, token),
  summary: (days = 30) => request<Summary>(`/api/admin/analytics/summary?days=${days}`, {}, token),
})

export const login = (email: string, password: string) =>
  request<Login>('/api/admin/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) })
