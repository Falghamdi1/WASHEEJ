// Design system shared by both videos. Navy ground, restrained blue, verdict colours only for meaning.
export const C = {
  navy: '#0B1F3A', panel: '#12294A', panel2: '#1C3760', blue: '#2F6FDE', blueSoft: '#5B9BFF', ice: '#D6E4FB', ink: '#0F172A',
  white: '#FFFFFF', red: '#C0392B', redSoft: '#E5736A', teal: '#0E9384', amber: '#B86E00', gold: '#F1C27D', slate: '#8EA3C2',
}
export const FPS = 30
export const W = 1920
export const H = 1080
export type Lang = 'ar' | 'en'
export const FONT = "'PlexArabic','PlexLatin',sans-serif"
export const ease = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3)   // one easing family: ease-out cubic
export const clamp01 = (x: number) => Math.min(1, Math.max(0, x))
