// Arabic for texts the engine writes (evidence, reports, the ten questions, playbook steps, live events).
// The server renders them from one catalog (washeej/i18n.py) and sends {english: arabic} with every response as `_i18n`;
// this store collects those maps so any component can show the Arabic in Arabic mode. Source data (company names,
// the customers' original Arabic notes) is never translated here.
const AR = new Map<string, string>()
const undash = (s: string) => s.replace(/\s*[–—]\s*/g, ' - ')   // the client shows plain hyphens (api.ts does the same to values)

export function learn(payload: unknown): void {
  const m = (payload as { _i18n?: { ar?: Record<string, string> } } | null)?._i18n?.ar
  if (!m) return
  for (const [en, ar] of Object.entries(m)) {
    AR.set(en, ar)
    AR.set(undash(en), undash(ar))
  }
}
export const serverText = (s: string | null | undefined, lang: 'en' | 'ar'): string => {
  if (s == null) return ''
  return lang === 'ar' ? AR.get(s) ?? s : s
}
