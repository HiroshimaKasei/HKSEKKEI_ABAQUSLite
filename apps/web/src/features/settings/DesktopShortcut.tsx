import { useEffect, useState } from 'react'
import { CheckCircle2, LoaderCircle, MonitorDown } from 'lucide-react'
import { err, request, type ShortcutStatus } from '../../api'
import { BrandMark } from '../../Brand'
import { useI18n } from '../../i18n'

/** Creates (or refreshes) the Abaqus-Lite shortcut on the Windows desktop. */
export function DesktopShortcut({ compact = false }: { compact?: boolean }) {
  const { t } = useI18n()
  const [state, setState] = useState<ShortcutStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    request<ShortcutStatus>('/api/settings/desktop-shortcut')
      .then(setState)
      .catch(() => setState(null))
  }, [])
  async function create() {
    setBusy(true)
    setMessage('')
    setFailed(false)
    try {
      const created = await request<ShortcutStatus>('/api/settings/desktop-shortcut', 'POST', {})
      setState(created)
      setMessage(t('shortcut.created', { path: created.path }))
    } catch (e) {
      setFailed(true)
      setMessage(err(e))
    } finally {
      setBusy(false)
    }
  }
  if (state && !state.available) return null
  return (
    <div className={'desktop-shortcut' + (compact ? ' compact' : '')} data-testid="desktop-shortcut">
      <BrandMark size={compact ? 40 : 48} />
      <div className="desktop-shortcut-text">
        <strong>{t('shortcut.title')}</strong>
        <small>{state?.exists ? t('shortcut.exists') : t('shortcut.hint')}</small>
        {message && (
          <small role={failed ? 'alert' : 'status'} className={failed ? 'error-text' : 'settings-ok'}>
            {message}
          </small>
        )}
      </div>
      <button type="button" onClick={create} disabled={busy} data-testid="create-shortcut">
        {busy ? (
          <LoaderCircle aria-hidden="true" className="spin" />
        ) : state?.exists ? (
          <CheckCircle2 aria-hidden="true" />
        ) : (
          <MonitorDown aria-hidden="true" />
        )}
        {busy ? t('shortcut.creating') : state?.exists ? t('shortcut.recreate') : t('shortcut.create')}
      </button>
    </div>
  )
}
