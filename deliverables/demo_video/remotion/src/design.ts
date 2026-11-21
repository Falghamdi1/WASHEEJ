// Design system shared by both videos. Purple matches the app (v3: #34005b / #4f008c); gold and verdict colours only for meaning.
export const C = {
  navy: '#2A0049', panel: '#3E0068', panel2: '#5A1B8C', blue: '#9A5BE0', blueSoft: '#C29BF5', ice: '#EADCF7', ink: '#1D252D',
  white: '#FFFFFF', red: '#C0392B', redSoft: '#E5736A', teal: '#0E9384', amber: '#B86E00', gold: '#F1C27D', slate: '#C4A6E3',
}
export const FPS = 30
export const W = 1920
export const H = 1080
export type Lang = 'ar' | 'en'
export const FONT = "'PlexArabic','PlexLatin',sans-serif"
export const ease = (t: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3)   // one easing family: ease-out cubic
export const clamp01 = (x: number) => Math.min(1, Math.max(0, x))
