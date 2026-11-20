import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FolderOpen, Play, RadioTower, UserCheck, X } from 'lucide-react'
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
  const { state, control } = useSim()
  const ar = lang === 'ar'
  const [guide, setGuide] = useState(() => { try { return localStorage.getItem('wj.guide') !== 'off' } catch { return true } })
  const hideGuide = () => { setGuide(false); try { localStorage.setItem('wj.guide', 'off') } catch { /* */ } }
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
        {!guide && <div className="right"><button className="btn primary" onClick={() => nav('/live')}><RadioTower size={15} />{t('start_sim')}</button></div>}
      </div>

      <div className="stack">
        {guide && (
          <section className="guide" aria-label={ar ? 'كيف تستخدم وشيج' : 'How to use WASHEEJ'}>
            <div><span className="gi"><Play size={15} /></span><div><b>{ar ? 'شغّل المحاكاة' : 'Run the simulation'}</b>
              <span className="small muted">{ar ? 'يعالج وشيج نشاط العملاء يوماً بيوم ويفتح حالات عند ظهور مؤشرات.' : 'WASHEEJ processes customer activity day by day and opens cases when signs appear.'}</span>
              <div style={{ marginTop: 8 }}><button className="btn sm primary" onClick={() => { control({ action: 'start' }); nav('/live') }}><Play size={13} />{ar ? 'تشغيل' : 'Play'}</button></div></div></div>
            <div><span className="gi"><FolderOpen size={15} /></span><div><b>{ar ? 'افتح حالة' : 'Open a case'}</b>
              <span className="small muted">{ar ? 'كل حالة تقول ما الذي تغيّر، ولماذا، وما قد يفسره أيضاً.' : 'Each case says what changed, why we think so, and what else could explain it.'}</span>
              <div style={{ marginTop: 8 }}><Link className="btn sm" to="/cases">{ar ? 'الحالات' : 'Go to cases'}</Link></div></div></div>
            <div><span className="gi"><UserCheck size={15} /></span><div><b>{ar ? 'قرّر أنت' : 'You decide'}</b>
              <span className="small muted">{ar ? 'اعتمد الخطوة المقترحة أو غيّرها أو ارفضها. لا يُتصل بالعميل تلقائياً.' : 'Approve the suggested step, change it, or dismiss it. Nothing contacts the customer automatically.'}</span></div></div>
            <div><button className="btn ghost sm" onClick={hideGuide} aria-label={ar ? 'إخفاء' : 'Hide guide'}><X size={15} /></button></div>
          </section>)}
        <div className="ledger" aria-label="Portfolio figures">
          <div><div className="k">{t('customers')}</div><div className="v">{loading ? <Skel h={24} w={60} /> : fmtNum(data?.customers)}</div></div>
          <div><div className="k">{t('warnings')}</div><div className="v" style={{ color: warn ? 'var(--c-high)' : undefined }}>{fmtNum(warn)}</div></div>
          <div><div className="k">{ar ? 'تحت المتابعة' : 'Watching'}</div><div className="v">{fmtNum(cc.monitor || 0)}</div></div>
          <div><div className="k">{t('suppressed')}</div><div className="v">{fmtNum((s?.cases_suppressed || 0) + (s?.cases_inconclusive || 0))}</div></div>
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
          <Sheet title={t('attention')} meta={<Link to="/cases">{ar ? 'كل الحالات' : 'All cases'}</Link>} flush>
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

        <div className="grid g-1-1">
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
