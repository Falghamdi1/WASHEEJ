import React from 'react'
import { AbsoluteFill, useCurrentFrame } from 'remotion'
import { C, FPS, Lang, clamp01, ease } from '../design'
import { SceneT } from '../timeline'
import { T, Words, isRtl } from '../components'

const NODES = {
  ar: ['رصد', 'تحقيق', 'إجراء'],
  en: ['DETECT', 'INVESTIGATE', 'ACT'],
}

export const Scene3Reveal: React.FC<{ lang: Lang; sc: SceneT }> = ({ lang, sc }) => {
  const f = useCurrentFrame() / FPS
  const tFlow = sc.sents[1].start - sc.start
  const mark = ease((f - 0.3) / 0.9)
  const tag = ease((f - 1.4) / 0.8)
  const rtl = isRtl(lang)
  return (
    <AbsoluteFill style={{ alignItems: 'center' }}>
      {/* wordmark: the app's own "WASHEEJ | وشيج" (no logo image exists) */}
      <div style={{ position: 'absolute', top: 210, display: 'flex', alignItems: 'baseline', gap: 28, opacity: mark, transform: `translateY(${(1 - mark) * 24}px) scale(${0.96 + 0.04 * mark})` }} dir="ltr">
        <span style={{ fontFamily: 'PlexLatin', fontWeight: 700, fontSize: 150, letterSpacing: 10, color: C.white }}>WASHEEJ</span>
        <span style={{ width: 6, height: 120, background: C.blue, alignSelf: 'center', borderRadius: 3 }} />
        <span style={{ fontFamily: "'PlexArabic'", fontWeight: 700, fontSize: 170, color: C.white }} dir="rtl">وشيج</span>
      </div>
      <div style={{ position: 'absolute', top: 470, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, opacity: tag }}>
        <Words lang={lang} text={lang === 'ar' ? 'نفهم العلاقة قبل أن تتراجع' : 'Understand the relationship before it weakens'} start={1.4} size={lang === 'ar' ? 64 : 56} weight={600} color={C.ice} align="center" />
        <T lang={lang === 'ar' ? 'en' : 'ar'} size={32} weight={500} color={C.slate} align="center">{lang === 'ar' ? 'Understand the relationship before it weakens' : 'نفهم العلاقة قبل أن تتراجع'}</T>
      </div>
      {/* workflow: DETECT, INVESTIGATE, ACT, closed by human review */}
      <div style={{ position: 'absolute', top: 720, display: 'flex', alignItems: 'center', gap: 28, flexDirection: rtl ? 'row-reverse' : 'row' }}>
        {NODES[lang].map((n, i) => {
          const p = ease((f - tFlow - i * 0.55) / 0.5)
          return (
            <React.Fragment key={i}>
              <div style={{ padding: '18px 44px', borderRadius: 999, border: `2px solid ${C.blue}`, background: 'rgba(154,91,224,0.18)', opacity: p, transform: `translateY(${(1 - p) * 18}px)` }}>
                <T lang={lang} size={lang === 'ar' ? 42 : 34} weight={700} color={C.white} style={{ letterSpacing: lang === 'ar' ? 0 : 3 }}>{n}</T>
              </div>
              <svg width="60" height="24" viewBox="0 0 60 24" style={{ opacity: p, transform: rtl ? 'scaleX(-1)' : undefined }}><path d="M2 12 H50 M40 3 L52 12 L40 21" stroke={C.slate} strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </React.Fragment>
          )
        })}
        {(() => {
          const p = ease((f - tFlow - 3 * 0.55) / 0.5)
          return (
            <div style={{ padding: '18px 36px', borderRadius: 999, border: `2px dashed ${C.gold}`, opacity: p, transform: `translateY(${(1 - p) * 18}px)` }}>
              <T lang={lang} size={lang === 'ar' ? 38 : 30} weight={600} color={C.gold}>{lang === 'ar' ? 'مراجعة بشرية' : 'Human review'}</T>
            </div>
          )
        })()}
      </div>
    </AbsoluteFill>
  )
}
export const sceneKeys3 = { mark: 0.3, flow: (sc: SceneT) => sc.sents[1].start - sc.start }
export const _unused = clamp01
