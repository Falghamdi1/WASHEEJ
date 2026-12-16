// Where a case stands, left to right: raised, reviewed, the manager's decision, the action, the customer contact, the
// outcome; and one line saying whose turn it is. Everything shown comes from the server.
import { Check } from 'lucide-react'
import { fmtDate } from './api'
import { useT } from './i18n'
import { actionName, actionStatusName, nextName, person, resolutionName, usePlatform, when, type Workflow } from './platform'
import { decided } from './plain'

type Decision = { decided_at: string; decision: string; rm_id: string }
type State = 'done' | 'now' | 'todo'

export default function CaseJourney({ w, decision, openedOn }: { w: Workflow | null; decision?: Decision; openedOn: string }) {
  const { lang } = useT()
  const ar = lang === 'ar'
  const { me } = usePlatform()
  const decidedBy = decision && (me && decision.rm_id === me.email ? (ar ? 'أنت' : 'you') : decision.rm_id.split('@')[0])

  const reviewed = w && !['new', 'in_review'].includes(w.status)
  const current = w ? [...w.actions].reverse().find((a) => a.status === 'planned' || a.status === 'in_progress') || [...w.actions].reverse().find((a) => a.status === 'done') : null
  const closed = w?.status === 'closed'
  const steps: { key: string; title: string; value: string; sub?: string; state: State }[] = [
    { key: 'raised', title: ar ? 'رُصدت' : 'Raised', value: w?.raised_by ? person(w.raised_by) : 'WASHEEJ', sub: w?.raised_by ? (ar ? `صعّدها · ${when(w.escalated_at, ar)}` : `escalated it · ${when(w.escalated_at, ar)}`) : fmtDate(openedOn, lang), state: 'done' },
    ...(w ? [{ key: 'review', title: ar ? 'المراجعة' : 'Review', value: person(w.assignee), sub: reviewed ? (ar ? 'تمت' : 'done') : w.status === 'in_review' ? (ar ? 'جارية' : 'in progress') : (ar ? 'لم تبدأ' : 'not started'),
      state: (reviewed ? 'done' : 'now') as State }] : []),
    { key: 'decision', title: ar ? 'قرار مدير العلاقة' : "Manager's decision", value: decision ? decided(decision.decision, lang) : (ar ? 'لم يُتخذ' : 'Not decided'),
      sub: decision ? `${decidedBy} · ${when(decision.decided_at, ar)}` : w?.manager ? person(w.manager) : undefined, state: decision ? 'done' : reviewed || !w ? 'now' : 'todo' },
  ]
  if (w) {
    steps.push(
      { key: 'action', title: ar ? 'الإجراء' : 'Action', value: current ? actionName(current.type, ar) : (ar ? 'لا إجراء بعد' : 'None yet'),
        sub: current ? `${actionStatusName(current.status, ar)} · ${person(current.owner)}${current.due_on ? ` · ${ar ? 'حتى' : 'due'} ${fmtDate(current.due_on, lang)}` : ''}` : undefined,
        state: current ? (current.status === 'done' ? 'done' : 'now') : 'todo' },
      { key: 'contact', title: ar ? 'التواصل مع العميل' : 'Customer contact', value: { none: ar ? 'غير مخطط' : 'Not planned', pending: ar ? 'بانتظار التنفيذ' : 'Pending', done: ar ? 'تم' : 'Completed' }[w.contact],
        state: w.contact === 'done' ? 'done' : w.contact === 'pending' ? 'now' : 'todo' })
  }
  // a recorded outcome (slice d) leads; closes recorded before it say so rather than guess one
  const recorded = w?.resolution ? resolutionName(w.resolution, ar) : null
  steps.push({ key: 'outcome', title: ar ? 'النتيجة' : 'Outcome', value: recorded || w?.outcome || (closed ? (ar ? 'أُغلقت' : 'Closed') : (ar ? 'مفتوحة' : 'Open')),
    sub: recorded ? w?.outcome || undefined : closed && w ? (ar ? 'لم تُسجَّل نتيجة من القائمة' : 'No outcome from the list recorded') : undefined, state: closed ? 'done' : 'todo' })

  return (
    <section className="journey3" aria-label={ar ? 'مسار الحالة' : 'Case progress'}>
      {w?.next && (
        <p className={`j-next${w.next.mine ? ' mine' : ''}`}>
          <b>{w.next.mine ? (ar ? 'دورك الآن' : 'Your turn') : (ar ? 'الخطوة التالية' : 'Next')}</b>
          <span>{nextName(w.next, ar)}</span>
          {!w.next.mine && w.next.who && <span className="muted">{person(w.next.who)}</span>}
        </p>
      )}
      <ol>
        {steps.map((s) => (
          <li key={s.key} className={s.state}>
            <span className="j-dot" aria-hidden>{s.state === 'done' && <Check size={11} strokeWidth={3} />}</span>
            <span className="j-title">{s.title}</span>
            <span className="j-value" dir="auto">{s.value}</span>
            {s.sub && <span className="j-sub">{s.sub}</span>}
          </li>
        ))}
      </ol>
    </section>
  )
}
