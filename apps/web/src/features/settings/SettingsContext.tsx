import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { request, type Capabilities, type Settings, type SettingsView } from '../../api'

interface SettingsValue {
  /** Saved settings, or null until the first response arrives. */
  view: SettingsView | null
  settings: Settings | null
  capabilities: Capabilities | null
  error: string
  reload: () => Promise<void>
  save: (next: Settings) => Promise<SettingsView>
}

const SettingsContext = createContext<SettingsValue | null>(null)

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [view, setView] = useState<SettingsView | null>(null)
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null)
  const [error, setError] = useState('')
  const reload = useCallback(async () => {
    try {
      const [loaded, caps] = await Promise.all([
        request<SettingsView>('/api/settings'),
        request<Capabilities>('/api/capabilities').catch(() => null),
      ])
      setView(loaded)
      setCapabilities(caps)
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [])
  const save = useCallback(async (next: Settings) => {
    const saved = await request<SettingsView>('/api/settings', 'PUT', next)
    setView(saved)
    // The launcher may have changed; the solver status follows the saved choice.
    setCapabilities(await request<Capabilities>('/api/capabilities').catch(() => null))
    return saved
  }, [])
  useEffect(() => {
    void reload()
  }, [reload])
  const value = useMemo<SettingsValue>(
    () => ({ view, settings: view?.settings ?? null, capabilities, error, reload, save }),
    [view, capabilities, error, reload, save],
  )
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>
}

export function useSettings(): SettingsValue {
  const value = useContext(SettingsContext)
  if (!value) throw new Error('useSettings must be used inside SettingsProvider')
  return value
}

/**
 * A value that starts from a saved default and follows it until the user edits
 * it. Settings arrive asynchronously, so a plain initial state would miss them.
 */
export function useDefaulted<T>(saved: T | undefined, fallback: T) {
  const [value, setValue] = useState<T>(saved ?? fallback)
  const [touched, setTouched] = useState(false)
  useEffect(() => {
    if (!touched && saved !== undefined) setValue(saved)
  }, [saved, touched])
  const set = useCallback((next: T) => {
    setTouched(true)
    setValue(next)
  }, [])
  return [value, set] as const
}
