// Thin client for washeej/api/server.py. Every value shown in the UI comes from these endpoints.
import { learn } from './tr'
export type EngineEvent = {
  seq: number; type: string; sim_date: string; data_date: string | null; severity: 'info' | 'notice' | 'warning' | 'alert'
  message: string; customer_id: string | null; case_id: string | null; data: Record<string, unknown>; wall_time: string
}
export type Stats = {
  records_processed: number; snapshots: number; interactions: number; customers_monitored: number; checks: number; candidates: number
  cases_open: number; cases_suppressed: number; cases_inconclusive: number; dq_warnings: number; days_processed: number; wall_seconds: number
}
export type SimState = {
  label: string; dataset: string; status: string; today: string; start: string; end: string; stats: Stats; records_per_second: number
  last_event: EngineEvent | null; n_events: number; last_delivered_month: string | null; running: boolean; speed: number
}
export type CaseRow = {
  case_id: string; customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; opened_on: string
  data_month: string; tier: string; trigger: string; verdict: string; confidence: string; concern: string; concern_label: string
  status: string; suppression_reason: string | null; primary_explanation: string | null; breadth: number | null; scope?: string; action_id: string
  action_title: string; headline: string; priority_sar: number; shortfall_sar: number | null; decision?: string | null; lead?: { state: string; rival: string | null }
}

// Engine texts may contain en or em dashes; the UI shows plain hyphens only.
const undash = (_k: string, v: unknown) => (typeof v === 'string' ? v.replace(/\s*[–—]\s*/g, ' - ') : v)
export async function get<T>(path: string): Promise<T> {
  const r = await fetch(path)
  if (r.status === 401) window.dispatchEvent(new Event('wj-unauth'))
  if (!r.ok) throw new Error(r.status === 404 ? 'not-found' : `${r.status} ${await r.text()}`)
  const d = JSON.parse(await r.text(), undash)
  learn(d)
  return d
}
export async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (r.status === 401) window.dispatchEvent(new Event('wj-unauth'))
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`)
  const d = await r.json()
  learn(d)
  return d
}

export const fmtSAR = (v: number | null | undefined, lang: 'en' | 'ar' = 'en') =>
  v == null ? '-' : Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}${lang === 'ar' ? ' مليون' : 'M'}`
    : Math.abs(v) >= 1e3 ? `${Math.round(v / 1e3).toLocaleString('en-US')}${lang === 'ar' ? ' ألف' : 'k'}` : Math.round(v).toLocaleString('en-US')
export const fmtNum = (v: number | null | undefined, d = 0) => (v == null ? '-' : v.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }))
export const fmtDate = (s: string | null | undefined, lang: 'en' | 'ar' = 'en') => {
  if (!s) return '-'
  const d = new Date(s + 'T00:00:00')
  return d.toLocaleDateString(lang === 'ar' ? 'ar-SA-u-ca-gregory-nu-latn' : 'en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}
export const fmtMonth = (s: string | null | undefined, lang: 'en' | 'ar' = 'en') => {
  if (!s) return '-'
  const d = new Date(s.slice(0, 7) + '-01T00:00:00')
  return d.toLocaleDateString(lang === 'ar' ? 'ar-SA-u-ca-gregory-nu-latn' : 'en-GB', { month: 'short', year: 'numeric' })
}
export const fmtMoney = (v: number | null | undefined, lang: 'en' | 'ar' = 'en') =>
  v == null ? '-' : lang === 'ar' ? `${fmtSAR(v, 'ar')} ريال` : `SAR ${fmtSAR(v)}`
