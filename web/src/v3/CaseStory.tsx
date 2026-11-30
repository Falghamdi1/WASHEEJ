// The case's story: why it matters (what happened, why, what next), the one chart tied to its figures, and the competing
// explanations. Every number comes from the server (washeej/api/story.py and the evidence); the sentences only frame them.
import { CircleHelp, Lightbulb, Minus, Plus } from 'lucide-react'
import { fmtMonth, fmtNum, fmtSAR } from '../api'
import { useT } from '../i18n'
import { EXPL_HELP, measure as measureName, stripIds } from '../plain'
import { EXPL } from '../i18n'
import { axisStyle, Chart, Expl } from '../ui'

export type Lead = { state: 'supported' | 'possible' | 'tie' | 'none'; rival: string | null }
export type Story = {
  expected_flat: boolean
  measure: string; unit: string; summed: boolean; window_from: string; window_to: string
  points: { month: string; actual: number | null; expected: number | null; lower: number | null; in_window: boolean }[]
  window: { actual_total: number; expected_total: number; change_pct: number; months: number } | null
  employees: { now: number; usual: number; change_pct: number; recorded: number | null; now_month: string; usual_from: string; usual_to: string; series: { month: string; employees: number | null }[] } | null
}
type Expl_ = { name: string; status: string; score: number; evidence_for: string[]; evidence_against: string[] }
type Ev = { evidence_id: string; text: string; available: boolean }

const range = (a: string, b: string, lang: 'en' | 'ar') => (lang === 'ar' ? `من ${fmtMonth(a, lang)} إلى ${fmtMonth(b, lang)}` : `${fmtMonth(a, lang)} to ${fmtMonth(b, lang)}`)

/** A money figure (or a monthly average for balances and logins), written with its unit. */
const amount = (s: Story, total: number, lang: 'en' | 'ar') => {
  const v = s.summed || !s.window ? total : total / s.window.months
  const n = s.unit === 'count' ? fmtNum(Math.round(v)) : fmtSAR(v, lang)
  return s.unit === 'count' ? n : lang === 'ar' ? `${n} ريال` : `SAR ${n}`
}

export function whatHappened(s: Story, lang: 'en' | 'ar'): string {
  const ar = lang === 'ar'
  const w = s.window
  const name = measureName(s.measure, lang)
  if (!w) return ar ? `رُصد تغيّر في ${name}.` : `A change was detected in ${name.toLowerCase()}.`
  const dir = w.change_pct < 0
  const pc = fmtNum(Math.abs(w.change_pct), 1)
  const first = ar
    ? `${name} ${range(s.window_from, s.window_to, lang)}: ${dir ? 'أقل' : 'أعلى'} من المتوقع بنسبة %${pc}.`
    : `${name} was ${pc}% ${dir ? 'below' : 'above'} what we expected, ${range(s.window_from, s.window_to, lang)}.`
  const e = s.employees
  if (!e || e.now >= e.usual) return first
  return `${first} ${ar ? `وتغطي الرواتب ${e.now} موظفاً بدلاً من ${e.usual} المعتادين.` : `Payroll now covers ${e.now} employees instead of the usual ${e.usual}.`}`
}

const WHY: Record<string, [string, string]> = {
  migration_to_other_provider: ['Part of this customer’s banking may be moving elsewhere. The evidence points that way; it does not prove why.', 'قد يكون جزء من تعامل العميل المصرفي ينتقل إلى جهة أخرى. الأدلة تشير إلى ذلك ولا تثبت السبب.'],
  financial_distress: ['The business may be under financial strain, which affects what it needs from the bank and the risk the bank carries.', 'قد تكون المنشأة تحت ضغط مالي، ما يؤثر في احتياجها للبنك وفي المخاطر التي يتحملها.'],
  business_contraction: ['The business itself may be shrinking, so its banking activity falls with it.', 'قد يكون نشاط المنشأة نفسه ينكمش، فينخفض تعاملها المصرفي معه.'],
  operational_problem: ['The customer may be affected by service problems that the bank can fix.', 'قد يكون العميل متأثراً بمشكلات خدمة يستطيع البنك معالجتها.'],
  seasonal: ['This fits the usual seasonal pattern; acting on it could bother the customer for nothing.', 'يتفق هذا مع النمط الموسمي المعتاد؛ التصرف بناءً عليه قد يزعج العميل دون سبب.'],
  channel_migration: ['The activity moved between channels and stayed with this bank.', 'انتقل النشاط بين القنوات وبقي لدى البنك.'],
  temporary_disruption: ['It was a short dip that has recovered.', 'كان انخفاضاً قصيراً وتعافى.'],
  incomplete_data: ['Some data did not arrive, so the change may not be real.', 'لم تصل بعض البيانات، وقد لا يكون التغيّر حقيقياً.'],
  insufficient_evidence: ['Something changed, but the evidence does not yet say why. Watch before acting.', 'تغيّر شيء ما، لكن الأدلة لا تبين السبب بعد. تابع قبل التصرف.'],
}

/** The business meaning, said only as firmly as the evidence allows. */
export function whySentence(concern: string, primary: string, lead: Lead, lang: 'en' | 'ar'): string {
  const i = lang === 'ar' ? 1 : 0
  const name = (e: string) => (EXPL[e] ? EXPL[e][i] : e.replace(/_/g, ' '))
  if (lead.state === 'tie' && lead.rival) return i ? `تفسيران متقاربان: «${name(primary)}» و«${name(lead.rival)}». الأدلة لا ترجّح أياً منهما بعد.`
    : `Two explanations fit about equally: "${name(primary)}" and "${name(lead.rival)}". The evidence does not yet favour either.`
  if (concern === 'inconclusive' || lead.state === 'none') return WHY.insufficient_evidence[i]
  const text = (WHY[primary] || WHY.insufficient_evidence)[i]
  return lead.state === 'supported' ? text : `${text.split('. ')[0].replace(/\.$/, '')}.`
}

export function WhyItMatters({ story, concern, primary, lead, status, next, nextDetail }: { story: Story; concern: string; primary: string; lead: Lead; status?: string; next: string; nextDetail?: string }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  return (
    <section className="why3" aria-labelledby="why3-h">
      <h2 id="why3-h"><Lightbulb size={18} />{ar ? 'لماذا يهم' : 'Why it matters'}{status && <span className="why3-status">{status}</span>}</h2>
      <div className="why3-cols">
        <div><h3>{ar ? 'ما الذي حدث؟' : 'What happened?'}</h3><p>{whatHappened(story, lang)}</p></div>
        <div><h3>{ar ? 'لماذا يهم البنك؟' : 'Why should the bank care?'}</h3><p>{whySentence(concern, primary, lead, lang)}</p></div>
        <div className="why3-next"><h3>{ar ? 'ما الخطوة التالية؟' : 'What should happen next?'}</h3><p><b>{next}</b></p>{nextDetail && <p className="small">{nextDetail}</p>}</div>
      </div>
    </section>
  )
}

export function StoryPanel({ story }: { story: Story }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const L = (en: string, a: string) => (ar ? a : en)
  const w = story.window
  const e = story.employees
  const pts = story.points
  const money = (v: number) => (story.unit === 'count' ? fmtNum(Math.round(v)) : fmtSAR(v, lang))
  const wins = pts.filter((p) => p.in_window)
  // The chart is drawn left-to-right (in a right-to-left page SVG hides the last digit of the axis figures);
  // an Arabic figure with its unit is embedded right-to-left so it still reads correctly.
  const axis = (v: number) => (ar ? `‫${money(v)}‬` : money(v))
  const opt = {
    grid: { left: 8, right: 12, top: 12, bottom: 4, containLabel: true },
    tooltip: { trigger: 'axis', valueFormatter: (v: number) => (v == null ? '-' : axis(v)) },
    xAxis: { type: 'category', data: pts.map((p) => fmtMonth(p.month, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: axis } },
    series: [
      { name: L('Actual', 'الفعلي'), type: 'bar', barMaxWidth: 18, data: pts.map((p) => ({ value: p.actual, itemStyle: { color: p.in_window ? '#a3241a' : '#8ba0bb', borderRadius: [3, 3, 0, 0] } })) },
      { name: L('Expected', 'المتوقع'), type: 'line', data: pts.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#0a3a63', type: 'dashed', width: 2 }, itemStyle: { color: '#0a3a63' },
        markArea: wins.length ? { silent: true, itemStyle: { color: 'rgba(163,36,26,.07)' }, data: [[{ xAxis: fmtMonth(wins[0].month, lang) }, { xAxis: fmtMonth(wins[wins.length - 1].month, lang) }]] } : undefined },
    ],
  }
  const period = range(story.window_from, story.window_to, lang)
  const cls = w && w.change_pct < 0 ? 'neg' : ''
  return (
    <section className="sheet story3" aria-labelledby="story-h"><div className="bd">
      <h2 id="story-h">{measureName(story.measure, lang)}: {L('what changed against normal', 'ما تغيّر مقارنة بالمعتاد')}</h2>
      {w && <div className="story-stats">
        <div><span>{!story.summed ? L('Monthly average', 'المتوسط الشهري') : story.measure === 'payroll_amount' ? L('Paid', 'المدفوع') : story.measure === 'inflow_amount' ? L('Received', 'المستلم') : L('Actual', 'الفعلي')} · {period}</span><b className="num"><bdi>{amount(story, w.actual_total, lang)}</bdi></b></div>
        <div><span>{L('Expected for the same months', 'المتوقع للأشهر نفسها')}</span><b className="num"><bdi>{amount(story, w.expected_total, lang)}</bdi></b></div>
        <div><span>{L('Difference', 'الفرق')}</span><b className={`num ${cls}`}><bdi>{w.change_pct > 0 ? '+' : ''}{fmtNum(w.change_pct, 1)}%</bdi></b></div>
        {e && <div><span>{L('Employees paid', 'الموظفون المدفوعة رواتبهم')} · {fmtMonth(e.now_month, lang)}</span><b className={`num ${e.now < e.usual ? 'neg' : ''}`}>{e.now} <small>{L('usual', 'المعتاد')} {e.usual} ({range(e.usual_from, e.usual_to, lang)})</small></b></div>}
      </div>}
      <p className="story-legend" aria-hidden><span><i className="lg-actual" />{L('Actual', 'الفعلي')}</span><span><i className="lg-window" />{L('Months in this case', 'أشهر هذه الحالة')}</span><span><i className="lg-expected" />{L('Expected', 'المتوقع')}</span></p>
      <div dir="ltr"><Chart option={opt} height={250} /></div>
      <p className="small muted">{L('Expected means what this customer’s own history and its sector led us to expect.', 'المتوقع: ما رجّحه سجل العميل وقطاعه.')}
        {story.expected_flat && <> {L('In the case months the line is the monthly average of what was expected when the case was raised; earlier months show today’s estimate.', 'في أشهر الحالة يمثل الخط المتوسط الشهري لما كان متوقعاً عند رصدها؛ وما قبلها تقدير اليوم.')}</>}
        {e?.recorded != null && <> {L(`The company’s recorded headcount is ${e.recorded}.`, `عدد موظفي المنشأة المسجل ${e.recorded}.`)}</>}</p>
    </div></section>
  )
}

const STATE: Record<string, [string, string, string]> = {
  supported: ['Supported', 'مدعوم', 'ok'], possible: ['Possible', 'محتمل', 'maybe'], weakened: ['Weakened', 'ضعيف', 'weak'],
  'not supported': ['Not supported', 'غير مدعوم', 'weak'], insufficient: ['Not enough evidence', 'أدلة غير كافية', 'none'],
}

export function Explanations({ list, evidence, missing, primary, tx }: { list: Expl_[]; evidence: Ev[]; missing: string[]; primary: string; tx: (s: string | null | undefined) => string }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const L = (en: string, a: string) => (ar ? a : en)
  const text = new Map(evidence.filter((x) => x.available).map((x) => [x.evidence_id, stripIds(tx(x.text))]))
  const state = (x: Expl_) => (x.status === 'not supported' && x.evidence_against.length ? 'weakened' : x.status)
  const ORDER = ['supported', 'possible', 'weakened', 'not supported', 'insufficient']
  const sorted = [...list].sort((a, b) => Number(b.name === primary) - Number(a.name === primary) || ORDER.indexOf(state(a)) - ORDER.indexOf(state(b)) || b.score - a.score)
  const shown = sorted.filter((x) => x.evidence_for.length || x.evidence_against.length)
  const empty = sorted.filter((x) => !shown.includes(x))
  const items = (ids: string[], sign: 'for' | 'against') => ids.length
    ? <ul>{ids.map((id) => <li key={id} className={sign} dir="auto">{sign === 'for' ? <Plus size={12} /> : <Minus size={12} />}<span>{text.get(id) || id}</span></li>)}</ul>
    : <p className="muted small">{sign === 'for' ? L('Nothing supports it.', 'لا شيء يدعمه.') : L('Nothing found against it.', 'لم يُوجد ما يعارضه.')}</p>
  return (
    <section className="expl3" aria-labelledby="expl-h">
      <h2 id="expl-h">{L('Possible explanations', 'التفسيرات الممكنة')}</h2>
      <p className="small muted">{L('The same evidence is weighed for each. This is a balance of evidence, not a probability, and none is treated as fact.', 'يوزن الدليل نفسه لكل تفسير. هذا توازن أدلة لا احتمال، ولا يُعامل أي تفسير كحقيقة.')}</p>
      <div className="expl-grid">
        {shown.map((x) => {
          const st = state(x)
          return (
            <article key={x.name} className={`expl-card st-${STATE[st][2]}${x.name === primary ? ' is-lead' : ''}`}>
              <header><h3><Expl e={x.name} /></h3><span className={`expl-state ${STATE[st][2]}`}>{STATE[st][ar ? 1 : 0]}</span></header>
              <p className="meaning">{(EXPL_HELP[x.name] || ['', ''])[ar ? 1 : 0]}</p>
              <h4>{L('Supports it', 'يدعمه')}</h4>{items(x.evidence_for, 'for')}
              <h4>{L('Speaks against it', 'يعارضه')}</h4>{items(x.evidence_against, 'against')}
            </article>)
        })}
      </div>
      {empty.length > 0 && <p className="small muted expl-empty">{L('Checked, with no evidence either way:', 'فُحصت ولا دليل لها أو عليها:')} {empty.map((x, i) => <span key={x.name}>{i > 0 && (ar ? '، ' : ', ')}<Expl e={x.name} /></span>)}</p>}
      <div className="expl-missing">
        <h3><CircleHelp size={15} />{L('What we do not know yet', 'ما لا نعرفه بعد')}</h3>
        {missing.length ? <ul>{missing.map((m, i) => <li key={i} dir="auto">{tx(m)}</li>)}</ul> : <p className="muted small">{L('Nothing listed.', 'لا شيء مدرج.')}</p>}
      </div>
    </section>
  )
}
