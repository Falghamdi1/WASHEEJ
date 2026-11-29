import { useId, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowLeft, BarChart3, Briefcase, Eye, EyeOff, Loader2, LogIn, PlayCircle, ShieldCheck, UserRound, Users } from 'lucide-react'
import Logo from '../Brand'
import { useT } from '../i18n'
import { useAuth } from './auth'

// Real sign-in against /api/auth/login. Demo access is a separate, clearly labelled button shown only when the server allows it.
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
// the demonstration viewpoints: [icon, title en, title ar, what it shows en, ar]. What each may do is decided by the server.
const VIEWS: Record<string, [typeof Users, string, string, string, string]> = {
  rm: [Briefcase, 'Relationship manager', 'مدير العلاقة', 'Decides on cases, records actions, prepares customer contact.', 'يقرر في الحالات ويسجل الإجراءات ويجهز التواصل مع العميل.'],
  junior: [UserRound, 'Junior team member', 'عضو مبتدئ', 'Reviews assigned cases and escalates them to the manager.', 'يراجع الحالات المسندة إليه ويصعّدها إلى المدير.'],
  supervisor: [Users, 'Team supervisor', 'مشرف الفريق', 'Sees the team’s customers and answers escalations.', 'يرى عملاء الفريق ويرد على ما يُرفع إليه.'],
  analyst: [BarChart3, 'Banking analyst', 'محلل مصرفي', 'Studies sectors and results, without contact details.', 'يدرس القطاعات والنتائج دون بيانات الاتصال.'],
  admin: [ShieldCheck, 'System administrator', 'مسؤول النظام', 'Manages users and access; sees no customer data.', 'يدير المستخدمين والصلاحيات ولا يرى بيانات العملاء.'],
}
/** Set before signing out so that the next screen is the chooser (the "Switch perspective" button). */
export const CHOOSE_KEY = 'wj.choose'
const wantsChooser = () => { try { return sessionStorage.getItem(CHOOSE_KEY) === '1' } catch { return false } }

export default function Login() {
  const { lang, setLang } = useT()
  const ar = lang === 'ar'
  const { login, demo, demoAvailable, perspectives, enterAs, offline } = useAuth()
  const nav = useNavigate()
  const [choosing, setChoosing] = useState(wantsChooser)
  const [entering, setEntering] = useState<string | null>(null)
  const choose = (on: boolean) => { try { sessionStorage.removeItem(CHOOSE_KEY) } catch { /* */ } setErr(''); setChoosing(on) }
  const [email, setEmail] = useState('')
  const [pw, setPw] = useState('')
  const [show, setShow] = useState(false)
  const [touched, setTouched] = useState<{ e?: boolean; p?: boolean }>({})
  const [busy, setBusy] = useState<'login' | 'demo' | null>(null)
  const [err, setErr] = useState('')
  const eid = useId(), pid = useId(), errId = useId()
  const emailRef = useRef<HTMLInputElement>(null)
  const pwRef = useRef<HTMLInputElement>(null)
  const emailBad = touched.e && !EMAIL.test(email.trim())
  const pwBad = touched.p && pw.length === 0
  const mins = (retry?: number) => Math.max(1, Math.ceil((retry || 60) / 60))
  const msg = (e: string, retry?: number) =>
    e === 'invalid_credentials' ? (ar ? 'البريد الإلكتروني أو كلمة المرور غير صحيحة.' : 'The email or password is incorrect.')
      : e === 'too_many_attempts' ? (ar ? `محاولات كثيرة. حاول مجدداً بعد ${mins(retry)} دقيقة.` : `Too many attempts. Try again in ${mins(retry)} min.`)
        : e === 'network' ? (ar ? 'تعذّر الوصول إلى الخادم. تحقق من الاتصال ثم أعد المحاولة.' : 'Cannot reach the server. Check the connection and try again.')
          : (ar ? 'تعذّر تسجيل الدخول. أعد المحاولة.' : 'Sign-in failed. Try again.')
  const submit = async (ev: FormEvent) => {
    ev.preventDefault(); setErr(''); setTouched({ e: true, p: true })
    if (!EMAIL.test(email.trim())) { emailRef.current?.focus(); return }
    if (!pw) { pwRef.current?.focus(); return }
    setBusy('login')
    const r = await login(email.trim(), pw)
    setBusy(null)
    if (!r.ok) { setErr(msg(r.error, r.retry)); setPw(''); pwRef.current?.focus() }
  }
  const enterDemo = async () => {
    setErr(''); setBusy('demo')
    const ok = await demo()
    setBusy(null)
    if (!ok) setErr(msg('error'))
  }
  const open = async (key: string) => {
    choose(true)
    setEntering(key)
    nav(key === 'admin' ? '/settings/users' : '/', { replace: true })        // set before the session exists, so the app opens there
    if (!(await enterAs(key))) { setEntering(null); setErr(msg('error')) }
  }
  return (
    <div className="login-page">
      <aside className="login-brand">
        <div className="lb-main">
          <Logo size="lg" />
          <h1 className="ar" lang="ar">نفهم العلاقة قبل أن تتراجع</h1>
          <p className="lb-en" dir="ltr">Understand the relationship before it weakens.</p>
          <ul className="lb-points">
            <li><b>{ar ? 'اكتشاف مبكر' : 'Detect early'}</b><span>{ar ? 'تغيّرات النشاط مقارنةً بنمط كل عميل وقطاعه.' : "Changes in activity against each customer's own pattern and sector."}</span></li>
            <li><b>{ar ? 'تحقيق بالأدلة' : 'Investigate'}</b><span>{ar ? 'تفسيرات متنافسة مع أدلة داعمة وأخرى معارضة.' : 'Competing explanations, with evidence for and against.'}</span></li>
            <li><b>{ar ? 'قرارك أنت' : 'You decide'}</b><span>{ar ? 'توصية مقترحة، والقرار لمدير العلاقة.' : 'A suggested step; the relationship manager decides.'}</span></li>
          </ul>
        </div>
        <div className="lb-foot">{ar ? 'نموذج أولي ببيانات اصطناعية. ليس تطبيقاً رسمياً لبنك STC.' : 'Prototype on synthetic data. Not an official STC Bank application.'}</div>
      </aside>
      <main className="login-form-wrap">
        <div className="seg lang login-lang" role="group" aria-label={ar ? 'اللغة' : 'Language'}>
          <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
          <button className={lang === 'ar' ? 'on ar' : 'ar'} onClick={() => setLang('ar')} aria-pressed={lang === 'ar'}>عربي</button>
        </div>
        {choosing && perspectives.length ? (
          <section className="login-card" aria-labelledby="views">
            <h2 id="views">{ar ? 'اختر منظور الدخول' : 'Choose a perspective'}</h2>
            <p className="muted">{ar ? 'بيانات اصطناعية. لا حاجة إلى كلمة مرور، ويمكنك التبديل في أي وقت.' : 'Synthetic data. No password needed, and you can switch at any time.'}</p>
            {err && <div className="login-alert" role="alert"><AlertCircle size={16} />{err}</div>}
            <ul className="views">{perspectives.filter((k) => VIEWS[k]).map((k) => {
              const [Icon, en, arTitle, enText, arText] = VIEWS[k]
              return <li key={k}><button type="button" onClick={() => open(k)} disabled={entering !== null}>
                {entering === k ? <Loader2 size={20} className="spin" /> : <Icon size={20} />}
                <span><b>{ar ? arTitle : en}</b><small>{ar ? arText : enText}</small></span></button></li>
            })}</ul>
            <button className="btn ghost sm" type="button" onClick={() => choose(false)}><ArrowLeft size={15} className="flip" />{ar ? 'تسجيل الدخول بحساب' : 'Sign in with an account'}</button>
          </section>
        ) : (
        <form className="login-card" onSubmit={submit} noValidate aria-describedby={err ? errId : undefined}>
          <h2>{ar ? 'تسجيل الدخول' : 'Sign in'}</h2>
          <p className="muted">{ar ? 'مساحة عمل مدراء العلاقات لرصد التغيّرات في علاقات عملاء الشركات وفهم أسبابها.' : 'The relationship-manager workspace for spotting and understanding changes in corporate customer relationships.'}</p>
          {offline && <div className="login-alert" role="alert"><AlertCircle size={16} />{msg('network')}</div>}
          {err && <div className="login-alert" role="alert" id={errId}><AlertCircle size={16} />{err}</div>}
          <label htmlFor={eid}>{ar ? 'البريد الإلكتروني' : 'Email'}</label>
          <input id={eid} ref={emailRef} type="email" inputMode="email" autoComplete="username" value={email} dir="ltr" aria-invalid={!!emailBad}
            onChange={(e) => setEmail(e.target.value)} onBlur={() => setTouched((t) => ({ ...t, e: true }))} placeholder="name@example.test" />
          {emailBad && <span className="field-err">{ar ? 'أدخل بريداً إلكترونياً صحيحاً.' : 'Enter a valid email address.'}</span>}
          <label htmlFor={pid}>{ar ? 'كلمة المرور' : 'Password'}</label>
          <div className="pw-wrap">
            <input id={pid} ref={pwRef} type={show ? 'text' : 'password'} autoComplete="current-password" value={pw} dir="ltr" aria-invalid={!!pwBad}
              onChange={(e) => setPw(e.target.value)} onBlur={() => setTouched((t) => ({ ...t, p: true }))} />
            <button type="button" className="pw-toggle" onClick={() => setShow((s) => !s)} aria-pressed={show}
              aria-label={show ? (ar ? 'إخفاء كلمة المرور' : 'Hide password') : (ar ? 'إظهار كلمة المرور' : 'Show password')}>{show ? <EyeOff size={18} /> : <Eye size={18} />}</button>
          </div>
          {pwBad && <span className="field-err">{ar ? 'أدخل كلمة المرور.' : 'Enter your password.'}</span>}
          <button className="btn primary lg" type="submit" disabled={busy !== null}>
            {busy === 'login' ? <Loader2 size={16} className="spin" /> : <LogIn size={16} className="flip" />}
            {busy === 'login' ? (ar ? 'جارٍ الدخول…' : 'Signing in…') : (ar ? 'دخول' : 'Sign in')}</button>
          {perspectives.length > 0 && <>
            <div className="login-or"><span>{ar ? 'أو' : 'or'}</span></div>
            <button className="btn lg" type="button" onClick={() => choose(true)}><PlayCircle size={16} />{ar ? 'الدخول إلى العرض التجريبي' : 'Enter the demo'}</button>
            <p className="small muted login-demo-note">{ar ? 'اختر منظوراً: مدير علاقة أو مشرف أو غيرهما. بيانات اصطناعية.' : 'Choose a perspective: manager, supervisor and others. Synthetic data.'}</p>
          </>}
          {demoAvailable && <>
            <div className="login-or"><span>{ar ? 'أو' : 'or'}</span></div>
            <button className="btn lg" type="button" onClick={enterDemo} disabled={busy !== null}>
              {busy === 'demo' ? <Loader2 size={16} className="spin" /> : <PlayCircle size={16} />}{ar ? 'الدخول إلى العرض التجريبي' : 'Enter the demo'}</button>
            <p className="small muted login-demo-note">{ar ? 'وصول تجريبي ببيانات اصطناعية، بلا حساب ولا كلمة مرور. لا يتصل بأي نظام بنكي.' : 'Demo access with synthetic data: no account or password, and no connection to any bank system.'}</p>
          </>}
        </form>
        )}
      </main>
    </div>
  )
}
