import React from 'react'
import { AbsoluteFill, useCurrentFrame } from 'remotion'
import { C, FPS, Lang, clamp01, ease } from '../design'
import { SceneT } from '../timeline'
import { T, Words, isRtl } from '../components'

// Real alert wording from the product's overview queue; each one stands alone with no explanation.
const CHIPS = {
  ar: ['الرواتب عبر البنك انخفضت', 'الأموال الواردة انخفضت', 'مبيعات البطاقات انخفضت'],
  en: ['Payroll paid through the bank dropped', 'Money coming in dropped', 'Card sales dropped'],
}

// Four verified figures. Global (McKinsey, 16 Sep 2026, corporates segment of a 300+ respondent survey) and Saudi market (GASTAT 2024).
// McKinsey wording: "Nearly 95 percent of surveyed corporates reassess their allocations annually ... 12 to 13 percent of their wallet share rotates per cycle".
// GASTAT: Business Demography 2024: "total number of active enterprises reached 1.022 million"; SME 2024: operating revenues of micro, small and medium establishments "SAR 1,720 billion".
type Card = { n: string; label: string; group: 0 | 1 }
const CARDS: Record<Lang, Card[]> = {
  en: [
    { n: 'Nearly 95%', label: 'of surveyed corporates reassess their bank allocations every year', group: 0 },
    { n: '12–13%', label: 'of their wallet share rotates between banks each cycle', group: 0 },
    { n: '1.022M', label: 'active enterprises in Saudi Arabia, 2024', group: 1 },
    { n: 'SAR 1.72T', label: 'operating revenues of micro, small and medium establishments, 2024', group: 1 },
  ],
  ar: [
    { n: 'نحو ⁦%95⁩', label: 'من الشركات المشمولة تعيد تقييم توزيع تعاملاتها البنكية كل عام', group: 0 },
    { n: '⁦%12⁩ إلى ⁦%13⁩', label: 'من حصتها البنكية تنتقل بين البنوك في كل دورة', group: 0 },
    { n: '1.022 مليون', label: 'منشأة نشطة في المملكة، 2024', group: 1 },
    { n: '1.72 تريليون ريال', label: 'إيرادات تشغيلية للمنشآت متناهية الصغر والصغيرة والمتوسطة، 2024', group: 1 },
  ],
}
const GROUPS: Record<Lang, [string, string]> = {
  en: ['GLOBAL · McKinsey, Sep 2026 · 300+ respondents · not Saudi-specific', 'SAUDI ARABIA · GASTAT 2024'],
  ar: ['عالمياً · ماكنزي، سبتمبر 2026 · أكثر من 300 مشارك · ليست خاصة بالسعودية', 'السعودية · الهيئة العامة للإحصاء 2024'],
}

export const Scene2Problem: React.FC<{ lang: Lang; sc: SceneT }> = ({ lang, sc }) => {
  const f = useCurrentFrame() / FPS
  const rtl = isRtl(lang)
  const t1 = sc.sents[1].start - sc.start        // statistics sentence
  const d1 = sc.sents[1].end - sc.sents[1].start
  const t2 = sc.sents[2].start - sc.start        // "seeing a change is not understanding it"
  const chipsOut = clamp01((f - (t1 - 0.2)) / 0.5)
  const pair = ease((f - t2) / 0.6)
  const at = [t1 + 0.2, t1 + 0.42 * d1, t1 + 0.68 * d1, t1 + 0.8 * d1]
  const CW = 405, GAPC = 20, GAPG = 60
  return (
    <AbsoluteFill>
      {/* alert chips: individual changes, no explanation */}
      <div style={{ position: 'absolute', top: 250, left: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 26, opacity: 1 - chipsOut, transform: `translateY(${-chipsOut * 30}px)` }}>
        {CHIPS[lang].map((c, i) => {
          const p = ease((f - 0.6 - i * 0.7) / 0.5)
          return (
            <div key={i} style={{ width: 920, padding: '22px 30px', borderRadius: 14, background: C.panel, border: `1px solid ${C.panel2}`, display: 'flex', alignItems: 'center', gap: 22, flexDirection: rtl ? 'row-reverse' : 'row', opacity: p, transform: `translateY(${(1 - p) * 26}px)`, justifyContent: 'space-between' }}>
              <T lang={lang} size={34} weight={600} color={C.white}>{c}</T>
              <div style={{ width: 54, height: 54, borderRadius: 27, border: `2px dashed ${C.slate}`, display: 'grid', placeItems: 'center', color: C.slate, fontSize: 32, fontFamily: 'PlexLatin' }}>?</div>
            </div>
          )
        })}
      </div>
      {/* the numbers carry the size of the problem: two global, two Saudi market, each with its source */}
      <div style={{ position: 'absolute', top: 170, left: 100, width: 1720, display: 'flex', gap: GAPG, flexDirection: rtl ? 'row-reverse' : 'row', opacity: 1 - pair * 0.8 }}>
        {[0, 1].map((g) => {
          const idx = CARDS[lang].map((c, i) => [c, i] as const).filter(([c]) => c.group === g)
          const gp = ease((f - at[idx[0][1]] + 0.2) / 0.5)
          return (
            <div key={g} style={{ width: CW * 2 + GAPC, opacity: gp }}>
              <T lang={lang} size={lang === 'ar' ? 24 : 20} weight={700} color={g === 0 ? C.blueSoft : C.gold} style={{ letterSpacing: lang === 'ar' ? 0 : 1.5, minHeight: 56 }}>{GROUPS[lang][g]}</T>
              <div style={{ display: 'flex', gap: GAPC, flexDirection: rtl ? 'row-reverse' : 'row', marginTop: 12 }}>
                {idx.map(([c, i]) => {
                  const p = ease((f - at[i]) / 0.5)
                  return (
                    <div key={i} style={{ width: CW, height: 262, boxSizing: 'border-box', padding: '34px 24px', borderRadius: 18, background: C.panel, border: `2px solid ${g === 0 ? C.blue : C.gold}`, opacity: p, transform: `translateY(${(1 - p) * 28}px)`, textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'flex-start', gap: 18 }}>
                      <T lang={lang} size={lang === 'ar' ? (c.n.length > 12 ? 44 : 58) : (c.n.length > 9 ? 54 : 70)} weight={700} color={C.white} align="center" style={{ lineHeight: 1.15 }}>{c.n}</T>
                      <T lang={lang} size={lang === 'ar' ? 27 : 25} weight={400} color={C.ice} align="center">{c.label}</T>
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
      {/* change is not reason */}
      <div style={{ position: 'absolute', top: 680, left: 0, right: 0, display: 'flex', justifyContent: 'center', opacity: pair }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 40, flexDirection: rtl ? 'row-reverse' : 'row' }}>
          <Words lang={lang} text={lang === 'ar' ? 'رصد التغيّر' : 'Seeing the change'} start={t2} size={64} />
          <svg width="150" height="40" viewBox="0 0 150 40"><path d="M2 20 H62 M88 20 H148" stroke={C.slate} strokeWidth="4" fill="none" strokeLinecap="round" /><path d="M64 6 L84 34" stroke={C.redSoft} strokeWidth="5" strokeLinecap="round" /></svg>
          <Words lang={lang} text={lang === 'ar' ? 'فهم السبب' : 'Knowing why'} start={t2 + 0.5} size={64} color={C.gold} />
        </div>
      </div>
    </AbsoluteFill>
  )
}
