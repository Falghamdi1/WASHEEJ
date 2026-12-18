// The live simulation lab (/api/live): any compatible SYNTHETIC dataset replayed record by record. Everything shown comes
// from the lab's own engine state and event stream; nothing here is computed for display only.
import { useEffect, useMemo, useRef, useState } from 'react'
import { ChevronsRight, FastForward, FileUp, FlaskConical, Pause, Play, RotateCcw, SkipForward, StepForward } from 'lucide-react'
import { fmtDate, fmtMonth, fmtNum, fmtSAR, get, post } from '../api'
import { useT } from '../i18n'
import { measure } from '../plain'
import { usePlatform } from '../platform'
import { axisStyle, Chart, Concern, Empty, Sheet } from '../ui'

type Ev = { seq: number; type: string; sim_date: string; data_date: string | null; severity: string; message: string; customer_id: string | null; case_id: string | null; data: Record<string, any> }
type Report = { name: string; layout: string; compatible: boolean; errors: string[]; warnings: string[]; fixes: string[]; sources: Record<string, number | null>; summary: Record<string, any>; has_answer_key: boolean }
type St = {
  loaded: boolean; running: boolean; unit: 'record' | 'day'; rate: number; error?: string | null
  dataset?: string; status?: string; today?: string; next_record_day?: string | null; start?: string; end?: string; position?: number; total?: number
  records_total?: number; by_source?: Record<string, number>; by_source_total?: Record<string, number>; customers_affected?: number; customers?: number
  records_per_second?: number; stats?: Record<string, number>; report?: Report
  // Stage 7: present only while WASHEEJ_MODEL_E2=V2G; a label and dates, never a number
  model_e2?: { applicable: boolean | null; reason?: { en: string; ar: string }; status?: string; label: { en: string; ar: string }; warnings: { customer_id: string; data_month: string }[] }
}
type Ds = { name: string; layout: string; compatible: boolean | null; reason?: string; customers?: number; months?: number; first_month?: string; last_month?: string; interactions?: number | null; coverage?: boolean; raw_feeds?: Record<string, number>; granularity?: string; has_answer_key: boolean; imported?: boolean }

const PACES: [string, string, 'record' | 'day', number][] = [['2 records/s', '2 سجل/ث', 'record', 2], ['20 records/s', '20 سجل/ث', 'record', 20], ['1 day/s', 'يوم/ث', 'day', 1],
  ['7 days/s', '7 أيام/ث', 'day', 7], ['30 days/s', '30 يوماً/ث', 'day', 30], ['Max', 'أقصى', 'day', 0]]
const GRAIN: Record<string, string> = { 'raw event feeds + monthly summaries': 'تغذيات أحداث خام + ملخصات شهرية', 'monthly summaries + interactions': 'ملخصات شهرية + رسائل' }
const SOURCES: Record<string, [string, string]> = {
  interaction: ['Messages and notes', 'الرسائل والملاحظات'], closure: ['Product closures', 'إغلاق المنتجات'], transaction: ['Transactions', 'المعاملات'],
  balance: ['End-of-day balances', 'أرصدة نهاية اليوم'], payroll: ['Payroll files', 'ملفات الرواتب'], facility: ['Facility events', 'أحداث التسهيلات'],
  monthly: ['Monthly summaries', 'الملخصات الشهرية'],
}
const FILTERS = ['all', 'records', 'detection', 'cases', 'dq'] as const
const kindOf = (t: string) => t.startsWith('record.') ? 'records' : t.startsWith('case.') || t === 'concern.assessed' || t === 'recommendation.generated' ? 'cases'
  : t.startsWith('dq.') ? 'dq' : t.startsWith('sim.') ? 'sim' : 'detection'

function useLabStream() {
  const [state, setState] = useState<St | null>(null)
  const [events, setEvents] = useState<Ev[]>([])
  const pending = useRef<Ev[]>([])
  useEffect(() => {
    const es = new EventSource('/api/live/stream?after=0')
    es.addEventListener('reset', () => { pending.current = []; setEvents([]) })
    es.addEventListener('lab', (m) => pending.current.push(JSON.parse((m as MessageEvent).data)))
    es.addEventListener('state', (m) => setState(JSON.parse((m as MessageEvent).data)))
    const t = window.setInterval(() => {
      if (!pending.current.length) return
      const b = pending.current; pending.current = []
      setEvents((p) => { const n = p.concat(b); return n.length > 800 ? n.slice(n.length - 800) : n })
    }, 250)
    return () => { es.close(); window.clearInterval(t) }
  }, [])
  return { state, setState, events }
}

export default function LiveLab() {
  const { lang } = useT()
  const ar = lang === 'ar'
  const L = (en: string, a: string) => (ar ? a : en)
  const { me, can } = usePlatform()
  const { state, setState, events } = useLabStream()
  const [datasets, setDatasets] = useState<Ds[]>([])
  const [pick, setPick] = useState('')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [raw, setRaw] = useState(true)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [refused, setRefused] = useState<Report | null>(null)
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>('all')
  const [cid, setCid] = useState<string | null>(null)
  const loadList = () => get<{ datasets: Ds[]; loaded: string | null }>('/api/live/datasets').then((d) => { setDatasets(d.datasets); setPick((p) => p || d.loaded || d.datasets.find((x) => x.compatible !== false)?.name || '') }).catch((e) => setErr(String(e)))
  useEffect(() => { loadList() }, [])
  useEffect(() => { if (state?.dataset) setPick(state.dataset) }, [state?.dataset])

  const control = async (body: Record<string, unknown>) => {
    setBusy(true); setErr(null); setRefused(null)
    try { setState(await post<St>('/api/live/control', body)) } catch (e) {
      const m = String(e).match(/^Error: (\d+) (.*)$/s)
      if (m && m[1] === '422') { try { setRefused(JSON.parse(m[2]).report) } catch { setErr(String(e)) } } else setErr(String(e))
    } finally { setBusy(false) }
  }
  const s = state?.stats || {}
  const loaded = !!state?.loaded
  const done = state?.status === 'completed'
  const running = !!state?.running
  const pct = state?.total ? Math.round(((state.position || 0) / state.total) * 1000) / 10 : 0
  const ds = datasets.find((d) => d.name === pick)
  const shown = useMemo(() => events.filter((e) => filter === 'all' || kindOf(e.type) === filter).slice(-300).reverse(), [events, filter])
  const activity = useMemo(() => events.filter((e) => ['detection.finished', 'detection.candidate', 'case.created', 'case.updated', 'case.suppressed', 'case.no_current_detection'].includes(e.type)).slice(-40).reverse(), [events])
  const showEval = done && (!me || can('evaluation'))

  return (
    <div className="page lab">
      <div className="page-head"><div>
        <h1><FlaskConical size={20} /> {L('Live simulation lab', 'مختبر المحاكاة الحية')}</h1>
        <div className="sub">{L('Replays a synthetic dataset record by record in arrival order. The existing monthly detector runs when a month\'s data is complete. A simulation: not a bank feed, and separate from your case list.',
          'يعيد تشغيل بيانات اصطناعية سجلاً بسجل بترتيب وصولها. يعمل كاشف وشيج الشهري الحالي عند اكتمال بيانات الشهر. محاكاة وليست اتصالاً ببنك، ومنفصلة عن قائمة حالاتك.')}</div>
      </div></div>

      <section className="sheet lab-controls" aria-label={L('Simulation controls', 'أدوات التحكم')}><div className="bd">
        <div className="lab-row">
          <label className="f lab-ds">{L('Dataset', 'مجموعة البيانات')}
            <select value={pick} onChange={(e) => setPick(e.target.value)}>
              {datasets.map((d) => <option key={d.name} value={d.name} disabled={d.compatible === false}>
                {d.name}{d.customers ? ` · ${d.customers} ${L('customers', 'عميل')} · ${d.months} ${L('months', 'شهراً')}` : ''}{d.compatible === false ? ` · ${L('not supported', 'غير مدعومة')}` : ''}</option>)}
            </select></label>
          <label className="f">{L('From (optional)', 'من (اختياري)')}<input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="f">{L('To (optional)', 'إلى (اختياري)')}<input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
          {ds?.raw_feeds && Object.keys(ds.raw_feeds).length > 0 && <label className="lab-check"><input type="checkbox" checked={raw} onChange={(e) => setRaw(e.target.checked)} />{L('Replay raw event feeds', 'إعادة تشغيل التغذيات الخام')}</label>}
          <button className="btn primary" disabled={busy || !pick} onClick={() => control({ action: 'load', dataset: pick, start: from || undefined, end: to || undefined, raw })}>
            {busy ? L('Checking and loading…', 'جارٍ الفحص والتحميل…') : L('Check and load', 'افحص وحمّل')}</button>
        </div>
        {ds && <p className="small muted lab-dsinfo">
          {ds.compatible === false ? ds.reason : <>{ar && ds.granularity ? GRAIN[ds.granularity] || ds.granularity : ds.granularity} · {fmtMonth(ds.first_month, lang)} – {fmtMonth(ds.last_month, lang)} · {L('messages', 'رسائل')}: {fmtNum(ds.interactions ?? 0)}
            {ds.raw_feeds && Object.keys(ds.raw_feeds).length > 0 && <> · {Object.entries(ds.raw_feeds).map(([k, n]) => `${k} ${fmtNum(n)}`).join(' · ')}</>}
            {' · '}{ds.coverage ? L('feed coverage recorded', 'تغطية التغذية مسجلة') : L('feed coverage not recorded', 'تغطية التغذية غير مسجلة')}
            {' · '}{ds.has_answer_key ? L('answer key kept apart for evaluation', 'مفتاح الإجابات محفوظ منفصلاً للتقييم') : L('no answer key', 'لا مفتاح إجابات')}</>}</p>}
        {refused && <div className="lab-refused" role="alert"><b>{L('This dataset cannot be replayed:', 'لا يمكن تشغيل هذه البيانات:')}</b><ul>{refused.errors.map((x) => <li key={x}>{x}</li>)}</ul></div>}
        {err && <p className="wf-error" role="alert">{err}</p>}

        {loaded && <div className="lab-transport">
          <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            <button className="btn primary" disabled={busy || done} onClick={() => control({ action: running ? 'pause' : 'start' })}>
              {running ? <Pause size={15} /> : <Play size={15} />}{running ? L('Pause', 'إيقاف مؤقت') : (state?.position ? L('Resume', 'استئناف') : L('Start', 'ابدأ'))}</button>
            <button className="btn" disabled={busy || done || running} onClick={() => control({ action: 'step', unit: 'record' })} title={L('Process exactly one record', 'معالجة سجل واحد فقط')}><StepForward size={15} />{L('One record', 'سجل واحد')}</button>
            <button className="btn" disabled={busy || done || running} onClick={() => control({ action: 'step', unit: 'day' })}><SkipForward size={15} />{L('One day', 'يوم واحد')}</button>
            <button className="btn" disabled={busy || done || running} onClick={() => control({ action: 'step', unit: 'month' })}><ChevronsRight size={15} />{L('To next detection', 'حتى الكشف التالي')}</button>
            <button className="btn" disabled={busy || done || running} onClick={() => control({ action: 'run_all' })}><FastForward size={15} />{L('Run to the end', 'حتى النهاية')}</button>
            <button className="btn ghost" disabled={busy} onClick={() => control({ action: 'reset' })}><RotateCcw size={15} />{L('Reset', 'إعادة الضبط')}</button>
          </div>
          <div className="seg" role="group" aria-label={L('Speed', 'السرعة')}>{PACES.map(([en, a, unit, rate]) =>
            <button key={en} className={state?.unit === unit && state?.rate === rate ? 'on' : ''} onClick={() => control({ action: 'speed', unit, rate })}>{L(en, a)}</button>)}</div>
        </div>}
      </div></section>

      {!loaded ? <Empty title={L('Choose a dataset and load it to start.', 'اختر مجموعة بيانات وحمّلها للبدء.')} /> : <>
        <div className="lab-status">
          <div><span className="lbl">{L('Simulated time', 'الوقت المحاكى')}</span><b className="num">{fmtDate(state?.today, lang)}</b></div>
          <div><span className="lbl">{L('Status', 'الحالة')}</span><b>{({ ready: L('Ready', 'جاهز'), running: L('Running', 'يعمل'), paused: L('Paused', 'متوقف'), completed: L('Completed', 'اكتمل'), error: L('Stopped by an error', 'توقف بسبب خطأ') } as Record<string, string>)[state?.status || ''] || state?.status}</b></div>
          <div className="lab-progress"><span className="lbl">{L('Processed', 'تمت معالجته')} {fmtNum(s.records_processed)} / {fmtNum(state?.records_total)} {L('records', 'سجل')} · {pct}%</span>
            <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${pct}%` }} /></div></div>
          <div><span className="lbl">{L('Speed', 'السرعة')}</span><b className="num">{fmtNum(state?.records_per_second)} {L('rec/s', 'سجل/ث')}</b></div>
        </div>
        {state?.error && <p className="wf-error" role="alert">{state.error}</p>}
        {state?.model_e2 && state.model_e2.applicable === false && <p className="note">{L('After-onset model (V2-G): not applicable here', 'نموذج ما بعد بدء التراجع (V2-G): لا ينطبق هنا')} · <span dir="auto">{state.model_e2.reason && (ar ? state.model_e2.reason.ar : state.model_e2.reason.en)}</span></p>}

        <div className="lab-ledger">
          {([['Records processed', 'سجلات عولجت', s.records_processed], ['Customers affected', 'عملاء تأثروا', state?.customers_affected], ['Detection runs', 'مرات الكشف', s.detection_runs],
            ['New alerts', 'تنبيهات جديدة', s.candidates], ['Cases opened', 'حالات فُتحت', s.cases_open], ['Cases updated', 'حالات حُدّثت', s.cases_updated],
            ['Level raised / lowered', 'مستوى ارتفع / انخفض', `${fmtNum(s.level_raised)} / ${fmtNum(s.level_lowered)}`], ['Inconclusive', 'غير حاسمة', s.cases_inconclusive],
            ['No case needed', 'لا تحتاج حالة', s.cases_suppressed], ['No current detection', 'لا كشف حالي', s.no_current_detection],
            ['Data-quality notes', 'ملاحظات جودة البيانات', s.dq_warnings], ['Processing errors', 'أخطاء المعالجة', s.processing_errors]] as [string, string, any][]).map(([en, a, v]) =>
            <div key={en}><span>{L(en, a)}</span><b className="num">{typeof v === 'string' ? v : fmtNum(v)}</b></div>)}
        </div>
        <p className="small muted lab-sources">{Object.entries(state?.by_source_total || {}).filter(([k]) => k !== 'close').map(([k, n]) =>
          `${SOURCES[k] ? L(SOURCES[k][0], SOURCES[k][1]) : k}: ${fmtNum(state?.by_source?.[k] || 0)} / ${fmtNum(n)}`).join(' · ')}</p>

        <div className="grid lab-grid">
          <Sheet flush title={L('Event stream', 'تدفق الأحداث')} meta={<div className="seg">{FILTERS.map((f) => <button key={f} className={filter === f ? 'on' : ''} onClick={() => setFilter(f)}>
            {({ all: L('All', 'الكل'), records: L('Records', 'السجلات'), detection: L('Detection', 'الكشف'), cases: L('Cases', 'الحالات'), dq: L('Data quality', 'جودة البيانات') })[f]}</button>)}</div>}>
            <div className="lab-feed" role="log" aria-live="off">{shown.length ? <table className="t lab-table"><thead><tr>
              <th>{L('Time', 'الوقت')}</th><th>{L('Customer', 'العميل')}</th><th>{L('What arrived or happened', 'ما وصل أو حدث')}</th><th>{L('Effect', 'الأثر')}</th></tr></thead>
              <tbody>{shown.map((e) => <tr key={e.seq} className={`sev-${e.severity}`}>
                <td className="num small">{fmtDate(e.sim_date, lang)}{e.data_date && e.data_date !== e.sim_date && <div className="muted">{L('about', 'عن')} {fmtDate(e.data_date, lang)}</div>}</td>
                <td>{e.customer_id ? <button className="linkish" onClick={() => setCid(e.customer_id)}>{e.customer_id}</button> : <span className="muted">-</span>}</td>
                <td><span className={`kind k-${kindOf(e.type)}`}>{label(e.type, ar)}</span> <span dir="auto">{say(e, ar)}</span>{e.data.source && <span className="small muted"> · {e.data.source}</span>}</td>
                <td className="small">{effect(e, ar)}</td></tr>)}</tbody></table> : <Empty title={L('Nothing processed yet.', 'لم يُعالج شيء بعد.')} />}</div>
          </Sheet>
          <div className="stack">
            <Sheet title={L('Detection activity', 'نشاط الكشف')}>{activity.length ? <ul className="lab-activity">{activity.map((e) => <li key={e.seq} className={`sev-${e.severity}`}>
              <span className="num small muted">{fmtMonth(e.data_date, lang)}</span> <b>{label(e.type, ar)}</b> {e.customer_id && <button className="linkish" onClick={() => setCid(e.customer_id)}>{e.customer_id}</button>} <span dir="auto">{say(e, ar)}</span></li>)}</ul>
              : <p className="muted small">{L('No detection run yet: the first runs once a whole month of data has arrived.', 'لم يعمل الكشف بعد: يعمل أول مرة عند وصول بيانات شهر كامل.')}</p>}</Sheet>
            <Customer cid={cid} setCid={setCid} version={`${s.detection_runs}-${Math.floor((state?.position || 0) / 2000)}`} ar={ar} lang={lang} />
          </div>
        </div>
        <ReportBox r={state?.report} ar={ar} />
        {showEval && <Evaluation ar={ar} />}
        {done && me && !can('evaluation') && <p className="small muted">{L('Comparing with the answer key needs the evaluation permission (analyst).', 'المقارنة بمفتاح الإجابات تتطلب صلاحية التقييم (المحلل).')}</p>}
      </>}
      <Import ar={ar} onDone={loadList} />
    </div>
  )
}

const LABELS: Record<string, [string, string]> = {
  'record.interaction': ['Message', 'رسالة'], 'record.transaction': ['Transaction', 'معاملة'], 'record.balance': ['Balance', 'رصيد'], 'record.payroll': ['Payroll file', 'ملف رواتب'],
  'record.facility': ['Facility', 'تسهيل'], 'record.product_closed': ['Product closed', 'إغلاق منتج'], 'record.monthly': ['Monthly row', 'صف شهري'], 'record.snapshot': ['Monthly summaries', 'ملخصات شهرية'],
  'record.batch': ['Batch', 'دفعة'], 'detection.started': ['Detection started', 'بدء الكشف'], 'detection.finished': ['Detection finished', 'انتهاء الكشف'], 'baseline.updated': ['Baselines', 'خطوط الأساس'],
  'detection.candidate': ['New alert', 'تنبيه جديد'], 'investigation.started': ['Investigation', 'تحقيق'], 'investigation.hypotheses': ['Causes weighed', 'موازنة الأسباب'],
  'investigation.contradiction': ['Evidence against', 'دليل معاكس'], 'gate.checked': ['Evidence gate', 'فحص الأدلة'], 'concern.assessed': ['Level set', 'تحديد المستوى'],
  'case.created': ['Case opened', 'فتح حالة'], 'case.updated': ['Case updated', 'تحديث حالة'], 'case.suppressed': ['No case', 'بلا حالة'], 'case.no_current_detection': ['No current detection', 'لا كشف حالي'],
  'recommendation.generated': ['Suggested step', 'خطوة مقترحة'], 'dq.missing_month': ['Feed missing', 'تغذية مفقودة'], 'dq.coverage_unknown': ['Coverage unknown', 'تغطية غير معروفة'],
  'dq.processing_error': ['Set aside', 'استُبعد'], 'sim.reset': ['Ready', 'جاهز'], 'sim.running': ['Running', 'يعمل'], 'sim.paused': ['Paused', 'توقف'], 'sim.completed': ['Completed', 'اكتمل'], 'sim.error': ['Stopped', 'توقف'],
}
const label = (t: string, ar: boolean) => (LABELS[t] ? LABELS[t][ar ? 1 : 0] : t)
const LEVEL_AR: Record<string, string> = { normal: 'طبيعي', contextual_change: 'تغير له سبب معتاد', monitor: 'مراقبة', early_warning: 'إنذار مبكر', high_priority: 'أولوية عالية', inconclusive: 'غير حاسم' }
const LEVEL_EN: Record<string, string> = { normal: 'Normal', contextual_change: 'Contextual change', monitor: 'Monitor', early_warning: 'Early warning', high_priority: 'High priority', inconclusive: 'Inconclusive' }
const lvl = (c: string, ar: boolean) => (ar ? LEVEL_AR : LEVEL_EN)[c] || c

// Arabic sentences are built from the event's own data; English uses the engine's sentence.
function say(e: Ev, ar: boolean): string {
  if (!ar) return e.message
  const d = e.data
  switch (e.type) {
    case 'record.interaction': return `رسالة من العميل (${d.event_type ?? ''})${d.other_bank_reference ? '؛ تذكر بنكاً أو مزوداً آخر' : ''}.`
    case 'record.transaction': return `${d.direction === 'in' ? 'وارد' : 'صادر'} ${fmtNum(d.amount, 2)} ريال (${d.flow}).`
    case 'record.balance': return `رصيد نهاية اليوم ${fmtNum(d.amount, 2)} ريال.`
    case 'record.payroll': return `ملف رواتب: ${d.effect?.beneficiaries} موظفاً، ${fmtNum(d.amount, 2)} ريال.`
    case 'record.facility': return `حدث تسهيل: ${d.event}.`
    case 'record.product_closed': return `أُغلق المنتج ${d.product}.`
    case 'record.monthly': return `وصل الملخص الشهري لشهر ${fmtMonth(d.month, 'ar')}${d.status !== 'received' ? ' (لم يصل)' : ''}${d.unknown?.length ? `؛ غير معروف: ${d.unknown.length}` : ''}.`
    case 'record.snapshot': return `وصلت الملخصات الشهرية لـ${d.rows} عميلاً.`
    case 'record.batch': return `وصل ${fmtNum(d.rows)} سجلاً من ${d.source} لـ${d.customers} عميلاً${d.top_payer_moved ? `؛ تغيرت حصة أكبر دافع بعشر نقاط أو أكثر لدى ${d.top_payer_moved}` : ''}.`
    case 'detection.started': return `بدء الكشف الشهري لشهر ${fmtMonth(d.month, 'ar')} على ${d.customers} عميلاً، بما وصل حتى اليوم فقط.`
    case 'detection.finished': return `انتهى الكشف: ${d.new_alerts} تنبيهاً جديداً؛ ${d.no_condition_met} عميلاً لم يستوفوا أي شرط كشف.`
    case 'baseline.updated': return `قورنت ${d.series_checked} قيمة شهرية بالمعتاد؛ ${d.below_range} دون المعتاد؛ ${d.too_little_history} بتاريخ غير كافٍ.`
    case 'case.updated': return `أدلة جديدة: المستوى من ${lvl(d.from, true)} إلى ${lvl(d.to, true)}.`
    case 'case.no_current_detection': return `لا شرط كشف هذا الشهر${d.below?.length ? `؛ ما زال دون المعتاد: ${d.below.length} مقياس` : '؛ الأرقام ضمن المتوقع'}. الحالة كما هي، والقرار للمدير.`
    case 'case.created': return `فُتحت حالة (${lvl(d.concern, true)}).`
    case 'case.suppressed': return d.concern === 'inconclusive' ? 'أدلة غير كافية لأي اتجاه؛ لا حالة الآن.' : 'لا حاجة لحالة؛ محفوظ للتقييم.'
    case 'concern.assessed': return `حُدد المستوى: ${lvl(d.concern, true)}.`
    case 'dq.missing_month': return `لم تصل تغذية الشهر (${d.status}): تُعامل كمجهولة لا صفراً.`
    case 'dq.coverage_unknown': return 'اكتمال التغذية غير مسجل في هذه البيانات: الصفر المسجل يُعامل كصفر فعلي.'
    default: return e.message
  }
}

function effect(e: Ev, ar: boolean): string {
  const f = e.data.effect
  if (e.type === 'record.transaction' && f) {
    const share = f.top_payer_share == null ? '-' : `${Math.round(f.top_payer_share * 100)}%`
    const was = f.top_payer_share_before == null ? '' : ` (${ar ? 'كان' : 'was'} ${Math.round(f.top_payer_share_before * 100)}%)`
    return ar ? `وارد الشهر ${fmtSAR(f.money_in_month_to_date, 'ar')}؛ حصة أكبر دافع ${share}${was}` : `Money in this month ${fmtSAR(f.money_in_month_to_date)}; top payer ${share}${was}`
  }
  if (e.type === 'record.balance' && f) return f.change == null ? '' : `${ar ? 'التغير' : 'change'} ${f.change > 0 ? '+' : ''}${fmtSAR(f.change, ar ? 'ar' : 'en')}`
  if (e.type === 'record.payroll' && f?.employees_change) return `${ar ? 'الموظفون' : 'employees'} ${f.employees_change > 0 ? '+' : ''}${f.employees_change}`
  if (e.type === 'record.interaction' && f) return `${ar ? 'رسائل' : 'messages'} ${f.interactions}${f.other_bank_mentions ? ` · ${ar ? 'ذكر بنك آخر' : 'other bank'} ${f.other_bank_mentions}` : ''}`
  if (e.type === 'record.monthly') {
    const ch = Object.entries(e.data.change_vs_previous_pct || {}).filter(([, v]) => v != null && Math.abs(v as number) >= 10)
    return ch.map(([k, v]) => `${measure(k, ar ? 'ar' : 'en')} ${(v as number) > 0 ? '+' : ''}${v}%`).join(' · ')
  }
  if (e.type === 'case.updated') return `${lvl(e.data.from, ar)} → ${lvl(e.data.to, ar)}`
  if (e.type === 'concern.assessed') return lvl(e.data.concern, ar)
  return ''
}

type Cust = { customer_id: string; company_name: string | null; sector: string; state: Record<string, any> | null; thread: { case_id: string; concern: string } | null
  timeline: { month: string; below: string[]; alert: string | null; concern: string | null; enough_history: boolean }[]
  series: { measure: string; points: { month: string; value: number | null; expected: number | null; lower: number | null }[] }[]
  cases: { case_id: string; month: string; status: string; concern: string; verdict: string; headline: string; action: string; gate: boolean | null; primary: string | null
    evidence_for: { id: string; text: string }[]; evidence_against: { id: string; text: string }[]; unknowns: string[] }[]
  model_e2?: { label: { en: string; ar: string }; data_months: string[] } }

function Customer({ cid, setCid, version, ar, lang }: { cid: string | null; setCid: (c: string | null) => void; version: string; ar: boolean; lang: 'en' | 'ar' }) {
  const L = (en: string, a: string) => (ar ? a : en)
  const [list, setList] = useState<{ customer_id: string; company_name: string | null; concern: string | null }[]>([])
  const [c, setC] = useState<Cust | null>(null)
  const [m, setM] = useState('')
  useEffect(() => { get<{ customers: typeof list }>('/api/live/customers').then((d) => setList(d.customers)).catch(() => {}) }, [version])
  useEffect(() => { if (cid) get<Cust>(`/api/live/customers/${cid}`).then((d) => { setC(d); setM((x) => x && d.series.some((s) => s.measure === x) ? x : d.series[0]?.measure || '') }).catch(() => setC(null)) }, [cid, version])
  const ser = c?.series.find((s) => s.measure === m)
  const opt = ser && {
    grid: { left: 52, right: 10, top: 24, bottom: 24 }, legend: { top: 0, textStyle: { fontSize: 11 } }, tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: ser.points.map((p) => fmtMonth(p.month, lang)), ...axisStyle },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { formatter: (v: number) => fmtSAR(v, lang) } },
    series: [{ name: L('Actual', 'الفعلي'), type: 'line', data: ser.points.map((p) => p.value), symbolSize: 4, lineStyle: { width: 2 } },
      { name: L('Expected', 'المتوقع'), type: 'line', data: ser.points.map((p) => p.expected), lineStyle: { type: 'dashed' }, symbol: 'none' },
      { name: L('Lower bound', 'الحد الأدنى'), type: 'line', data: ser.points.map((p) => p.lower), lineStyle: { type: 'dotted', opacity: .6 }, symbol: 'none' }],
  }
  const st = c?.state
  return (
    <Sheet title={L('Customer evolution', 'تطور العميل')} meta={<select aria-label={L('Customer', 'العميل')} value={cid || ''} onChange={(e) => setCid(e.target.value || null)}>
      <option value="">{L('Choose a customer…', 'اختر عميلاً…')}</option>
      {list.map((x) => <option key={x.customer_id} value={x.customer_id}>{x.customer_id}{x.company_name ? ` · ${x.company_name}` : ''}{x.concern ? ` · ${lvl(x.concern, ar)}` : ''}</option>)}</select>}>
      {!c ? <p className="muted small">{L('Choose a customer, or click one in the stream.', 'اختر عميلاً، أو انقر عليه في التدفق.')}</p> : <div className="lab-cust">
        <p><b dir="auto">{c.company_name || c.customer_id}</b> <span className="muted small">{c.customer_id} · {c.sector}</span> {c.thread && <Concern c={c.thread.concern} />}</p>
        {c.model_e2 && <p className="note" dir="auto">{ar ? c.model_e2.label.ar : c.model_e2.label.en} <span className="muted">({c.model_e2.data_months.map((m) => fmtMonth(m, lang)).join(', ')})</span></p>}
        {st && <dl className="facts lab-state">
          {st.mtd_month && <><dt>{L('Money in, month to date', 'الوارد منذ بداية الشهر')}</dt><dd className="num">{fmtSAR(st.mtd_in, lang)} ({st.mtd_month})</dd></>}
          {st.top_payer_share != null && <><dt>{L("Top payer's share", 'حصة أكبر دافع')}</dt><dd className="num">{Math.round(st.top_payer_share * 100)}%</dd></>}
          {st.balance != null && <><dt>{L('Latest balance', 'آخر رصيد')}</dt><dd className="num">{fmtSAR(st.balance, lang)} · {fmtDate(st.balance_date, lang)}</dd></>}
          {st.payroll && <><dt>{L('Latest payroll file', 'آخر ملف رواتب')}</dt><dd className="num">{st.payroll.beneficiaries} {L('employees', 'موظفاً')} · {fmtSAR(st.payroll.amount, lang)}</dd></>}
          <dt>{L('Messages', 'الرسائل')}</dt><dd className="num">{st.interactions}{st.other_bank_mentions ? ` · ${L('other bank mentioned', 'ذكر بنك آخر')} ${st.other_bank_mentions}` : ''}</dd>
          <dt>{L('Monthly summaries', 'الملخصات الشهرية')}</dt><dd className="num">{st.months_received} {L('received', 'وصلت')}{st.months_missing ? ` · ${st.months_missing} ${L('not received (unknown)', 'لم تصل (مجهولة)')}` : ''}</dd>
        </dl>}
        {c.series.length > 0 && <>
          <div className="seg lab-measures">{c.series.map((s) => <button key={s.measure} className={m === s.measure ? 'on' : ''} onClick={() => setM(s.measure)}>{measure(s.measure, lang)}</button>)}</div>
          {opt && <Chart option={opt} height={190} />}
        </>}
        {c.timeline.length > 0 && <details><summary className="small">{L('Assessment at each detection run', 'التقييم في كل مرة كشف')} ({c.timeline.length})</summary>
          <table className="t small"><tbody>{c.timeline.slice().reverse().map((t) => <tr key={t.month}><td className="num">{fmtMonth(t.month, lang)}</td>
            <td>{!t.enough_history ? <span className="muted">{L('too little history to judge', 'تاريخ غير كافٍ للحكم')}</span> : t.below.length ? `${L('below normal', 'دون المعتاد')}: ${t.below.map((x) => measure(x, lang)).join(ar ? '، ' : ', ')}` : <span className="muted">{L('within expected range', 'ضمن المتوقع')}</span>}</td>
            <td>{t.concern ? <Concern c={t.concern} /> : <span className="muted small">{L('no alert', 'لا تنبيه')}</span>}</td></tr>)}</tbody></table></details>}
        {c.cases.slice().reverse().slice(0, 2).map((k) => <div key={k.case_id} className="lab-case">
          <p><b>{fmtMonth(k.month, lang)}</b> <Concern c={k.concern} /> <span className="small muted">{k.verdict} · {L('evidence gate', 'فحص الأدلة')}: {k.gate ? L('passed', 'اجتاز') : L('blocked', 'حُجب')}</span></p>
          <p className="small" dir="auto">{k.headline}</p>
          {k.evidence_for.length > 0 && <><h4>{L('Supporting evidence', 'أدلة داعمة')}</h4><ul className="small">{k.evidence_for.slice(0, 3).map((x) => <li key={x.id} dir="auto">{x.text}</li>)}</ul></>}
          {k.evidence_against.length > 0 && <><h4>{L('Pointing the other way', 'ما يشير في الاتجاه الآخر')}</h4><ul className="small">{k.evidence_against.slice(0, 2).map((x) => <li key={x.id} dir="auto">{x.text}</li>)}</ul></>}
          {k.unknowns.length > 0 && <><h4>{L('Not known', 'غير معروف')}</h4><ul className="small">{k.unknowns.slice(0, 2).map((x) => <li key={x} dir="auto">{x}</li>)}</ul></>}
          <p className="small"><b>{L('Suggested step', 'الخطوة المقترحة')}:</b> <span dir="auto">{k.action}</span> · {L('the manager decides', 'القرار للمدير')}</p>
        </div>)}
      </div>}
    </Sheet>
  )
}

function ReportBox({ r, ar }: { r?: Report; ar: boolean }) {
  if (!r) return null
  const L = (en: string, a: string) => (ar ? a : en)
  return (
    <details className="sheet lab-report"><summary>{L('Dataset check', 'فحص البيانات')}: {r.name} · {r.summary?.granularity} · {r.warnings.length} {L('notes', 'ملاحظات')}, {r.fixes.length} {L('corrections', 'تصحيحات')}</summary>
      <div className="bd">
        <p className="small">{Object.entries(r.sources).map(([k, v]) => `${k}: ${v == null ? '-' : fmtNum(v)}`).join(' · ')}</p>
        {r.fixes.length > 0 && <><h4>{L('Corrections made (never a fill with zero)', 'تصحيحات أُجريت (دون تعويض بصفر)')}</h4><ul className="small">{r.fixes.map((x) => <li key={x}>{x}</li>)}</ul></>}
        {r.warnings.length > 0 && <><h4>{L('Notes', 'ملاحظات')}</h4><ul className="small">{r.warnings.map((x) => <li key={x}>{x}</li>)}</ul></>}
      </div>
    </details>
  )
}

function Evaluation({ ar }: { ar: boolean }) {
  const L = (en: string, a: string) => (ar ? a : en)
  const [r, setR] = useState<Record<string, any> | null>(null)
  const [busy, setBusy] = useState(false)
  const run = async () => { setBusy(true); try { setR(await get('/api/live/evaluation')) } finally { setBusy(false) } }
  const pc = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(v * 1000) / 10}%`)
  return (
    <Sheet title={L('Evaluation against the answer key', 'التقييم مقابل مفتاح الإجابات')}>
      <p className="small muted">{L('Done only now, after the replay: the answer key was never available to the engine.', 'يتم الآن فقط بعد انتهاء التشغيل: لم يكن مفتاح الإجابات متاحاً للمحرك.')}</p>
      {!r ? <button className="btn" disabled={busy} onClick={run}>{busy ? L('Scoring…', 'جارٍ الحساب…') : L('Compare with the answer key', 'قارن بمفتاح الإجابات')}</button>
        : !r.answer_key ? <p>{r.note}</p> : <div className="lab-ledger">
          {([['Customers', 'العملاء', r.customers], ['Customers who declined', 'عملاء تراجعوا', r.decline_customers], ['Healthy customers', 'عملاء أصحاء', r.healthy_customers],
            ['Decliners warned in time', 'إنذار في الوقت للمتراجعين', pc(r.decline_warned_in_time)], ['Decliners with any warning', 'متراجعون بأي إنذار', pc(r.decline_any_warning)],
            ['Healthy with a manager case', 'أصحاء بحالة للمدير', pc(r.healthy_with_rm_case)], ['Healthy with a warning', 'أصحاء بإنذار', pc(r.healthy_with_warning)],
            ['Warnings that were right', 'إنذارات صحيحة', pc(r.warning_precision)], ['Inconclusive cases', 'حالات غير حاسمة', r.inconclusive_cases]] as [string, string, any][]).map(([en, a, v]) =>
            <div key={en}><span>{L(en, a)}</span><b className="num">{typeof v === 'number' ? fmtNum(v) : v}</b></div>)}
        </div>}
      {r?.answer_key && <p className="small muted">{L('Synthetic data. Not banking accuracy.', 'بيانات اصطناعية. ليست دقة مصرفية فعلية.')}</p>}
    </Sheet>
  )
}

function Import({ ar, onDone }: { ar: boolean; onDone: () => void }) {
  const L = (en: string, a: string) => (ar ? a : en)
  const [name, setName] = useState('')
  const [files, setFiles] = useState<Record<string, File>>({})
  const [res, setRes] = useState<{ ok: boolean; dataset?: string; report?: Report; error?: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const send = async () => {
    setBusy(true); setRes(null)
    try {
      const texts: Record<string, string> = {}
      for (const [k, f] of Object.entries(files)) texts[k] = await f.text()
      const r = await fetch('/api/live/import', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, files: texts }) })
      const d = await r.json().catch(() => ({}))
      setRes(r.ok ? d : { ok: false, report: d.report, error: d.detail || `${r.status}` })
      if (r.ok) onDone()
    } finally { setBusy(false) }
  }
  return (
    <details className="sheet lab-import"><summary><FileUp size={15} /> {L('Import a dataset (CSV)', 'استيراد بيانات (CSV)')}</summary>
      <div className="bd">
        <p className="small muted">{L('customers.csv and monthly.csv are required; events, products and coverage are optional. Checked before anything is saved; saved as a new dataset only. Synthetic data only: never real customer data.',
          'ملفا العملاء والملخص الشهري مطلوبان؛ والرسائل والمنتجات والتغطية اختيارية. تُفحص قبل الحفظ وتُحفظ كمجموعة جديدة فقط. بيانات اصطناعية فقط وليست بيانات عملاء حقيقية.')}</p>
        <div className="lab-row">
          <label className="f">{L('Name', 'الاسم')}<input value={name} onChange={(e) => setName(e.target.value.toLowerCase())} placeholder="my_test" pattern="[a-z0-9_]{1,40}" /></label>
          {['customers', 'monthly', 'events', 'products', 'coverage'].map((k) => <label key={k} className="f">{k}.csv<input type="file" accept=".csv,text/csv" onChange={(e) => {
            const f = e.target.files?.[0]; setFiles((x) => { const n = { ...x }; if (f) n[k] = f; else delete n[k]; return n })
          }} /></label>)}
          <button className="btn" disabled={busy || !name || !files.customers || !files.monthly} onClick={send}>{busy ? L('Checking…', 'جارٍ الفحص…') : L('Check and import', 'افحص واستورد')}</button>
        </div>
        {res && (res.ok ? <p className="small">{L('Imported as', 'استُورد باسم')} <b>{res.dataset}</b>. {L('Choose it above.', 'اختره من الأعلى.')}</p>
          : <div className="lab-refused" role="alert"><b>{L('Not imported', 'لم يُستورد')}: {res.error}</b>{res.report && <ul>{res.report.errors.map((x) => <li key={x}>{x}</li>)}</ul>}</div>)}
      </div>
    </details>
  )
}
