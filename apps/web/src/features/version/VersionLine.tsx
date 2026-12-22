import { useCallback, useEffect, useState } from 'react'
import { CircleAlert, CircleCheck, CircleArrowUp, GitCommitHorizontal, RefreshCw } from 'lucide-react'
import { request } from '../../api'
import { useI18n, type TranslationKey } from '../../i18n'
import './version.css'

interface Commit { commit: string; number: number | null; date: string | null; title: string }
interface Version extends Commit {
  branch: string
  repository: string
  update: {
    state: string; detail: string; checked: number | null; files: string[]; latest: Commit | null
    /** Jobs that would be interrupted, so a restart keeps the installed version. */
    jobs: Array<{ name: string; status: string }>
  }
}

const STATES = ['current', 'updated', 'available', 'restart', 'off', 'offline', 'sign_in', 'no_git', 'not_cloned',
  'local_changes', 'diverged', 'no_upstream', 'failed', 'busy', 'in_use', 'install_failed', 'still_running']
/** A newer version is known, but the last start could not install it or the next one will not. */
const HELD = ['busy', 'in_use', 'install_failed', 'still_running']
/** An open page asks GitHub again after this time. */
const CHECK_MS = 30 * 60 * 1000
/** A second double-click on the icon only brings the open window to the front: look again then. */
const FOCUS_MS = 2 * 60 * 1000

const stateOf = (version: Version) => STATES.includes(version.update.state) ? version.update.state : 'unknown'

/** The GitHub version of this installation and whether it is up to date. */
export function VersionLine() {
  const { t, formatDateTime } = useI18n()
  const [version, setVersion] = useState<Version | null>(null)
  const [checking, setChecking] = useState(false)

  const check = useCallback(async (signIn = false) => {
    setChecking(true)
    try {
      setVersion(await request<Version>('/api/version/check', 'POST', { sign_in: signIn }))
    } catch {
      // The line keeps its last answer; other requests report a lost connection.
    } finally {
      setChecking(false)
    }
  }, [])

  useEffect(() => {
    const ac = new AbortController()
    request<Version>('/api/version', 'GET', undefined, ac.signal).then((found) => {
      setVersion(found)
      const age = Date.now() - (found.update.checked ?? 0) * 1000
      if (found.update.state !== 'off' && age > CHECK_MS) void check()
    }).catch(() => {})
    return () => ac.abort()
  }, [check])
  const off = !version || version.update.state === 'off'
  useEffect(() => {
    if (off) return
    let last = Date.now()
    const look = (wait: number) => {
      if (document.hidden || Date.now() - last < wait) return
      last = Date.now()
      void check()
    }
    const timer = setInterval(() => look(0), CHECK_MS)
    const focused = () => look(FOCUS_MS)
    window.addEventListener('focus', focused)
    return () => { clearInterval(timer); window.removeEventListener('focus', focused) }
  }, [off, check])

  if (!version) return null
  const state = stateOf(version)
  const name = (item: Commit) => item.number ? `${item.number} (${item.commit})` : item.commit
  const when = (item: Commit) => item.date ? formatDateTime(Date.parse(item.date) / 1000) : ''
  const newer = state === 'available' || state === 'restart'
  const good = state === 'current' || state === 'updated'
  const quiet = good || state === 'off' || state === 'unknown'
  return (
    <section className={'version-line ' + (newer ? 'newer' : quiet ? '' : 'problem')} data-testid="version-line" data-state={state}
      aria-label={t('version.label')}>
      <GitCommitHorizontal aria-hidden />
      <div className="version-text">
        <p>
          <strong data-testid="version-name">{version.commit ? t('version.name', { version: name(version) }) : t('version.unknown')}</strong>
          {version.date && <span> · {when(version)}</span>}
          {version.repository && <span> · {version.repository}{version.branch && version.branch !== 'main' ? ' / ' + version.branch : ''}</span>}
        </p>
        <p className="version-state" role="status">
          {newer ? <CircleArrowUp aria-hidden /> : good ? <CircleCheck aria-hidden /> : <CircleAlert aria-hidden />}
          <span>
            {checking ? t('version.checking') : t(('version.state.' + state) as TranslationKey)}
            {!checking && state === 'busy' && ' ' + version.update.jobs.map((job) =>
              t('version.job', { name: job.name, status: t(('state.' + job.status) as TranslationKey) })).join(', ') + '.'}
            {!checking && ['local_changes', 'in_use'].includes(state) && version.update.files.length > 0 && ' ' + version.update.files.join(', ') + '.'}
            {!checking && (state === 'available' || HELD.includes(state)) && version.update.latest &&
              ' ' + t('version.latest', { version: name(version.update.latest), date: when(version.update.latest) })}
          </span>
        </p>
        {!checking && !quiet && !newer && version.update.detail && (
          <details><summary>{t('version.details')}</summary><pre>{version.update.detail}</pre></details>
        )}
      </div>
      <div className="version-actions">
        {state === 'sign_in' && (
          <button type="button" className="primary" disabled={checking} onClick={() => void check(true)}>{t('version.signIn')}</button>
        )}
        <button type="button" disabled={checking} onClick={() => void check()}><RefreshCw aria-hidden /> {t('version.check')}</button>
      </div>
    </section>
  )
}
