import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { post, type EngineEvent, type SimState } from './api'
import { learn } from './tr'

// One EventSource for the whole app: the engine's real events and its state counters, pushed over SSE.
type Sim = {
  state: SimState | null
  events: EngineEvent[]
  connected: boolean
  version: number // bumps when the engine has produced something new; pages refetch on change
  control: (body: Record<string, unknown>) => Promise<void>
  toast: (msg: string) => void
  toasts: { id: number; msg: string }[]
}
const Ctx = createContext<Sim>(null as unknown as Sim)
const KEEP = 600

export function SimProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SimState | null>(null)
  const [events, setEvents] = useState<EngineEvent[]>([])
  const [connected, setConnected] = useState(false)
  const [version, setVersion] = useState(0)
  const [toasts, setToasts] = useState<{ id: number; msg: string }[]>([])
  const pending = useRef<EngineEvent[]>([])
  const lastSeq = useRef(0)

  useEffect(() => {
    let es: EventSource | null = null
    let flush: number | undefined
    const open = () => {
      es = new EventSource(`/api/stream?after=0`)
      es.onopen = () => setConnected(true)
      es.onerror = () => setConnected(false)
      es.addEventListener('reset', () => { pending.current = []; lastSeq.current = 0; setEvents([]); setVersion((v) => v + 1) })
      es.addEventListener('engine', (m) => {
        const ev = JSON.parse((m as MessageEvent).data) as EngineEvent
        learn(ev)
        if (ev.seq <= lastSeq.current) return
        lastSeq.current = ev.seq
        pending.current.push(ev)
      })
      es.addEventListener('state', (m) => { const st = JSON.parse((m as MessageEvent).data); learn(st); setState(st) })
      // batch DOM updates: the engine can emit hundreds of events in a second
      flush = window.setInterval(() => {
        if (!pending.current.length) return
        const batch = pending.current
        pending.current = []
        setEvents((prev) => { const next = prev.concat(batch); return next.length > KEEP ? next.slice(next.length - KEEP) : next })
        if (batch.some((e) => e.type.startsWith('case.') || e.type === 'record.snapshot' || e.type.startsWith('sim.') || e.type === 'rm.decision'))
          setVersion((v) => v + 1)
      }, 250)
    }
    open()
    return () => { es?.close(); window.clearInterval(flush) }
  }, [])

  const toast = useCallback((msg: string) => {
    const id = Date.now() + Math.random()
    setToasts((t) => [...t, { id, msg }])
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3600)
  }, [])
  const control = useCallback(async (body: Record<string, unknown>) => {
    try {
      const s = await post<SimState>('/api/sim/control', body)
      setState(s)
      setVersion((v) => v + 1)
    } catch (e) { toast(String(e)) }
  }, [toast])

  return <Ctx.Provider value={{ state, events, connected, version, control, toast, toasts }}>{children}</Ctx.Provider>
}
export const useSim = () => useContext(Ctx)
