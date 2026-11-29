// The case-to-action panel: who has the case, what can be done now, the actions and their outcomes.
// The server lists what this user may do from the case's current status; the buttons follow that list.
import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { fmtDate, get } from './api'
import { useT } from './i18n'
import { actionName, actionStatusName, historyName, send, statusName, stepName, type Action, type Workflow } from './platform'

const NEEDS_NOTE = new Set(['escalate', 'close', 'return_from_supervisor'])

export default function CaseActions({ caseId }: { caseId: string }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const [w, setW] = useState<Workflow | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [step, setStep] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [type, setType] = useState('')
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => { get<Workflow>(`/api/ops/cases/${caseId}`).then(setW).catch(() => setW(null)) }, [caseId])
  useEffect(load, [load])
  if (!w) return <p className="small muted">{ar ? 'لا يوجد مسار عمل لهذه الحالة.' : 'This case has no workflow: it did not need a person.'}</p>

  const run = async (path: string, body: unknown) => {
    setBusy(true); setError(null)
    const r = await send<Workflow>(path, body)
    setBusy(false)
    if (r.error !== null) { setError(r.error); return }
    setW(r.data); setStep(null); setNote(''); setType('')
  }
  const press = (s: string) => (NEEDS_NOTE.has(s) ? (setStep(s), setError(null)) : run(`/api/ops/cases/${caseId}/${s}`, {}))
  const open = w.actions.filter((a) => a.status === 'planned' || a.status === 'in_progress')

  return (
    <div className="wf">
      <div className="wf-state">
        <span className={`pill wf-${w.status}`}>{statusName(w.status, ar)}</span>
        <span className="small muted">{ar ? 'المسؤول' : 'Assigned to'}: <b>{w.assignee || '-'}</b>{w.manager && w.manager !== w.assignee && <> · {ar ? 'مدير العلاقة' : 'Manager'}: <b>{w.manager}</b></>}</span>
      </div>
      <div className="wf-buttons">
        {w.allowed.filter((s) => s !== 'add_action').map((s) => (
          <button key={s} className={`btn sm${s === 'close' ? '' : ' primary'}`} disabled={busy} onClick={() => press(s)}>{stepName(s, ar)}</button>))}
        {w.allowed.includes('add_action') && (
          <select aria-label={ar ? 'اختر إجراءً' : 'Choose an action'} value={type} onChange={(e) => { setType(e.target.value); setStep(null); setError(null) }}>
            <option value="">{ar ? 'اختر إجراءً…' : 'Choose an action…'}</option>
            {w.action_types.map((a) => <option key={a} value={a}>{actionName(a, ar)}</option>)}
          </select>)}
      </div>
      {(step || type) && (
        <div className="wf-form">
          <label className="f">{step ? stepName(step, ar) : actionName(type, ar)}: {ar ? 'ملاحظة' : 'note'}
            <input type="text" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} autoFocus /></label>
          {type === 'contact_customer' && <p className="small muted">{ar ? 'يسجّل وشيج المهمة فقط. لا يُرسل أي شيء إلى العميل.' : 'WASHEEJ only records the task. Nothing is sent to the customer.'}</p>}
          <div className="row">
            <button className="btn sm primary" disabled={busy} onClick={() => step ? run(`/api/ops/cases/${caseId}/${step}`, { note }) : run(`/api/ops/cases/${caseId}/actions`, { type, notes: note })}>{ar ? 'تأكيد' : 'Confirm'}</button>
            <button className="btn sm ghost" onClick={() => { setStep(null); setType(''); setNote('') }}>{ar ? 'إلغاء' : 'Cancel'}</button>
          </div>
        </div>)}
      {error && <p className="wf-error" role="alert">{error}</p>}
      {open.length > 0 && <ul className="wf-actions">{open.map((a) => <OpenAction key={a.id} a={a} ar={ar} busy={busy} can={w.allowed.includes('add_action') || w.status === 'with_supervisor'}
        change={(body) => run(`/api/ops/actions/${a.id}`, body)} />)}</ul>}
      <details className="wf-history">
        <summary>{ar ? 'سجل الحالة' : 'Case history'} ({w.history.length})</summary>
        <ol>{w.history.map((h, i) => <li key={i}><b>{historyName(h.event, ar)}</b> <span className="small muted">{h.by || (ar ? 'وشيج' : 'WASHEEJ')} · {fmtDate(h.at.slice(0, 10), lang)}</span>{h.note && <div className="small" dir="auto">{h.note}</div>}</li>)}</ol>
        {w.actions.filter((a) => a.status === 'done' || a.status === 'cancelled').map((a) => <p key={a.id} className="small"><CheckCircle2 size={12} /> {actionName(a.type, ar)} · {actionStatusName(a.status, ar)}: <span dir="auto">{a.outcome}</span></p>)}
      </details>
    </div>
  )
}

function OpenAction({ a, ar, busy, can, change }: { a: Action; ar: boolean; busy: boolean; can: boolean; change: (body: unknown) => void }) {
  const [text, setText] = useState('')
  return (
    <li>
      <div><b>{actionName(a.type, ar)}</b> <span className="small muted">{actionStatusName(a.status, ar)} · {a.owner}</span>{a.notes && <div className="small" dir="auto">{a.notes}</div>}</div>
      {can && a.type !== 'escalate_supervisor' && (
        <div className="row">
          {a.status === 'planned' && <button className="btn sm" disabled={busy} onClick={() => change({ status: 'in_progress' })}>{ar ? 'بدأت' : 'Start'}</button>}
          <input type="text" aria-label={ar ? 'النتيجة أو سبب الإلغاء' : 'Outcome or reason to cancel'} placeholder={ar ? 'النتيجة أو سبب الإلغاء' : 'Outcome or reason to cancel'} value={text} onChange={(e) => setText(e.target.value)} />
          {a.status === 'in_progress' && <button className="btn sm primary" disabled={busy} onClick={() => change({ status: 'done', outcome: text })}>{ar ? 'أنجز' : 'Done'}</button>}
          <button className="btn sm ghost" disabled={busy} onClick={() => change({ status: 'cancelled', notes: text })}>{ar ? 'ألغِ' : 'Cancel'}</button>
        </div>)}
    </li>
  )
}
