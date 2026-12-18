// Keeps the administrator's JWT in sessionStorage (cleared when the browser tab closes).
import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import { adminApi } from '../../api'

interface Auth {
  token: string | null
  name: string
  signIn: (token: string, name: string, expiresIn: number) => void
  signOut: () => void
}

const KEY = 'uniassist.admin'
const AuthContext = createContext<Auth | null>(null)

function load(): { token: string; name: string; expires: number } | null {
  try {
    const v = JSON.parse(sessionStorage.getItem(KEY) || 'null')
    return v && v.expires > Date.now() ? v : null
  } catch { return null }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState(load)
  const value: Auth = {
    token: state?.token ?? null,
    name: state?.name ?? '',
    signIn: (token, name, expiresIn) => {
      const v = { token, name, expires: Date.now() + expiresIn * 1000 }
      try { sessionStorage.setItem(KEY, JSON.stringify(v)) } catch { /* ignore */ }
      setState(v)
    },
    signOut: () => {
      try { sessionStorage.removeItem(KEY) } catch { /* ignore */ }
      setState(null)
    },
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

/** API client for the signed-in administrator; signs out automatically when the token is rejected. */
export function useAdminApi() {
  const { token, signOut } = useAuth()
  return useMemo(() => {
    const client = adminApi(token ?? '')
    return new Proxy(client, {
      get(target, prop: keyof typeof client) {
        const fn = target[prop] as (...args: unknown[]) => Promise<unknown>
        return async (...args: unknown[]) => {
          try { return await fn(...args) } catch (e) {
            if ((e as { status?: number }).status === 401) signOut()
            throw e
          }
        }
      },
    }) as typeof client
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])
}
