import React from 'react'
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion'
import boxesAr from '../data/boxes_ar.json'
import boxesEn from '../data/boxes_en.json'
import { C, FPS, Lang, clamp01, ease } from '../design'
import { SceneT } from '../timeline'
import { SyntheticTag, T, isRtl } from '../components'

type Box = { x: number; y: number; w: number; h: number }
type Boxes = Record<string, Record<string, Box | null>>
const BOXES: Record<Lang, Boxes> = { ar: boxesAr as unknown as Boxes, en: boxesEn as unknown as Boxes }

// Real captures of the running app (1920x1080) in the video's own language, shown at 80% inside a frame. One callout at a time.
const FRAME = { x: 221, y: 64, w: 1478, h: 832, s: 0.77 }

const LABELS: Record<string, Record<Lang, string>> = {
  row: { ar: 'أعلى حالة في قائمة المراجعة', en: 'Top of the review queue' },
  changed: { ar: 'ما الذي تغيّر: الرواتب عبر البنك -19.1% عن المتوقع', en: 'What changed: payroll through the bank -19.1% vs expected' },
  chart: { ar: 'النطاق المتوقع من سجل العميل نفسه وقطاعه', en: "Expected range from this customer's own history and sector" },
  why: { ar: 'التحويلات إلى بنوك أخرى 5.69 ضعف المعتاد · 9 موظفين بدل 13', en: 'Transfers to other banks 5.69x the usual · 9 payroll employees vs 13' },
  lead: { ar: 'ثمانية تفسيرات تُوزَن: ميزان أدلة وليس احتمالاً', en: 'Eight explanations weighed: a balance of evidence, not a probability' },
  decide: { ar: 'الخطوة المقترحة، والقرار لمدير العلاقة', en: 'A suggested step. The relationship manager decides' },
}

const ZoomCtx = React.createContext(1)

const Callout: React.FC<{ lang: Lang; box: Box; label: string; at: number; to?: number; pad?: number; below?: boolean }> = ({ lang, box, label, at, to = 1e9, pad = 10, below }) => {
  const f = useCurrentFrame() / FPS
  const z = React.useContext(ZoomCtx)
  const p = Math.min(ease((f - at) / 0.4), clamp01((to - f) / 0.3))
  if (p <= 0) return null
  const rtl = isRtl(lang)
  const fs = Math.round(Math.max(22, Math.min(36, 40 / z)))
  const lblH = fs + 34
  const lblTop = below || box.y < 130 ? box.y + box.h + pad + 14 / z : box.y - pad - lblH - 10
  return (
    <>
      <div style={{ position: 'absolute', left: box.x - pad, top: box.y - pad, width: box.w + pad * 2, height: box.h + pad * 2, border: `${Math.max(3, 5 / z)}px solid ${C.gold}`, borderRadius: 14, background: 'rgba(241,194,125,0.10)', boxShadow: '0 0 0 9999px rgba(7,17,33,0.16)', opacity: p }} />
      <div style={{ position: 'absolute', top: lblTop, [rtl ? 'right' : 'left']: rtl ? 1920 - (box.x + box.w) - pad : box.x - pad, padding: `${fs * 0.3}px ${fs * 0.6}px`, borderRadius: 10, background: C.navy, border: `2px solid ${C.gold}`, opacity: p, transform: `translateY(${(1 - p) * 10}px)`, maxWidth: 1500 }}>
        <T lang={lang} size={fs} weight={600} color={C.white}>{label}</T>
      </div>
    </>
  )
}

// Slow push toward the focus box: the box centre ends up in the middle of the frame, never showing the image edge.
const Shot: React.FC<{ lang: Lang; img: string; from: number; to: number; focus: Box | null; zoom?: number; children?: React.ReactNode }> = ({ lang, img, from, to, focus, zoom = 1.3, children }) => {
  const f = useCurrentFrame() / FPS
  const op = Math.min(clamp01((f - from) / 0.35), clamp01((to - f) / 0.35))
  if (op <= 0) return null
  const p = ease((f - from - 0.2) / 1.4)
  const drift = 0.04 * clamp01((f - from) / (to - from))
  const K = focus ? zoom : 1
  const cx = focus ? focus.x + focus.w / 2 : 960, cy = focus ? focus.y + focus.h / 2 : 540
  const k = 1 + (K - 1) * p + drift
  const kk = 1 + (K - 1) * p
  const tx = Math.min(0, Math.max(1920 - 1920 * k, (960 - cx * K) * p - 0)), ty = Math.min(0, Math.max(1080 - 1080 * k, (540 - cy * K) * p - 0))
  return (
    <ZoomCtx.Provider value={kk}>
      <div style={{ position: 'absolute', inset: 0, opacity: op }}>
        <div style={{ width: 1920, height: 1080, transform: `translate(${tx}px, ${ty}px) scale(${k})`, transformOrigin: '0 0', position: 'relative' }}>
          <Img src={staticFile(`footage/${lang}/${img}.png`)} style={{ width: 1920, height: 1080 }} />
          {children}
        </div>
      </div>
    </ZoomCtx.Provider>
  )
}

export const Scene4Product: React.FC<{ lang: Lang; sc: SceneT }> = ({ lang, sc }) => {
  const f = useCurrentFrame() / FPS
  const B = BOXES[lang]
  const s = sc.sents.map((x) => x.start - sc.start)
  const e = sc.sents.map((x) => x.end - sc.start)
  const split = s[2] + (s[3] - s[2]) * 0.5
  const frameOp = clamp01(f / 0.5)
  const seasonal = B.case_seasonal?.hero
  const insetAt = e[3] - 1.2, insetTo = s[4] + 0.9
  const ins = Math.min(ease((f - insetAt) / 0.5), clamp01((insetTo - f) / 0.4))
  return (
    <AbsoluteFill>
      <SyntheticTag lang={lang} />
      <div style={{ position: 'absolute', left: FRAME.x, top: FRAME.y, width: FRAME.w, height: FRAME.h, borderRadius: 16, overflow: 'hidden', background: '#fff', boxShadow: '0 30px 90px rgba(0,0,0,0.55)', opacity: frameOp }}>
        <div style={{ width: 1920, height: 1080, transform: `scale(${FRAME.s})`, transformOrigin: '0 0', position: 'relative' }}>
          <Shot lang={lang} img="overview" from={0} to={s[1] - 0.05} focus={B.overview.row} zoom={1.2}>
            {B.overview.row && <Callout lang={lang} box={B.overview.row} label={LABELS.row[lang]} at={0.9} to={s[1] - 0.3} below />}
          </Shot>
          <Shot lang={lang} img="case_top" from={s[1] - 0.05} to={s[2] - 0.05} focus={B.case_top.changed} zoom={2.0}>
            {B.case_top.changed && <Callout lang={lang} box={B.case_top.changed} label={LABELS.changed[lang]} at={s[1] + 0.9} to={s[2] - 0.3} below />}
          </Shot>
          <Shot lang={lang} img="case_chart" from={s[2] - 0.05} to={split} focus={B.case_chart.chart} zoom={1.3}>
            {B.case_chart.chart && <Callout lang={lang} box={B.case_chart.chart} label={LABELS.chart[lang]} at={s[2] + 0.5} to={split - 0.3} below />}
          </Shot>
          <Shot lang={lang} img="case_top" from={split - 0.05} to={s[3] - 0.05} focus={B.case_top.why} zoom={1.75}>
            {B.case_top.why && <Callout lang={lang} box={B.case_top.why} label={LABELS.why[lang]} at={split + 0.4} to={s[3] - 0.3} below />}
          </Shot>
          <Shot lang={lang} img="case_explanations" from={s[3] - 0.05} to={s[4] - 0.05} focus={B.case_explanations.bars} zoom={1.4}>
            {B.case_explanations.lead && <Callout lang={lang} box={B.case_explanations.lead} label={LABELS.lead[lang]} at={s[3] + 0.6} to={s[4] - 0.3} />}
          </Shot>
          <Shot lang={lang} img="case_decision" from={s[4] - 0.05} to={sc.dur + 1} focus={B.case_decision.decide} zoom={1.4}>
            {B.case_decision.decide && <Callout lang={lang} box={B.case_decision.decide} label={LABELS.decide[lang]} at={s[4] + 0.5} />}
          </Shot>
        </div>
        {/* a second REAL case: a seasonal dip is recognised, not escalated */}
        {seasonal && ins > 0 && (
          <div style={{ position: 'absolute', [isRtl(lang) ? 'left' : 'right']: 36, bottom: 36, width: 600, opacity: ins, transform: `translateY(${(1 - ins) * 30}px)`, borderRadius: 14, overflow: 'hidden', border: `3px solid ${C.gold}`, background: '#fff', boxShadow: '0 20px 60px rgba(0,0,0,0.5)' }}>
            <div style={{ width: 600, height: 250, overflow: 'hidden', position: 'relative' }}>
              <Img src={staticFile(`footage/${lang}/case_seasonal.png`)} style={{ width: 1920 * (600 / seasonal.w), height: 1080 * (600 / seasonal.w), position: 'absolute', left: -seasonal.x * (600 / seasonal.w), top: -(seasonal.y + 40) * (600 / seasonal.w) }} />
            </div>
            <div style={{ background: C.navy, padding: '10px 16px' }}>
              <T lang={lang} size={24} weight={600} color={C.white}>{lang === 'ar' ? 'حالة حقيقية أخرى: انخفاض موسمي يُعرَّف ولا يُصعَّد' : 'Another real case: a seasonal dip is recognised, not escalated'}</T>
            </div>
          </div>
        )}
      </div>
    </AbsoluteFill>
  )
}
