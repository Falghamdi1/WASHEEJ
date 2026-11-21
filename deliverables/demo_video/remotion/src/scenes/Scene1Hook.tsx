import React from 'react'
import { AbsoluteFill, useCurrentFrame } from 'remotion'
import hook from '../data/hook.json'
import { C, FPS, H, Lang, W, clamp01, ease } from '../design'
import { T, isRtl } from '../components'

// Four REAL monthly series of the synthetic customer CL-00011 draw in one at a time; alone each looks small,
// then one region opens across all four: the pattern. Time runs left to right in both languages (as the app's charts do).
const LANES = [
  { key: 'payroll', ar: 'الرواتب عبر البنك', en: 'Payroll through the bank', at: 0.9 },
  { key: 'transfers_other_banks', ar: 'التحويلات إلى بنوك أخرى', en: 'Transfers to other banks', at: 2.6 },
  { key: 'card_sales', ar: 'مبيعات البطاقات', en: 'Card sales', at: 4.3 },
  { key: 'inflow', ar: 'الأموال الواردة', en: 'Money in', at: 6.0 },
] as const

export const Scene1Hook: React.FC<{ lang: Lang }> = ({ lang }) => {
  const f = useCurrentFrame() / FPS
  const rtl = isRtl(lang)
  const x0 = rtl ? 200 : 400, x1 = rtl ? 1520 : 1720, laneH = 130, top = 190, gap = 30
  const n = hook.months.length
  const px = (i: number) => x0 + ((x1 - x0) * i) / (n - 1)
  const reveal = ease((f - 9.2) / 1.1)
  const regionStart = 10, regionX = px(regionStart) - 20
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', top: 70, left: 0, right: 0, display: 'flex', justifyContent: 'center', opacity: clamp01(f / 0.8) * 0.8 }}>
        <T lang={lang} size={24} weight={500} color={C.slate} align="center">
          {lang === 'ar' ? 'عميل افتراضي (CL-00011) · سلاسل شهرية حقيقية من البيانات الاصطناعية · نوفمبر 2024 إلى ديسمبر 2025' : 'Synthetic customer CL-00011 · real monthly series from the synthetic data · Nov 2024 to Dec 2025'}
        </T>
      </div>
      <svg width={W} height={H} style={{ position: 'absolute', inset: 0 }}>
        {LANES.map((ln, li) => {
          const y0 = top + li * (laneH + gap)
          const raw = (hook as unknown as Record<string, (number | null)[]>)[ln.key]
          const vals = raw.map((v) => (v == null ? 0 : v))
          const mn = Math.min(...vals), mx = Math.max(...vals)
          const y = (v: number) => y0 + laneH - ((v - mn) / (mx - mn || 1)) * (laneH - 14) - 7
          const pts = vals.map((v, i) => [px(i), y(v)] as const)
          const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
          let len = 0
          for (let i = 1; i < pts.length; i++) len += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
          const p = ease((f - ln.at) / 1.5)
          return (
            <g key={ln.key} opacity={clamp01((f - ln.at + 0.2) / 0.4)}>
              <line x1={x0} x2={x1} y1={y0 + laneH} y2={y0 + laneH} stroke="rgba(196,166,227,0.28)" strokeWidth={1} />
              <path d={d} fill="none" stroke={C.blueSoft} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={len} strokeDashoffset={len * (1 - p)} />
              {p > 0.98 && <circle cx={pts[n - 1][0]} cy={pts[n - 1][1]} r={7} fill={C.white} />}
            </g>
          )
        })}
        {/* the pattern: one region across all lanes */}
        <rect x={regionX} y={top - 20} width={(x1 - regionX + 30) * reveal} height={4 * laneH + 3 * gap + 40} rx={16} fill="rgba(192,57,43,0.16)" stroke={C.redSoft} strokeWidth={2} strokeDasharray="10 8" opacity={reveal} />
      </svg>
      {LANES.map((ln, li) => (
        <div key={ln.key} style={{ position: 'absolute', top: top + li * (laneH + gap) + laneH / 2 - 30, [rtl ? 'right' : 'left']: 90, width: 300, opacity: clamp01((f - ln.at + 0.2) / 0.4) }}>
          <T lang={lang} size={28} weight={600} color={C.ice}>{lang === 'ar' ? ln.ar : ln.en}</T>
        </div>
      ))}
      <div style={{ position: 'absolute', top: 850, left: 0, right: 0, display: 'flex', justifyContent: 'center', opacity: reveal }}>
        <T lang={lang} size={30} weight={600} color={C.redSoft} align="center">{lang === 'ar' ? 'أربع إشارات صغيرة، نمط واحد' : 'Four small signals. One pattern.'}</T>
      </div>
    </AbsoluteFill>
  )
}
