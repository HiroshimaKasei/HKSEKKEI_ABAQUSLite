import { useEffect, useState } from 'react'

/**
 * Light and dark mode. The choice is a display preference of this browser
 * profile, like the language: it never touches models, settings.json or
 * solver evidence. 'system' follows the operating system.
 */
export type ThemePreference = 'system' | 'light' | 'dark'
export type Theme = 'light' | 'dark'

const KEY = 'abaqus-qol.theme'
const EVENT = 'abaqus-qol:theme'

export function themePreference(): ThemePreference {
  try {
    const stored = localStorage.getItem(KEY)
    if (stored === 'light' || stored === 'dark') return stored
  } catch {
    // Storage can be denied; follow the system.
  }
  return 'system'
}

function systemTheme(): Theme {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function resolveTheme(preference = themePreference()): Theme {
  return preference === 'system' ? systemTheme() : preference
}

/** Apply the resolved theme to <html>; tokens.css switches on data-theme. */
export function applyTheme(preference = themePreference()) {
  const theme = resolveTheme(preference)
  document.documentElement.dataset.theme = theme
  document.documentElement.style.colorScheme = theme
  return theme
}

export function setThemePreference(preference: ThemePreference) {
  try {
    if (preference === 'system') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, preference)
  } catch {
    // Best effort: the choice still applies to this page.
  }
  applyTheme(preference)
  window.dispatchEvent(new CustomEvent(EVENT))
}

/** The current preference and resolved theme; re-renders on any change. */
export function useTheme() {
  const [preference, setPreference] = useState<ThemePreference>(themePreference)
  const [theme, setTheme] = useState<Theme>(() => resolveTheme())
  useEffect(() => {
    const query = window.matchMedia?.('(prefers-color-scheme: dark)')
    const update = () => {
      const next = themePreference()
      setPreference(next)
      setTheme(applyTheme(next))
    }
    window.addEventListener(EVENT, update)
    window.addEventListener('storage', update)
    query?.addEventListener('change', update)
    return () => {
      window.removeEventListener(EVENT, update)
      window.removeEventListener('storage', update)
      query?.removeEventListener('change', update)
    }
  }, [])
  return { preference, theme, setPreference: setThemePreference }
}

/** Colours for Plotly figures, read from the active tokens. */
export function plotColors() {
  const style = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback
  return {
    line: read('--plot-line', '#3d6880'),
    mark: read('--plot-mark', '#c64952'),
    grid: read('--plot-grid', '#e5ebef'),
    zero: read('--plot-zero', '#b7c5ce'),
    text: read('--plot-text', '#334855'),
    paper: read('--color-surface', '#ffffff'),
  }
}
