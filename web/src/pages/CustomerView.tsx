import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import Contacts from '../Contacts'
import { fmtDate, fmtMonth, fmtNum, fmtSAR, type CaseRow } from '../api'
import { SECTOR, useT } from '../i18n'
import { decided, errorText, intent as intentLabel, measure as measureLabel } from '../plain'
import { useUiV2 } from '../uiv2'
import { learn } from '../tr'
import { actionName, actionStatusName, resolutionName, statusName } from '../platform'
import { axisStyle, Chart, Concern, CONCERN_COLOR, Empty, Expl, Sheet, SkelRows, useData } from '../ui'

type Pt = { month: string; actual: number | null; expected: number | null; lower: number | null; upper: number | null }
type Profile = {
  today: string; last_delivered_month: string | null
  customer: { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; employees: number; revenue_band: string; service_model: string; onboard_date: string; other_banks_count: number }
  products: { product_code: string; product_ar: string; open_date: string; closed: string | null; active: boolean }[]
  series: Record<string, Pt[]>; monthly: Record<string, number | string>[]; cases: CaseRow[]
  interactions: { event_id: string; date: string; type: string; text_ar: string; intent: string; sentiment: string; other_bank_reference: boolean }[]
}

function Small({ pts, title, caseMonths }: { pts: Pt[]; title: string; caseMonths: Record<string, string> }) {
  const { lang, t } = useT()
  const opt = {
    grid: { left: 46, right: 8, top: 10, bottom: 22 },
    xAxis: { type: 'category', data: pts.map((p) => fmtMonth(p.month, lang)), ...axisStyle, splitLine: { show: false }, axisLabel: { ...axisStyle.axisLabel, interval: 5 } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => fmtSAR(v, lang) } },
    series: [
      { type: 'line', stack: 'b', data: pts.map((p) => p.lower), symbol: 'none', lineStyle: { opacity: 0 }, tooltip: { show: false } },
      { type: 'line', stack: 'b', data: pts.map((p) => (p.upper != null && p.lower != null ? p.upper - p.lower : null)), symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: '#2f6fde1a' }, tooltip: { show: false } },
      { name: t('expected'), type: 'line', data: pts.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.2 } },
      { name: t('actual'), type: 'line', data: pts.map((p) => ({ value: p.actual, itemStyle: caseMonths[p.month.slice(0, 7)] ? { color: CONCERN_COLOR[caseMonths[p.month.slice(0, 7)]], borderColor: '#fff', borderWidth: 1 } : undefined })),
        symbolSize: (_: unknown, p: { dataIndex: number }) => (caseMonths[pts[p.dataIndex]?.month.slice(0, 7)] ? 8 : 3), lineStyle: { color: '#0f172a', width: 1.8 }, itemStyle: { color: '#0f172a' } },
    ],
  }
  return <Sheet title={title}><Chart option={opt} height={160} /></Sheet>
}

// UI v2: one plain sentence above the charts, computed only from the plotted series (latest month with both an actual and an expected value)
function CustomerSummary({ series }: { series: Record<string, Pt[]> }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const moves = Object.entries(series).map(([k, pts]) => {
    const p = [...pts].reverse().find((x) => x.actual != null && x.expected != null && x.expected !== 0)
    return p ? { k, ch: ((p.actual as number) / (p.expected as number) - 1) * 100, month: p.month } : null
  }).filter((x): x is { k: string; ch: number; month: string } => !!x && Math.abs(x.ch) >= 10).sort((a, b) => Math.abs(b.ch) - Math.abs(a.ch))
  return (
    <p className="cust-summary" role="note">
      {moves.length
        ? <>{ar ? 'الأحدث مقابل المتوقع: ' : 'Latest month against what we expected: '}
            {moves.slice(0, 3).map((m, i) => <span key={m.k}>{i ? (ar ? '، ' : ', ') : ''}<b>{measureLabel(m.k, lang)}</b> <span className="num">{m.ch > 0 ? '+' : ''}{Math.round(m.ch)}%</span></span>)}
            {ar ? '. باقي المؤشرات ضمن النطاق المتوقع.' : '. The other figures are within their expected range.'}</>
        : (ar ? 'كل المؤشرات المتابَعة ضمن النطاق المتوقع في آخر شهر.' : 'Every tracked figure is within its expected range in the latest month.')}
    </p>)
}

type Stored = {
  case_id: string; data_month: string; status: string; resolution: string | null; explanation: string; closed_at: string | null
  verdict: string | null; scope: string | null; action_id: string | null; action_title: string | null
  rm_decision: { decision: string; final_action_id: string; final_action_title: string | null; action_changed: boolean } | null
  actions: { type: string; status: string; due_on: string | null; completed_at: string | null; outcome: string }[]
}

// one stored case's trail, oldest first: suggested step, the RM's decision, the actions, the recorded outcome (slice e)
function Trail({ k, ar, v, tx, chosenBy }: { k: Stored; ar: boolean; v: (s: string | null | undefined) => string; tx: (s: string | null | undefined) => string; chosenBy: (k: Stored) => string }) {
  const lang = ar ? 'ar' : 'en'
  const dec = k.rm_decision
  return (
    <details className="trail-case">
      <summary><Link className="tag link" to={`/cases/${k.case_id}`}>{k.case_id}</Link>
        <span className="num">{fmtMonth(k.data_month, lang)}</span>
        {k.scope && k.scope !== 'n/a' && <span className="chip">{v(k.scope)}</span>}
        <span className="muted">{statusName(k.status, ar)}</span></summary>
      <dl>
        <dt>{ar ? 'الخطوة المقترحة' : 'Suggested step'}</dt>
        <dd>{k.action_title ? <>{tx(k.action_title)} <span className="muted">({chosenBy(k)})</span></> : <span className="muted">{ar ? 'غير مسجّلة' : 'Not recorded'}</span>}</dd>
        <dt>{ar ? 'قرار مدير العلاقة' : "RM's decision"}</dt>
        <dd>{dec ? <>{decided(dec.decision, lang)}{dec.action_changed && dec.final_action_title && <> · {ar ? 'الخطوة المعتمدة: ' : 'step taken: '}{tx(dec.final_action_title)}</>}</> : <span className="muted">{ar ? 'لم يُسجَّل بعد' : 'Not recorded yet'}</span>}</dd>
        <dt>{ar ? 'الإجراءات' : 'Actions'}</dt>
        <dd>{k.actions.length ? <ul>{k.actions.map((a, i) => <li key={i}>{actionName(a.type, ar)} · {actionStatusName(a.status, ar)}
          {a.due_on && <> · {ar ? 'الاستحقاق ' : 'due '}<span className="num">{fmtDate(a.due_on, lang)}</span></>}
          {a.completed_at && <> · {ar ? 'أُنجز ' : 'done '}<span className="num">{fmtDate(a.completed_at.slice(0, 10), lang)}</span></>}
          {a.outcome && <div className="muted">{a.outcome}</div>}</li>)}</ul> : <span className="muted">{ar ? 'لا توجد' : 'None'}</span>}</dd>
        <dt>{ar ? 'النتيجة المسجّلة' : 'Recorded outcome'}</dt>
        <dd>{k.status !== 'closed' ? <span className="muted">{ar ? 'الحالة مفتوحة' : 'The case is open'}</span>
          : k.resolution ? <>{resolutionName(k.resolution, ar)}{k.explanation && <div className="muted">{k.explanation}</div>}</>
          : <span className="muted">{ar ? 'أُغلقت، دون نتيجة مسجّلة' : 'Closed, no outcome recorded'}</span>}</dd>
      </dl>
    </details>)
}

export default function CustomerView() {
  const { id } = useParams()
  const { t, lang, v, tx } = useT()
  const ar = lang === 'ar'
  const { data: d, loading, error } = useData<Profile>(`/api/customers/${id}`, [id])
  const ui2 = useUiV2()
  const [ctab, setCtab] = useState<'overview' | 'cases' | 'messages' | 'data'>('overview')
  // platform mode only: each stored case's status and recorded outcome (slice d), and its stored recommendation, the RM's
  // decision and its actions (slice e). Stored values only: codes, dates and people's notes; no amounts, nothing re-derived.
  const [recorded, setRecorded] = useState<Record<string, Stored> | null>(null)
  useEffect(() => {
    fetch(`/api/ops/customers/${id}/cases`).then(async (r) => { const j = r.ok ? await r.json() : null; if (j) learn(j); setRecorded(j ? Object.fromEntries((j.cases as Stored[]).map((k) => [k.case_id, k])) : null) })
      .catch(() => setRecorded(null))
  }, [id])
  // what chose the suggested step: the scope only for a relationship deterioration (PB-DET-02 for a single product, PB-DET-01
  // otherwise, as the engine's playbook does); for the other explanations the explanation itself sets the step
  const chosenBy = (k: { verdict?: string | null; scope?: string | null }) => k.verdict === 'deterioration'
    ? (ar ? 'اختاره نطاق التغيّر' : 'chosen by the scope of the change')
    : (ar ? 'يحدده التفسير لا النطاق' : 'set by the explanation, not the scope')
  const recordedCell = (caseId: string) => {
    const k = recorded?.[caseId]
    if (!k) return '-'
    if (k.status !== 'closed') return statusName(k.status, ar)
    return k.resolution ? resolutionName(k.resolution, ar) : (ar ? 'أُغلقت، دون نتيجة مسجّلة' : 'Closed, no outcome recorded')
  }
  if (error) return <div className="page"><Empty title={errorText(error, lang)} /></div>
  if (loading || !d) return <div className="page"><SkelRows n={12} /></div>
  const c = d.customer
  const caseMonths: Record<string, string> = {}
  for (const k of d.cases) if (k.status !== 'suppressed') caseMonths[k.data_month.slice(0, 7)] = k.concern
  const sector = (SECTOR[c.sector] || [c.sector, c.sector])[lang === 'ar' ? 1 : 0]
  return (
    <div className="page">
      <nav className="crumbs" aria-label={ar ? 'مسار التنقل' : 'Breadcrumb'}><Link to="/customers"><ArrowLeft size={14} className="flip" />{t('nav_customers')}</Link><span aria-hidden>/</span><span className="ar">{c.company_name}</span></nav>
      <div className="page-head">
        <div>
          <h1 className="ar">{c.company_name}</h1>
          <div className="sub num">{c.customer_id} · {sector} · {v(c.size_band)} · {v(c.revenue_band)} · {v(c.service_model)} · {t('rm')} {c.rm_id} · {t('employees')} {fmtNum(c.employees)} · {t('tenure')} {fmtDate(c.onboard_date, lang)}</div>
        </div>
        <div className="right"><span className="small muted">{t('delivered_to')} <b>{fmtMonth(d.last_delivered_month, lang)}</b></span></div>
      </div>
      <Contacts customerId={c.customer_id} />
      {ui2 && <CustomerSummary series={d.series} />}
      {ui2 && (
        <div className="seg tabs" role="tablist" style={{ marginBottom: 14, width: 'fit-content', maxWidth: '100%', overflowX: 'auto' }}>
          {([['overview', ar ? 'نظرة على العلاقة' : 'Relationship overview'], ['cases', `${ar ? 'التحقيقات السابقة' : 'Past investigations'} (${d.cases.length})`],
            ['messages', `${ar ? 'ملاحظات ورسائل' : 'Notes and messages'} (${d.interactions.length})`], ['data', ar ? 'البيانات الشهرية' : 'Monthly data']] as const).map(([k, label]) => (
            <button key={k} role="tab" aria-selected={ctab === k} className={ctab === k ? 'on' : ''} onClick={() => setCtab(k)}>{label}</button>))}
        </div>)}
      <div className="stack">
        {(!ui2 || ctab === 'overview') && (<>
        <section className="sheet"><div className="bd row" style={{ gap: 8 }}>
          <span className="small muted" style={{ marginInlineEnd: 6 }}>{t('products')}</span>
          {d.products.map((p) => <span key={p.product_code} className={`chip${p.active ? ' on' : ''}`} title={ar ? `${p.product_ar} · فُتح في ${fmtDate(p.open_date, lang)}${p.closed ? ` · أُغلق في ${fmtDate(p.closed, lang)}` : ''}` : `${v(p.product_code)} · opened ${fmtDate(p.open_date, lang)}${p.closed ? ` · closed ${fmtDate(p.closed, lang)}` : ''}`}
            style={p.closed ? { textDecoration: 'line-through', color: 'var(--muted)' } : undefined}>{v(p.product_code)}</span>)}
        </div></section>
        <div className="grid g-3">{Object.entries(d.series).map(([k, pts]) => <Small key={k} pts={pts} title={measureLabel(k, lang)} caseMonths={caseMonths} />)}</div>
        </>)}
        <div className={ui2 ? 'stack' : 'grid g-1-1'}>
          {(!ui2 || ctab === 'cases') && <Sheet title={t('history')} flush meta={d.cases.length}>
            {d.cases.length ? <div style={{ overflowX: 'auto' }}><table className="t"><thead><tr><th>{t('col_month')}</th><th>{t('col_concern')}</th><th>{t('col_expl')}</th><th>{ar ? 'نطاق التغيّر' : 'Scope of the change'}</th><th>{ar ? 'الخطوة المقترحة' : 'Suggested step'}</th>{recorded && <th>{ar ? 'الوضع والنتيجة المسجّلة' : 'Status and recorded outcome'}</th>}<th>{t('col_case')}</th></tr></thead>
              <tbody>{d.cases.slice().sort((a, b) => a.data_month.localeCompare(b.data_month)).map((k) => (
                <tr key={k.case_id}><td className="num">{fmtMonth(k.data_month, lang)}</td><td><Concern c={k.concern} /></td>
                  <td><Expl e={k.primary_explanation} /></td>
                  <td className="small">{k.scope && k.scope !== 'n/a' ? <span className="chip">{v(k.scope)}</span> : <span className="muted">{ar ? 'لا ينطبق' : 'Not applicable'}</span>}</td>
                  <td className="small">{tx(k.action_title)}<div className="muted">{chosenBy(k)}</div></td>{recorded && <td className="small">{recordedCell(k.case_id)}</td>}<td><Link className="tag link" to={`/cases/${k.case_id}`}>{k.case_id}</Link></td></tr>))}</tbody></table></div>
              : <Empty title={t('no_case')} />}
          </Sheet>}
          {(!ui2 || ctab === 'cases') && recorded && Object.keys(recorded).length > 0 && <Sheet title={ar ? 'القرارات والإجراءات لكل حالة' : 'Decisions and actions per case'} flush meta={Object.keys(recorded).length}>
            <div className="trail">{Object.values(recorded).map((k) => <Trail key={k.case_id} k={k} ar={ar} v={v} tx={tx} chosenBy={chosenBy} />)}</div>
            <p className="small muted" style={{ padding: '0 16px 12px' }}>{ar ? 'القيم المسجّلة كما هي، دون أي حساب جديد. بيانات اصطناعية.' : 'The recorded values as stored; nothing is recalculated. Synthetic data.'}</p>
          </Sheet>}
          {(!ui2 || ctab === 'messages') && <Sheet title={t('all_interactions')} flush meta={d.interactions.length}>
            <div style={{ padding: '0 16px 6px', maxHeight: 420, overflow: 'auto' }}>
              {d.interactions.map((x) => (
                <div key={x.event_id} className="int"><div className="txt" lang="ar">{x.text_ar}</div>
                  <div className="meta"><span className="tag">{x.event_id}</span><span className="num">{fmtDate(x.date, lang)}</span><span>{v(x.type)}</span><span><b>{intentLabel(x.intent, lang)}</b></span>
                    {x.other_bank_reference && <span className="flag">{ar ? 'يذكر بنكاً أو مزوداً آخر' : 'mentions another bank or provider'}</span>}</div></div>))}
              {!d.interactions.length && <Empty title="-" />}
            </div>
          </Sheet>}
        </div>
        {(!ui2 || ctab === 'data') && <details className="sheet dr" style={{ borderTop: '1px solid var(--rule)' }} open={ui2 || undefined}>
          <summary>{t('monthly')} · {d.monthly.length}</summary>
          <div className="tablewrap" style={{ maxHeight: 420 }}>
            <table className="t"><thead><tr>{Object.keys(d.monthly[0] || {}).map((k) => <th key={k} className={k === 'month' ? '' : 'r'}>{k === 'month' ? '' : measureLabel(k, lang)}</th>)}</tr></thead>
              <tbody>{d.monthly.slice().reverse().map((r) => <tr key={String(r.month)}>{Object.entries(r).map(([k, v]) =>
                <td key={k} className={k === 'month' ? 'num' : 'r num'}>{k === 'month' ? fmtMonth(String(v), lang) : typeof v === 'number' ? (Math.abs(v) >= 1000 ? fmtSAR(v, lang) : fmtNum(v, 2)) : '-'}</td>)}</tr>)}</tbody></table>
          </div>
        </details>}
      </div>
    </div>
  )
}
