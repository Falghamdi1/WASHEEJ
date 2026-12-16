// Stage 5 slice a: the text of every refusal code, in English and Arabic. The codes are exactly those of
// washeej/api/refusal.py CODES (checked by tests/test_s5_refusals.py). One code per line: [English, Arabic].
type Pair = [string, string]

export const REFUSALS: Record<string, Pair> = {
  sign_in: ['Please sign in.', 'يرجى تسجيل الدخول.'],
  role_not_allowed: ['Your role does not allow this step.', 'دورك لا يسمح بهذه الخطوة.'],
  platform_off: ['Case management is not switched on.', 'إدارة الحالات غير مفعّلة.'],
  contacts_not_allowed: ['Your role cannot see contact details.', 'دورك لا يسمح بعرض بيانات التواصل.'],
  case_not_found: ['This case was not found, or it is outside your portfolio.', 'لم يُعثر على هذه الحالة، أو أنها خارج محفظتك.'],
  case_not_processed: ['This case has not been processed yet.', 'لم تُعالَج هذه الحالة بعد.'],
  customer_not_delivered: ['This customer is not available yet at the current simulated date.', 'هذا العميل غير متاح بعد في التاريخ المحاكى الحالي.'],
  unknown_step: ['This step is not known.', 'هذه الخطوة غير معروفة.'],
  no_such_action: ['This action was not found.', 'لم يُعثر على هذا الإجراء.'],
  no_such_notification: ['This notification was not found.', 'لم يُعثر على هذا التنبيه.'],
  no_such_user: ['This user was not found.', 'لم يُعثر على هذا المستخدم.'],
  no_such_grant: ['This access grant was not found.', 'لم يُعثر على صلاحية الوصول هذه.'],
  dataset_not_loaded: ['This dataset is not loaded.', 'مجموعة البيانات هذه غير محمّلة.'],
  unknown_dataset: ['This dataset is not known.', 'مجموعة البيانات هذه غير معروفة.'],
  customer_not_in_dataset: ['This customer is not in the chosen dataset.', 'هذا العميل ليس ضمن مجموعة البيانات المختارة.'],
  step_not_allowed_in_status: ['This step cannot be taken while the case is in its current status.', 'لا يمكن تنفيذ هذه الخطوة والحالة في وضعها الحالي.'],
  escalation_needs_reason: ['An escalation needs a reason.', 'التصعيد يحتاج إلى سبب.'],
  no_rm_covers_customer: ['No relationship manager covers this customer.', 'لا يوجد مدير علاقة مسؤول عن هذا العميل.'],
  rm_cannot_escalate_own: ['You are this case\'s relationship manager: review it, or escalate it to a supervisor.', 'أنت مدير العلاقة لهذه الحالة: راجعها بنفسك أو صعّدها إلى المشرف.'],
  close_needs_explanation: ['Closing a case needs an explanation.', 'إغلاق الحالة يحتاج إلى توضيح.'],
  open_actions_first: ['Finish or cancel the open actions first.', 'أكمل الإجراءات المفتوحة أو ألغِها أولاً.'],
  supervisor_only_return: ['Only a supervisor can return an escalation.', 'المشرف وحده يمكنه إعادة التصعيد.'],
  awaiting_approval: ['This case is waiting for a supervisor\'s approval.', 'هذه الحالة بانتظار موافقة المشرف.'],
  no_supervisor_to_approve: ['No other supervisor of this team can approve this step.', 'لا يوجد مشرف آخر في هذا الفريق يمكنه الموافقة على هذه الخطوة.'],
  no_pending_approval: ['This case is not waiting for an approval.', 'هذه الحالة ليست بانتظار أي موافقة.'],
  approval_needs_team_supervisor: ['Only a supervisor of the relationship manager\'s team can decide this.', 'القرار هنا لمشرف فريق مدير العلاقة وحده.'],
  cannot_approve_own_request: ['You asked for this step, so another supervisor must decide it.', 'أنت من طلب هذه الخطوة، لذا يقرر فيها مشرف آخر.'],
  refusal_needs_note: ['A refusal needs a note.', 'الرفض يحتاج إلى ملاحظة توضح سببه.'],
  close_needs_outcome: ['Closing a case needs an outcome from the list.', 'إغلاق الحالة يحتاج إلى اختيار نتيجة من القائمة.'],
  unknown_outcome: ['That outcome is not in the list.', 'هذه النتيجة ليست ضمن القائمة.'],
  unknown_action_type: ['This action type is not in the playbook.', 'نوع الإجراء هذا غير موجود في دليل الإجراءات.'],
  action_not_allowed_in_status: ['An action cannot be added while the case is in its current status.', 'لا يمكن إضافة إجراء والحالة في وضعها الحالي.'],
  owner_not_eligible: ['The owner must be a manager or supervisor who can see this case.', 'يجب أن يكون المسؤول مدير علاقة أو مشرفاً يمكنه رؤية هذه الحالة.'],
  action_step_not_allowed: ['The action cannot move to that status.', 'لا يمكن نقل الإجراء إلى هذا الوضع.'],
  supervisor_escalation_returned_by_supervisor: ['A supervisor escalation is finished when the supervisor returns it.', 'ينتهي التصعيد إلى المشرف عندما يعيده المشرف.'],
  action_done_needs_outcome: ['A finished action needs an outcome.', 'الإجراء المكتمل يحتاج إلى نتيجة.'],
  action_cancel_needs_reason: ['A cancelled action needs a reason.', 'الإجراء الملغى يحتاج إلى سبب.'],
  decision_invalid: ['The decision is not valid: check the reason and note.', 'القرار غير صالح: تحقق من السبب والملاحظة.'],
  account_fields_needed: ['An email, a known role and a password of at least 10 characters are needed.', 'يلزم بريد إلكتروني ودور معروف وكلمة مرور لا تقل عن 10 أحرف.'],
  email_taken: ['That email already has an account.', 'هذا البريد الإلكتروني مسجّل بحساب آخر.'],
  unknown_role: ['This role is not known.', 'هذا الدور غير معروف.'],
  admin_own_account: ['An administrator does not change their own account here.', 'لا يعدّل مدير النظام حسابه من هنا.'],
  grant_fields_needed: ['A grant needs a known kind and a value.', 'صلاحية الوصول تحتاج إلى نوع معروف وقيمة.'],
  choose_dataset_first: ['Choose a dataset first.', 'اختر مجموعة بيانات أولاً.'],
  unknown_action: ['This action is not known.', 'هذا الإجراء غير معروف.'],
  lab_request_invalid: ['The live lab could not do that.', 'تعذّر على المختبر المباشر تنفيذ ذلك.'],
  finish_replay_first: ['Finish the replay first: evaluation is done only after processing.', 'أكمل إعادة التشغيل أولاً: لا يتم التقييم إلا بعد المعالجة.'],
  import_too_large: ['The import is larger than 25 MB.', 'حجم الملفات المستوردة أكبر من 25 ميغابايت.'],
  import_bad_json: ['Expected JSON with a name and files.', 'المتوقع ملف JSON يتضمن اسماً وملفات.'],
  import_bad_name: ['Name: 1 to 40 lower-case letters, digits or _.', 'الاسم: من 1 إلى 40 حرفاً لاتينياً صغيراً أو رقماً أو _.'],
  import_missing_files: ['The customers and monthly files are required.', 'ملفا العملاء والبيانات الشهرية مطلوبان.'],
  import_bad_csv: ['A file is not a readable CSV.', 'أحد الملفات ليس ملف CSV قابلاً للقراءة.'],
  dataset_exists: ['A dataset with this name already exists.', 'توجد مجموعة بيانات بهذا الاسم.'],
  unknown_filter_value: ['A filter value is not known.', 'إحدى قيم التصفية غير معروفة.'],
  pdf_unavailable: ['The PDF engine is not available; use the page\'s Print / Save as PDF instead.', 'محرك PDF غير متاح؛ استخدم الطباعة أو الحفظ بصيغة PDF من الصفحة.'],
  pdf_timeout: ['The PDF engine took too long; use the page\'s Print / Save as PDF instead.', 'استغرق محرك PDF وقتاً طويلاً؛ استخدم الطباعة أو الحفظ بصيغة PDF من الصفحة.'],
}

/** The refusal's text in the user's language, from the code in the server's answer; null when there is no known code. */
export function refusalText(raw: string, ar: boolean): string | null {
  const m = /"code":\s*"([a-z_]+)"/.exec(raw)
  const pair = m ? REFUSALS[m[1]] : undefined
  return pair ? pair[ar ? 1 : 0] : null
}
