import { CheckCircle2, CircleHelp, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useT } from '../i18n'
import { setUiV2, useUiV2 } from '../uiv2'
import { Empty, Sheet, SkelRows, useData } from '../ui'

type Rt = {
  label: string; llm_mode: string
  llm: { backend: string; model: string; endpoint: string; endpoint_host: string; endpoint_is_local: boolean; endpoint_is_approved_internal: boolean
    model_info: { available: boolean | null; name?: string; digest?: string; size_bytes?: number; parameters?: string; quantization?: string; family?: string; reason?: string }; note: string }
  guard: { active: boolean; blocked_attempts: number; blocked_hosts: string[]; connections_checked: number }
  data_sent_to_model: { sent: string[]; never_sent: string[] }
  not_covered: string
}

// "Where this runs": only facts measured at runtime. No compliance wording.
export default function Runtime() {
  const { lang, tx } = useT()
  const ar = lang === 'ar'
  const ui2 = useUiV2()
  const { data: d, error, loading } = useData<Rt>('/api/runtime', [], true)
  if (error) return <div className="page"><Empty title={ar ? 'تعذّر قراءة حالة التشغيل.' : 'Could not read the runtime status.'} /></div>
  if (loading || !d) return <div className="page"><SkelRows n={8} /></div>
  const mi = d.llm.model_info
  const local = d.llm.endpoint_is_local || d.llm.endpoint_is_approved_internal
  const gb = mi.size_bytes ? `${(mi.size_bytes / 2 ** 30).toFixed(1)} ${ar ? 'غيغابايت' : 'GB'}` : '-'
  return (
    <div className="page">
      <div className="page-head">
        <div><h1>{ar ? 'أين يعمل وشيج' : 'Where this runs'}</h1>
          <p className="muted">{ar ? 'ما نقيسه أثناء التشغيل فقط. لا ادعاءات امتثال.' : 'Only what is measured while it runs. No compliance claims.'}</p></div>
      </div>

      <div className="ledger" style={{ marginBottom: 16 }}>
        <div><div className="k">{ar ? 'نموذج الذكاء الاصطناعي' : 'AI model'}</div><div className="v" style={{ fontSize: 17 }}>{d.llm.model}</div></div>
        <div><div className="k">{ar ? 'العنوان' : 'Endpoint'}</div><div className="v num" style={{ fontSize: 15 }}>{d.llm.endpoint_host}</div></div>
        <div><div className="k">{ar ? 'اتصالات خارجية محجوبة' : 'Outside connections blocked'}</div>
          <div className="v">{d.guard.active ? d.guard.blocked_attempts : '-'}<small>{d.guard.active ? (ar ? `من ${d.guard.connections_checked} فحصاً` : `of ${d.guard.connections_checked} checked`) : (ar ? 'الحارس غير مفعّل' : 'guard off')}</small></div></div>
      </div>

      <div className="grid g-2-1">
        <Sheet title={ar ? 'النموذج المحلي' : 'The local model'}>
          <div className={`gate ${local ? 'pass' : 'block'}`}>{local ? <ShieldCheck size={16} /> : <ShieldAlert size={16} />}
            <div>{local ? (ar ? 'يعمل على هذا الجهاز (أو خادم داخلي معتمد).' : 'Runs on this machine (or an approved internal server).')
              : (ar ? 'العنوان ليس محلياً.' : 'The endpoint is not local.')}</div></div>
          <dl className="qa" style={{ marginTop: 12 }}>
            <dt>{ar ? 'الحالة' : 'Status'}</dt><dd>{mi.available ? (ar ? 'محمّل ومتاح' : 'Installed and reachable') : (mi.reason ? tx(mi.reason) : (ar ? 'غير متاح' : 'Not available'))}</dd>
            {mi.available && <><dt>{ar ? 'بصمة الأوزان' : 'Weights fingerprint'}</dt><dd className="num">{mi.digest}</dd>
              <dt>{ar ? 'الحجم' : 'Size'}</dt><dd className="num">{mi.parameters} · {mi.quantization} · {gb}</dd></>}
            <dt>{ar ? 'الواجهة' : 'Backend'}</dt><dd>{d.llm.backend} · {d.llm.endpoint}</dd>
            <dt>{ar ? 'الوضع الافتراضي' : 'Default mode'}</dt><dd>{d.llm_mode === 'local' ? (ar ? 'نموذج محلي' : 'Local model') : (ar ? 'قالب ثابت بدون نموذج' : 'Fixed template, no model')}</dd>
          </dl>
          <p className="small muted" style={{ marginTop: 10 }}>{ar ? 'النموذج لا ينتج أي رقم. فحص الأدلة يمنع أي رقم غير موثّق.' : 'The model never produces a number. The evidence gate blocks any figure the evidence does not back.'}</p>
        </Sheet>

        <Sheet title={ar ? 'ماذا يصل إلى النموذج' : 'What reaches the model'}>
          <h3 className="colh">{ar ? 'يُرسل' : 'Sent'}</h3>
          <ul className="plain">{d.data_sent_to_model.sent.map((x) => <li key={x}><CheckCircle2 size={13} /> {tx(x)}</li>)}</ul>
          <h3 className="colh">{ar ? 'لا يُرسل أبداً' : 'Never sent'}</h3>
          <ul className="plain">{d.data_sent_to_model.never_sent.map((x) => <li key={x}>{tx(x)}</li>)}</ul>
        </Sheet>
      </div>

      <Sheet title={ar ? 'حارس الاتصالات' : 'The connection guard'}>
        {d.guard.active ? (
          <div className={`gate ${d.guard.blocked_attempts === 0 ? 'pass' : 'block'}`}>{d.guard.blocked_attempts === 0 ? <ShieldCheck size={16} /> : <ShieldAlert size={16} />}
            <div>{d.guard.blocked_attempts === 0
              ? (ar ? `فُحص ${d.guard.connections_checked} اتصالاً في هذه الجلسة ولم تحاول العملية الوصول لأي جهة خارجية.` : `${d.guard.connections_checked} connections were checked in this session and this process tried to reach no outside host.`)
              : (ar ? `حُجبت ${d.guard.blocked_attempts} محاولات: ${d.guard.blocked_hosts.join('، ')}` : `${d.guard.blocked_attempts} attempts were blocked: ${d.guard.blocked_hosts.join(', ')}`)}</div></div>
        ) : (
          <div className="gate" style={{ background: 'var(--panel)' }}><CircleHelp size={16} /><div>{ar ? 'الحارس غير مفعّل. شغّل الخادم مع WASHEEJ_OFFLINE=1 ليحجب ويحصي أي اتصال خارجي.' : 'The guard is off. Start the server with WASHEEJ_OFFLINE=1 to block and count every outside connection.'}</div></div>
        )}
        <p className="small muted" style={{ marginTop: 10 }}>{tx(d.not_covered)}</p>
      </Sheet>
      <Sheet title={ar ? 'شكل الواجهة' : 'Interface'}>
        <div className="ui-switch">
          <div className="seg" role="group" aria-label={ar ? 'شكل الواجهة' : 'Interface'}>
            <button className={!ui2 ? 'on' : ''} aria-pressed={!ui2} onClick={() => setUiV2(false)}>{ar ? 'الكلاسيكية' : 'Classic'}</button>
            <button className={ui2 ? 'on' : ''} aria-pressed={ui2} onClick={() => setUiV2(true)}>{ar ? 'المبسّطة (تجريبية)' : 'Simplified (preview)'}</button>
          </div>
          <span className="small muted">{ar ? 'تطوي الصفحات الداعمة في قائمة واحدة، وتُبقي في النظرة العامة الأهم فقط، وتضيف الثقة وجملة ملخّصة. لا يتغير أي رقم.' : 'Folds the supporting pages into one menu, keeps only the essentials on the overview, and adds a confidence line and a one-sentence customer summary. No figure changes.'}</span>
        </div>
      </Sheet>
      <p className="small muted" style={{ marginTop: 12 }}>{tx(d.label)}</p>
    </div>
  )
}
