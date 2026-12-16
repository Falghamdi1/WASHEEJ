// Platform mode (roles, case-to-action). The server decides: when /api/ops/me answers 404 the app behaves as before.
// What is shown here is convenience only; every permission is enforced by the server.
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { post } from './api'
import { refusalText } from './refusals'

export type Me = { name: string; email: string; role: Role; customers: string[]; can: string[] }
export type Role = 'admin' | 'rm' | 'supervisor' | 'analyst' | 'junior' | 'reviewer'
export type Action = { id: number; type: string; status: string; owner: string | null; due_on: string | null; notes: string; outcome: string; created_at: string; completed_at: string | null }
export type Next = { step: string; action: string | null; who: string | null; mine: boolean }
/** A step waiting for a supervisor of the RM's team (Stage 5 slice c). The case does not move until they answer. */
export type Approval = { kind: string; requested_by: string | null; requested_at: string; note: string; concern: string; owner: string | null; due_on: string | null; resolution: string | null }
export type Workflow = {
  case_id: string; status: string; allowed: string[]; action_types: string[]; assignee: string | null; manager: string | null; actions: Action[]
  next: Next | null; raised_by: string | null; escalated_at: string | null; opened_at: string | null; contact: 'none' | 'pending' | 'done'
  outcome: string; owners: { id: number; name: string }[]
  approval: Approval | null
  resolution: string | null; resolutions: string[]
  history: { event: string; to: string; by: string | null; note: string; at: string; resolution: string | null }[]
}

type Ctx = { loading: boolean; me: Me | null; can: (capability: string) => boolean }
const C = createContext<Ctx>({ loading: false, me: null, can: () => true })

export function PlatformProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<{ loading: boolean; me: Me | null }>({ loading: true, me: null })
  useEffect(() => {
    fetch('/api/ops/me').then(async (r) => setState({ loading: false, me: r.ok && (r.headers.get('content-type') || '').includes('json') ? await r.json() : null })).catch(() => setState({ loading: false, me: null }))
  }, [])
  // platform mode off: nothing is restricted (the server restricts nothing either)
  const can = (capability: string) => !state.me || state.me.can.includes(capability)
  return <C.Provider value={{ ...state, can }}>{children}</C.Provider>
}
export const usePlatform = () => useContext(C)

/** A change request. Returns the new data, or the server's reason for refusing it, in the user's language when the
 *  answer carries a refusal code (Stage 5 slice a; web/src/refusals.ts). */
export async function send<T>(path: string, body: unknown = {}, ar = false): Promise<{ data: T; error: null } | { data: null; error: string }> {
  try {
    return { data: await post<T>(path, body), error: null }
  } catch (e) {
    const text = String(e)
    const detail = /"detail":\s*"([^"]+)"/.exec(text)
    return { data: null, error: refusalText(text, ar) ?? (detail ? detail[1] : text) }
  }
}

type Pair = [string, string]
const pick = (map: Record<string, Pair>, key: string, ar: boolean) => (map[key] || [key, key])[ar ? 1 : 0]
const ROLE: Record<string, Pair> = {
  admin: ['System administrator', 'مدير النظام'], rm: ['Relationship manager', 'مدير علاقة'], supervisor: ['Team supervisor', 'مشرف الفريق'],
  analyst: ['Banking analyst', 'محلل مصرفي'], junior: ['Junior team member', 'عضو فريق مبتدئ'],
  reviewer: ['Reviewer (read only)', 'مراجع (اطلاع فقط)'],
}
const STATUS: Record<string, Pair> = {
  new: ['New', 'جديدة'], in_review: ['In review', 'قيد المراجعة'], escalated: ['Escalated to the manager', 'مصعّدة إلى المدير'],
  rm_review: ['With the relationship manager', 'لدى مدير العلاقة'], action_open: ['Action in progress', 'إجراء قيد التنفيذ'],
  monitoring: ['Being monitored', 'قيد المتابعة'], with_supervisor: ['With the supervisor', 'لدى المشرف'], closed: ['Closed', 'مغلقة'],
}
const ACTION: Record<string, Pair> = {
  contact_customer: ['Contact the customer', 'التواصل مع العميل'], relationship_review: ['Schedule a relationship review', 'تحديد موعد لمراجعة العلاقة'],
  request_information: ['Request more information', 'طلب معلومات إضافية'], refer_department: ['Refer to another department', 'إحالة إلى إدارة أخرى'],
  escalate_supervisor: ['Escalate to a supervisor', 'تصعيد إلى المشرف'], continue_monitoring: ['Keep monitoring', 'مواصلة المتابعة'],
  close_with_explanation: ['Close with an explanation', 'إغلاق مع توضيح'],
}
const ACTION_STATUS: Record<string, Pair> = { planned: ['Planned', 'مخطط'], in_progress: ['In progress', 'قيد التنفيذ'], done: ['Done', 'منجز'], cancelled: ['Cancelled', 'ملغى'] }
const NOTICE: Record<string, Pair> = {
  new_case: ['New case assigned to you', 'حالة جديدة أسندت إليك'], escalated: ['A case was escalated to you', 'صُعّدت إليك حالة'],
  to_supervisor: ['A case needs your decision', 'حالة تحتاج قرارك'], returned: ['The supervisor returned a case', 'أعاد المشرف الحالة'],
  action_assigned: ['An action was assigned to you', 'أسند إليك إجراء'],
  approval_requested: ['A step needs your approval', 'خطوة تحتاج موافقتك'], approval_granted: ['Your request was approved', 'تمت الموافقة على طلبك'],
  approval_refused: ['Your request was refused', 'رُفض طلبك'],
}
// What closing a case recorded (Stage 5 slice d). Recorded events only: never amounts, never retention claims.
const RESOLUTION: Record<string, Pair> = {
  seasonal_or_one_off: ['Seasonal or one-off change', 'تغيّر موسمي أو عارض'],
  customer_explained: ['The customer explained the change', 'أوضح العميل سبب التغيّر'],
  business_contraction_confirmed: ['Business contraction confirmed', 'تأكّد انكماش نشاط العميل'],
  relationship_kept: ['Relationship kept', 'استمرت العلاقة'],
  relationship_reduced: ['Relationship reduced', 'تقلّصت العلاقة'],
  no_action_needed: ['No action needed', 'لا حاجة إلى إجراء'],
  other: ['Other (see the explanation)', 'أخرى (انظر التوضيح)'],
}
const STEP: Record<string, Pair> = {
  start_review: ['Start review', 'ابدأ المراجعة'], escalate: ['Escalate to the manager', 'صعّد إلى المدير'], accept: ['Accept the case', 'استلم الحالة'],
  resume: ['Back to review', 'أعد للمراجعة'], return_from_supervisor: ['Return to the manager', 'أعد إلى المدير'], close: ['Close the case', 'أغلق الحالة'],
  approve: ['Approve the request', 'الموافقة على الطلب'], refuse: ['Refuse the request', 'رفض الطلب'],
}
const NEXT: Record<string, Pair> = {
  review: ['Start the review', 'بدء المراجعة'], escalate_or_finish: ['Review and escalate', 'المراجعة والتصعيد'], accept: ['Accept the escalation', 'استلام التصعيد'],
  choose_action: ['Decide and choose an action', 'اتخاذ القرار واختيار الإجراء'], carry_out: ['Carry out', 'تنفيذ'],
  supervisor_decides: ["Supervisor's decision", 'قرار المشرف'], check_again: ['Check again, then continue', 'إعادة الفحص ثم المتابعة'],
  close_or_follow_up: ['Close the case or add a follow-up', 'إغلاق الحالة أو إضافة متابعة'],
  approve_or_refuse: ["Supervisor's approval", 'موافقة المشرف'],
}
export const nextName = (n: Next, ar: boolean) => (n.step === 'carry_out' && n.action ? `${pick(NEXT, n.step, ar)}: ${pick(ACTION, n.action, ar)}` : pick(NEXT, n.step, ar))
/** Demonstration accounts carry "(demo)" in their names; the screens already say the data is synthetic. */
export const person = (name: string | null | undefined) => (name || '-').replace(' (demo)', '')
/** When a person did something: real clock time, not the replay's simulated date. */
export const when = (iso: string | null | undefined, ar: boolean) => {
  if (!iso) return ''
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`)          // stored in UTC
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  if (d.toDateString() === new Date().toDateString()) return `${ar ? 'اليوم' : 'today'} ${time}`
  return `${d.toLocaleDateString(ar ? 'ar-SA-u-ca-gregory-nu-latn' : 'en-GB', { day: 'numeric', month: 'short' })} ${time}`
}
export const roleName = (k: string, ar: boolean) => pick(ROLE, k, ar)
export const statusName = (k: string, ar: boolean) => pick(STATUS, k, ar)
export const actionName = (k: string, ar: boolean) => pick(ACTION, k, ar)
export const actionStatusName = (k: string, ar: boolean) => pick(ACTION_STATUS, k, ar)
export const noticeName = (k: string, ar: boolean) => pick(NOTICE, k, ar)
export const stepName = (k: string, ar: boolean) => pick(STEP, k, ar)
export const resolutionName = (k: string, ar: boolean) => pick(RESOLUTION, k, ar)
/** What a waiting request asks for: closing the case, or the action it would add. */
export const approvalKindName = (k: string, ar: boolean) => (k === 'close' ? (ar ? 'إغلاق الحالة' : 'Closing the case') : actionName(k, ar))
export const historyName = (event: string, ar: boolean) => {
  const [head, tail] = event.split(':')
  if (head === 'created') return ar ? 'أُنشئت الحالة' : 'Case created'
  if (head === 'add_action') return `${ar ? 'إجراء' : 'Action'}: ${actionName(tail, ar)}`
  if (head === 'action') return `${ar ? 'حالة الإجراء' : 'Action'}: ${actionStatusName(tail, ar)}`
  if (head === 'approval_asked') return `${ar ? 'طلب موافقة' : 'Approval requested'}: ${approvalKindName(tail, ar)}`
  if (head === 'approval_granted') return ar ? 'وافق المشرف' : 'Supervisor approved'
  if (head === 'approval_refused') return ar ? 'رفض المشرف' : 'Supervisor refused'
  return stepName(event, ar)
}
