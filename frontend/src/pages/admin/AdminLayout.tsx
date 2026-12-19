import { NavLink, Outlet } from 'react-router-dom'
import { CrestTile } from '../../components/Brand'
import { useAuth } from './auth'
import Login from './Login'

const NAV = [
  { to: '/admin', label: 'Overview', end: true },
  { to: '/admin/sources', label: 'Sources' },
  { to: '/admin/enquiries', label: 'Enquiries' },
  { to: '/admin/feedback', label: 'Feedback' },
]

export default function AdminLayout() {
  const { token, name, signOut } = useAuth()
  if (!token) return <Login />

  return (
    <div className="min-h-full bg-stone-100">
      <header className="bg-gradient-to-r from-brand-800 via-brand-700 to-brand-600 text-white shadow-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <div className="flex items-center gap-2">
            <CrestTile size="sm" />
            <span className="font-bold tracking-tight">UniAssist <span className="font-medium text-white/70">dashboard</span></span>
          </div>
          <nav className="order-3 flex w-full gap-1 overflow-x-auto sm:order-none sm:w-auto">
            {NAV.map(n => (
              <NavLink key={n.to} to={n.to} end={n.end}
                       className={({ isActive }) => `whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm ${isActive ? 'bg-white font-semibold text-brand-700 shadow-sm' : 'text-white/80 hover:bg-white/10 hover:text-white'}`}>
                {n.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="hidden text-white/70 sm:inline">{name}</span>
            <button onClick={signOut} className="rounded-full px-3.5 py-1.5 ring-1 ring-white/25 hover:bg-white/10">Sign out</button>
          </div>
        </div>
        <div className="knust-band-dark" />
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}

export function Card({ title, children, action }: { title?: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <section className="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      {(title || action) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="font-semibold text-slate-800">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

export function ErrorNote({ error }: { error: string }) {
  return error ? <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700" role="alert">{error}</p> : null
}

export function fmtDate(iso: string | null) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}
