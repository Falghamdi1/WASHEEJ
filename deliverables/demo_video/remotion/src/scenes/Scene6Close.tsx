import React from 'react'
import { AbsoluteFill, useCurrentFrame } from 'remotion'
import { C, FPS, Lang, ease } from '../design'
import { T, Words } from '../components'

export const Scene6Close: React.FC<{ lang: Lang }> = ({ lang }) => {
  const f = useCurrentFrame() / FPS
  const mark = ease((f - 0.4) / 1.0)
  const line = ease((f - 2.6) / 0.8)
  return (
    <AbsoluteFill style={{ alignItems: 'center' }}>
      <div style={{ position: 'absolute', top: 300, display: 'flex', alignItems: 'baseline', gap: 30, opacity: mark, transform: `translateY(${(1 - mark) * 20}px)` }} dir="ltr">
        <span style={{ fontFamily: 'PlexLatin', fontWeight: 700, fontSize: 160, letterSpacing: 10, color: C.white }}>WASHEEJ</span>
        <span style={{ width: 6, height: 130, background: C.blue, alignSelf: 'center', borderRadius: 3 }} />
        <span style={{ fontFamily: "'PlexArabic'", fontWeight: 700, fontSize: 180, color: C.white }} dir="rtl">وشيج</span>
      </div>
      <div style={{ position: 'absolute', top: 560, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
        <Words lang={lang} text={lang === 'ar' ? 'نفهم العلاقة قبل أن تتراجع' : 'Understand the relationship before it weakens'} start={1.2} size={lang === 'ar' ? 68 : 58} weight={600} color={C.ice} align="center" />
        <div style={{ opacity: ease((f - 2.0) / 0.8) }}>
          <T lang={lang === 'ar' ? 'en' : 'ar'} size={34} weight={500} color={C.slate} align="center">{lang === 'ar' ? 'Understand the relationship before it weakens' : 'نفهم العلاقة قبل أن تتراجع'}</T>
        </div>
      </div>
      <div style={{ position: 'absolute', bottom: 230, opacity: line * 0.9 }}>
        <T lang="en" size={26} weight={500} color={C.slate} align="center">Prototype on synthetic data. Not STC Bank data.</T>
      </div>
    </AbsoluteFill>
  )
}
