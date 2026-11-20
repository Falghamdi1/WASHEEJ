import { useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Bot, CheckCircle2, ShieldAlert, ShieldCheck } from 'lucide-react'
import { fmtDate, fmtMonth, fmtSAR, post, type EngineEvent } from '../api'
import { EXPL, SECTOR, useT, type Key } from '../i18n'
import { useSim } from '../sim'
import { axisStyle, Chart, Concern, Empty, EventRow, Sheet, SkelRows, useData, Verdict, VERDICT_COLOR } from '../ui'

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
const Q_ORDER = ['what_changed', 'when_started', 'products_affected', 'how_unusual', 'evidence_for', 'evidence_against', 'alternatives_considered', 'missing_information', 'why_this_level', 'next_step']
const Q_LABEL: Record<string, [string, string]> = {
  what_changed: ['What changed?', 'ما الذي تغيّر؟'], when_started: ['When did it start?', 'متى بدأ؟'], products_affected: ['Which products?', 'أي المنتجات؟'],
  how_unusual: ['How unusual?', 'ما مدى غرابته؟'], evidence_for: ['Evidence for the concern', 'أدلة تدعم القلق'], evidence_against: ['Evidence against it', 'أدلة تعارضه'],
  alternatives_considered: ['Alternatives considered', 'البدائل التي دُرست'], missing_information: ['Missing information', 'معلومات ناقصة'],
  why_this_level: ['Why this level?', 'لماذا هذا المستوى؟'], next_step: ['What next?', 'ما الخطوة التالية؟'],
}
const STATUS_COLOR: Record<string, string> = { supported: '#c0392b', possible: '#e0a39b', 'not supported': '#c9d1dc', insufficient: '#eef1f6' }
const REASONS: Record<string, string[]> = {
  approve: ['evidence_convincing', 'matches_rm_knowledge', 'other'], edit: ['action_adjusted', 'wording_adjusted', 'other'],
  dismiss: ['known_seasonal_or_one_off', 'customer_already_contacted', 'evidence_wrong_or_stale', 'business_reason_known', 'not_material', 'other'],
}

export default function CaseView() {
  const { id } = useParams()
  const { t, lang } = useT()
  const { toast } = useSim()
  const { data: d, loading, error } = useData<Detail>(`/api/cases/${id}`, [id])
  const [tab, setTab] = useState<'for' | 'against' | 'missing'>('for')
  const [choice, setChoice] = useState<'approve' | 'edit' | 'dismiss'>('approve')
  const [reason, setReason] = useState('evidence_convincing')
  const [note, setNote] = useState('')
  const [alt, setAlt] = useState('')
  const [llm, setLlm] = useState<null | 'running' | { mode: string; model: string | null; gate: { passed: boolean; failures: string[] }; seconds: number; report: Detail['report']; error: string | null; first_attempt_failures: string[] }>(null)
  const ev = useMemo(() => Object.fromEntries((d?.diagnosis.evidence || []).map((e) => [e.evidence_id, e])), [d])
  if (error) return <div className="page"><Empty title={error} /></div>
  if (loading || !d) return <div className="page"><SkelRows n={12} /></div>
  const a = d.assessment
  const lead = d.diagnosis.verdict !== 'inconclusive' ? d.diagnosis.verdict : [...d.diagnosis.hypotheses].sort((x, y) => y.score - x.score)[0].name
  const fors = d.diagnosis.evidence.filter((e) => e.available && e.direction === 'for' && e.hypothesis === lead).sort((x, y) => y.strength - x.strength)
  const against = d.diagnosis.evidence.filter((e) => e.available && ((e.hypothesis === lead && e.direction === 'against') || (e.hypothesis !== lead && e.hypothesis !== 'none' && e.direction === 'for'))).sort((x, y) => y.strength - x.strength)
  const missing = [...d.diagnosis.evidence.filter((e) => !e.available).map((e) => e.text), ...d.diagnosis.missing_evidence.filter((m) => !d.diagnosis.evidence.some((e) => !e.available && e.text === m))]
  const s = d.series
  const winStart = d.alert.window.start.slice(0, 7), winEnd = d.alert.window.end.slice(0, 7)
  const chartOpt = {
    grid: { left: 54, right: 10, top: 14, bottom: 26 },
    xAxis: { type: 'category', data: s.map((p) => fmtMonth(p.month, lang)), ...axisStyle, splitLine: { show: false } },
    yAxis: { type: 'value', ...axisStyle, axisLabel: { ...axisStyle.axisLabel, formatter: (v: number) => fmtSAR(v) } },
    series: [
      { name: 'lower', type: 'line', stack: 'band', data: s.map((p) => p.lower), lineStyle: { opacity: 0 }, symbol: 'none', tooltip: { show: false } },
      { name: t('band'), type: 'line', stack: 'band', data: s.map((p) => (p.upper != null && p.lower != null ? p.upper - p.lower : null)), lineStyle: { opacity: 0 }, symbol: 'none', areaStyle: { color: '#2f6fde1f' }, tooltip: { show: false } },
      { name: t('expected'), type: 'line', data: s.map((p) => p.expected), symbol: 'none', lineStyle: { color: '#2f6fde', type: 'dashed', width: 1.5 } },
      { name: t('actual'), type: 'line', data: s.map((p) => p.actual), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#0f172a', width: 2 }, itemStyle: { color: '#0f172a' },
        markArea: { silent: true, itemStyle: { color: `${VERDICT_COLOR[d.case.verdict]}18` },
          data: [[{ xAxis: fmtMonth(s.find((p) => p.month.slice(0, 7) >= winStart)?.month, lang) }, { xAxis: fmtMonth(s.filter((p) => p.month.slice(0, 7) <= winEnd).slice(-1)[0]?.month, lang) }]] } },
    ],
  }
  const decide = async () => {
    try {
      const r = await post<{ decision: string; report_sha256: string }>(`/api/cases/${d.case.case_id}/decision`,
        { decision: choice, reason, note, action_id: alt || d.recommendation.action_id, rm_id: d.customer.rm_id })
      toast(`${t('recorded')}: ${t(r.decision as Key)} · ${r.report_sha256.slice(0, 12)}`)
      setNote('')
    } catch (e) { toast(String(e)) }
  }
  const runLocal = async (lng: 'en' | 'ar') => {
    setLlm('running')
    try { setLlm(await post(`/api/cases/${d.case.case_id}/local_report`, { lang: lng })) } catch (e) { toast(String(e)); setLlm(null) }
  }
  const evItem = (e: Ev) => (
    <div className="evi" key={e.evidence_id}>
      <div>{e.text}</div>
      <div className="prov"><span className="tag">{e.evidence_id}</span><span className="small muted">{e.tool}</span>
        {e.available && <span className="str">strength {e.strength.toFixed(2)}{e.hypothesis !== lead && e.hypothesis !== 'none' ? ` · for ${e.hypothesis}` : ''}</span>}</div>
    </div>)
  const sector = (SECTOR[d.customer.sector] || [d.customer.sector, d.customer.sector])[lang === 'ar' ? 1 : 0]
  return (
    <div className="page">
      <div className="row" style={{ marginBottom: 10 }}>
        <Link to="/cases" className="btn ghost sm"><ArrowLeft size={14} />{t('nav_cases')}</Link>
        <span className="muted small">/</span><span className="tag">{d.case.case_id}</span>
      </div>
      <section className="sheet" style={{ marginBottom: 16 }}>
        <div className="bd" style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) auto', gap: 16, alignItems: 'center' }}>
          <div>
            <div className="row" style={{ gap: 10 }}>
              <Concern c={d.case.concern} lg />
              <Verdict v={d.case.verdict} />
              <span className="small muted">confidence {d.case.confidence} · {d.case.tier} · {d.alert.detector}</span>
            </div>
            <h1 style={{ marginTop: 8 }}>{d.report.headline}</h1>
            <div className="row small" style={{ marginTop: 6, gap: 14 }}>
              <Link to={`/customers/${d.customer.customer_id}`} className="ar" style={{ fontWeight: 600 }}>{d.customer.company_name}</Link>
              <span className="num muted">{d.customer.customer_id} · {sector} · {d.customer.size_band} · {d.customer.rm_id}</span>
              <span className="muted">{t('col_month')}: <b className="num">{fmtMonth(d.case.data_month, lang)}</b> · {t('processing_date')}: <b className="num">{fmtDate(d.case.opened_on, lang)}</b></span>
            </div>
          </div>
          <div className={`gate ${d.gate.passed ? 'pass' : 'block'}`} style={{ maxWidth: 320 }}>
            {d.gate.passed ? <ShieldCheck size={18} /> : <ShieldAlert size={18} />}
            <div>{d.gate.passed ? t('gate_pass') : t('gate_block')}{a && <div className="small" style={{ marginTop: 2 }}>10 answers checked: {a.questions_checked ? 'pass' : 'fail'}</div>}</div>
          </div>
        </div>
        {a?.suppressed && <div className="bd" style={{ paddingTop: 0 }}><div className="gate pass" style={{ background: 'var(--c-contextual-bg)', color: '#0b6d62' }}>No RM case: {a.suppression_reason}. Kept for evaluation.</div></div>}
      </section>

      <div className="grid g-case">
        {/* ---------------------------------------------------------- what changed */}
        <div className="stack">
          <Sheet title={t('what_changed')} meta={d.measure_label}>
            <Chart option={chartOpt} height={230} />
            <div className="small muted" style={{ marginTop: 4 }}>{t('actual')} · {t('expected')} (own level + sector peers) · {t('band')}. Shaded: case window. Hijri events in window: {d.alert.calendar_overlap.join(', ') || 'none'}.</div>
          </Sheet>
          <Sheet title={t('measures')} flush>
            <table className="t">
              <thead><tr><th>Measure</th><th className="r">{t('actual')}</th><th className="r">{t('expected')}</th><th className="r">Δ</th><th className="r">Below</th></tr></thead>
              <tbody>{d.alert.measures.map((m) => (
                <tr key={m.measure}><td>{m.measure}</td><td className="r num">{fmtSAR(m.actual_sar)}</td><td className="r num">{fmtSAR(m.expected_sar)}</td>
                  <td className="r num" style={{ color: m.change_pct <= -15 ? 'var(--c-early)' : undefined, fontWeight: m.change_pct <= -15 ? 600 : 400 }}>{m.change_pct > 0 ? '+' : ''}{m.change_pct}%</td>
                  <td className="r num muted">{m.weeks_below_band}/{m.weeks_in_window}</td></tr>))}</tbody>
            </table>
          </Sheet>
          {a && <Sheet title={t('products_affected')}>
            <div className="row" style={{ gap: 6 }}>{a.families.length ? a.families.map((f) => <span key={f} className="chip on">{f.replace('_', ' ')}</span>) : <span className="muted small">{a.questions.products_affected}</span>}</div>
            <div className="small muted" style={{ marginTop: 8 }}>{a.questions.how_unusual}</div>
          </Sheet>}
        </div>

        {/* ---------------------------------------------------------- competing explanations */}
        <div className="stack">
          <Sheet title={t('competing')} meta={a ? <>primary: <b><span>{(EXPL[a.primary_explanation] || [a.primary_explanation])[lang === 'ar' ? 1 : 0]}</span></b></> : null}>
            <div className="bars">
              {a?.explanations.slice().sort((x, y) => y.score - x.score || y.support - x.support).map((x) => (
                <div key={x.name} className={`bar${x.name === a.primary_explanation ? ' lead' : ''}`} title={`for ${x.support} · against ${x.against}`}>
                  <span className="nm">{(EXPL[x.name] || [x.label])[lang === 'ar' ? 1 : 0]}</span>
                  <div className="track"><div className="fill" style={{ width: `${Math.max(x.score * 100, x.status === 'insufficient' ? 0 : 1.5)}%`, background: STATUS_COLOR[x.status] }} /></div>
                  <span className="st">{x.score.toFixed(2)} · {x.status}</span>
                </div>
              ))}
            </div>
            <div className="small muted" style={{ marginTop: 10 }}>Score = evidence for minus against, 0 to 1. An evidence balance, never a probability.</div>
            <details className="dr" style={{ marginTop: 10, marginInline: -16 }}>
              <summary>{t('outcome_level')}: <Verdict v={d.diagnosis.verdict} /></summary>
              <div className="in bars">
                {d.diagnosis.hypotheses.map((h) => (
                  <div key={h.name} className="bar"><span className="nm">{t(`v_${h.name}` as Key)}</span>
                    <div className="track"><div className="fill" style={{ width: `${Math.max(h.score * 100, 1.5)}%`, background: VERDICT_COLOR[h.name] }} /></div>
                    <span className="st">{h.score.toFixed(2)} · {h.support.toFixed(2)}/{h.against.toFixed(2)}</span></div>))}
                <div className="small muted">{d.diagnosis.rule}</div>
              </div>
            </details>
          </Sheet>
          <section className="sheet">
            <div className="hd"><div className="seg" role="tablist">
              <button role="tab" aria-selected={tab === 'for'} className={tab === 'for' ? 'on' : ''} onClick={() => setTab('for')}>{t('evidence_for')} · {fors.length}</button>
              <button role="tab" aria-selected={tab === 'against'} className={tab === 'against' ? 'on' : ''} onClick={() => setTab('against')}>{t('evidence_against')} · {against.length}</button>
              <button role="tab" aria-selected={tab === 'missing'} className={tab === 'missing' ? 'on' : ''} onClick={() => setTab('missing')}>{t('missing')} · {missing.length}</button>
            </div><div className="meta">{t(`v_${lead}` as Key)}</div></div>
            <div className="bd">
              {tab === 'for' && (fors.length ? fors.map(evItem) : <Empty title="None" />)}
              {tab === 'against' && (against.length ? against.map(evItem) : <Empty title="None recorded" />)}
              {tab === 'missing' && missing.map((m, i) => <div className="evi" key={i}>{m}</div>)}
            </div>
          </section>
        </div>

        {/* ---------------------------------------------------------- assessment and decision */}
        <div className="stack">
          {a && <Sheet title={t('why_level')}>
            <Concern c={a.concern} />
            <p style={{ marginTop: 8 }}>{a.rule}</p>
            <div className="small muted" style={{ marginTop: 6 }}>{a.breadth} signal famil{a.breadth === 1 ? 'y' : 'ies'} moving away from the bank.</div>
          </Sheet>}
          <Sheet title={t('action')} meta={<span className="tag">{d.recommendation.action_id}</span>}>
            <div style={{ fontWeight: 600 }}>{d.recommendation.action_title}</div>
            <ol className="steps">{d.recommendation.steps.map((x) => <li key={x}>{x}</li>)}</ol>
            <div className="never"><b>{t('never')}:</b> {d.recommendation.never.join(' · ')}</div>
            <div className="small muted" style={{ marginTop: 8 }}>{d.recommendation.eligibility_note}</div>
          </Sheet>
          <Sheet title={t('decide')}>
            <div className="stack" style={{ gap: 10 }}>
              <div className="seg" role="radiogroup">
                {(['approve', 'edit', 'dismiss'] as const).map((c) => <button key={c} role="radio" aria-checked={choice === c} className={choice === c ? 'on' : ''}
                  onClick={() => { setChoice(c); setReason(REASONS[c][0]) }}>{t(c)}</button>)}
              </div>
              <label className="f">{t('reason')}<select value={reason} onChange={(e) => setReason(e.target.value)}>{REASONS[choice].map((r) => <option key={r} value={r}>{r.replace(/_/g, ' ')}</option>)}</select></label>
              {choice === 'edit' && <label className="f">{t('action')}<select value={alt} onChange={(e) => setAlt(e.target.value)}>{d.playbook_alternatives.map((p) => <option key={p}>{p}</option>)}</select></label>}
              <label className="f">{t('note')}<textarea rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} /></label>
              <button className="btn primary" onClick={decide}><CheckCircle2 size={15} />{t('record')}</button>
              {d.decisions.length > 0 && <div className="small muted">{d.decisions.length} decision(s) logged · last: {d.decisions[d.decisions.length - 1].decision} ({d.decisions[d.decisions.length - 1].reason}) · sha256 {d.decisions[d.decisions.length - 1].report_sha256.slice(0, 12)}…</div>}
            </div>
          </Sheet>
          <Sheet title={t('outcome')}>
            <div className="row"><span className="pill normal">{d.outcome.status.replace(/_/g, ' ')}</span>
              {d.outcome.pre_change_pct != null && <span className="small num">window {d.outcome.pre_change_pct}% → after {d.outcome.post_change_pct}% ({d.outcome.follow_up_weeks_available} mo)</span>}</div>
            <div className="small muted" style={{ marginTop: 6 }}>{d.outcome.note} {t('outcome_note')}</div>
          </Sheet>
        </div>
      </div>

      <div className="grid g-1-1" style={{ marginTop: 16 }}>
        <Sheet title={t('report')} meta={<>{d.report.generated_by} · <span className="row" style={{ display: 'inline-flex', gap: 6 }}>
          <button className="btn sm" disabled={llm === 'running'} onClick={() => runLocal('en')}><Bot size={13} />{t('local_model')} EN</button>
          <button className="btn sm ar" disabled={llm === 'running'} onClick={() => runLocal('ar')}><Bot size={13} />عربي</button></span></>}>
          {llm === 'running' && <div className="gate pass" style={{ background: 'var(--blue-weak)', color: 'var(--blue-ink)' }}>{t('local_running')}</div>}
          {llm && llm !== 'running' && (
            <div style={{ marginBottom: 12 }}>
              <div className={`gate ${llm.gate.passed ? 'pass' : 'block'}`}>{llm.gate.passed ? <ShieldCheck size={16} /> : <ShieldAlert size={16} />}
                <div><b>{llm.model || llm.mode}</b> · {llm.seconds}s · {llm.gate.passed ? t('gate_pass') : t('gate_block')}{llm.error ? ` (${llm.error})` : ''}
                  {!llm.gate.passed && llm.first_attempt_failures.length > 0 && <div className="small">{llm.first_attempt_failures.slice(0, 3).join(' · ')}</div>}</div></div>
              <div style={{ marginTop: 8, fontWeight: 600 }} dir="auto">{llm.report.headline}</div>
              {llm.report.statements.map((x, i) => <div key={i} className="evi" dir="auto"><span className="kind">{x.kind}</span>{x.text} {x.evidence_ids.map((id) => <span key={id} className="tag" style={{ marginInlineStart: 4 }}>{id}</span>)}</div>)}
            </div>)}
          {d.report.statements.map((x, i) => (
            <div key={i} className="evi"><span className="kind">{x.kind}</span>{x.text} {x.evidence_ids.map((id) => <span key={id} className="tag" title={ev[id]?.tool} style={{ marginInlineStart: 4 }}>{id}</span>)}</div>))}
        </Sheet>
        <div className="stack">
          {a && <Sheet title={t('questions')}>
            <dl className="qa">{Q_ORDER.map((k) => <div key={k} style={{ display: 'contents' }}><dt>{Q_LABEL[k][lang === 'ar' ? 1 : 0]}</dt><dd>{a.questions[k]}</dd></div>)}</dl>
          </Sheet>}
          <Sheet title={t('interactions')} flush meta={d.interactions.length}>
            <div style={{ padding: '0 16px 6px' }}>
              {d.interactions.length ? d.interactions.map((x) => (
                <div key={x.event_id} className="int">
                  <div className="txt" lang="ar">{x.text_ar}</div>
                  <div className="meta"><span className="tag">{x.event_id}</span><span className="num">{x.date}</span><span>{x.type}</span>
                    <span>WASHEEJ: <b>{x.intent}</b> / {x.sentiment}</span>{x.other_bank_reference && <span className="flag">another bank or provider</span>}
                    <span>workbook: {x.workbook_sentiment}</span></div>
                </div>)) : <Empty title="No interactions in this period." />}
            </div>
          </Sheet>
          <details className="sheet dr" style={{ borderTop: '1px solid var(--rule)' }}>
            <summary>{t('trail')} · {d.events.length}</summary>
            <div className="feed">{d.events.map((e) => <EventRow key={e.seq} e={e} compact />)}</div>
          </details>
        </div>
      </div>
    </div>
  )
}
