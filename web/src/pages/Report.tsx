// Relationship-manager case report: an A4 document for one customer, in English or Arabic.
// Every figure comes from /api/cases/:id/report (detector results and gate-checked evidence); this page adds
// labels only. It is rendered outside the app shell so it prints cleanly and keeps no live connection open.
import { useEffect, useMemo, useState } from 'react'
import { ArrowLeft, Download, Printer } from 'lucide-react'
import { fmtDate, fmtMonth, fmtSAR, get } from '../api'
import { EXPL, SECTOR } from '../i18n'
import { EXPL_HELP, LEVEL_HELP, family, intent, measure, status as statusLabel, stripIds, trigger } from '../plain'
import { axisStyle, Chart } from '../ui'

type L = 'en' | 'ar'
type Ev = { evidence_id: string; tool: string; hypothesis: string; direction: string; strength: number; text: string }
type Rep = {
  label: string; case_id: string; fingerprint: string
  customer: { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; employees: number | null; revenue_band: string; onboard_date: string }
  summary: { concern: string; primary_explanation: string | null; breadth: number | null; families: string[]; suppressed: boolean; suppression_reason: string | null; headline: string; trigger: string; action_id: string; action_title: string; first_step: string | null }
  figures: { measure: string; label: string; actual_sar: number; expected_sar: number; change_pct: number; months_below: number; months_in_window: number }[]
  window: { start: string; end: string }; trigger_measure: string
  timeline: { measure: string; label: string; points: { month: string; actual: number | null; expected: number | null; lower: number | null; upper: number | null }[] }[]
  events: { date: string; kind: string; id: string | null; type?: string; text_ar?: string; intent?: string; other_bank_reference?: boolean; product?: string }[]
  evidence: { lead: string; supports: Ev[]; against: Ev[]; missing: string[] }
  explanations: { name: string; label: string; support: number; against: number; score: number; status: string }[]
  questions: Record<string, string>
  uncertainty: { confidence: string; history_months: number; months_not_received: string[]; calendar_events_in_window: string[]; missing: string[]; missing_information: string | null; why_this_level: string | null }
  recommendation: { action_id: string; action_title: string; steps: string[]; never: string[]; affected_products: string[]; eligibility_note: string }
  decision: { decided_at: string; decision: string; reason: string; final_action_id: string; rm_id: string; report_sha256: string } | null
  method: { data_cutoff: string; data_month: string; processed_on: string; detector: string; tier: string; corroborated_by: string[]; diagnosis_rule: string; verdict: string; level_rule: string | null; written_by: string; gate_passed: boolean; questions_checked: boolean; report_sha256: string }
}

const T = (en: string, ar: string) => ({ en, ar })
const S = {
  title: T('Relationship manager case report', 'تقرير حالة لمدير العلاقة'),
  internal: T('Internal: for the relationship manager, not for the customer.', 'داخلي: لمدير العلاقة، وليس للعميل.'),
  synthetic: T('SYNTHETIC DATA. Fictional customers, not STC Bank data.', 'بيانات اصطناعية. عملاء وهميون، وليست بيانات بنك STC.'),
  dataUpTo: T('Data up to', 'البيانات حتى'), prepared: T('Processed on', 'عولجت في'), caseId: T('Case', 'الحالة'),
  fingerprint: T('Fingerprint', 'البصمة'), rm: T('RM', 'مدير العلاقة'), sector: T('Sector', 'القطاع'), size: T('Size', 'الحجم'),
  employees: T('Employees', 'الموظفون'), customerSince: T('Customer since', 'عميل منذ'),
  level: T('Concern level', 'مستوى القلق'), likely: T('Most likely explanation', 'التفسير الأرجح'), next: T('Suggested next step', 'الخطوة المقترحة'),
  youDecide: T('The relationship manager decides. Nothing has been sent to the customer.', 'القرار لمدير العلاقة. لم يُرسل أي شيء إلى العميل.'),
  noAction: T('No action needed', 'لا يلزم إجراء'),
  s1: T('1. What changed', '1. ما الذي تغيّر'), s2: T('2. Timeline', '2. الخط الزمني'), s3: T('3. Evidence', '3. الأدلة'),
  s4: T('4. Explanations considered', '4. التفسيرات المدروسة'), s5: T('5. Investigation findings', '5. نتائج التحقيق'),
  s6: T('6. Uncertainty and missing information', '6. عدم اليقين والمعلومات الناقصة'), s7: T('7. Recommended actions', '7. الإجراءات المقترحة'),
  s8: T('8. Decision record', '8. سجل القرار'), s9: T('9. Method and provenance', '9. المنهجية والمصدر'),
  measure: T('Measure', 'المقياس'), actual: T('Actual', 'الفعلي'), expected: T('Expected', 'المتوقع'), change: T('Change', 'التغيّر'),
  below: T('Months below range', 'أشهر تحت النطاق'), windowLbl: T('Case window', 'فترة الحالة'),
  figNote: T('Totals over the case window. Expected = what this customer\'s own history and its sector predicted.',
    'المجاميع خلال فترة الحالة. المتوقع = ما تنبأ به سجل العميل وقطاعه.'),
  chartNote: T('Solid: actual. Dashed: expected. Band: normal range. Shaded: the case window. Monthly figures up to the data cut-off only.',
    'المتصل: الفعلي. المتقطع: المتوقع. الظل الفاتح: النطاق الطبيعي. المظلل: فترة الحالة. أرقام شهرية حتى تاريخ قطع البيانات فقط.'),
  date: T('Date', 'التاريخ'), event: T('Event', 'الحدث'), detail: T('Detail', 'التفاصيل'), ref: T('Ref.', 'المرجع'),
  noEvents: T('No messages or product changes in the 12 months before the cut-off.', 'لا رسائل أو تغييرات منتجات في 12 شهراً قبل تاريخ القطع.'),
  supports: T('Supports this conclusion', 'يدعم هذا الاستنتاج'), against: T('Points the other way', 'يشير في الاتجاه الآخر'),
  none: T('None found.', 'لا يوجد.'),
  explNote: T('Each explanation is scored from the same evidence. The balance is support minus against, from 0 to 1. It is a balance of evidence, not a probability.',
    'كل تفسير يُقيَّم من الأدلة نفسها. التوازن = الداعم ناقص المعارض، من 0 إلى 1. هذا توازن أدلة وليس احتمالاً.'),
  expl: T('Explanation', 'التفسير'), for_: T('For', 'يدعم'), ag: T('Against', 'يعارض'), balance: T('Balance', 'التوازن'), stat: T('Status', 'الحالة'),
  confidence: T('Confidence', 'الثقة'), history: T('History available', 'السجل المتاح'), months: T('months', 'شهراً'),
  notReceived: T('Months not received', 'أشهر لم تصل'), calendar: T('Calendar events in the window', 'مناسبات في الفترة'),
  missing: T('Not known', 'غير معروف'), whyLevel: T('Why this level', 'لماذا هذا المستوى'),
  never: T('Never', 'لا تفعل أبداً'), affected: T('Products affected', 'المنتجات المتأثرة'),
  decision: T('Decision', 'القرار'), reason: T('Reason', 'السبب'), decidedOn: T('Decided on', 'تاريخ القرار'), byRm: T('By', 'بواسطة'),
  approve: T('Approve the suggested step', 'اعتماد الخطوة المقترحة'), different: T('Different step', 'خطوة أخرى'), notIssue: T('Not an issue', 'ليست مشكلة'),
  signature: T('RM signature', 'توقيع مدير العلاقة'),
  notDecided: T('Not decided yet. Record the decision in WASHEEJ or below.', 'لم يُتخذ قرار بعد. سجّل القرار في وشيج أو أدناه.'),
  cutoff: T('Data cut-off', 'تاريخ قطع البيانات'), cutoffNote: T('nothing dated after it is used', 'لا يُستخدم أي شيء بعده'),
  detection: T('Detection', 'الكشف'), diagnosis: T('Diagnosis rule', 'قاعدة التشخيص'), levelRule: T('Level rule', 'قاعدة المستوى'),
  writtenBy: T('Written by', 'كُتب بواسطة'), template: T('Fixed template (no AI model). Figures come only from detector and evidence results.', 'قالب ثابت (بدون نموذج ذكاء اصطناعي). الأرقام من نتائج الكاشف والأدلة فقط.'),
  gate: T('Evidence gate', 'فحص الأدلة'), gatePass: T('Passed: every number is backed by evidence', 'اجتاز: كل رقم موثّق بالأدلة'),
  gateFail: T('Blocked: replaced by an inconclusive report', 'حُجب: استُبدل بتقرير غير حاسم'),
  tenQ: T('Ten-question check', 'فحص الأسئلة العشرة'), checked: T('Passed', 'اجتاز'),
  recordHash: T('Report record SHA-256', 'بصمة سجل التقرير'), fullHash: T('Document fingerprint (SHA-256)', 'بصمة المستند'),
  hashNote: T('Recompute from the case record to confirm this copy is unchanged.', 'أعد حسابها من سجل الحالة للتأكد أن هذه النسخة لم تتغيّر.'),
  qNote: T('The remaining answers (evidence, what is missing, why this level, next step) are in sections 3, 6 and 7.', 'بقية الإجابات (الأدلة، الناقص، سبب المستوى، الخطوة التالية) في الأقسام 3 و6 و7.'),
  enNote: T('', 'ملاحظة: نصوص الأدلة والنتائج مكتوبة بالإنجليزية في هذا النموذج الأولي.'),
  back: T('Back to case', 'العودة إلى الحالة'), download: T('Download PDF', 'تنزيل PDF'), print: T('Print', 'طباعة'), working: T('Preparing PDF…', 'جارٍ تجهيز الملف…'),
  fallback: T('PDF engine not available here; opening the print dialog. Choose "Save as PDF".', 'محرك PDF غير متاح هنا؛ سيفتح مربع الطباعة. اختر "حفظ كملف PDF".'),
  loading: T('Loading report…', 'جارٍ تحميل التقرير…'), notFound: T('This case has not been processed yet at the current simulated date.', 'لم تُعالج هذه الحالة بعد في التاريخ المحاكى الحالي.'),
  breadth: T('independent signal families', 'عائلات إشارات مستقلة'),
}
const LEVEL: Record<string, [string, string]> = {
  high_priority: ['High-priority investigation', 'تحقيق عالي الأولوية'], early_warning: ['Early warning', 'إنذار مبكر'], monitor: ['Monitor', 'مراقبة'],
  contextual_change: ['Contextual change', 'تغيّر له سياق'], inconclusive: ['Inconclusive', 'غير حاسم'], normal: ['Normal', 'طبيعي'],
}
// The ten questions every case answers. Four are shown in their own sections (evidence in 3, missing information
// and why-this-level in 6, next step in 7), so section 5 lists the other six to avoid printing the same text twice.
const Q: [string, [string, string]][] = [
  ['what_changed', ['What changed?', 'ما الذي تغيّر؟']], ['when_started', ['When did it start?', 'متى بدأ؟']], ['products_affected', ['Which products?', 'أي المنتجات؟']],
  ['how_unusual', ['How unusual is it?', 'ما مدى غرابته؟']], ['alternatives_considered', ['Alternatives considered', 'البدائل المدروسة']],
]
const EVENT: Record<string, [string, string]> = {
  message: ['Customer message', 'رسالة من العميل'], product_opened: ['Product opened', 'فُتح منتج'], product_closed: ['Product closed', 'أُغلق منتج'],
  month_not_received: ['Month of data not received', 'لم تصل بيانات الشهر'],
}
const PRODUCT: Record<string, [string, string]> = {
  CASA: ['Current account', 'الحساب الجاري'], PAYROLL: ['Payroll (Mudad/WPS)', 'الرواتب (مدد/WPS)'], POS: ['Point of sale', 'نقاط البيع'],
  ECOM: ['E-commerce gateway', 'بوابة الدفع الإلكتروني'], WCF: ['Working-capital financing', 'تمويل رأس المال العامل'], CARD: ['Corporate card', 'بطاقة شركات'],
  XFER: ['Transfers', 'الحوالات'],
}
const DECISION: Record<string, [string, string]> = { approve: ['Approved', 'اعتُمدت'], edit: ['Step changed', 'غُيّرت الخطوة'], dismiss: ['Dismissed', 'رُفضت'] }
// The fixed playbook in Arabic (the playbook is written by the bank, not by a model; English source in washeej/playbook.py)
const PLAYBOOK_AR: Record<string, string> = {
  'No action: seasonal pattern': 'لا إجراء: نمط موسمي', 'Business-health check-in': 'مراجعة صحة النشاط',
  'RM relationship review (relationship-wide)': 'مراجعة العلاقة من مدير العلاقة (العلاقة كاملة)', 'Product-level review': 'مراجعة على مستوى المنتج',
  'Monitor and gather missing evidence': 'المتابعة وجمع الأدلة الناقصة',
  'Close the alert as seasonal': 'إغلاق التنبيه كنمط موسمي', 'Re-check automatically after the calendar event ends': 'إعادة الفحص تلقائياً بعد انتهاء المناسبة',
  "Schedule a relationship review focused on the customer's trading conditions": 'جدولة مراجعة للعلاقة تركّز على أوضاع نشاط العميل',
  'Ask for recent management accounts or financial statements': 'طلب أحدث الحسابات الإدارية أو القوائم المالية',
  'Inform the credit team if the customer has facilities with the bank': 'إبلاغ فريق الائتمان إن كان للعميل تسهيلات لدى البنك',
  'Do not treat as a retention case': 'لا تُعامل كحالة احتفاظ',
  'RM calls the customer to review service quality and changing needs': 'يتصل مدير العلاقة بالعميل لمراجعة جودة الخدمة واحتياجاته المتغيرة',
  'Review recent service incidents, pricing and turnaround times internally before the call': 'مراجعة حوادث الخدمة الأخيرة والأسعار ومدد الإنجاز داخلياً قبل الاتصال',
  "Check whether the current banking package still fits the customer's operations": 'التحقق من أن الباقة المصرفية الحالية ما زالت تناسب عمليات العميل',
  "Record the customer's stated reasons in the CRM": 'تسجيل الأسباب التي يذكرها العميل في نظام إدارة العلاقات',
  "Review the affected product's service record (settlement delays, outages, pricing)": 'مراجعة سجل خدمة المنتج المتأثر (تأخر التسويات، الأعطال، الأسعار)',
  'RM discusses the specific product with the customer': 'يناقش مدير العلاقة المنتج المعني مع العميل',
  'Check eligibility before discussing any alternative product': 'التحقق من الأهلية قبل مناقشة أي منتج بديل',
  'Keep the customer on the watch list': 'إبقاء العميل في قائمة المتابعة', 'Collect the missing evidence listed in the report': 'جمع الأدلة الناقصة المذكورة في التقرير',
  'Re-run the investigation next week': 'إعادة التحقيق الأسبوع القادم',
  'Contact the customer automatically': 'التواصل مع العميل تلقائياً',
  'Offer discounts, fee waivers or financing without an eligibility and suitability check': 'عرض خصومات أو إعفاء من الرسوم أو تمويل دون فحص الأهلية والملاءمة',
  'Tell the customer the bank believes it is moving to a competitor': 'إخبار العميل بأن البنك يعتقد أنه ينتقل إلى منافس',
}
const COUNT_MEASURES = new Set(['digital_logins', 'active_users', 'failed_txn_count', 'payroll_employees', 'active_pos_terminals'])

function useReport(id: string) {
  const [d, setD] = useState<Rep | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { get<Rep>(`/api/cases/${id}/report`).then(setD).catch((e) => setErr(String(e))) }, [id])
  return { d, err }
}

export default function Report({ id }: { id: string }) {
  const params = new URLSearchParams(window.location.search)
  const lang: L = params.get('lang') === 'ar' ? 'ar' : 'en'
  const printMode = params.get('print') === '1'
  const ar = lang === 'ar'
  const x = (s: { en: string; ar: string }) => s[lang]
  const { d, err } = useReport(id)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = ar ? 'rtl' : 'ltr'
    document.title = d ? `WASHEEJ ${x(S.title)} · ${d.case_id} · SYNTHETIC` : 'WASHEEJ report'
  }, [lang, d]) // eslint-disable-line react-hooks/exhaustive-deps

  const money = (v: number | null | undefined) => (v == null ? '-' : `${ar ? '' : 'SAR '}${Math.round(v).toLocaleString('en-US')}${ar ? ' ريال' : ''}`)
  const val = (m: string, v: number | null | undefined) => (COUNT_MEASURES.has(m) ? (v == null ? '-' : Math.round(v).toLocaleString('en-US')) : money(v))
  const range = (a: string, b: string) => (ar ? `من ${fmtMonth(a, lang)} إلى ${fmtMonth(b, lang)}` : `${fmtMonth(a, lang)} to ${fmtMonth(b, lang)}`)
  const pb = (s: string) => (ar ? PLAYBOOK_AR[s] || s : s)

  const charts = useMemo(() => (d ? d.timeline.map((s) => {
    const ws = d.window.start.slice(0, 7), we = d.window.end.slice(0, 7)
    const xs = s.points.map((p) => fmtMonth(p.month, lang))
    const inWin = s.points.filter((p) => p.month.slice(0, 7) >= ws && p.month.slice(0, 7) <= we)
    const isCount = COUNT_MEASURES.has(s.measure)
    return {
      key: s.measure, title: measure(s.measure, lang),
      option: {
        animation: false, tooltip: { show: false },
        grid: { left: ar ? 8 : 46, right: ar ? 46 : 8, top: 8, bottom: 22 },
        xAxis: { type: 'category', data: xs, inverse: ar, ...axisStyle, axisLabel: { ...axisStyle.axisLabel, fontSize: 9, interval: 2 }, splitLine: { show: false } },
        yAxis: { type: 'value', position: ar ? 'right' : 'left', ...axisStyle, splitNumber: 3,
          axisLabel: { ...axisStyle.axisLabel, fontSize: 9, formatter: (v: number) => (isCount ? String(v) : fmtSAR(v)) },
          splitLine: { lineStyle: { color: '#eef1f6' } } },
        series: [
          { type: 'line', stack: 'b', data: s.points.map((p) => p.lower), lineStyle: { opacity: 0 }, symbol: 'none' },
          { type: 'line', stack: 'b', data: s.points.map((p) => (p.upper != null && p.lower != null ? p.upper - p.lower : null)), lineStyle: { opacity: 0 }, symbol: 'none', areaStyle: { color: '#2f6fde14' } },
          { type: 'line', data: s.points.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.2 } },
          { type: 'line', data: s.points.map((p) => p.actual), symbol: 'circle', symbolSize: 3.5, lineStyle: { color: '#0f172a', width: 1.6 }, itemStyle: { color: '#0f172a' },
            markArea: inWin.length ? { silent: true, itemStyle: { color: '#c0392b14' },
              data: [[{ xAxis: fmtMonth(inWin[0].month, lang) }, { xAxis: fmtMonth(inWin[inWin.length - 1].month, lang) }]] } : undefined },
        ],
      },
    }
  }) : []), [d, lang, ar])

  const download = async () => {
    if (!d) return
    setBusy(true); setNote(null)
    try {
      const r = await fetch(`/api/cases/${d.case_id}/report.pdf?lang=${lang}`)
      if (!r.ok) throw new Error(String(r.status))
      const blob = await r.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = `WASHEEJ_case_${d.case_id}_${lang}_SYNTHETIC.pdf`
      document.body.appendChild(a); a.click(); a.remove()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
    } catch {
      setNote(x(S.fallback)); setTimeout(() => window.print(), 300)
    } finally { setBusy(false) }
  }

  if (err) return <div className="rp-shell"><div className="rp-page"><p>{err.includes('404') ? x(S.notFound) : err}</p></div></div>
  if (!d) return <div className="rp-shell"><div className="rp-page"><p className="muted">{x(S.loading)}</p></div></div>

  const sm = d.summary
  const sector = (SECTOR[d.customer.sector] || [d.customer.sector, d.customer.sector])[ar ? 1 : 0]
  const primary = sm.primary_explanation || d.evidence.lead
  const otherLang = ar ? 'en' : 'ar'
  const evRow = (e: Ev) => <li key={e.evidence_id}><span dir="auto">{stripIds(e.text)}</span> <span className="rp-ref">{e.evidence_id}</span></li>

  return (
    <div className={`rp-shell${printMode ? ' print' : ''}`} dir={ar ? 'rtl' : 'ltr'} lang={lang}>
      <div className="rp-toolbar no-print">
        <a className="btn sm ghost" href={`/cases/${d.case_id}`}><ArrowLeft size={14} className="flip" />{x(S.back)}</a>
        <span className="spacer" />
        <a className="btn sm" href={`/cases/${d.case_id}/report?lang=${otherLang}`}>{ar ? 'English' : 'عربي'}</a>
        <button className="btn sm" onClick={() => window.print()}><Printer size={14} />{x(S.print)}</button>
        <button className="btn sm primary" onClick={download} disabled={busy}><Download size={14} />{busy ? x(S.working) : x(S.download)}</button>
        {note && <span className="rp-note">{note}</span>}
      </div>

      <article className="rp-page">
        <header className="rp-mast">
          <div className="rp-word">WASHEEJ <span>|</span> <span className="ar">وشيج</span></div>
          <div className="rp-doc">{x(S.title)}</div>
        </header>
        <div className="rp-synth">{x(S.synthetic)} {x(S.internal)}</div>

        <section className="rp-id">
          <div>
            <h1 className="rp-co" dir="rtl" lang="ar">{d.customer.company_name}</h1>
            <p className="rp-meta">
              <span className="num">{d.customer.customer_id}</span><span>{x(S.sector)}: {sector}</span><span>{x(S.size)}: {d.customer.size_band}</span>
              <span>{x(S.rm)}: <span className="num">{d.customer.rm_id}</span></span>
              {d.customer.employees != null && <span>{x(S.employees)}: <span className="num">{d.customer.employees.toLocaleString('en-US')}</span></span>}
              <span>{x(S.customerSince)}: <span className="num">{fmtDate(d.customer.onboard_date, lang)}</span></span>
            </p>
          </div>
          <dl className="rp-facts">
            <dt>{x(S.caseId)}</dt><dd className="num">{d.case_id}</dd>
            <dt>{x(S.dataUpTo)}</dt><dd className="num">{fmtDate(d.method.data_cutoff, lang)}</dd>
            <dt>{x(S.prepared)}</dt><dd className="num">{fmtDate(d.method.processed_on, lang)}</dd>
            <dt>{x(S.fingerprint)}</dt><dd className="num">{d.fingerprint.slice(0, 16)}</dd>
          </dl>
        </section>

        <section className={`rp-summary lv-${sm.concern}`}>
          <div>
            <div className="rp-k">{x(S.level)}</div>
            <div className={`pill lg ${sm.concern}`}>{(LEVEL[sm.concern] || [sm.concern, sm.concern])[ar ? 1 : 0]}</div>
            <p>{(LEVEL_HELP[sm.concern] || ['', ''])[ar ? 1 : 0]}</p>
            {sm.breadth != null && <p className="rp-small">{sm.breadth} {x(S.breadth)}{sm.families.length ? `: ${sm.families.map((f) => family(f, lang)).join(ar ? '، ' : ', ')}` : ''}</p>}
          </div>
          <div>
            <div className="rp-k">{x(S.likely)}</div>
            <div className="rp-v">{(EXPL[primary] || [primary, primary])[ar ? 1 : 0]}</div>
            <p>{(EXPL_HELP[primary] || ['', ''])[ar ? 1 : 0]}</p>
          </div>
          <div>
            <div className="rp-k">{x(S.next)}</div>
            {sm.suppressed ? <><div className="rp-v">{x(S.noAction)}</div><p dir="auto">{sm.suppression_reason}</p></>
              : <><div className="rp-v">{pb(sm.action_title)}</div>{sm.first_step && <p>{pb(sm.first_step)}</p>}</>}
          </div>
          <div className="rp-decide">{x(S.youDecide)}</div>
        </section>

        <section className="rp-sec">
          <h2>{x(S.s1)}</h2>
          <p className="rp-lead">{trigger(sm.trigger, lang)}. {x(S.windowLbl)}: {range(d.window.start, d.window.end)}.</p>
          <table className="rp-t">
            <thead><tr><th>{x(S.measure)}</th><th className="n">{x(S.actual)}</th><th className="n">{x(S.expected)}</th><th className="n">{x(S.change)}</th><th className="n">{x(S.below)}</th></tr></thead>
            <tbody>{d.figures.map((f) => (
              <tr key={f.measure} className={f.change_pct <= -10 ? 'neg' : ''}>
                <td>{measure(f.measure, lang)}</td><td className="n num">{val(f.measure, f.actual_sar)}</td><td className="n num">{val(f.measure, f.expected_sar)}</td>
                <td className="n num"><span dir="ltr">{f.change_pct > 0 ? '+' : ''}{f.change_pct}%</span></td><td className="n num">{f.months_below} / {f.months_in_window}</td>
              </tr>))}</tbody>
          </table>
          <p className="rp-small">{x(S.figNote)}</p>
        </section>

        <section className="rp-sec">
          <h2>{x(S.s2)}</h2>
          <div className="rp-charts">
            {charts.map((c) => <figure key={c.key}><figcaption>{c.title}</figcaption><Chart option={c.option} height={112} /></figure>)}
          </div>
          <p className="rp-small">{x(S.chartNote)}</p>
          {d.events.length ? (
            <table className="rp-t rp-events">
              <thead><tr><th>{x(S.date)}</th><th>{x(S.event)}</th><th>{x(S.detail)}</th><th>{x(S.ref)}</th></tr></thead>
              <tbody>{d.events.map((e, i) => (
                <tr key={i}>
                  <td className="num nowrap">{fmtDate(e.date, lang)}</td>
                  <td className="nowrap">{(EVENT[e.kind] || [e.kind, e.kind])[ar ? 1 : 0]}</td>
                  <td>{e.kind === 'message' ? <><span dir="rtl" lang="ar" className="ar">{e.text_ar}</span>
                    <span className="rp-small"> · {intent(e.intent || '', lang)}{e.other_bank_reference ? (ar ? ' · يذكر بنكاً أو مزوداً آخر' : ' · mentions another bank or provider') : ''}</span></>
                    : e.product ? (PRODUCT[e.product] || [e.product, e.product])[ar ? 1 : 0] : '-'}</td>
                  <td className="rp-ref">{e.id || '-'}</td>
                </tr>))}</tbody>
            </table>) : <p className="rp-small">{x(S.noEvents)}</p>}
        </section>

        <section className="rp-sec rp-break">
          <h2>{x(S.s3)}</h2>
          <div className="rp-two">
            <div><h3>{x(S.supports)} ({d.evidence.supports.length})</h3>{d.evidence.supports.length ? <ul className="rp-ev">{d.evidence.supports.map(evRow)}</ul> : <p className="rp-small">{x(S.none)}</p>}</div>
            <div><h3>{x(S.against)} ({d.evidence.against.length})</h3>{d.evidence.against.length ? <ul className="rp-ev">{d.evidence.against.map(evRow)}</ul> : <p className="rp-small">{x(S.none)}</p>}</div>
          </div>
        </section>

        <section className="rp-sec">
          <h2>{x(S.s4)}</h2>
          <table className="rp-t rp-expl">
            <thead><tr><th>{x(S.expl)}</th><th className="n">{x(S.for_)}</th><th className="n">{x(S.ag)}</th><th>{x(S.balance)}</th><th>{x(S.stat)}</th></tr></thead>
            <tbody>{d.explanations.map((e) => (
              <tr key={e.name} className={e.name === primary ? 'lead' : ''}>
                <td>{(EXPL[e.name] || [e.label, e.label])[ar ? 1 : 0]}</td><td className="n num">{e.support.toFixed(2)}</td><td className="n num">{e.against.toFixed(2)}</td>
                <td><span className="rp-bar"><i className={`st-${e.status.replace(' ', '-')}`} style={{ width: `${Math.max(e.score * 100, 0)}%` }} /></span> <span className="num">{e.score.toFixed(2)}</span></td>
                <td>{statusLabel(e.status, lang)}</td>
              </tr>))}</tbody>
          </table>
          <p className="rp-small">{x(S.explNote)}</p>
        </section>

        <section className="rp-sec">
          <h2>{x(S.s5)}</h2>
          {ar && <p className="rp-small">{x(S.enNote)}</p>}
          <p className="rp-small">{x(S.qNote)}</p>
          <dl className="rp-qa">{Q.map(([k, lbl]) => d.questions[k] ? <div key={k}><dt>{lbl[ar ? 1 : 0]}</dt><dd dir="auto">{stripIds(d.questions[k])}</dd></div> : null)}</dl>
        </section>

        <section className="rp-sec">
          <h2>{x(S.s6)}</h2>
          <dl className="rp-kv">
            <dt>{x(S.confidence)}</dt><dd>{d.uncertainty.confidence}</dd>
            <dt>{x(S.history)}</dt><dd className="num">{d.uncertainty.history_months} {x(S.months)}</dd>
            <dt>{x(S.notReceived)}</dt><dd className="num">{d.uncertainty.months_not_received.length ? d.uncertainty.months_not_received.map((m) => fmtMonth(m, lang)).join(', ') : '0'}</dd>
            {d.uncertainty.calendar_events_in_window.length > 0 && <><dt>{x(S.calendar)}</dt><dd>{d.uncertainty.calendar_events_in_window.join(', ')}</dd></>}
            {d.uncertainty.why_this_level && <><dt>{x(S.whyLevel)}</dt><dd dir="auto">{stripIds(d.uncertainty.why_this_level)}</dd></>}
          </dl>
          <h3>{x(S.missing)}</h3>
          <ul className="rp-list">{d.uncertainty.missing.map((m, i) => <li key={i} dir="auto">{m}</li>)}</ul>
        </section>

        <section className="rp-sec rp-keep">
          <h2>{x(S.s7)}</h2>
          <div className="rp-v">{pb(d.recommendation.action_title)} <span className="rp-ref">{d.recommendation.action_id}</span></div>
          <ol className="rp-steps">{d.recommendation.steps.map((s) => <li key={s}>{pb(s)}</li>)}</ol>
          {d.recommendation.affected_products.length > 0 && <p><b>{x(S.affected)}:</b> {d.recommendation.affected_products.map((p) => (PRODUCT[p] || [p, p])[ar ? 1 : 0]).join(', ')}</p>}
          <p className="rp-never"><b>{x(S.never)}:</b> {d.recommendation.never.map(pb).join(ar ? '؛ ' : '; ')}.</p>
          <p className="rp-small" dir="auto">{d.recommendation.eligibility_note}</p>
        </section>

        <section className="rp-sec rp-keep">
          <h2>{x(S.s8)}</h2>
          {d.decision ? (
            <dl className="rp-kv">
              <dt>{x(S.decision)}</dt><dd><b>{(DECISION[d.decision.decision] || [d.decision.decision, d.decision.decision])[ar ? 1 : 0]}</b> ({d.decision.final_action_id})</dd>
              <dt>{x(S.reason)}</dt><dd>{d.decision.reason.replace(/_/g, ' ')}</dd>
              <dt>{x(S.decidedOn)}</dt><dd className="num">{d.decision.decided_at.slice(0, 16).replace('T', ' ')}</dd>
              <dt>{x(S.byRm)}</dt><dd className="num">{d.decision.rm_id}</dd>
            </dl>
          ) : (
            <div className="rp-form">
              <p className="rp-small">{x(S.notDecided)}</p>
              <div className="rp-boxes"><span><i />{x(S.approve)}</span><span><i />{x(S.different)}</span><span><i />{x(S.notIssue)}</span></div>
              <div className="rp-lines"><span>{x(S.reason)}</span><span>{x(S.signature)}</span><span>{x(S.date)}</span></div>
            </div>)}
        </section>

        <section className="rp-sec rp-keep">
          <h2>{x(S.s9)}</h2>
          <dl className="rp-kv rp-method">
            <dt>{x(S.cutoff)}</dt><dd><span className="num">{fmtDate(d.method.data_cutoff, lang)}</span> ({x(S.cutoffNote)})</dd>
            <dt>{x(S.detection)}</dt><dd className="num">{d.method.detector} · {d.method.tier} · {d.method.corroborated_by.join(', ') || '-'}</dd>
            <dt>{x(S.diagnosis)}</dt><dd dir="auto">{d.method.verdict} · {d.method.diagnosis_rule}</dd>
            {d.method.level_rule && <><dt>{x(S.levelRule)}</dt><dd dir="auto">{d.method.level_rule}</dd></>}
            <dt>{x(S.writtenBy)}</dt><dd>{d.method.written_by === 'template' ? x(S.template) : d.method.written_by}</dd>
            <dt>{x(S.gate)}</dt><dd>{d.method.gate_passed ? x(S.gatePass) : x(S.gateFail)}</dd>
            <dt>{x(S.tenQ)}</dt><dd>{d.method.questions_checked ? x(S.checked) : '-'}</dd>
            <dt>{x(S.recordHash)}</dt><dd className="num rp-hash">{d.method.report_sha256}</dd>
            <dt>{x(S.fullHash)}</dt><dd className="num rp-hash">{d.fingerprint}<div className="rp-small">{x(S.hashNote)}</div></dd>
          </dl>
        </section>

        <footer className="rp-foot">{d.label} · WASHEEJ · {d.case_id}</footer>
      </article>
    </div>
  )
}
