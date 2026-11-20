import { Link, useNavigate } from 'react-router-dom'
import { RadioTower } from 'lucide-react'
import { fmtDate, fmtMonth, fmtNum, fmtSAR, type CaseRow, type EngineEvent, type Stats } from '../api'
import { SECTOR, useT, type Key } from '../i18n'
import { useSim } from '../sim'
import { axisStyle, Chart, Concern, CONCERN_COLOR, CONCERN_ORDER, Empty, EventRow, Expl, Sheet, Skel, SkelRows, useData } from '../ui'

type OverviewData = {
  today: string; stats: Stats; customers: number; cases: number; by_concern?: Record<string, number>; customer_concern?: Record<string, number>
  trend?: Record<string, number | string>[]; sector_concern?: Record<string, number | string>[]; attention?: CaseRow[]
  explanations?: Record<string, number>; activity?: { month: string; actual: number | null; expected: number | null }[]
  recent_events?: EngineEvent[]; unmonitored_customers?: number
}

export default function Overview() {
  const { t, lang } = useT()
  const { state } = useSim()
  const nav = useNavigate()
  const { data, loading } = useData<OverviewData>('/api/overview')
  const cc = data?.customer_concern || {}
  const withCase = Object.values(cc).reduce((a, b) => a + b, 0)
  const noCase = Math.max((data?.customers || 0) - withCase, 0)
  const split = [...CONCERN_ORDER.map((c) => ({ c, n: cc[c] || 0 })), { c: 'normal', n: noCase }]
  const warn = (cc.high_priority || 0) + (cc.early_warning || 0)
  const months = (data?.trend || []).map((r) => String(r.month))
  const trendOpt = {
    grid: { left: 36, right: 12, top: 16, bottom: 24 },
    xAxis: { type: 'category', data: months.map((m) => fmtMonth(m, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', minInterval: 1, ...axisStyle },
    series: [...CONCERN_ORDER].reverse().map((c) => ({
      name: t(c as Key), type: 'bar', stack: 'c', barMaxWidth: 22, itemStyle: { color: CONCERN_COLOR[c] },
      data: (data?.trend || []).map((r) => (r[c] as number) || 0),
    })),
    legend: { show: false },
  }
  const act = data?.activity || []
  const actOpt = {
    grid: { left: 52, right: 12, top: 16, bottom: 24 },
    xAxis: { type: 'category', data: act.map((a) => fmtMonth(a.month, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => fmtSAR(v) } },
    series: [
      { name: t('expected'), type: 'line', data: act.map((a) => a.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.5 } },
      { name: t('actual'), type: 'line', data: act.map((a) => a.actual), symbol: 'circle', symbolSize: 4, lineStyle: { color: '#0f172a', width: 2 }, itemStyle: { color: '#0f172a' } },
    ],
  }
  const sectorRows = data?.sector_concern || []
  const maxCell = Math.max(1, ...sectorRows.flatMap((r) => CONCERN_ORDER.map((c) => (r[c] as number) || 0)))
  const ex = Object.entries(data?.explanations || {}).sort((a, b) => b[1] - a[1])
  const exMax = Math.max(1, ...ex.map((e) => e[1]))
  const s = data?.stats
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{t('ov_title')} · {fmtDate(data?.today || state?.today, lang)}</h1>
          <div className="sub">{t('ov_sub')}</div>
        </div>
        <div className="right"><button className="btn primary" onClick={() => nav('/live')}><RadioTower size={15} />{t('start_sim')}</button></div>
      </div>

      <div className="stack">
        <div className="ledger" aria-label="Portfolio figures">
          <div><div className="k">{t('customers')}</div><div className="v">{loading ? <Skel h={24} w={60} /> : fmtNum(data?.customers)}<small>{t('monitored')} {fmtNum(s?.customers_monitored)}</small></div></div>
          <div><div className="k">{t('warnings')}</div><div className="v" style={{ color: warn ? 'var(--c-high)' : undefined }}>{fmtNum(warn)}</div></div>
          <div><div className="k">{t('open_cases')}</div><div className="v">{fmtNum(s?.cases_open)}</div></div>
          <div><div className="k">{t('suppressed')}</div><div className="v">{fmtNum(s?.cases_suppressed)}<small>{t('inconclusive')} {fmtNum(s?.cases_inconclusive)}</small></div></div>
          <div><div className="k">{t('records')}</div><div className="v">{fmtNum(s?.records_processed)}</div></div>
          <div><div className="k">{t('dq')}</div><div className="v">{fmtNum(s?.dq_warnings)}</div></div>
        </div>

        <Sheet title={t('portfolio_split')} meta={`${fmtNum(data?.customers)} ${t('customers')}`}>
          <div className="cbar" role="img" aria-label={t('portfolio_split')}>
            {split.map(({ c, n }) => <i key={c} title={`${c === 'normal' ? t('no_case') : t(c as Key)}: ${n}`} style={{ flexGrow: n, background: CONCERN_COLOR[c] }} />)}
          </div>
          <div className="legend">
            {split.map(({ c, n }) => <span key={c}><i style={{ background: CONCERN_COLOR[c] }} />{c === 'normal' ? t('no_case') : t(c as Key)} <b className="num">{n}</b></span>)}
          </div>
        </Sheet>

        <div className="grid g-2-1">
          <div className="stack">
            <Sheet title={t('trend')}>{loading ? <Skel h={220} /> : months.length ? <Chart option={trendOpt} height={230} /> : <Empty title={t('attention_empty')} />}</Sheet>
            <Sheet title={t('activity')} meta={`SAR · ${t('actual')} / ${t('expected')}`}>{act.length ? <Chart option={actOpt} height={200} /> : <Skel h={200} />}</Sheet>
          </div>
          <Sheet title={t('attention')} meta={fmtNum(data?.attention?.length)} flush>
            {loading ? <SkelRows n={7} /> : (data?.attention || []).length === 0 ? <Empty title={t('attention_empty')} /> :
              <div>
                {(data?.attention || []).map((c) => (
                  <Link key={c.case_id} to={`/cases/${c.case_id}`} className="attn" style={{ display: 'block', padding: '10px 16px', borderBottom: '1px solid var(--rule-2)', color: 'inherit' }}>
                    <div className="row" style={{ justifyContent: 'space-between', gap: 8 }}>
                      <Concern c={c.concern} />
                      <span className="small muted num">{fmtMonth(c.data_month, lang)} · SAR {fmtSAR(c.priority_sar)}</span>
                    </div>
                    <div style={{ marginTop: 6, fontWeight: 600 }} className="ar">{c.company_name}</div>
                    <div className="small muted"><span className="num">{c.customer_id}</span> · {(SECTOR[c.sector] || [c.sector, c.sector])[lang === 'ar' ? 1 : 0]} · <Expl e={c.primary_explanation} /></div>
                  </Link>
                ))}
              </div>}
          </Sheet>
        </div>

        <div className="grid g-3">
          <Sheet title={t('sectors')} flush>
            <table className="t">
              <thead><tr><th>{t('sector')}</th>{CONCERN_ORDER.map((c) => <th key={c} className="r" title={t(c as Key)}><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: CONCERN_COLOR[c] }} /></th>)}</tr></thead>
              <tbody>
                {sectorRows.map((r) => (
                  <tr key={String(r.sector)}>
                    <td>{(SECTOR[String(r.sector)] || [r.sector, r.sector])[lang === 'ar' ? 1 : 0]}</td>
                    {CONCERN_ORDER.map((c) => {
                      const v = (r[c] as number) || 0
                      return <td key={c} className="r num" style={{ background: v ? `color-mix(in srgb, ${CONCERN_COLOR[c]} ${18 + 60 * v / maxCell}%, white)` : undefined }}>{v || ''}</td>
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            {!sectorRows.length && <Empty title={t('attention_empty')} />}
          </Sheet>
          <Sheet title={t('explanations')}>
            <div className="bars">
              {ex.map(([k, v]) => (
                <div className="bar" key={k}><span className="nm"><Expl e={k} /></span>
                  <div className="track"><div className="fill" style={{ width: `${100 * v / exMax}%`, background: '#5b6b80' }} /></div>
                  <span className="st num">{v}</span></div>
              ))}
              {!ex.length && <Empty title={t('attention_empty')} />}
            </div>
          </Sheet>
          <Sheet title={t('recent')} flush meta={<Link to="/live">{t('nav_live')}</Link>}>
            <div className="feed" style={{ maxHeight: 340 }}>{(data?.recent_events || []).map((e) => <EventRow key={e.seq} e={e} compact />)}</div>
          </Sheet>
        </div>
      </div>
    </div>
  )
}
