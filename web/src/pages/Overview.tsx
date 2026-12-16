import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ChevronRight, FolderOpen, Play, RadioTower, UserCheck, X } from 'lucide-react'
import { fmtDate, fmtMoney, fmtMonth, fmtNum, fmtSAR, type CaseRow, type EngineEvent, type Stats } from '../api'
import { useT, type Key } from '../i18n'
import { trigger } from '../plain'
import { useSim } from '../sim'
import { usePlatform } from '../platform'
import { useUiV2 } from '../uiv2'
import OverviewExtras from '../v3/OverviewExtras'
import Scenarios from '../v3/Scenarios'
import { axisStyle, Chart, Concern, CONCERN_COLOR, CONCERN_ORDER, Empty, EventRow, Expl, Sheet, Skel, SkelRows, useData } from '../ui'

type OverviewData = {
  today: string; stats: Stats; customers: number; cases: number; by_concern?: Record<string, number>; customer_concern?: Record<string, number>
  trend?: Record<string, number | string>[]; attention?: CaseRow[]; attention_total?: number
  explanations?: Record<string, number>; activity?: { month: string; actual: number | null; expected: number | null }[]
  recent_events?: EngineEvent[]
}
// which Cases view each level opens
const VIEW_OF: Record<string, string> = { high_priority: 'review', early_warning: 'review', monitor: 'watching', inconclusive: 'quiet', contextual_change: 'quiet' }

export default function Overview() {
  const { t, lang } = useT()
  const { state, control } = useSim()
  const ar = lang === 'ar'
  const [guide, setGuide] = useState(() => { try { return localStorage.getItem('wj.guide') !== 'off' } catch { return true } })
  const hideGuide = () => { setGuide(false); try { localStorage.setItem('wj.guide', 'off') } catch { /* */ } }
  const nav = useNavigate()
  const ui2 = useUiV2()
  const { can } = usePlatform()
  const { data, loading } = useData<OverviewData>('/api/overview')
  const cc = data?.customer_concern || {}
  const withCase = Object.values(cc).reduce((a, b) => a + b, 0)
  const noCase = Math.max((data?.customers || 0) - withCase, 0)
  const high = cc.high_priority || 0, early = cc.early_warning || 0, watch = cc.monitor || 0
  const quiet = (cc.inconclusive || 0) + (cc.contextual_change || 0)
  const review = high + early
  const dq = data?.stats?.dq_warnings || 0
  const levels = [...CONCERN_ORDER.map((c) => ({ c, n: cc[c] || 0 })), { c: 'normal', n: noCase }]
  const lvMax = Math.max(1, ...levels.map((l) => l.n))

  const months = (data?.trend || []).map((r) => String(r.month))
  const trendOpt = {
    grid: { left: 32, right: 8, top: 12, bottom: 24 },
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
    grid: { left: 52, right: 12, top: 12, bottom: 24 },
    xAxis: { type: 'category', data: act.map((a) => fmtMonth(a.month, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => fmtSAR(v, lang) } },
    series: [
      { name: t('expected'), type: 'line', data: act.map((a) => a.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.5 } },
      { name: t('actual'), type: 'line', data: act.map((a) => a.actual), symbol: 'circle', symbolSize: 4, lineStyle: { color: '#0f172a', width: 2 }, itemStyle: { color: '#0f172a' } },
    ],
  }
  const ex = Object.entries(data?.explanations || {}).sort((a, b) => b[1] - a[1])
  const exMax = Math.max(1, ...ex.map((e) => e[1]))
  const date = fmtDate(data?.today || state?.today, lang)

  const whySheet = (
            <Sheet title={ar ? 'لماذا تتغيّر الحسابات' : 'Why accounts are changing'} meta={ar ? 'التفسير الأرجح لكل حالة' : 'most likely explanation per case'}>
              <div className="bars stacked">
                {ex.map(([k, v]) => (
                  <div className="bar" key={k}><span className="nm"><Expl e={k} /></span>
                    <div className="track"><div className="fill" style={{ width: `${(100 * v) / exMax}%`, background: k === 'migration_to_other_provider' ? '#a3241a' : '#8796ab' }} /></div>
                    <span className="st num">{v}</span></div>
                ))}
                {!ex.length && <Empty title={t('attention_empty')} />}
              </div>
            </Sheet>
  )
  const secondary = (
    <>
        <div className="grid g-2-1">
          <Sheet title={t('trend')}>
            {loading ? <Skel h={220} /> : months.length ? <Chart option={trendOpt} height={240} /> : <Empty title={t('attention_empty')} />}
            <div className="legend">{CONCERN_ORDER.map((c) => <span key={c}><i style={{ background: CONCERN_COLOR[c] }} />{t(c as Key)}</span>)}</div>
          </Sheet>
          <Sheet title={t('recent')} flush meta={<Link to="/live">{t('nav_live')}</Link>}>
            <div className="feed" style={{ maxHeight: 300 }}>{(data?.recent_events || []).length ? (data?.recent_events || []).map((e) => <EventRow key={e.seq} e={e} compact />) : <Empty title={t('feed_empty')} />}</div>
          </Sheet>
        </div>

        <Sheet title={t('activity')} meta={<span className="legend" style={{ marginTop: 0 }}><span><i style={{ background: '#0f172a' }} />{t('actual')}</span><span><i style={{ background: '#2f6fde' }} />{t('expected')}</span><span>{ar ? 'ريال' : 'SAR'}</span></span>}>
          {act.length ? <Chart option={actOpt} height={210} /> : <Skel h={200} />}
        </Sheet>
    </>
  )
  return (
    <div className="page">
      {/* ------------------------------------------------ the briefing is the heading */}
      <header className="brief">
        <div>
          {loading ? <><Skel h={34} w="60%" /><div style={{ height: 12 }} /><Skel h={16} w="80%" /></> : review > 0 ? <>
            <h1>{ar ? <><em className="num">{fmtNum(review)}</em> عميلاً بحاجة إلى مراجعتك</> : <><em className="num">{fmtNum(review)}</em> customers need your review</>}</h1>
            <p>{ar
              ? <><b>{high}</b> منها عالية الأولوية و<b>{early}</b> إنذار مبكر. يُتابَع <b>{watch}</b> آخرون، و<b>{quiet}</b> تغيّراً له سبب طبيعي أو أدلته غير كافية، و<b>{noCase}</b> عميلاً بلا أي تغيّر. حتى {date} (تاريخ محاكى){dq ? `، مع ${dq} تنبيه جودة بيانات` : ''}.</>
              : <><b>{high}</b> are high priority and <b>{early}</b> are early warnings. <b>{watch}</b> more are being watched, <b>{quiet}</b> changes had a normal reason or too little evidence, and <b>{noCase}</b> customers show no change. As of {date}, simulated{dq ? `, with ${dq} data-quality warning${dq > 1 ? 's' : ''}` : ''}.</>}</p>
          </> : <>
            <h1>{ar ? 'لا يوجد عملاء بحاجة إلى مراجعة بعد' : 'No customers need review yet'}</h1>
            <p>{ar ? `حتى ${date}. شغّل المحاكاة ليعالج وشيج نشاط العملاء شهراً بعد شهر.` : `As of ${date}. Press Play and WASHEEJ will process customer activity month by month.`}</p>
          </>}
        </div>
        <div className="brief-actions">
          {review > 0 && <Link className="btn primary" to="/cases">{ar ? 'افتح قائمة المراجعة' : 'Open the review queue'}<ArrowRight size={15} className="flip" /></Link>}
          <button className={`btn${review > 0 ? '' : ' primary'}`} onClick={() => nav(ui2 ? '/monitoring/live' : '/live')}><RadioTower size={15} />{t('start_sim')}</button>
        </div>
      </header>

      {guide && !ui2 && (
        <section className="guide" aria-label={ar ? 'كيف تستخدم وشيج' : 'How to use WASHEEJ'}>
          <div><span className="gi"><Play size={15} /></span><div><b>{ar ? 'شغّل المحاكاة' : 'Run the simulation'}</b>
            <span className="small muted">{ar ? 'يعالج وشيج نشاط العملاء يوماً بيوم ويفتح حالات عند ظهور مؤشرات.' : 'WASHEEJ processes customer activity day by day and opens cases when signs appear.'}</span>
            <div style={{ marginTop: 8 }}><button className="btn sm" onClick={() => { control({ action: 'start' }); nav('/live') }}><Play size={13} />{ar ? 'تشغيل' : 'Play'}</button></div></div></div>
          <div><span className="gi"><FolderOpen size={15} /></span><div><b>{ar ? 'افتح حالة' : 'Open a case'}</b>
            <span className="small muted">{ar ? 'كل حالة تقول ما الذي تغيّر، ولماذا، وما قد يفسره أيضاً.' : 'Each case says what changed, why we think so, and what else could explain it.'}</span></div></div>
          <div><span className="gi"><UserCheck size={15} /></span><div><b>{ar ? 'قرّر أنت' : 'You decide'}</b>
            <span className="small muted">{ar ? 'اعتمد الخطوة المقترحة أو غيّرها أو ارفضها. لا يُتصل بالعميل تلقائياً.' : 'Approve the suggested step, change it, or dismiss it. Nothing contacts the customer automatically.'}</span></div></div>
          <div><button className="btn ghost sm" onClick={hideGuide} aria-label={ar ? 'إخفاء الدليل' : 'Hide guide'}><X size={15} /></button></div>
        </section>)}

      <div className="stack">
        {ui2 && <Scenarios />}
        <div className="grid g-2-1">
          {/* ------------------------------------------------ the queue */}
          <Sheet title={ar ? 'الأهم أولاً' : 'Most urgent first'} meta={ar ? 'حسب المستوى ثم النقص المرجّح' : 'by level, then weighted shortfall'} flush>
            {loading ? <SkelRows n={8} /> : (data?.attention || []).length === 0 ? <Empty title={t('attention_empty')} /> : <>
              <div className="queue">
                {(data?.attention || []).slice(0, ui2 ? 5 : undefined).map((c) => (
                  <Link key={c.case_id} to={`/cases/${c.case_id}`} className="qrow">
                    <div className="who"><Concern c={c.concern} /><span className="co" dir="rtl">{c.company_name}</span></div>
                    <div className="amt">{c.shortfall_sar
                      ? <><b className="num">{fmtMoney(c.shortfall_sar, lang)}</b><span>{ar ? 'دون المتوقع' : 'below expected'}</span></>
                      : <><b className="num">{fmtMoney(c.priority_sar, lang)}</b><span>{ar ? 'الأولوية' : 'priority'}</span></>}</div>
                    <ChevronRight size={16} className="go flip" aria-hidden />
                    <div className="why"><b>{trigger(c.trigger, lang)}</b> · <Expl e={c.primary_explanation} /> · <span className="num">{fmtMonth(c.data_month, lang)}</span></div>
                  </Link>))}
              </div>
              <div className="sheet-foot"><span className="muted">{ar ? `أعلى ${Math.min((data?.attention || []).length, ui2 ? 5 : 99)} من ${data?.attention_total ?? (data?.attention || []).length}` : `Top ${Math.min((data?.attention || []).length, ui2 ? 5 : 99)} of ${data?.attention_total ?? (data?.attention || []).length}`}</span>
                <Link to="/cases">{ar ? 'كل الحالات التي تحتاج مراجعة' : 'All cases that need review'}</Link></div>
            </>}
          </Sheet>

          <div className="stack">
            {/* ------------------------------------------------ where the portfolio stands */}
            <Sheet title={ar ? 'وضع المحفظة' : 'Where the portfolio stands'} meta={`${fmtNum(data?.customers)} ${t('customers')}`}>
              {loading ? <SkelRows n={6} /> : <nav className="lv" aria-label={ar ? 'العملاء حسب المستوى' : 'Customers by level'}>
                {levels.map(({ c, n }, i) => (
                  <div key={c} style={{ display: 'contents' }}>
                    {i === 5 && <hr />}
                    <Link to={c === 'normal' ? '/customers' : `/cases?view=${VIEW_OF[c]}`}>
                      <span className="nm"><i style={{ background: CONCERN_COLOR[c] }} />{c === 'normal' ? (ar ? 'بلا تغيّر' : 'No change') : t(c as Key)}</span>
                      <span className="tr"><i style={{ width: `${(100 * n) / lvMax}%`, background: CONCERN_COLOR[c] }} /></span>
                      <span className="n num">{n}</span>
                    </Link>
                  </div>))}
              </nav>}
            </Sheet>
            {!ui2 && whySheet}
          </div>
        </div>

        {!ui2 && secondary}
        {ui2 && (
          <details className="more">
            <summary>{ar ? 'مزيد من التفاصيل' : 'More detail'} <span className="muted">{ar ? 'التفسيرات، الاتجاه، النشاط' : 'explanations, trend, activity'}</span></summary>
            <div className="stack">
              <p className="small ov-links"><Link to="/monitoring/trends">{ar ? 'اتجاهات النشاط' : 'Trends over time'}</Link><Link to="/monitoring/live">{ar ? 'المحاكاة الحية' : 'Live simulation'}</Link>{can('scenario_lab') && <Link to="/monitoring/scenarios">{ar ? 'تحليل السيناريوهات' : 'Scenario analysis'}</Link>}{can('evaluation') && <Link to="/monitoring/evaluation">{ar ? 'أداء الكشف' : 'Detection performance'}</Link>}</p>
              {whySheet}{secondary}</div>
          </details>)}
        {ui2 && <OverviewExtras />}
      </div>
    </div>
  )
}
