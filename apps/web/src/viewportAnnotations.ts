import { useSyncExternalStore } from 'react'

/**
 * Whether the picture shows what is drawn over the parts: lines, angles,
 * arrows, dimensions and labels. A display preference of this browser profile,
 * like the theme: it never touches a setup, a result or an export.
 */
const KEY = 'abaqus-qol.annotations'

let shown = true

function stored() {
  try {
    return localStorage.getItem(KEY) !== 'hidden'
  } catch {
    // Storage can be denied; the choice then lasts as long as this page.
    return shown
  }
}
const listeners = new Set<() => void>()

function publish(next: boolean) {
  if (next === shown) return
  shown = next
  for (const listener of listeners) listener()
}

export function showAnnotations(next: boolean) {
  try {
    if (next) localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, 'hidden')
  } catch {
    // Best effort, see stored().
  }
  publish(next)
}

function subscribe(listener: () => void) {
  // Another window of the application changed the choice.
  const update = (event: StorageEvent) => {
    if (event.key === KEY || event.key === null) publish(stored())
  }
  // Nobody listened while no picture was open, so read the choice again.
  if (!listeners.size) shown = stored()
  listeners.add(listener)
  window.addEventListener('storage', update)
  return () => {
    listeners.delete(listener)
    window.removeEventListener('storage', update)
  }
}

export function useAnnotations() {
  return useSyncExternalStore(subscribe, () => shown)
}
