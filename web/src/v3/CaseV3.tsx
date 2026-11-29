// The case page of the current interface: what happened, why it matters, what to do next; everything else opens on
// demand. Same data and decision logic as pages/CaseView.tsx (the classic interface), which is unchanged.
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Bot, CheckCircle2, CircleHelp, Download, FileText, ShieldAlert, ShieldCheck, ThumbsDown, ThumbsUp, Wrench } from 'lucide-react'
import { fmtDate, fmtMonth, fmtSAR, post, type EngineEvent } from '../api'
import { errorText } from '../plain'
import { SECTOR, useT } from '../i18n'
import { EXPL_HELP, LEVEL_HELP, decided, family, intent, measure, outcome, reason as reasonLabel, status as statusLabel, stripIds, trigger } from '../plain'
import { useSim } from '../sim'
import CaseActions from '../CaseActions'
import CaseJourney from '../CaseJourney'
import Contacts from '../Contacts'
import { usePlatform, type Workflow } from '../platform'
import { get } from '../api'
import { axisStyle, Chart, Concern, Empty, EventRow, Expl, SkelRows, useData, VERDICT_COLOR } from '../ui'

type Ev = { evidence_id: string; tool: string; hypothesis: string; direction: string; strength: number; values: Record<string, unknown>; text: string; available: boolean }
type ExplScore = { name: string; label: string; rolls_up_to: string; support: number; against: number; score: number; status: string; evidence_for: string[]; evidence_against: string[] }
type Detail = {
  today: string
  case: { case_id: string; customer_id: string; opened_on: string; data_month: string; tier: string; trigger: string; verdict: string; confidence: string; status: string; suppression_reason: string | null; headline: string; concern: string }
  customer: { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; employees: number; onboard_date: string }
  alert: { window: { start: string; end: string }; as_of: string; detector: string; tier: string; corroborated_by: string[]; calendar_overlap: string[]; measures: { measure: string; actual_sar: number; expected_sar: number; change_pct: number; weeks_below_band: number; weeks_in_window: number }[] }
  measure: string; measure_label: string
  series: { month: string; actual: number | null; expected: number | null; lower: number | null; upper: number | null; z: number | null }[]
  diagnosis: { verdict: string; confidence: string; scope: string; persistence: string; rule: string; hypotheses: { name: string; support: number; against: number; score: number; label: string }[]; evidence: Ev[]; missing_evidence: string[] }
  report: { headline: string; statements: { text: string; kind: string; evidence_ids: string[] }[]; recommended_action_id: string; next_investigation: string; generated_by: string }
  gate: { passed: boolean; failures: string[] }
  assessment: { concern: string; concern_label: string; rule: string; suppressed: boolean; suppression_reason: string | null; primary_explanation: string; breadth: number; families: string[]; explanations: ExplScore[]; questions: Record<string, string>; questions_checked: boolean } | null
  recommendation: { action_id: string; action_title: string; steps: string[]; never: string[]; affected_products: string[]; adopted_products: string[]; eligibility_note: string }
  playbook_alternatives: string[]
  interactions: { event_id: string; date: string; type: string; channel: string; text_ar: string; intent: string; sentiment: string; other_bank_reference: boolean; workbook_sentiment: string; status: string }[]
  outcome: { status: string; pre_change_pct?: number | null; post_change_pct?: number | null; follow_up_weeks_available?: number; note: string }
  decisions: { decided_at: string; decision: string; reason: string; final_action_id: string; report_sha256: string; rm_id: string }[]
  events: EngineEvent[]
}
const REASONS: Record<string, string[]> = {
  approve: ['evidence_convincing', 'matches_rm_knowledge', 'other'], edit: ['action_adjusted', 'wording_adjusted', 'other'],
  dismiss: ['known_seasonal_or_one_off', 'customer_already_contacted', 'evidence_wrong_or_stale', 'business_reason_known', 'not_material', 'other'],
}
const STATUS_COLOR: Record<string, string> = { supported: '#c0392b', possible: '#e0a39b', 'not supported': '#c9d1dc', insufficient: '#eef1f6' }
const Q_LABEL: Record<string, [string, string]> = {
  what_changed: ['What changed?', 'ما الذي تغيّر؟'], when_started: ['When did it start?', 'متى بدأ؟'], products_affected: ['Which products?', 'أي المنتجات؟'],
  how_unusual: ['How unusual?', 'ما مدى غرابته؟'], evidence_for: ['Evidence for', 'أدلة تدعم'], evidence_against: ['Evidence against', 'أدلة تعارض'],
  alternatives_considered: ['Alternatives considered', 'البدائل المدروسة'], missing_information: ['Missing information', 'معلومات ناقصة'],
  why_this_level: ['Why this level?', 'لماذا هذا المستوى؟'], next_step: ['What next?', 'ما الخطوة التالية؟'],
}
type Tab = 'evidence' | 'explanations' | 'messages' | 'report' | 'technical'

export default function CaseV3() {
  const { id } = useParams()
  const { t, lang, tx, v } = useT()
  const { toast } = useSim()
  const { data: d, loading, error } = useData<Detail>(`/api/cases/${id}`, [id])
  const { data: meta } = useData<{ playbook: Record<string, { title: string }> }>('/api/meta', [], true)
  const [sp] = useSearchParams()
  const [tab, setTab] = useState<Tab>(((['evidence', 'explanations', 'messages', 'report', 'technical'] as string[]).includes(sp.get('tab') || '') ? sp.get('tab') : 'evidence') as Tab)
  const { me, can } = usePlatform()
  const decides = can('act')
  const focus = sp.get('focus')
  const ready = !!d
  useEffect(() => { if (focus && ready) setTimeout(() => document.getElementById(focus)?.scrollIntoView({ block: 'start' }), 350) }, [focus, ready])
  const [wf, setWf] = useState<Workflow | null>(null)
  useEffect(() => {
    setWf(null)
    if (me) get<Workflow>(`/api/ops/cases/${id}`).then(setWf).catch(() => setWf(null))      // no workflow: nobody needs it
  }, [id, me])
  const [choice, setChoice] = useState<'approve' | 'edit' | 'dismiss' | null>(null)
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [alt, setAlt] = useState('')
  const [busy, setBusy] = useState(false)
  const [pdf, setPdf] = useState<null | 'working' | 'failed'>(null)
  const [llm, setLlm] = useState<null | 'running' | { mode: string; model: string | null; gate: { passed: boolean; failures: string[] }; seconds: number; report: Detail['report']; error: string | null; first_attempt_failures: string[] }>(null)
  const ar = lang === 'ar'
  if (error) return <div className="page"><Empty title={error === 'Error: not-found' ? (ar ? 'لم تُعالج هذه الحالة بعد في التاريخ المحاكى الحالي.' : 'This case has not been processed yet at the current simulated date.') : errorText(error, lang)}>
    <Link to="/cases">{t('nav_cases')}</Link></Empty></div>
  if (loading || !d) return <div className="page"><SkelRows n={12} /></div>
  const a = d.assessment
  const lead = d.diagnosis.verdict !== 'inconclusive' ? d.diagnosis.verdict : [...d.diagnosis.hypotheses].sort((x, y) => y.score - x.score)[0].name
  const fors = d.diagnosis.evidence.filter((e) => e.available && e.direction === 'for' && e.hypothesis === lead).sort((x, y) => y.strength - x.strength)
  const against = d.diagnosis.evidence.filter((e) => e.available && ((e.hypothesis === lead && e.direction === 'against') || (e.hypothesis !== lead && e.hypothesis !== 'none' && e.direction === 'for'))).sort((x, y) => y.strength - x.strength)
  const missing = [...d.diagnosis.evidence.filter((e) => !e.available).map((e) => e.text), ...d.diagnosis.missing_evidence.filter((m) => !d.diagnosis.evidence.some((e) => !e.available && e.text === m))]
  const drops = d.alert.measures.filter((m) => m.change_pct <= -10).sort((x, y) => x.change_pct - y.change_pct)
  const primary = a?.primary_explanation || lead
  const sector = (SECTOR[d.customer.sector] || [d.customer.sector, d.customer.sector])[ar ? 1 : 0]
  const s = d.series
  const winStart = d.alert.window.start.slice(0, 7), winEnd = d.alert.window.end.slice(0, 7)
  const chartOpt = {
    grid: { left: 54, right: 10, top: 14, bottom: 26 },
    xAxis: { type: 'category', data: s.map((p) => fmtMonth(p.month, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (n: number) => fmtSAR(n, lang) } },
    series: [
      { name: 'lower', type: 'line', stack: 'band', data: s.map((p) => p.lower), lineStyle: { opacity: 0 }, symbol: 'none', tooltip: { show: false } },
      { name: t('band'), type: 'line', stack: 'band', data: s.map((p) => (p.upper != null && p.lower != null ? p.upper - p.lower : null)), lineStyle: { opacity: 0 }, symbol: 'none', areaStyle: { color: '#2f6fde1f' }, tooltip: { show: false } },
      { name: t('expected'), type: 'line', data: s.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.5 } },
      { name: t('actual'), type: 'line', data: s.map((p) => p.actual), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#0f172a', width: 2 }, itemStyle: { color: '#0f172a' },
        markArea: { silent: true, itemStyle: { color: `${VERDICT_COLOR[d.case.verdict]}18` },
          data: [[{ xAxis: fmtMonth(s.find((p) => p.month.slice(0, 7) >= winStart)?.month, lang) }, { xAxis: fmtMonth(s.filter((p) => p.month.slice(0, 7) <= winEnd).slice(-1)[0]?.month, lang) }]] } },
    ],
  }
  const last = d.decisions[d.decisions.length - 1]
  const decide = async () => {
    if (!choice) return
    setBusy(true)
    try {
      const r = await post<{ decision: string; report_sha256: string }>(`/api/cases/${d.case.case_id}/decision`,
        { decision: choice, reason: reason || REASONS[choice][0], note, action_id: alt || d.recommendation.action_id, rm_id: d.customer.rm_id })
      toast(`${t('recorded')}: ${decided(r.decision, lang)}`)
      setChoice(null); setNote('')
      if (me) get<Workflow>(`/api/ops/cases/${d.case.case_id}`).then(setWf).catch(() => {})
    } catch (e) { toast(errorText(String(e), lang)) } finally { setBusy(false) }
  }
  const downloadPdf = async () => {
    setPdf('working')
    try {
      const r = await fetch(`/api/cases/${d.case.case_id}/report.pdf?lang=${lang}`)
      if (!r.ok) throw new Error(String(r.status))
      const url = URL.createObjectURL(await r.blob())
      const link = Object.assign(document.createElement('a'), { href: url, download: `WASHEEJ_case_${d.case.case_id}_${lang}_SYNTHETIC.pdf` })
      document.body.appendChild(link); link.click(); link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
      setPdf(null)
    } catch { setPdf('failed') }
  }
  const runLocal = async (lng: 'en' | 'ar') => {
    setLlm('running')
    try { setLlm(await post(`/api/cases/${d.case.case_id}/local_report`, { lang: lng })) } catch (e) { toast(errorText(String(e), lang)); setLlm(null) }
  }
  const evText = (e: Ev, tech = false) => (
    <div className="evi" key={e.evidence_id}>
      <div>{tech ? tx(e.text) : stripIds(tx(e.text))}</div>
      {tech && <div className="prov"><span className="tag">{e.evidence_id}</span><span className="small muted">{v(e.tool)}</span><span className="str">{ar ? 'الوزن' : 'weight'} {e.strength.toFixed(2)}</span></div>}
    </div>)
  const TABS: [Tab, string][] = [
    ['evidence', ar ? 'كل الأدلة' : 'All evidence'], ['explanations', ar ? 'التفسيرات الثمانية' : 'All 8 explanations'],
    ['messages', `${ar ? 'رسائل العميل' : 'Customer messages'} (${d.interactions.length})`], ['report', ar ? 'التقرير' : 'Written report'],
    ['technical', ar ? 'تفاصيل تقنية' : 'Technical details'],
  ]
  return (
    <div className="page case3">
      <nav className="crumbs" aria-label={ar ? 'مسار التنقل' : 'Breadcrumb'}>
        <Link to="/cases"><ArrowLeft size={14} className="flip" />{t('nav_cases')}</Link><span aria-hidden>/</span>
        <span className="ar">{d.customer.company_name}</span>
      </nav>

      <header className="c3-head">
        <div className="c3-title">
          <div className="row"><Concern c={d.case.concern} lg /><h1><Expl e={primary} /></h1></div>
          <p className="muted">
            <Link to={`/customers/${d.customer.customer_id}`} className="ar c3-customer">{d.customer.company_name}</Link> · {sector} · {ar ? 'بيانات' : 'data for'} {fmtMonth(d.case.data_month, lang)}
            {' · '}{ar ? 'الثقة' : 'confidence'}: <b>{v(d.diagnosis.confidence)}</b>
            <span className={`c3-gate ${d.gate.passed ? 'pass' : 'block'}`}>{d.gate.passed ? <ShieldCheck size={14} /> : <ShieldAlert size={14} />}
              {d.gate.passed ? (ar ? 'اجتاز فحص الأدلة' : 'Passed the evidence check') : (ar ? 'حجب فحص الأدلة المسودة' : 'The evidence check blocked the draft')}</span>
          </p>
        </div>
        <div className="c3-report">
          <a className="btn sm" href={`/cases/${d.case.case_id}/report?lang=${lang}`} target="_blank" rel="noreferrer"><FileText size={14} />{ar ? 'التقرير الكامل' : 'Full report'}</a>
          <button className="btn sm" onClick={downloadPdf} disabled={pdf === 'working'}><Download size={14} />{pdf === 'working' ? (ar ? 'جارٍ التجهيز…' : 'Preparing…') : (ar ? 'تنزيل PDF' : 'Download PDF')}</button>
          {pdf === 'failed' && <span className="wf-error" role="alert">{ar ? 'تعذّر إنشاء الملف. افتح التقرير واطبعه.' : 'Could not create the file. Open the report and print it.'}</span>}
        </div>
      </header>

      {!a?.suppressed && <CaseJourney w={wf} decision={last} openedOn={d.case.opened_on} />}

      <div className="c3-flow">
        <div className="c3-main">
          <section className="sheet" aria-labelledby="q1"><div className="bd">
            <h2 id="q1">{ar ? 'ما الذي حدث؟' : 'What happened?'}</h2>
            {d.case.trigger.includes(':') && <p className="c3-lead">{trigger(d.case.trigger, lang)}</p>}
            <ul className="c3-figures">
              {drops.slice(0, 3).map((m) => <li key={m.measure}><b className="num neg"><bdi>{m.change_pct}%</bdi></b><span>{measure(m.measure, lang)}</span></li>)}
              {!drops.length && <li className="muted">{ar ? 'لا انخفاض كبير في الأرقام الشهرية بعد.' : 'No large drop in the monthly figures yet.'}</li>}
            </ul>
            <p className="small muted">{ar ? `مقارنة بالمتوقع، من ${fmtMonth(d.alert.window.start, lang)} إلى ${fmtMonth(d.alert.window.end, lang)}` : `Against expected, ${fmtMonth(d.alert.window.start, lang)} to ${fmtMonth(d.alert.window.end, lang)}`}</p>
          </div></section>

          <section className="sheet" aria-labelledby="q2"><div className="bd">
            <h2 id="q2">{ar ? 'لماذا يهم؟' : 'Why does it matter?'}</h2>
            <p className="c3-lead">{(EXPL_HELP[primary] || ['', ''])[ar ? 1 : 0]}</p>
            <p className="small muted">{(LEVEL_HELP[d.case.concern] || ['', ''])[ar ? 1 : 0]}</p>
            <div className="c3-evidence">
              <div>
                <h3>{ar ? 'أقوى الأدلة' : 'Strongest evidence'}</h3>
                {fors.slice(0, 2).map((e) => <p key={e.evidence_id} className="pt">{stripIds(tx(e.text))}</p>)}
                {!fors.length && <p className="muted">{ar ? 'لا دليل قوي بعد.' : 'No strong evidence yet.'}</p>}
              </div>
              <div>
                <h3>{ar ? 'ما يشير في الاتجاه الآخر' : 'Pointing the other way'}</h3>
                {against.slice(0, 1).map((e) => <p key={e.evidence_id} className="pt">{stripIds(tx(e.text))}</p>)}
                {!against.length && <p className="muted small">{ar ? 'لا شيء يشير في الاتجاه الآخر.' : 'Nothing points the other way.'}</p>}
                <h3>{ar ? 'ما لا نعرفه' : 'What we do not know'}</h3>
                <ul className="c3-unknown">{missing.slice(0, 2).map((m, i) => <li key={i}>{tx(m)}</li>)}</ul>
                {missing.length > 2 && <button className="btn sm ghost" onClick={() => { setTab('evidence'); const el = document.getElementById('evidence') as HTMLDetailsElement | null; if (el) { el.open = true; el.scrollIntoView({ block: 'start' }) } }}>
                  {ar ? `و${missing.length - 2} غيرها` : `and ${missing.length - 2} more`}</button>}
              </div>
            </div>
          </div></section>
        </div>

        <section className="sheet c3-next" id="decide" aria-labelledby="q3"><div className="bd">
          <h2 id="q3">{ar ? 'ما الخطوة التالية؟' : 'What should I do next?'}</h2>
          {a?.suppressed ? (
            <p><CheckCircle2 size={16} color="var(--ok)" /> <b>{ar ? 'لا يلزم إجراء' : 'No action needed'}</b> <span className="small muted">{tx(a.suppression_reason)}</span></p>
          ) : <>
            <p className="c3-lead">{tx(d.recommendation.action_title)}</p>
            <p>{tx(d.recommendation.steps[0])}</p>
            <details className="c3-never"><summary>{ar ? 'ما يجب تجنّبه' : 'What never to do'}</summary><p className="never small">{d.recommendation.never.map(tx).join(ar ? '؛ ' : '. ')}.</p></details>
            {decides && (
              <div className="c3-decide">
                <h3>{ar ? 'قرارك بشأن الخطوة المقترحة' : 'Your decision on this step'}</h3>
                {last && !choice ? <p className="small"><CheckCircle2 size={14} color="var(--ok)" /> <b>{decided(last.decision, lang)}</b> · {reasonLabel(last.reason, lang)}
                  <button className="btn sm ghost" onClick={() => setChoice('approve')}>{ar ? 'تغيير' : 'Change'}</button></p> : (
                  <div className="decide-buttons" role="group" aria-label={t('decide')}>
                    <button className={`btn sm${!choice || choice === 'approve' ? ' primary' : ''}`} onClick={() => { setChoice('approve'); setReason('evidence_convincing') }}><ThumbsUp size={14} />{ar ? 'اعتماد' : 'Approve'}</button>
                    <button className={`btn sm${choice === 'edit' ? ' primary' : ''}`} onClick={() => { setChoice('edit'); setReason('action_adjusted') }}><Wrench size={14} />{ar ? 'خطوة أخرى' : 'Different step'}</button>
                    <button className={`btn sm${choice === 'dismiss' ? ' primary' : ''}`} onClick={() => { setChoice('dismiss'); setReason('known_seasonal_or_one_off') }}><ThumbsDown size={14} />{ar ? 'ليست مشكلة' : 'Not an issue'}</button>
                  </div>)}
                {choice && (
                  <div className="wf-form">
                    <label className="f">{t('reason')}<select value={reason} onChange={(e) => setReason(e.target.value)}>{REASONS[choice].map((r) => <option key={r} value={r}>{reasonLabel(r, lang)}</option>)}</select></label>
                    {choice === 'edit' && <label className="f">{ar ? 'الخطوة' : 'Step'}<select value={alt} onChange={(e) => setAlt(e.target.value)}>{d.playbook_alternatives.map((p) => <option key={p} value={p}>{meta?.playbook?.[p] ? tx(meta.playbook[p].title) : p}</option>)}</select></label>}
                    <label className="f">{ar ? 'ملاحظة (اختيارية)' : 'Note (optional)'}<input type="text" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} /></label>
                    <div className="row"><button className="btn sm primary" disabled={busy} onClick={decide}><CheckCircle2 size={14} />{t('record')}</button>
                      <button className="btn sm ghost" onClick={() => setChoice(null)}>{ar ? 'إلغاء' : 'Cancel'}</button></div>
                  </div>)}
              </div>)}
            {wf && <CaseActions w={wf} onChange={setWf} customerId={d.customer.customer_id} playbook={{ step: tx(d.recommendation.steps[0]), never: d.recommendation.never.map(tx) }} />}
            <p className="small muted c3-foot"><CircleHelp size={12} /> {ar ? 'لا يُتصل بالعميل تلقائياً؛ أنت من يقرر. بيانات اصطناعية.' : 'Nothing contacts the customer automatically. Synthetic data.'}</p>
          </>}
        </div></section>
      </div>

      <Contacts customerId={d.customer.customer_id} />

      <details className="sheet contacts" id="step" open={focus === 'step' || undefined}>
        <summary>{ar ? 'الرسم البياني والخطوة بالتفصيل' : 'Chart and the full step'}</summary>
        <div className="bd grid g-2-1">
          <div>
            <h3 className="colh">{measure(d.measure, lang)}: {ar ? 'الفعلي مقابل المتوقع' : 'actual vs expected'}</h3>
            <Chart option={chartOpt} height={250} />
            <div className="small muted">{ar ? 'الخط الأسود: الفعلي. المتقطع: ما توقعناه من سجل العميل وقطاعه. الظل: فترة الحالة.' : 'Black: actual. Dashed: what we expected from this customer\'s own history and its sector. Shaded: the months behind this case.'}</div>
          </div>
          <div>
            <ol className="steps">{d.recommendation.steps.map((x) => <li key={x}>{tx(x)}</li>)}</ol>
            <div className="small muted">{ar ? 'بعد الحالة' : 'After the case'}: <b>{outcome(d.outcome.status, lang)}</b>{d.outcome.post_change_pct != null && <> ({d.outcome.post_change_pct}%)</>}. {t('outcome_note')}</div>
          </div>
        </div>
      </details>

      <details className="sheet contacts" id="evidence" open={focus === 'evidence' || !!sp.get('tab') || undefined}>
        <summary>{ar ? 'التحقيق الكامل: الأدلة والتفسيرات والرسائل والتقرير' : 'Full investigation: evidence, explanations, messages and report'}</summary>
        <div className="hd"><div className="seg tabs" role="tablist">
          {TABS.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{label}</button>)}
        </div></div>
        <div className="bd">
          {tab === 'evidence' && <div className="grid g-3">
            <div><h3 className="colh">{ar ? 'الأدلة الداعمة' : 'Supports this'} ({fors.length})</h3>{fors.length ? fors.map((e) => evText(e)) : <p className="muted small">-</p>}</div>
            <div><h3 className="colh">{ar ? 'أدلة معارضة' : 'Points the other way'} ({against.length})</h3>{against.length ? against.map((e) => evText(e)) : <p className="muted small">-</p>}</div>
            <div><h3 className="colh">{ar ? 'معلومات غير مكتملة' : 'Not known'} ({missing.length})</h3>{missing.map((m, i) => <div className="evi" key={i}>{tx(m)}</div>)}</div>
          </div>}
          {tab === 'explanations' && a && <div className="bars" style={{ maxWidth: 820 }}>
            <p className="small muted" style={{ marginBottom: 6 }}>{ar ? 'كل حالة تُختبر مقابل ثمانية تفسيرات. الأقوى يظهر أولاً. هذا توازن أدلة وليس احتمالاً.' : 'Every case is tested against eight explanations. The strongest is first. This is a balance of evidence, not a probability.'}</p>
            {a.explanations.slice().sort((x, y) => y.score - x.score || y.support - x.support).map((x) => (
              <div key={x.name} className={`bar${x.name === primary ? ' lead' : ''}`}>
                <span className="nm"><Expl e={x.name} /><span className="small muted" style={{ display: 'block', fontWeight: 400 }}>{(EXPL_HELP[x.name] || ['', ''])[ar ? 1 : 0]}</span></span>
                <div className="track"><div className="fill" style={{ width: `${Math.max(x.score * 100, x.status === 'insufficient' ? 0 : 1.5)}%`, background: STATUS_COLOR[x.status] }} /></div>
                <span className="st">{statusLabel(x.status, lang)}</span>
              </div>))}
          </div>}
          {tab === 'messages' && (d.interactions.length ? d.interactions.map((x) => (
            <div key={x.event_id} className="int"><div className="txt" lang="ar">{x.text_ar}</div>
              <div className="meta"><span className="num">{fmtDate(x.date, lang)}</span><span>{ar ? 'قراءة وشيج' : 'WASHEEJ reads it as'}: <b>{intent(x.intent, lang)}</b></span>
                {x.other_bank_reference && <span className="flag">{ar ? 'يذكر بنكاً أو مزوداً آخر' : 'mentions another bank or provider'}</span>}</div></div>))
            : <Empty title={ar ? 'لا رسائل في آخر 120 يوماً.' : 'No customer messages in the 120 days before this case.'} />)}
          {tab === 'report' && <div style={{ maxWidth: 900 }}>
            <div className="row" style={{ marginBottom: 10 }}>
              <span className="small muted">{ar ? 'كتبه القالب الثابت. يمكنك إعادة صياغته بنموذج يعمل على هذا الجهاز:' : 'Written by the fixed template. You can have a model that runs on this machine reword it:'}</span>
              <button className="btn sm" disabled={llm === 'running'} onClick={() => runLocal('en')}><Bot size={13} />{ar ? 'بالإنجليزية' : 'In English'}</button>
              <button className="btn sm ar" disabled={llm === 'running'} onClick={() => runLocal('ar')}><Bot size={13} />{ar ? 'بالعربية' : 'In Arabic'}</button>
            </div>
            {llm === 'running' && <div className="gate pass" style={{ background: 'var(--blue-weak)', color: 'var(--blue-ink)' }}>{t('local_running')}</div>}
            {llm && llm !== 'running' && <div style={{ marginBottom: 14 }}>
              <div className={`gate ${llm.gate.passed ? 'pass' : 'block'}`}>{llm.gate.passed ? <ShieldCheck size={16} /> : <ShieldAlert size={16} />}
                <div>{llm.gate.passed ? (ar ? 'اجتاز فحص الأدلة: كل رقم موثّق.' : 'Passed the evidence check: every number is backed by evidence.') : (ar ? 'حُجب: احتوى على ادعاء غير موثّق، فاستُبدل بتقرير غير محسوم.' : 'Blocked: it made a claim the evidence does not support, so it was replaced.')}
                  {llm.error && <div className="small">{errorText(llm.error, lang)}</div>}</div></div>
              <div style={{ marginTop: 8, fontWeight: 600 }} dir="auto">{tx(llm.report.headline)}</div>
              {llm.report.statements.map((x, i) => <p key={i} className="pt" dir="auto">{tx(x.text)}</p>)}
            </div>}
            {d.report.statements.map((x, i) => <p key={i} className="pt"><span className="kind">{x.kind === 'fact' ? (ar ? 'حقيقة' : 'Fact') : x.kind === 'assumption' ? (ar ? 'افتراض' : 'Assumption') : (ar ? 'غير معروف' : 'Unknown')}</span>{tx(x.text)}</p>)}
          </div>}
          {tab === 'technical' && <div className="grid g-1-1">
            <div className="stack">
              <div className={`gate ${d.gate.passed ? 'pass' : 'block'}`}>{d.gate.passed ? <ShieldCheck size={16} /> : <ShieldAlert size={16} />}<div>{d.gate.passed ? t('gate_pass') : t('gate_block')}</div></div>
              <dl className="qa">
                <dt>{t('rm')}</dt><dd className="num">{d.customer.rm_id}</dd>
                <dt>{ar ? 'كُتب بواسطة' : 'Written by'}</dt><dd>{ar ? 'قالب ثابت، بلا نموذج' : 'Fixed template, no AI model'}</dd>
                <dt>{ar ? 'الإشارات' : 'Signals'}</dt><dd>{ar ? `${a?.breadth ?? 0} من 5 عائلات` : `${a?.breadth ?? 0} of 5 families`}{a && a.families.length > 0 && <>: {a.families.map((f) => family(f, lang)).join(ar ? '، ' : ', ')}</>}</dd>
                <dt>{ar ? 'القاعدة' : 'Level rule'}</dt><dd>{tx(a?.rule)}</dd>
                <dt>{ar ? 'التشخيص' : 'Diagnosis'}</dt><dd>{v(d.diagnosis.verdict)} · {ar ? 'الثقة' : 'confidence'}: {v(d.diagnosis.confidence)} · {tx(d.diagnosis.rule)}</dd>
                <dt>{ar ? 'الكاشف' : 'Detector'}</dt><dd>{v(d.alert.detector)} · {v(d.alert.tier)}{d.alert.corroborated_by.length ? <> · {d.alert.corroborated_by.map(v).join(ar ? '، ' : ', ')}</> : null}</dd>
                <dt>{ar ? 'الإشارة' : 'Trigger'}</dt><dd>{v(d.case.trigger)}</dd>
                <dt>{ar ? 'التواريخ' : 'Dates'}</dt><dd>{ar ? `فترة الحالة من ${fmtDate(d.alert.window.start, lang)} إلى ${fmtDate(d.alert.window.end, lang)} · عولجت في ${fmtDate(d.case.opened_on, lang)}` : `window ${fmtDate(d.alert.window.start, lang)} to ${fmtDate(d.alert.window.end, lang)} · processed ${fmtDate(d.case.opened_on, lang)}`}</dd>
                <dt>{ar ? 'المعرّف' : 'IDs'}</dt><dd><span className="tag">{d.case.case_id}</span> <span className="tag">{d.customer.customer_id}</span></dd>
                {last && <><dt>{ar ? 'بصمة التقرير' : 'Report hash'}</dt><dd className="num small">{last.report_sha256}</dd></>}
              </dl>
              <h3 className="colh">{ar ? 'كل الأدلة مع المصدر' : 'All evidence with sources'}</h3>
              {d.diagnosis.evidence.map((e) => evText(e, true))}
            </div>
            <div className="stack">
              {a && <><h3 className="colh">{ar ? 'الأسئلة العشرة (مفحوصة)' : 'The ten questions (checked)'}</h3>
                <dl className="qa">{Object.keys(Q_LABEL).map((k) => <div key={k} style={{ display: 'contents' }}><dt>{Q_LABEL[k][ar ? 1 : 0]}</dt><dd>{tx(a.questions[k])}</dd></div>)}</dl></>}
              <h3 className="colh">{ar ? 'مسار المحرك' : 'Engine trail'}</h3>
              <div className="feed">{d.events.map((e) => <EventRow key={e.seq} e={e} compact />)}</div>
            </div>
          </div>}
        </div>
      </details>
    </div>
  )
}
