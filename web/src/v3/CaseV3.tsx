// The case page of the current interface: why it matters first, then the figures behind it, the decision, and the competing
// explanations; the rest opens on demand. Same data and decision logic as pages/CaseView.tsx (the classic interface), which is unchanged.
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Bot, CheckCircle2, CircleHelp, Download, FileText, ShieldAlert, ShieldCheck, ThumbsDown, ThumbsUp, Wrench } from 'lucide-react'
import { fmtDate, fmtMonth, post, type EngineEvent } from '../api'
import { errorText } from '../plain'
import { SECTOR, useT } from '../i18n'
import { decided, family, intent, outcome, reason as reasonLabel, stripIds } from '../plain'
import { useSim } from '../sim'
import { Explanations, StoryPanel, WhyItMatters, type Lead, type Story } from './CaseStory'
import Scenarios from './Scenarios'
import CaseActions from '../CaseActions'
import CaseJourney from '../CaseJourney'
import Contacts from '../Contacts'
import { usePlatform, type Workflow } from '../platform'
import { get } from '../api'
import { Concern, Empty, EventRow, Expl, SkelRows, useData } from '../ui'

type Ev = { evidence_id: string; tool: string; hypothesis: string; direction: string; strength: number; values: Record<string, unknown>; text: string; available: boolean }
type ExplScore = { name: string; label: string; rolls_up_to: string; support: number; against: number; score: number; status: string; evidence_for: string[]; evidence_against: string[] }
type Detail = {
  today: string
  case: { case_id: string; customer_id: string; opened_on: string; data_month: string; tier: string; trigger: string; verdict: string; confidence: string; status: string; suppression_reason: string | null; headline: string; concern: string }
  customer: { customer_id: string; company_name: string; sector: string; size_band: string; rm_id: string; employees: number; onboard_date: string }
  alert: { window: { start: string; end: string }; as_of: string; detector: string; tier: string; corroborated_by: string[]; calendar_overlap: string[]; measures: { measure: string; actual_sar: number; expected_sar: number; change_pct: number; weeks_below_band: number; weeks_in_window: number }[] }
  measure: string; measure_label: string
  story: Story
  lead: Lead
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
const Q_LABEL: Record<string, [string, string]> = {
  what_changed: ['What changed?', 'ما الذي تغيّر؟'], when_started: ['When did it start?', 'متى بدأ؟'], products_affected: ['Which products?', 'أي المنتجات؟'],
  how_unusual: ['How unusual?', 'ما مدى غرابته؟'], evidence_for: ['Evidence for', 'أدلة تدعم'], evidence_against: ['Evidence against', 'أدلة تعارض'],
  alternatives_considered: ['Alternatives considered', 'البدائل المدروسة'], missing_information: ['Missing information', 'معلومات ناقصة'],
  why_this_level: ['Why this level?', 'لماذا هذا المستوى؟'], next_step: ['What next?', 'ما الخطوة التالية؟'],
}
type Tab = 'evidence' | 'messages' | 'report' | 'technical'

export default function CaseV3() {
  const { id } = useParams()
  const { t, lang, tx, v } = useT()
  const { toast } = useSim()
  const { data: d, loading, error } = useData<Detail>(`/api/cases/${id}`, [id])
  const { data: meta } = useData<{ playbook: Record<string, { title: string }> }>('/api/meta', [], true)
  const [sp] = useSearchParams()
  const [tab, setTab] = useState<Tab>(((['evidence', 'messages', 'report', 'technical'] as string[]).includes(sp.get('tab') || '') ? sp.get('tab') : 'evidence') as Tab)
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
  const primary = a?.primary_explanation || lead
  const sector = (SECTOR[d.customer.sector] || [d.customer.sector, d.customer.sector])[ar ? 1 : 0]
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
    ['evidence', ar ? 'كل الأدلة' : 'All evidence'],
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
          <div className="row"><Concern c={d.case.concern} lg /><h1 className="ar"><Link to={`/customers/${d.customer.customer_id}`}>{d.customer.company_name}</Link></h1></div>
          <p className="c3-leading">{d.lead.state === 'tie' && d.lead.rival
            ? <>{ar ? 'تفسيران متقاربان:' : 'Two explanations fit about equally:'} <b><Expl e={primary} /></b> {ar ? 'و' : 'and'} <b><Expl e={d.lead.rival} /></b></>
            : <>{ar ? 'أقوى تفسير حتى الآن (لم يثبت):' : 'Leading explanation so far (not established):'} <b><Expl e={primary} /></b></>}</p>
          <p className="muted">
            {sector} · {ar ? 'بيانات' : 'data for'} {fmtMonth(d.case.data_month, lang)}
            {' · '}{ar ? 'الثقة' : 'confidence'}: <b>{v(d.diagnosis.confidence)}</b>
            <span className={`c3-gate ${d.gate.passed ? 'pass' : 'block'}`}>{d.gate.passed ? <ShieldCheck size={14} /> : <ShieldAlert size={14} />}
              {d.gate.passed ? (ar ? 'اجتاز فحص الأدلة' : 'Passed the evidence check') : (ar ? 'حجب فحص الأدلة المسودة' : 'The evidence check blocked the draft')}</span>
          </p>
        </div>
        <div className="c3-report">
          <a className="btn sm" href={`/cases/${d.case.case_id}/report?lang=${lang}`} target="_blank" rel="noreferrer"><FileText size={14} />{ar ? 'التقرير الكامل' : 'Full report'}</a>
          <Scenarios current={d.case.case_id} compact />
          <button className="btn sm" onClick={downloadPdf} disabled={pdf === 'working'}><Download size={14} />{pdf === 'working' ? (ar ? 'جارٍ التجهيز…' : 'Preparing…') : (ar ? 'تنزيل PDF' : 'Download PDF')}</button>
          {pdf === 'failed' && <span className="wf-error" role="alert">{ar ? 'تعذّر إنشاء الملف. افتح التقرير واطبعه.' : 'Could not create the file. Open the report and print it.'}</span>}
        </div>
      </header>

      <WhyItMatters story={d.story} concern={d.case.concern} primary={primary} lead={d.lead} status={last ? decided(last.decision, lang) : undefined}
        next={a?.suppressed ? (ar ? 'لا يلزم إجراء' : 'No action needed') : tx(d.recommendation.action_title)}
        nextDetail={a?.suppressed ? tx(a.suppression_reason) : tx(d.recommendation.steps[0])} />

      {!a?.suppressed && <CaseJourney w={wf} decision={last} openedOn={d.case.opened_on} />}

      <div className="c3-flow">
        <div className="c3-main">
          <StoryPanel story={d.story} />
        </div>

        <section className="sheet c3-next" id="decide" aria-labelledby="q3"><div className="bd">
          <h2 id="q3">{ar ? 'القرار والإجراء' : 'Decide and act'}</h2>
          {a?.suppressed ? (
            <p><CheckCircle2 size={16} color="var(--ok)" /> <b>{ar ? 'لا يلزم إجراء' : 'No action needed'}</b> <span className="small muted">{tx(a.suppression_reason)}</span></p>
          ) : <>
            <p className="c3-lead">{tx(d.recommendation.action_title)}</p>
            <details className="c3-never c3-steps" id="step" open={focus === 'step' || undefined}><summary>{ar ? 'الخطوات بالتفصيل' : 'The steps in full'}</summary>
              <ol className="steps">{d.recommendation.steps.map((x) => <li key={x}>{tx(x)}</li>)}</ol>
              <p className="small muted">{ar ? 'بعد الحالة' : 'After the case'}: <b>{outcome(d.outcome.status, lang)}</b>{d.outcome.post_change_pct != null && <> ({d.outcome.post_change_pct}%)</>}. {t('outcome_note')}</p>
            </details>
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

      {a && <Explanations list={a.explanations} evidence={d.diagnosis.evidence} missing={missing} primary={primary} tx={tx} />}

      <Contacts customerId={d.customer.customer_id} />

      <details className="sheet contacts" id="evidence" open={focus === 'evidence' || !!sp.get('tab') || undefined}>
        <summary>{ar ? 'التحقيق الكامل: الأدلة والرسائل والتقرير' : 'Full investigation: evidence, messages and report'}</summary>
        <div className="hd"><div className="seg tabs" role="tablist">
          {TABS.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{label}</button>)}
        </div></div>
        <div className="bd">
          {tab === 'evidence' && <div className="grid g-3">
            <div><h3 className="colh">{ar ? 'الأدلة الداعمة' : 'Supports this'} ({fors.length})</h3>{fors.length ? fors.map((e) => evText(e)) : <p className="muted small">-</p>}</div>
            <div><h3 className="colh">{ar ? 'أدلة معارضة' : 'Points the other way'} ({against.length})</h3>{against.length ? against.map((e) => evText(e)) : <p className="muted small">-</p>}</div>
            <div><h3 className="colh">{ar ? 'معلومات غير مكتملة' : 'Not known'} ({missing.length})</h3>{missing.map((m, i) => <div className="evi" key={i}>{tx(m)}</div>)}</div>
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
