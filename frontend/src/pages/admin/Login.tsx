// UC-07 Log in
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, login } from '../../api'
import { useAuth } from './auth'

export default function Login() {
  const { signIn } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const r = await login(email, password)
      signIn(r.access_token, r.name, r.expires_in)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="chat-backdrop grid min-h-full place-items-center p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 overflow-hidden rounded-3xl bg-white p-8 pt-0 shadow-xl ring-1 ring-slate-200">
        <div className="knust-band -mx-8 mb-6" />
        <img src="/knust-logo.png" alt="Kwame Nkrumah University of Science and Technology" className="mx-auto h-12 w-auto" />
        <div className="text-center">
          <h1 className="text-lg font-bold">UniAssist dashboard</h1>
          <p className="text-xs text-slate-500">Authorised staff only</p>
        </div>
        <label className="block">
          <span className="text-sm font-medium">Email</span>
          <input type="email" required autoComplete="username" value={email} onChange={e => setEmail(e.target.value)}
                 className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
        </label>
        <label className="block">
          <span className="text-sm font-medium">Password</span>
          <input type="password" required autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)}
                 className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100" />
        </label>
        {error && <p className="text-sm text-red-600" role="alert">{error}</p>}
        <button disabled={busy} className="w-full rounded-full bg-brand-600 py-2.5 font-medium text-white hover:bg-brand-700 disabled:opacity-60">
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <Link to="/" className="block text-center text-sm text-slate-500 hover:text-slate-700">← Back to the chat</Link>
      </form>
    </div>
  )
}
