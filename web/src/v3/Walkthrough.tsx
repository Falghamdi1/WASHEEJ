import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, X } from 'lucide-react'
import type { CaseRow } from '../api'
import { useT } from '../i18n'
import { useData } from '../ui'
import { markIntroSeen, useAuth } from './auth'

// Guided introduction. Every picture is the REAL page, loaded in a frame (?embed=1) with the demo's own records, so nothing shown here
// can drift from what the product does. The example customer is the first case in the live review queue.
type Slide = { id: string; src?: string; title: [string, string]; body: [string, string]; note?: [string, string] }
const W = 1280, H = 780

function Frame({ src, label }: { src: string; label: string }) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0.5)
  const [ready, setReady] = useState(false)
  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const f = () => setScale(el.clientWidth / W)
    f()
    const ro = new ResizeObserver(f)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  useEffect(() => setReady(false), [src])
  return (
    <div className="tour-frame" ref={box} style={{ aspectRatio: `${W} / ${H}` }} dir="ltr">
      {!ready && <div className="tour-skel" aria-hidden />}
      <iframe key={src} title={label} src={src} width={W} height={H} tabIndex={-1} aria-hidden="true" loading="eager" onLoad={() => setReady(true)}
        style={{ transform: `scale(${scale})`, opacity: ready ? 1 : 0 }} />
    </div>
  )
}

export default function Walkthrough() {
  const { lang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const { user } = useAuth()
  const { data } = useData<{ attention?: CaseRow[] }>('/api/overview')
  const [i, setI] = useState(0)
  const [dir, setDir] = useState(1)
  const first = data?.attention?.[0]
  const slides: Slide[] = useMemo(() => {
    const c = first ? `/cases/${encodeURIComponent(first.case_id)}` : '/cases'
    const eg: [string, string] | undefined = first ? [`Real example from the demo data: ${first.company_name}`, `مثال حقيقي من بيانات العرض: ${first.company_name}`] : undefined
    return [
      { id: 'welcome', title: ['Welcome to WASHEEJ', 'مرحباً بك في وَشيج'], body: ['Understand the relationship before it weakens.', 'نفهم العلاقة قبل أن تتراجع.'] },
      { id: 'overview', src: '/', title: ['See which relationships need you', 'اعرف أي العلاقات تحتاج اهتمامك'],
        body: ['WASHEEJ watches corporate customer activity and brings the meaningful changes to the top.', 'يراقب وشيج نشاط عملاء الشركات ويضع التغيّرات المهمة في المقدمة.'] },
      { id: 'detect', src: '/cases', title: ['Detect changes early', 'اكتشف التغيّر مبكراً'],
        body: ["Activity is compared with each customer's own history, sector and calendar. An alert is a reason to look, not proof of attrition.", 'يقارن وشيج النشاط بتاريخ كل عميل وقطاعه والتقويم. التنبيه سبب للمراجعة وليس دليلاً على فقدان العميل.'] },
      { id: 'investigate', src: c, title: ['Investigate the reasons', 'افحص الأسباب'],
        body: ['Competing explanations are weighed against the evidence. The answer can also be "inconclusive".', 'تُوزَن التفسيرات المتنافسة مقابل الأدلة، وقد تكون الإجابة «غير محسومة».'], note: eg },
      { id: 'evidence', src: `${c}?focus=evidence`, title: ['Review the evidence', 'راجع الأدلة'],
        body: ['What supports the reading, what points the other way, and what is not known.', 'ما يدعم التفسير، وما يعارضه، وما لا يزال غير معروف.'], note: eg },
      { id: 'decide', src: `${c}?focus=step`, title: ['Take informed action', 'اتخذ الإجراء بثقة'],
        body: ['A suggested step from a fixed playbook. You approve it, change it or dismiss it. Nothing contacts the customer automatically.', 'خطوة مقترحة من دليل إجراءات ثابت. تعتمدها أو تغيّرها أو ترفضها. لا يتصل وشيج بالعميل تلقائياً.'], note: eg },
      { id: 'ready', title: ["You're ready to explore WASHEEJ", 'أنت الآن جاهز لاستكشاف وَشيج'], body: ['Open a case, search a customer, record a decision.', 'افتح حالة، وابحث عن عميل، وسجّل قرارك.'] },
    ]
  }, [first])
  const n = slides.length, s = slides[i], last = i === n - 1
  const done = useCallback(() => { markIntroSeen(user); nav('/', { replace: true }) }, [nav, user])
  const go = useCallback((d: number) => { setDir(d); setI((x) => Math.min(n - 1, Math.max(0, x + d))) }, [n])
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') done()
      else if (e.key === 'ArrowRight') go(ar ? -1 : 1)
      else if (e.key === 'ArrowLeft') go(ar ? 1 : -1)
      else if (e.key === 'Enter' && !(e.target instanceof HTMLButtonElement)) { if (last) done(); else go(1) }
    }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [ar, go, done, last])
  const src = s.src ? `${s.src}${s.src.includes('?') ? '&' : '?'}embed=1` : null
  const cover = !src
  return (
    <div className={`tour-page${cover ? ' cover' : ''}`} role="region" aria-roledescription="presentation" aria-label={ar ? 'جولة تعريفية بوشيج' : 'WASHEEJ guided demo'}>
      <header className="tour-top">
        <div className="lb-top"><span className="w">WASHEEJ</span><span className="mark-sep">|</span><span className="ar">وشيج</span></div>
        <div className="tour-count num" dir="ltr" aria-live="polite" aria-label={ar ? `الشريحة ${i + 1} من ${n}` : `Slide ${i + 1} of ${n}`}>{i + 1} / {n}</div>
        <button className="btn ghost sm tour-skip" onClick={done}><X size={15} />{ar ? 'تخطي المقدمة' : 'Skip introduction'}</button>
      </header>
      <div className={`tour-slide ${dir > 0 ? 'fwd' : 'back'}`} key={s.id}>
        <div className="tour-copy">
          {cover && s.id === 'welcome' && !ar && <p className="tour-eyebrow ar" lang="ar">نفهم العلاقة قبل أن تتراجع</p>}
          <h1>{s.title[ar ? 1 : 0]}</h1>
          <p className="tour-body">{s.body[ar ? 1 : 0]}</p>
          {s.note && <p className="tour-note">{s.note[ar ? 1 : 0]}</p>}
          {last && <button className="btn primary lg" onClick={done}><Check size={17} />{ar ? 'ادخل إلى وشيج' : 'Enter WASHEEJ'}</button>}
        </div>
        {src && <Frame src={src} label={s.title[ar ? 1 : 0]} />}
      </div>
      <footer className="tour-nav">
        <button className="btn" onClick={() => go(-1)} disabled={i === 0} aria-label={ar ? 'السابق' : 'Back'}><ArrowLeft size={16} className="flip" />{ar ? 'السابق' : 'Back'}</button>
        <ol className="tour-dots" aria-hidden>{slides.map((x, k) => <li key={x.id} className={k === i ? 'on' : k < i ? 'past' : ''} />)}</ol>
        {last ? <span /> : <button className="btn primary" onClick={() => go(1)} aria-label={ar ? 'التالي' : 'Next'}>{ar ? 'التالي' : 'Next'}<ArrowRight size={16} className="flip" /></button>}
      </footer>
    </div>
  )
}
