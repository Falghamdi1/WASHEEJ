// Session state for UI v3. The server decides: with WASHEEJ_AUTH off, `required` is false and nobody is asked to sign in.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'

export type User = { email: string | null; name: string; role: string; demo: boolean; perspective?: boolean }
type Me = { auth_required: boolean; authenticated: boolean; user: User | null; demo_available: boolean; demo_perspectives?: string[] }
type Ctx = {
  loading: boolean; required: boolean; authenticated: boolean; user: User | null; demoAvailable: boolean; offline: boolean
  perspectives: string[]; enterAs: (key: string) => Promise<boolean>
  login: (email: string, password: string) => Promise<{ ok: true } | { ok: false; error: string; retry?: number }>
  demo: () => Promise<boolean>; logout: () => Promise<void>
}
const C = createContext<Ctx | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [offline, setOffline] = useState(false)
  const refresh = useCallback(async () => {
    try {
      const r = await fetch('/api/auth/me')
      setMe(await r.json()); setOffline(false)
    } catch { setOffline(true); setMe({ auth_required: false, authenticated: true, user: null, demo_available: false }) }
  }, [])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => {
    const f = () => setMe((m) => (m ? { ...m, authenticated: !m.auth_required, user: m.auth_required ? null : m.user } : m))
    window.addEventListener('wj-unauth', f); return () => window.removeEventListener('wj-unauth', f)
  }, [])
  const login: Ctx['login'] = async (email, password) => {
    try {
      const r = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) return { ok: false, error: d.error || 'error', retry: d.retry_after }
      await refresh(); return { ok: true }
    } catch { return { ok: false, error: 'network' } }
  }
  const demo = async () => {
    try { const r = await fetch('/api/auth/demo', { method: 'POST' }); if (!r.ok) return false; await refresh(); return true } catch { return false }
  }
  // one of the server's fixed demonstration accounts, no password; offered only when the server says so
  const enterAs = async (key: string) => {
    try {
      const r = await fetch('/api/auth/demo/as', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ perspective: key }) })
      if (!r.ok) return false
      markIntroSeen({ email: null, name: '', role: key, demo: true })       // straight into the chosen view; the tour stays in Settings
      await refresh(); return true
    } catch { return false }
  }
  const logout = async () => { try { await fetch('/api/auth/logout', { method: 'POST' }) } catch { /* the cookie also expires */ } await refresh() }
  const v: Ctx = { loading: !me, required: !!me?.auth_required, authenticated: !!me?.authenticated, user: me?.user ?? null, demoAvailable: !!me?.demo_available, offline, perspectives: me?.demo_perspectives ?? [], enterAs, login, demo, logout }
  return <C.Provider value={v}>{children}</C.Provider>
}
export function useAuth() { const c = useContext(C); if (!c) throw new Error('useAuth outside AuthProvider'); return c }

// first-run introduction: remembered per account (or per browser when nobody signs in)
const key = (u: User | null) => `wj.intro.${u?.demo ? 'demo' : u?.email ?? 'local'}`
export const introSeen = (u: User | null) => { try { return localStorage.getItem(key(u)) === '1' } catch { return true } }
export const markIntroSeen = (u: User | null) => { try { localStorage.setItem(key(u), '1') } catch { /* */ } }
