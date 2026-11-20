import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { fmtDate, fmtMonth, fmtSAR, type EngineEvent } from '../api'
import { useT } from '../i18n'
import { measure } from '../plain'
import { useSim } from '../sim'
import { Concern, Empty, EventRow, Sheet, SkelRows, useData } from '../ui'

type Day = { date: string; events: number; interactions: number; snapshot: boolean; cases: number; suppressed: number }
type DayDetail = {
  day: string; processed: boolean; events: EngineEvent[]
  snapshot: null | { month: string; rows: number; totals: Record<string, number>; previous_totals: Record<string, number> | null; note: string }
}

export default function Timeline() {
  const { t, lang, tx } = useT()
  const { state } = useSim()
  const { data: days } = useData<{ days: Day[] }>('/api/timeline/days')
  const byDate = useMemo(() => Object.fromEntries((days?.days || []).map((d) => [d.date, d])), [days])
  const [sel, setSel] = useState<string | null>(null)
  const current = sel || (state ? prevDay(state.today) : null)
  const { data: det, loading } = useData<DayDetail>(current ? `/api/timeline/${current}` : null, [current])
  const months = useMemo(() => {
    if (!state) return []
    const out: Date[] = []
    const s = new Date(state.start + 'T00:00:00'), e = new Date(state.end + 'T00:00:00')
    for (let d = new Date(s.getFullYear(), s.getMonth(), 1); d <= e; d = new Date(d.getFullYear(), d.getMonth() + 1, 1)) out.push(d)
    return out
  }, [state])
  const today = state?.today || ''
  const evs = det?.events || []
  const records = evs.filter((e) => e.type.startsWith('record.'))
  const engine = evs.filter((e) => !e.type.startsWith('record.') && !e.case_id)
  const caseEvs = evs.filter((e) => e.type === 'concern.assessed' || e.type === 'case.created' || e.type === 'case.suppressed')
  return (
    <div className="page">
      <div className="page-head"><div><h1>{t('tl_title')}</h1><div className="sub">{t('tl_sub')}</div></div></div>
      <div className="stack">
        <Sheet title={lang === 'ar' ? `من ${fmtMonth(state?.start, lang)} إلى ${fmtMonth(state?.end, lang)}` : `${fmtMonth(state?.start, lang)} to ${fmtMonth(state?.end, lang)}`} meta={
          <span className="legend" style={{ marginTop: 0 }}>
            <span><i style={{ background: '#cfdcf2' }} />{lang === 'ar' ? 'وصول أرقام شهرية' : 'monthly figures arrived'}</span><span><i style={{ background: '#e3e9f3' }} />{lang === 'ar' ? 'رسائل عملاء' : 'customer messages'}</span>
            <span><i style={{ background: '#f2b9b1' }} />{lang === 'ar' ? 'فُتحت حالة' : 'case opened'}</span></span>}>
          <div className="cal" role="grid" aria-label={lang === 'ar' ? 'أيام المحاكاة' : 'Simulation days'}>
            {months.map((m) => {
              const n = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate()
              return (
                <div key={m.toISOString()} style={{ display: 'contents' }}>
                  <div className="mo">{fmtMonth(isoDate(m), lang)}</div>
                  <div className="days">
                    {Array.from({ length: n }).map((_, i) => {
                      const ds = isoDate(new Date(m.getFullYear(), m.getMonth(), i + 1))
                      const d = byDate[ds]
                      const future = ds >= today
                      const cls = future ? 'future' : d?.cases ? 'case' : d?.snapshot ? 'snap' : d?.interactions ? 'int1' : ''
                      return <button key={ds} className={`d ${cls}${ds === current ? ' sel' : ''}`} disabled={future}
                        title={`${fmtDate(ds, lang)}${d ? ` · ${d.events} ${lang === 'ar' ? 'حدثاً' : 'events'}` : ''}`} aria-label={fmtDate(ds, lang)} onClick={() => setSel(ds)} />
                    })}
                  </div>
                </div>
              )
            })}
          </div>
        </Sheet>

        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h2>{fmtDate(current, lang)} <span className="muted small">· {t('processing_date')}</span></h2>
          {current && current >= today && <span className="muted small">{t('tl_future')}</span>}
        </div>

        <div className="grid g-3">
          <Sheet title={t('tl_records')} flush>
            {loading ? <SkelRows /> : <>
              {det?.snapshot && (
                <div style={{ padding: '4px 16px 12px', borderBottom: '1px solid var(--rule-2)' }}>
                  <div className="small muted">{t('dataset_date')}: {fmtMonth(det.snapshot.month, lang)} · {det.snapshot.rows} {lang === 'ar' ? 'صفاً' : 'rows'}</div>
                  <table className="t" style={{ marginTop: 6 }}>
                    <thead><tr><th>{lang === 'ar' ? 'المقياس' : 'Measure'}</th><th className="r">{lang === 'ar' ? 'ريال' : 'SAR'}</th><th className="r">{t('vs_prev')}</th></tr></thead>
                    <tbody>{Object.entries(det.snapshot.totals).map(([k, v]) => {
                      const p = det.snapshot?.previous_totals?.[k]
                      const ch = p ? (v / p - 1) * 100 : null
                      return <tr key={k}><td>{measure(k, lang)}</td><td className="r num">{fmtSAR(v, lang)}</td>
                        <td className="r num" style={{ color: ch != null && ch < -5 ? 'var(--c-early)' : undefined }}>{ch == null ? '-' : `${ch > 0 ? '+' : ''}${ch.toFixed(1)}%`}</td></tr>
                    })}</tbody>
                  </table>
                  <div className="note" style={{ marginTop: 6 }}>{t('snapshot_note')}</div>
                </div>
              )}
              {records.filter((e) => e.type === 'record.interaction').map((e) => <EventRow key={e.seq} e={e} />)}
              {!det?.snapshot && !records.length && <Empty title={det?.processed === false ? t('tl_future') : t('tl_none')} />}
            </>}
          </Sheet>
          <Sheet title={t('tl_engine')} flush>
            {loading ? <SkelRows /> : engine.length ? engine.map((e) => <EventRow key={e.seq} e={e} />) : <Empty title={t('tl_none')} />}
          </Sheet>
          <Sheet title={t('tl_cases')} flush>
            {loading ? <SkelRows /> : caseEvs.filter((e) => e.type === 'concern.assessed').length ?
              caseEvs.filter((e) => e.type === 'concern.assessed').map((e) => (
                <div key={e.seq} className="evi" style={{ padding: '10px 16px' }}>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <Concern c={String(e.data.concern)} />
                    <span className="row" style={{ gap: 6 }}>
                      {e.customer_id && <Link className="tag link" to={`/customers/${e.customer_id}`}>{e.customer_id}</Link>}
                      {e.case_id && <Link className="tag link" to={`/cases/${e.case_id}`}>{e.case_id}</Link>}
                    </span>
                  </div>
                  <div style={{ marginTop: 6 }}>{tx(e.message)}</div>
                  <div className="small muted">{t('dataset_date')} {fmtDate(e.data_date, lang)}</div>
                </div>)) : <Empty title={t('tl_none')} />}
          </Sheet>
        </div>
      </div>
    </div>
  )
}

function isoDate(d: Date) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }
function prevDay(s: string) { const d = new Date(s + 'T00:00:00'); d.setDate(d.getDate() - 1); return isoDate(d) }
