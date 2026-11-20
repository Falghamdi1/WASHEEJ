import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { fmtDate, fmtMonth, fmtNum, fmtSAR, type CaseRow } from '../api'
import { SECTOR, useT } from '../i18n'
import { axisStyle, Chart, Concern, CONCERN_COLOR, Empty, Expl, Sheet, SkelRows, useData, Verdict } from '../ui'

type Pt = { month: string; actual: number | null; expected: number | null; lower: number | null; upper: number | null }
type Profile = {
  today: string; last_delivered_month: string | null
  customer: { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; employees: number; revenue_band: string; service_model: string; onboard_date: string; other_banks_count: number }
  products: { product_code: string; product_ar: string; open_date: string; closed: string | null; active: boolean }[]
  series: Record<string, Pt[]>; monthly: Record<string, number | string>[]; cases: CaseRow[]
  interactions: { event_id: string; date: string; type: string; text_ar: string; intent: string; sentiment: string; other_bank_reference: boolean }[]
}
const MEAS: Record<string, string> = { inflow_amount: 'Money in', payroll_amount: 'Payroll through the bank', card_sales: 'Card sales (POS + e-commerce)', avg_balance: 'Average balance', digital_logins: 'Digital logins' }

function Small({ pts, title, caseMonths }: { pts: Pt[]; title: string; caseMonths: Record<string, string> }) {
  const { lang } = useT()
  const opt = {
    grid: { left: 46, right: 8, top: 10, bottom: 22 },
    xAxis: { type: 'category', data: pts.map((p) => fmtMonth(p.month, lang)), ...axisStyle, splitLine: { show: false }, axisLabel: { ...axisStyle.axisLabel, interval: 5 } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => fmtSAR(v) } },
    series: [
      { type: 'line', stack: 'b', data: pts.map((p) => p.lower), symbol: 'none', lineStyle: { opacity: 0 }, tooltip: { show: false } },
      { type: 'line', stack: 'b', data: pts.map((p) => (p.upper != null && p.lower != null ? p.upper - p.lower : null)), symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: '#2f6fde1a' }, tooltip: { show: false } },
      { name: 'Expected', type: 'line', data: pts.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.2 } },
      { name: 'Actual', type: 'line', data: pts.map((p) => ({ value: p.actual, itemStyle: caseMonths[p.month.slice(0, 7)] ? { color: CONCERN_COLOR[caseMonths[p.month.slice(0, 7)]], borderColor: '#fff', borderWidth: 1 } : undefined })),
        symbolSize: (_: unknown, p: { dataIndex: number }) => (caseMonths[pts[p.dataIndex]?.month.slice(0, 7)] ? 8 : 3), lineStyle: { color: '#0f172a', width: 1.8 }, itemStyle: { color: '#0f172a' } },
    ],
  }
  return <Sheet title={title}><Chart option={opt} height={160} /></Sheet>
}

export default function CustomerView() {
  const { id } = useParams()
  const { t, lang } = useT()
  const { data: d, loading, error } = useData<Profile>(`/api/customers/${id}`, [id])
  if (error) return <div className="page"><Empty title={error} /></div>
  if (loading || !d) return <div className="page"><SkelRows n={12} /></div>
  const c = d.customer
  const caseMonths: Record<string, string> = {}
  for (const k of d.cases) if (k.status !== 'suppressed') caseMonths[k.data_month.slice(0, 7)] = k.concern
  const sector = (SECTOR[c.sector] || [c.sector, c.sector])[lang === 'ar' ? 1 : 0]
  return (
    <div className="page">
      <div className="row" style={{ marginBottom: 10 }}><Link to="/customers" className="btn ghost sm"><ArrowLeft size={14} />{t('nav_customers')}</Link></div>
      <div className="page-head">
        <div>
          <h1 className="ar">{c.company_name}</h1>
          <div className="sub num">{c.customer_id} · {sector} · {c.size_band} · {t('rm')} {c.rm_id} · {t('employees')} {fmtNum(c.employees)} · {t('tenure')} {fmtDate(c.onboard_date, lang)}</div>
        </div>
        <div className="right"><span className="small muted">{t('delivered_to')} <b>{fmtMonth(d.last_delivered_month, lang)}</b></span></div>
      </div>
      <div className="stack">
        <section className="sheet"><div className="bd row" style={{ gap: 8 }}>
          <span className="small muted" style={{ marginInlineEnd: 6 }}>{t('products')}</span>
          {d.products.map((p) => <span key={p.product_code} className={`chip${p.active ? ' on' : ''}`} title={`${p.product_ar} · opened ${p.open_date}${p.closed ? ` · closed ${p.closed}` : ''}`}
            style={p.closed ? { textDecoration: 'line-through', color: 'var(--muted)' } : undefined}>{p.product_code}</span>)}
        </div></section>
        <div className="grid g-3">{Object.entries(d.series).map(([k, pts]) => <Small key={k} pts={pts} title={MEAS[k] || k} caseMonths={caseMonths} />)}</div>
        <div className="grid g-1-1">
          <Sheet title={t('history')} flush meta={d.cases.length}>
            {d.cases.length ? <table className="t"><thead><tr><th>{t('col_month')}</th><th>{t('col_concern')}</th><th>{t('col_verdict')}</th><th>{t('col_expl')}</th><th>{t('col_case')}</th></tr></thead>
              <tbody>{d.cases.slice().sort((a, b) => a.data_month.localeCompare(b.data_month)).map((k) => (
                <tr key={k.case_id}><td className="num">{fmtMonth(k.data_month, lang)}</td><td><Concern c={k.concern} /></td><td><Verdict v={k.verdict} /></td>
                  <td><Expl e={k.primary_explanation} /></td><td><Link className="tag link" to={`/cases/${k.case_id}`}>{k.case_id}</Link></td></tr>))}</tbody></table>
              : <Empty title={t('no_case')} />}
          </Sheet>
          <Sheet title={t('all_interactions')} flush meta={d.interactions.length}>
            <div style={{ padding: '0 16px 6px', maxHeight: 420, overflow: 'auto' }}>
              {d.interactions.map((x) => (
                <div key={x.event_id} className="int"><div className="txt" lang="ar">{x.text_ar}</div>
                  <div className="meta"><span className="tag">{x.event_id}</span><span className="num">{x.date}</span><span>{x.type}</span><span><b>{x.intent}</b> / {x.sentiment}</span>
                    {x.other_bank_reference && <span className="flag">another bank or provider</span>}</div></div>))}
              {!d.interactions.length && <Empty title="–" />}
            </div>
          </Sheet>
        </div>
        <details className="sheet dr" style={{ borderTop: '1px solid var(--rule)' }}>
          <summary>{t('monthly')} · {d.monthly.length}</summary>
          <div className="tablewrap" style={{ maxHeight: 420 }}>
            <table className="t"><thead><tr>{Object.keys(d.monthly[0] || {}).map((k) => <th key={k} className={k === 'month' ? '' : 'r'}>{k.replace(/_/g, ' ')}</th>)}</tr></thead>
              <tbody>{d.monthly.slice().reverse().map((r) => <tr key={String(r.month)}>{Object.entries(r).map(([k, v]) =>
                <td key={k} className={k === 'month' ? 'num' : 'r num'}>{k === 'month' ? fmtMonth(String(v), lang) : typeof v === 'number' ? (Math.abs(v) >= 1000 ? fmtSAR(v) : fmtNum(v, 2)) : '–'}</td>)}</tr>)}</tbody></table>
          </div>
        </details>
      </div>
    </div>
  )
}
