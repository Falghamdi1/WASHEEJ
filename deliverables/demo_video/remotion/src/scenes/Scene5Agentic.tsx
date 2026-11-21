import React from 'react'
import { AbsoluteFill, useCurrentFrame } from 'remotion'
import { C, FPS, Lang, ease } from '../design'
import { SceneT } from '../timeline'
import { T, isRtl } from '../components'

// The product's real stages (solid = implemented today) and the roadmap (outlined, labelled planned). Verified against the code and docs.
const TODAY = {
  ar: [['رصد', 'خط أساس لكل عميل وقطاعه'], ['11 فحصاً', 'على الأدلة'], ['8 تفسيرات', 'متنافسة'], ['بوابة الأدلة', 'كل رقم موثّق'], ['التوصية', 'من دليل إجراءات ثابت'], ['مراجعة بشرية', 'القرار لمدير العلاقة']],
  en: [['Detect', "each customer's baseline and sector"], ['11 evidence checks', 'on every case'], ['8 explanations', 'weighed against each other'], ['Evidence gate', 'every number backed'], ['Recommendation', 'from a fixed playbook'], ['Human review', 'the manager decides']],
} as const
const PLANNED = { ar: ['تحقيق متعدد الخطوات', 'اختيار أذكى لأدوات التحقق'], en: ['Multi-step investigation', 'Smarter tool selection'] } as const

export const Scene5Agentic: React.FC<{ lang: Lang; sc: SceneT }> = ({ lang, sc }) => {
  const f = useCurrentFrame() / FPS
  const rtl = isRtl(lang)
  const s = sc.sents.map((x) => x.start - sc.start)
  const nodeT = (i: number) => 0.6 + i * 0.5 + (i >= 3 ? 0.2 : 0)
  const planned = ease((f - (s[2] - 0.2)) / 0.6)
  const label = ease((f - 0.3) / 0.5)
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', top: 170, left: 160, right: 160, opacity: label }}>
        <T lang={lang} size={30} weight={700} color={C.blueSoft} style={{ letterSpacing: lang === 'ar' ? 0 : 3 }}>{lang === 'ar' ? 'ما يعمل اليوم' : 'TODAY'}</T>
      </div>
      <div style={{ position: 'absolute', top: 240, left: 100, right: 100, display: 'flex', alignItems: 'stretch', justifyContent: 'center', gap: 14, flexDirection: rtl ? 'row-reverse' : 'row' }}>
        {TODAY[lang].map(([a, b], i) => {
          const p = ease((f - nodeT(i)) / 0.5)
          return (
            <React.Fragment key={i}>
              <div style={{ width: 252, padding: '26px 16px', borderRadius: 16, background: C.panel, border: `2px solid ${i === 5 ? C.gold : C.blue}`, opacity: p, transform: `translateY(${(1 - p) * 24}px)`, textAlign: 'center' }}>
                <T lang={lang} size={lang === 'ar' ? 36 : 28} weight={700} color={i === 5 ? C.gold : C.white} align="center">{a}</T>
                <T lang={lang} size={lang === 'ar' ? 24 : 22} weight={400} color={C.ice} align="center" style={{ marginTop: 10 }}>{b}</T>
              </div>
              {i < 5 && <div style={{ alignSelf: 'center', opacity: p }}><svg width="26" height="24" viewBox="0 0 26 24" style={{ transform: rtl ? 'scaleX(-1)' : undefined }}><path d="M2 12 H20 M13 4 L22 12 L13 20" stroke={C.slate} strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" /></svg></div>}
            </React.Fragment>
          )
        })}
      </div>
      {/* the optional local model is only the report writer */}
      <div style={{ position: 'absolute', top: 535, left: 0, right: 0, display: 'flex', justifyContent: 'center', opacity: ease((f - 3.9) / 0.6) }}>
        <div style={{ padding: '10px 26px', borderRadius: 999, border: `1px solid ${C.slate}`, background: 'rgba(142,163,194,0.10)' }}>
          <T lang={lang} size={26} weight={500} color={C.ice}>{lang === 'ar' ? 'نموذج محلي اختياري (دون اتصال) يساعد في كتابة التقرير. الحكم والأرقام من الشيفرة والأدلة.' : 'An optional local model (offline) helps write the report. The verdict and every number come from code and evidence.'}</T>
        </div>
      </div>
      <div style={{ position: 'absolute', top: 640, left: 160, right: 160, opacity: planned }}>
        <T lang={lang} size={30} weight={700} color={C.gold} style={{ letterSpacing: lang === 'ar' ? 0 : 3 }}>{lang === 'ar' ? 'في خارطة الطريق (مخطط، غير منفّذ بعد)' : 'ROADMAP (PLANNED, NOT BUILT YET)'}</T>
        <div style={{ display: 'flex', gap: 24, marginTop: 22, flexDirection: rtl ? 'row-reverse' : 'row', justifyContent: rtl ? 'flex-start' : 'flex-start' }}>
          {PLANNED[lang].map((t, i) => (
            <div key={i} style={{ padding: '22px 36px', borderRadius: 16, border: `2px dashed ${C.gold}`, opacity: ease((f - (s[2] + 0.2 + i * 0.5)) / 0.5) }}>
              <T lang={lang} size={lang === 'ar' ? 36 : 32} weight={600} color={C.gold}>{t}</T>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  )
}
