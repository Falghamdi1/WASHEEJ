// UI v2 flag. Client-side only; default OFF, so the current interface is unchanged unless someone opts in.
// Turn on with ?ui=v2 in the address (remembered), off with ?ui=v1, or with the switch on the "Where this runs" page.
import { useSyncExternalStore } from 'react'

const KEY = 'wj.ui'
const subs = new Set<() => void>()

function read(): boolean {
  try {
    const q = new URLSearchParams(window.location.search).get('ui')
    if (q === 'v2' || q === 'v1') localStorage.setItem(KEY, q)
    return localStorage.getItem(KEY) === 'v2'
  } catch { return false }
}

let current = typeof window === 'undefined' ? false : read()
let forced = false     // the new app shell turns this on for itself (also when sign-in is required) without touching the saved choice

export function forceNewUi(on: boolean) { forced = on; subs.forEach((f) => f()) }

export function setUiV2(on: boolean) {
  current = on
  try { localStorage.setItem(KEY, on ? 'v2' : 'v1') } catch { /* storage can be blocked: the switch then lasts for this page only */ }
  subs.forEach((f) => f())
}

export function useUiV2(): boolean {
  return useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f) } }, () => current || forced, () => false)
}
