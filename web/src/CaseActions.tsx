// What the signed-in person can do about a case now. The server lists the allowed steps and refuses the rest.
// Routine steps are one choice and one click; a note is always optional.
import { useState } from 'react'
import { Phone } from 'lucide-react'
import { useT } from './i18n'
import { actionName, actionStatusName, approvalKindName, historyName, person, resolutionName, send, stepName, when, type Action, type Workflow } from './platform'
import Contacts from './Contacts'

type Pair = [string, string]
// ready-made reasons and outcomes: [English, Arabic]. The chosen sentence is what gets recorded.
const REASONS: Record<string, Pair[]> = {
  escalate: [['The evidence needs the manager’s judgement', 'الأدلة تحتاج إلى تقدير المدير'], ['The customer may need contact soon', 'قد يحتاج العميل إلى تواصل قريباً'], ['I need more information to finish', 'أحتاج إلى معلومات إضافية لإكمالها']],
  close: [['Reviewed, no further action', 'تمت المراجعة ولا إجراء إضافياً'], ['Known seasonal or one-off change', 'تغيّر موسمي أو عارض معروف'], ['Customer already contacted', 'سبق التواصل مع العميل']],
  return_from_supervisor: [['Go ahead as proposed', 'امضِ كما هو مقترح'], ['Collect more information first', 'اجمع معلومات إضافية أولاً']],
  close_with_explanation: [['Reviewed, no further action', 'تمت المراجعة ولا إجراء إضافياً'], ['Known seasonal or one-off change', 'تغيّر موسمي أو عارض معروف']],
  done_contact_customer: [['Spoke with the customer', 'تم الحديث مع العميل'], ['Meeting booked', 'تم حجز موعد'], ['No answer; try again', 'لم يرد؛ تُعاد المحاولة']],
  done: [['Completed as planned', 'أُنجز كما خُطط له'], ['Completed; follow-up needed', 'أُنجز ويحتاج متابعة']],
  cancelled: [['No longer needed', 'لم يعد مطلوباً'], ['Added by mistake', 'أُضيف بالخطأ']],
  refuse: [['Contact the customer first', 'تواصل مع العميل أولاً'], ['The evidence does not support this yet', 'الأدلة لا تدعم ذلك بعد'], ['Not needed at this stage', 'غير لازمة في هذه المرحلة']],
}
// approve opens the form too (an optional note) so a consequential step is never one stray click
const NEEDS_REASON = new Set(['escalate', 'close', 'return_from_supervisor', 'approve', 'refuse'])

type Playbook = { step: string; never: string[] }

export default function CaseActions({ w, onChange, customerId, playbook }: { w: Workflow; onChange: (w: Workflow) => void; customerId: string; playbook: Playbook }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const say = (p: Pair) => p[ar ? 1 : 0]
  const [error, setError] = useState<string | null>(null)
  const [step, setStep] = useState<string | null>(null)
  const [type, setType] = useState('')
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [due, setDue] = useState('')
  const [owner, setOwner] = useState('')
  const [resolution, setResolution] = useState('')
  const [busy, setBusy] = useState(false)
  const reset = () => { setStep(null); setType(''); setReason(''); setNote(''); setDue(''); setOwner(''); setResolution('') }

  const run = async (path: string, body: unknown) => {
    setBusy(true); setError(null)
    const r = await send<Workflow>(path, body, ar)
    setBusy(false)
    if (r.error !== null) { setError(r.error); return }
    onChange(r.data); reset()
  }
  const withNote = (chosen: string) => [chosen, note.trim()].filter(Boolean).join(' · ')
  const presets = step ? REASONS[step] : type === 'close_with_explanation' ? REASONS.close_with_explanation : null
  // closing records one outcome from the closed list, besides the explanation (slice d); neither is pre-selected there,
  // so the explanation recorded is one the person chose and cannot contradict the outcome by default
  const closing = step === 'close' || type === 'close_with_explanation'
  const chosen = reason || (presets && !closing ? say(presets[0]) : '')
  const press = (s: string) => { setError(null); if (NEEDS_REASON.has(s)) { reset(); setStep(s) } else run(`/api/ops/cases/${w.case_id}/${s}`, {}) }
  const confirm = () => step ? run(`/api/ops/cases/${w.case_id}/${step}`, { note: withNote(chosen), resolution: closing ? resolution : undefined })
    : run(`/api/ops/cases/${w.case_id}/actions`, { type, notes: presets ? withNote(chosen) : note.trim(), due_on: due || undefined, owner_id: owner ? Number(owner) : undefined,
      resolution: closing ? resolution : undefined })
  const open = w.actions.filter((a) => a.status === 'planned' || a.status === 'in_progress')
  const steps = w.allowed.filter((s) => s !== 'add_action')
  const waiting = w.approval

  return (
    <div className="wf">
      {waiting && (
        <div className="wf-waiting" role="status">
          <b>{ar ? 'بانتظار موافقة المشرف' : "Waiting for a supervisor's approval"}: {approvalKindName(waiting.kind, ar)}</b>
          <span className="small muted">{ar ? 'طلبها' : 'Asked by'} {person(waiting.requested_by)} · <span className="num">{when(waiting.requested_at, ar)}</span>
            {waiting.owner && <> · {ar ? 'المسؤول' : 'Owner'}: {person(waiting.owner)}</>}
            {waiting.due_on && <> · {ar ? 'المتابعة بحلول' : 'Follow up by'} <span className="num">{waiting.due_on}</span></>}</span>
          {waiting.resolution && <span className="small">{ar ? 'النتيجة التي ستُسجَّل' : 'Outcome to record'}: <b>{resolutionName(waiting.resolution, ar)}</b></span>}
          {waiting.note && <div className="small" dir="auto">{waiting.note}</div>}
          <span className="small muted">{ar ? 'لا تتغير الحالة حتى يوافق المشرف أو يرفض.' : 'The case does not move until the supervisor approves or refuses.'}</span>
        </div>)}
      {open.length > 0 && <ul className="wf-actions">{open.map((a) => <OpenAction key={a.id} a={a} ar={ar} busy={busy} canChange={w.allowed.includes('add_action') || w.status === 'with_supervisor' || (waiting !== null && w.owners.length > 0)}
        change={(body) => run(`/api/ops/actions/${a.id}`, body)} />)}</ul>}

      {(steps.length > 0 || w.allowed.includes('add_action')) && (
        <div className="wf-buttons">
          {w.allowed.includes('add_action') && (
            <select aria-label={ar ? 'إضافة إجراء' : 'Add an action'} value={type} onChange={(e) => { const v = e.target.value; reset(); setType(v); setError(null) }}>
              <option value="">{ar ? 'إضافة إجراء…' : 'Add an action…'}</option>
              {w.action_types.map((a) => <option key={a} value={a}>{actionName(a, ar)}</option>)}
            </select>)}
          {steps.map((s) => <button key={s} className={`btn sm${s === 'close' || s === 'refuse' || (s === 'escalate' && w.allowed.includes('add_action')) ? '' : ' primary'}`} disabled={busy} onClick={() => press(s)}>{stepName(s, ar)}</button>)}
        </div>)}

      {(step || type) && (
        <div className="wf-form" role="group" aria-label={step ? stepName(step, ar) : actionName(type, ar)}>
          <b>{step ? stepName(step, ar) : actionName(type, ar)}</b>
          {type === 'contact_customer' && (
            <div className="wf-prepare">
              <p className="small"><Phone size={13} /> {ar ? 'قبل الاتصال. يسجّل وشيج المهمة فقط ولا يرسل شيئاً إلى العميل.' : 'Before you call. WASHEEJ only records the task; nothing is sent to the customer.'}</p>
              <p className="small">{playbook.step}</p>
              <p className="small never"><b>{ar ? 'لا تفعل' : 'Never'}:</b> {playbook.never.join(ar ? '؛ ' : '. ')}</p>
              <Contacts customerId={customerId} inline />
            </div>)}
          {closing && <div className="wf-chips" role="radiogroup" aria-label={ar ? 'النتيجة' : 'Outcome'}>
            <span className="small muted">{ar ? 'النتيجة (مطلوبة):' : 'Outcome (required):'}</span>
            {w.resolutions.map((k) => <button key={k} type="button" role="radio" aria-checked={resolution === k} className={`chip${resolution === k ? ' on' : ''}`} onClick={() => setResolution(k)}>{resolutionName(k, ar)}</button>)}</div>}
          {closing && <span className="small muted">{ar ? 'التوضيح' : 'Explanation'}:</span>}
          {presets && <div className="wf-chips" role="radiogroup" aria-label={ar ? 'السبب' : 'Reason'}>
            {presets.map((p) => <button key={p[0]} type="button" role="radio" aria-checked={chosen === say(p)} className={`chip${chosen === say(p) ? ' on' : ''}`} onClick={() => setReason(say(p))}>{say(p)}</button>)}</div>}
          {type && !presets && type !== 'continue_monitoring' && (
            <div className="row">
              <label className="f">{ar ? 'المتابعة بحلول (اختياري)' : 'Follow up by (optional)'}<input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
              {type !== 'escalate_supervisor' && w.owners.length > 1 && <label className="f">{ar ? 'المسؤول عن الإجراء' : 'Action owner'}
                <select value={owner} onChange={(e) => setOwner(e.target.value)}><option value="">{ar ? 'أنا' : 'Me'}</option>{w.owners.map((o) => <option key={o.id} value={o.id}>{person(o.name)}</option>)}</select></label>}
            </div>)}
          <label className="f">{ar ? 'ملاحظة (اختيارية)' : 'Note (optional)'}<input type="text" maxLength={600} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <div className="row">
            <button className="btn sm primary" disabled={busy || (closing && (!resolution || !(chosen || note.trim())))} onClick={confirm}>{ar ? 'تأكيد' : 'Confirm'}</button>
            <button className="btn sm ghost" onClick={reset}>{ar ? 'إلغاء' : 'Cancel'}</button>
          </div>
        </div>)}
      {error && <p className="wf-error" role="alert">{error}</p>}

      <details className="wf-history">
        <summary>{ar ? 'سجل الحالة' : 'Case history'} ({w.history.length})</summary>
        <ol>{w.history.map((h, i) => <li key={i}><span className="small muted num">{when(h.at, ar)}</span> <b>{historyName(h.event, ar)}</b>{h.resolution && <> · {resolutionName(h.resolution, ar)}</>} <span className="small muted">{h.by ? person(h.by) : 'WASHEEJ'}</span>{h.note && <div className="small" dir="auto">{h.note}</div>}</li>)}</ol>
      </details>
    </div>
  )
}

function OpenAction({ a, ar, busy, canChange, change }: { a: Action; ar: boolean; busy: boolean; canChange: boolean; change: (body: unknown) => void }) {
  const [ending, setEnding] = useState<'done' | 'cancelled' | null>(null)
  const list = ending === 'done' ? REASONS[a.type === 'contact_customer' ? 'done_contact_customer' : 'done'] : REASONS.cancelled
  return (
    <li>
      <div className="wf-action-head"><b>{actionName(a.type, ar)}</b><span className="pill wf-in_review">{actionStatusName(a.status, ar)}</span></div>
      <span className="small muted">{person(a.owner)}{a.notes && <> · <bdi>{a.notes}</bdi></>}</span>
      {canChange && a.type !== 'escalate_supervisor' && !ending && (
        <div className="row">
          {a.status === 'planned' && <button className="btn sm primary" disabled={busy} onClick={() => change({ status: 'in_progress' })}>{ar ? 'بدأت' : 'Start'}</button>}
          {a.status === 'in_progress' && <button className="btn sm primary" disabled={busy} onClick={() => setEnding('done')}>{ar ? 'أنجز' : 'Mark done'}</button>}
          <button className="btn sm ghost" disabled={busy} onClick={() => setEnding('cancelled')}>{ar ? 'ألغِ' : 'Cancel action'}</button>
        </div>)}
      {ending && (
        <div className="wf-chips" role="group" aria-label={ending === 'done' ? (ar ? 'النتيجة' : 'Outcome') : (ar ? 'سبب الإلغاء' : 'Reason to cancel')}>
          <span className="small muted">{ending === 'done' ? (ar ? 'النتيجة:' : 'Outcome:') : (ar ? 'سبب الإلغاء:' : 'Why cancel:')}</span>
          {list.map((p) => <button key={p[0]} className="chip" disabled={busy} onClick={() => change(ending === 'done' ? { status: 'done', outcome: p[ar ? 1 : 0] } : { status: 'cancelled', notes: p[ar ? 1 : 0] })}>{p[ar ? 1 : 0]}</button>)}
          <button className="btn sm ghost" onClick={() => setEnding(null)}>{ar ? 'رجوع' : 'Back'}</button>
        </div>)}
    </li>
  )
}
