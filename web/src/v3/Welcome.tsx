import { useNavigate } from 'react-router-dom'
import { ArrowRight, Presentation } from 'lucide-react'
import { useT } from '../i18n'
import { markIntroSeen, useAuth } from './auth'

// Shown once after sign-in: the guided demo, or straight into the product.
export default function Welcome() {
  const { lang, setLang } = useT()
  const ar = lang === 'ar'
  const nav = useNavigate()
  const { user } = useAuth()
  const go = (to: string) => { markIntroSeen(user); nav(to, { replace: true }) }
  const who = user?.name && !user.demo ? user.name : ''
  return (
    <div className="welcome-page">
      <div className="seg lang login-lang" role="group" aria-label={ar ? 'اللغة' : 'Language'}>
        <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')} aria-pressed={lang === 'en'}>EN</button>
        <button className={lang === 'ar' ? 'on ar' : 'ar'} onClick={() => setLang('ar')} aria-pressed={lang === 'ar'}>عربي</button>
      </div>
      <div className="welcome-card">
        <div className="lb-top dark"><span className="w">WASHEEJ</span><span className="mark-sep">|</span><span className="ar">وشيج</span></div>
        <h1>{ar ? `مرحباً${who ? `، ${who}` : ''}` : `Welcome${who ? `, ${who}` : ''}`}</h1>
        <p className="muted">{ar ? 'تعرّف على وشيج في أقل من دقيقتين، أو ادخل مباشرة.' : 'See how WASHEEJ works in under two minutes, or go straight in.'}</p>
        <div className="welcome-actions">
          <button className="btn primary lg" onClick={() => go('/tour')} autoFocus><Presentation size={17} />{ar ? 'ابدأ الجولة التعريفية' : 'Start the guided demo'}</button>
          <button className="btn lg" onClick={() => go('/')}>{ar ? 'تخطَّ المقدمة وادخل إلى وشيج' : 'Skip the introduction and enter WASHEEJ'}<ArrowRight size={17} className="flip" /></button>
        </div>
        <p className="small muted">{ar ? 'يمكنك إعادة الجولة في أي وقت من الإعدادات.' : 'You can replay the guided demo any time from Settings.'}</p>
      </div>
    </div>
  )
}
