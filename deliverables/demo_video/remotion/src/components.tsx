import React from 'react'
import { AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig, delayRender, continueRender } from 'remotion'
import { C, FONT, FPS, Lang, clamp01, ease } from './design'
import { Sentence, Timeline } from './timeline'

export const isRtl = (l: Lang) => l === 'ar'

// ---------- fonts (local IBM Plex files; Arabic subset and Latin subset share one stack)
export const FontLoader: React.FC = () => {
  const [h] = React.useState(() => delayRender('fonts'))
  React.useEffect(() => {
    const load = async () => {
      const faces: [string, string, string][] = []
      for (const w of [400, 500, 600, 700]) {
        faces.push(['PlexLatin', `fonts/ibm-plex-sans-latin-${w}-normal.woff2`, String(w)])
        faces.push(['PlexArabic', `fonts/ibm-plex-sans-arabic-arabic-${w}-normal.woff2`, String(w)])
      }
      await Promise.all(faces.map(async ([fam, f, w]) => { const ff = new FontFace(fam, `url(${staticFile(f)})`, { weight: w }); await ff.load(); document.fonts.add(ff) }))
      continueRender(h)
    }
    load().catch(() => continueRender(h))
  }, [h])
  return null
}

// ---------- text. Arabic is animated per WORD, never per letter, so letters stay joined (Remotion arabic-text rule).
export const T: React.FC<{ lang: Lang; children: string; size?: number; weight?: number; color?: string; style?: React.CSSProperties; align?: 'start' | 'center' }> =
  ({ lang, children, size = 40, weight = 500, color = C.white, style, align = 'start' }) => (
    <div dir={isRtl(lang) ? 'rtl' : 'ltr'} lang={lang} style={{ fontFamily: FONT, fontSize: size, fontWeight: weight, color, lineHeight: 1.35, textAlign: align, ...style }}>{children}</div>
  )

export const Words: React.FC<{ lang: Lang; text: string; start: number; size?: number; weight?: number; color?: string; stagger?: number; align?: 'start' | 'center'; style?: React.CSSProperties }> =
  ({ lang, text, start, size = 64, weight = 600, color = C.white, stagger = 0.07, align = 'start', style }) => {
    const f = useCurrentFrame()
    const words = text.split(' ')
    return (
      <div dir={isRtl(lang) ? 'rtl' : 'ltr'} lang={lang} style={{ fontFamily: FONT, fontSize: size, fontWeight: weight, color, lineHeight: 1.3, textAlign: align, ...style }}>
        {words.map((w, i) => {
          const p = ease((f / FPS - start - i * stagger) / 0.5)
          return <span key={i} style={{ display: 'inline-block', opacity: p, transform: `translateY(${(1 - p) * 18}px)`, marginInline: '0.14em' }}>{w}</span>
        })}
      </div>
    )
  }

export const Fade: React.FC<{ dur: number; children: React.ReactNode; inS?: number; outS?: number }> = ({ dur, children, inS = 0.4, outS = 0.4 }) => {
  const f = useCurrentFrame() / FPS
  const o = Math.min(clamp01(f / inS), clamp01((dur - f) / outS))
  return <AbsoluteFill style={{ opacity: o }}>{children}</AbsoluteFill>
}

export const Ground: React.FC = () => <AbsoluteFill style={{ backgroundColor: C.navy }} />

export const SyntheticTag: React.FC<{ lang: Lang }> = ({ lang }) => (
  <div style={{ position: 'absolute', top: 30, [isRtl(lang) ? 'right' : 'left']: 40, padding: '6px 14px', border: `1px solid ${C.gold}`, borderRadius: 999, background: 'rgba(241,194,125,0.12)' }}>
    <T lang={lang} size={20} weight={600} color={C.gold}>{lang === 'ar' ? 'بيانات اصطناعية' : 'Synthetic data'}</T>
  </div>
)

// ---------- subtitles: one sentence at a time, in the OTHER language, from the measured sentence times
export const Subtitles: React.FC<{ lang: Lang; sentences: Sentence[] }> = ({ lang, sentences }) => {
  const sub: Lang = lang === 'ar' ? 'en' : 'ar'
  const t = useCurrentFrame() / FPS
  const cur = sentences.find((s) => t >= s.start - 0.05 && t <= s.end + 0.25)
  if (!cur) return null
  const o = Math.min(clamp01((t - cur.start + 0.05) / 0.2), clamp01((cur.end + 0.25 - t) / 0.2))
  return (
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: 52, display: 'flex', justifyContent: 'center', opacity: o }}>
      <div style={{ maxWidth: 1560, padding: '12px 26px', borderRadius: 12, background: 'rgba(26,0,44,0.78)' }}>
        <T lang={sub} size={36} weight={500} color={C.white} align="center">{cur.sub}</T>
      </div>
    </div>
  )
}

// ---------- audio
const dBs = (db: number) => Math.pow(10, db / 20)
export const AudioBed: React.FC<{ tl: Timeline }> = ({ tl }) => {
  const { fps } = useVideoConfig()
  return (
    <>
      <Audio src={staticFile('music/bed.wav')} volume={(f) => {
        const t = f / fps
                // smooth ducking: gain follows distance to the nearest sentence (0.5 s ramps) instead of stepping per frame
        const near = Math.min(...tl.sentences.map((s) => (t < s.start ? s.start - t : t > s.end ? t - s.end : 0)))
        const duck = 0.15 + (0.26 - 0.15) * clamp01((near - 0.3) / 0.6)
        const out = clamp01((tl.total - t) / 5)
        return duck * out
      }} />
      {tl.sentences.map((s, i) => (
        <Sequence key={i} from={Math.round(s.start * fps)} durationInFrames={Math.ceil(s.seconds * fps) + 6}><Audio src={staticFile(s.file)} volume={(f) => Math.min(1, f / (fps * 0.04), Math.max(0, (Math.ceil(s.seconds * fps) + 6 - f) / (fps * 0.12)))} /></Sequence>
      ))}
    </>
  )
}
export const Sfx: React.FC<{ cues: { t: number; name: string; v?: number }[] }> = ({ cues }) => {
  const { fps } = useVideoConfig()
  return <>{cues.map((c, i) => <Sequence key={i} from={Math.round(c.t * fps)}><Audio src={staticFile(`sfx/${c.name}.wav`)} volume={c.v ?? 0.6} /></Sequence>)}</>
}
export { dBs }
