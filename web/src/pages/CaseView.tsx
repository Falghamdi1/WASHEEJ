import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Bot, Cpu, CheckCircle2, CircleHelp, FileText, HelpCircle, Info, ShieldAlert, ShieldCheck, ThumbsDown, ThumbsUp, TrendingDown, Wrench, Scale } from 'lucide-react'
import { fmtDate, fmtMonth, fmtSAR, post, type EngineEvent } from '../api'
import { errorText } from '../plain'
import { SECTOR, useT } from '../i18n'
import { EXPL_HELP, LEVEL_HELP, decided, family, intent, measure, outcome, reason as reasonLabel, status as statusLabel, stripIds, trigger } from '../plain'
import { useSim } from '../sim'
import { useUiV2 } from '../uiv2'
import { axisStyle, Breadth, Chart, Concern, Empty, EventRow, Expl, Sheet, SkelRows, useData, VERDICT_COLOR } from '../ui'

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

export default function CaseView() {
  const { id } = useParams()
  const { t, lang, tx, v } = useT()
  const { toast } = useSim()
  const { data: d, loading, error } = useData<Detail>(`/api/cases/${id}`, [id])
  const { data: meta } = useData<{ playbook: Record<string, { title: string }> }>('/api/meta', [], true)
  const [sp] = useSearchParams()
  const [tab, setTab] = useState<Tab>(((['evidence', 'explanations', 'messages', 'report', 'technical'] as string[]).includes(sp.get('tab') || '') ? sp.get('tab') : 'evidence') as Tab)
  const ui2 = useUiV2()
  const focus = sp.get('focus')
  const ready = !!d
  useEffect(() => { if (focus && ready) setTimeout(() => document.getElementById(focus)?.scrollIntoView({ block: 'start' }), 350) }, [focus, ready])
  const [choice, setChoice] = useState<'approve' | 'edit' | 'dismiss' | null>(null)
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [alt, setAlt] = useState('')
  const [busy, setBusy] = useState(false)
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
    } catch (e) { toast(errorText(String(e), lang)) } finally { setBusy(false) }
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
    <div className={`page${ui2 ? ' case-page' : ''}`}>
      <nav className="crumbs" aria-label={ar ? 'مسار التنقل' : 'Breadcrumb'}>
        <Link to="/cases"><ArrowLeft size={14} className="flip" />{t('nav_cases')}</Link><span aria-hidden>/</span>
        <span className="ar">{d.customer.company_name}</span>
        <a className="btn sm crumb-report" href={`/cases/${d.case.case_id}/report?lang=${lang}`} target="_blank" rel="noreferrer"><FileText size={14} />{ar ? 'تقرير مدير العلاقة (PDF)' : 'RM report (PDF)'}</a>
      </nav>

      {ui2 && (
        <ol className="journey" aria-label={ar ? 'مسار الحالة' : 'Case journey'}>
          <li className="done"><span className="jn">1</span><div><b>{ar ? 'التنبيه' : 'Alert raised'}</b><span className="small muted">{fmtDate(d.case.opened_on, lang)} · {d.case.trigger.includes(':') ? trigger(d.case.trigger, lang) : measure(d.measure, lang)}</span></div></li>
          <li className="done"><span className="jn">2</span><div><b>{ar ? 'التحقيق' : 'Investigated'}</b><span className="small muted">{v(d.diagnosis.verdict)} · {ar ? 'الثقة' : 'confidence'} {v(d.diagnosis.confidence)}</span></div></li>
          <li className={last || a?.suppressed ? 'done' : 'now'}><span className="jn">3</span><div><b>{ar ? 'قرارك' : 'Your decision'}</b>
            <span className="small muted">{last ? decided(last.decision, lang) : a?.suppressed ? (ar ? 'لا يلزم إجراء' : 'No action needed') : (ar ? 'بانتظار قرارك' : 'Waiting for you')}</span></div></li>
        </ol>)}

      {/* ------------------------------------------------ the answer, first */}
      <section className="sheet case-hero">
        <div className="bd">
          <div>
            <Concern c={d.case.concern} lg />
            <h1 className="case-title"><Expl e={primary} /></h1>
            <p className="case-explain">{(EXPL_HELP[primary] || ['', ''])[ar ? 1 : 0]}</p>
            <p className="levelnote"><Info size={14} />{(LEVEL_HELP[d.case.concern] || ['', ''])[ar ? 1 : 0]}</p>
            {ui2 && <p className={`conf ${d.diagnosis.confidence}`}><span>{ar ? 'الثقة في التشخيص' : 'Confidence in this reading'}</span><b>{v(d.diagnosis.confidence)}</b>
              <span className="muted">{ar
                ? `${a?.breadth ?? 0} من 5 عائلات إشارات · الأدلة: ${fors.length} تدعم، ${against.length} تعارض، ${missing.length} غير معروفة`
                : `${a?.breadth ?? 0} of 5 signal families · evidence: ${fors.length} for, ${against.length} against, ${missing.length} not known`}</span></p>}
          </div>
          <dl className="facts">
            <dt>{ar ? 'العميل' : 'Customer'}</dt><dd className="name"><Link to={`/customers/${d.customer.customer_id}`}>{d.customer.company_name}</Link></dd>
            <dt>{t('sector')}</dt><dd>{sector} · {v(d.customer.size_band)}</dd>
            <dt>{t('rm')}</dt><dd className="num">{d.customer.rm_id}</dd>
            <dt>{ar ? 'شهر البيانات' : 'Data for'}</dt><dd className="num">{fmtMonth(d.case.data_month, lang)}</dd>
            <dt>{ar ? 'عولجت في' : 'Processed on'}</dt><dd className="num">{fmtDate(d.case.opened_on, lang)}</dd>
            <dt>{ar ? 'كُتب بواسطة' : 'Written by'}</dt><dd><Link to="/runtime" className="prov-chip" title={ar ? 'أين يعمل وشيج' : 'Where this runs'}><Cpu size={12} />{
              llm && llm !== 'running' && llm.mode === 'local' ? (ar ? `نموذج محلي ${llm.model}` : `Local model ${llm.model}`) : (ar ? 'قالب ثابت، بلا نموذج' : 'Fixed template, no AI model')}</Link>
              <div className="small muted">{ar ? 'كل رقم موثّق بالأدلة.' : 'Every figure is backed by evidence.'}</div></dd>
            <dt>{ar ? 'الإشارات' : 'Signals'}</dt><dd><Breadth n={a?.breadth} /> <span className="small muted">{ar ? `${a?.breadth ?? 0} من 5 عائلات` : `${a?.breadth ?? 0} of 5 families`}</span></dd>
          </dl>
        </div>
        <div className="case-three">
          <div>
            <h3><TrendingDown size={15} />{ar ? 'ما الذي تغيّر' : 'What changed'}</h3>
            {d.case.trigger.includes(':') && <p className="lead">{trigger(d.case.trigger, lang)}</p>}
            <ul className="plain">
              {drops.slice(0, 3).map((m) => <li key={m.measure}><b>{measure(m.measure, lang)}</b> <span className="num neg">{m.change_pct}%</span> <span className="muted small">{ar ? 'عن المتوقع' : 'vs expected'}</span></li>)}
              {!drops.length && <li className="muted">{ar ? 'لا انخفاض كبير في الأرقام الشهرية بعد.' : 'No large drop in the monthly figures yet.'}</li>}
            </ul>
          </div>
          <div>
            <h3><Scale size={15} />{ar ? 'أسباب التنبيه' : 'Why we think so'}</h3>
            {fors.slice(0, 2).map((e) => <p key={e.evidence_id} className="pt">{stripIds(tx(e.text))}</p>)}
            {!fors.length && <p className="muted">{ar ? 'لا دليل قوي بعد.' : 'No strong evidence yet.'}</p>}
            {a && a.families.length > 0 && <p className="small muted">{ar ? 'إشارات من' : 'Signals from'}: {a.families.map((f) => family(f, lang)).join(ar ? '، ' : ', ')}</p>}
          </div>
          <div>
            <h3><HelpCircle size={15} />{ar ? 'تفسيرات أخرى محتملة' : 'What else could explain it'}</h3>
            {against.slice(0, 2).map((e) => <p key={e.evidence_id} className="pt">{stripIds(tx(e.text))}</p>)}
            {!against.length && <p className="muted">{ar ? 'لا شيء يشير في الاتجاه الآخر.' : 'Nothing points the other way.'}</p>}
            {missing.length > 0 && <p className="small muted">{ar ? 'معلومات غير مكتملة' : 'Not known'}: {tx(missing[0])}</p>}
          </div>
        </div>
      </section>

      {/* ------------------------------------------------ details on demand */}
      <div className="grid g-2-1" style={{ marginTop: 16 }}>
        <Sheet title={`${measure(d.measure, lang)}: ${ar ? 'الفعلي مقابل المتوقع' : 'actual vs expected'}`}>
          <Chart option={chartOpt} height={250} />
          <div className="small muted" style={{ marginTop: 4 }}>{ar ? 'الخط الأسود: الفعلي. المتقطع: ما توقعناه من سجل العميل وقطاعه. الظل: فترة الحالة.' : 'Black: actual. Dashed: what we expected from this customer\'s own history and its sector. Shaded: the months behind this case.'}</div>
        </Sheet>
        <Sheet id="step" title={ar ? 'الخطوة المقترحة بالتفصيل' : 'The suggested step in full'}>
          <ol className="steps">{d.recommendation.steps.map((x) => <li key={x}>{tx(x)}</li>)}</ol>
          <div className="never"><b>{ar ? 'لا تفعل' : 'Never'}:</b> {d.recommendation.never.map(tx).join(ar ? '؛ ' : '. ')}.</div>
          <div className="small muted" style={{ marginTop: 10 }}>{ar ? 'بعد الحالة' : 'After the case'}: <b>{outcome(d.outcome.status, lang)}</b>{d.outcome.post_change_pct != null && <> ({d.outcome.post_change_pct}%)</>}. {t('outcome_note')}</div>
        </Sheet>
      </div>

      <section className="sheet" id="evidence" style={{ marginTop: 16 }}>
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
      </section>
      {/* ------------------------------------------------ the decision */}
      <section className="sheet decide-bar" id="decide">
        <div className="bd">
          {a?.suppressed ? (
            <div className="row" style={{ gap: 12 }}><CheckCircle2 size={20} color="var(--ok)" />
              <div><b>{ar ? 'لا يلزم إجراء' : 'No action needed'}</b><div className="small muted">{tx(a.suppression_reason)}. {ar ? 'محفوظة للتقييم.' : 'Kept for evaluation.'}</div></div></div>
          ) : <>
            <div className="decide-action">
              <div className="small muted">{ar ? 'الخطوة المقترحة. القرار لك' : 'Suggested next step. You decide'}</div>
              <div className="lead">{tx(d.recommendation.action_title)}</div>
              <div className="small">{tx(d.recommendation.steps[0])}</div>
            </div>
            {last ? (
              <div className="decided"><CheckCircle2 size={18} color="var(--ok)" />
                <div><b>{decided(last.decision, lang)}</b><div className="small muted">{reasonLabel(last.reason, lang)} · {fmtDate(last.decided_at.slice(0, 10), lang)}</div></div>
                <button className="btn sm ghost" onClick={() => setChoice('approve')}>{ar ? 'تغيير' : 'Change'}</button></div>
            ) : null}
            {(!last || choice) && (
              <div className="decide-buttons" role="group" aria-label={t('decide')}>
                <button className={`btn${choice === 'approve' ? ' primary' : ''}`} onClick={() => { setChoice('approve'); setReason('evidence_convincing') }}><ThumbsUp size={15} />{ar ? 'اعتماد الخطوة' : 'Approve step'}</button>
                <button className={`btn${choice === 'edit' ? ' primary' : ''}`} onClick={() => { setChoice('edit'); setReason('action_adjusted') }}><Wrench size={15} />{ar ? 'خطوة أخرى' : 'Different step'}</button>
                <button className={`btn${choice === 'dismiss' ? ' primary' : ''}`} onClick={() => { setChoice('dismiss'); setReason('known_seasonal_or_one_off') }}><ThumbsDown size={15} />{ar ? 'ليست مشكلة' : 'Not an issue'}</button>
              </div>)}
          </>}
        </div>
        {choice && (
          <div className="bd decide-form">
            <label className="f">{t('reason')}<select value={reason} onChange={(e) => setReason(e.target.value)}>{REASONS[choice].map((r) => <option key={r} value={r}>{reasonLabel(r, lang)}</option>)}</select></label>
            {choice === 'edit' && <label className="f">{ar ? 'الخطوة' : 'Step'}<select value={alt} onChange={(e) => setAlt(e.target.value)}>{d.playbook_alternatives.map((p) => <option key={p} value={p}>{meta?.playbook?.[p] ? tx(meta.playbook[p].title) : p}</option>)}</select></label>}
            <label className="f" style={{ flex: 1 }}>{ar ? 'ملاحظة (اختيارية)' : 'Note (optional)'}<input type="text" maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} /></label>
            <button className="btn primary" disabled={busy} onClick={decide}><CheckCircle2 size={15} />{t('record')}</button>
            <button className="btn ghost" onClick={() => setChoice(null)}>{ar ? 'إلغاء' : 'Cancel'}</button>
          </div>)}
      </section>

      <p className="small muted" style={{ marginTop: 12, display: 'flex', gap: 6, alignItems: 'center' }}><CircleHelp size={14} />
        {ar ? 'كل الأرقام من بيانات اصطناعية. لا يُتصل بالعميل تلقائياً؛ أنت من يقرر.' : 'All figures come from synthetic data. Nothing contacts the customer automatically; you decide.'}</p>
    </div>
  )
}
