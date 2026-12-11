import { useEffect, useRef, type ReactNode } from 'react'
import { Check, ChevronRight, ExternalLink, FileCog, Grid2X2, LoaderCircle, Play } from 'lucide-react'
import { useI18n } from '../../i18n'

export type QuickState = 'done' | 'next' | 'ready' | 'running' | 'blocked'

export interface QuickStep {
  state: QuickState
  /** Why the action is unavailable; shown as the tooltip and to assistive tech. */
  reason: string
  onRun: () => void
}

/** Alt+Shift+M / D / R. Plain letters never reach an input, so typing is unaffected. */
const KEYS = { mesh: 'KeyM', deck: 'KeyD', run: 'KeyR' } as const

/**
 * The three production actions in one always-visible row above the work area:
 * Generate mesh → Prepare deck → Run Abaqus. Each uses the same handler and the
 * same server-side checks as the full controls in the Mesh and Results panes;
 * this bar only makes them reachable from every stage. The left side carries
 * the next-action guidance.
 */
export function QuickActions({
  status,
  mesh,
  deck,
  run,
  activeRun,
}: {
  status: ReactNode
  mesh: QuickStep
  deck: QuickStep
  run: QuickStep
  activeRun: (() => void) | null
}) {
  const { t } = useI18n()
  const latest = useRef({ mesh, deck, run })
  latest.current = { mesh, deck, run }
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (!event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey) return
      const id = (Object.keys(KEYS) as (keyof typeof KEYS)[]).find((key) => KEYS[key] === event.code)
      if (!id) return
      event.preventDefault()
      const step = latest.current[id]
      if (step.state !== 'blocked' && step.state !== 'running') step.onRun()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const steps: { id: keyof typeof KEYS; step: QuickStep; icon: ReactNode; label: string; done: string }[] = [
    { id: 'mesh', step: mesh, icon: <Grid2X2 />, label: t('quick.mesh'), done: t('quick.meshDone') },
    { id: 'deck', step: deck, icon: <FileCog />, label: t('quick.deck'), done: t('quick.deckDone') },
    { id: 'run', step: run, icon: <Play />, label: t('quick.run'), done: t('quick.run') },
  ]
  return (
    <div className="quick-bar" data-testid="quick-actions">
      <div className="quick-status">{status}</div>
      <ol className="quick-steps" aria-label={t('quick.label')}>
        {steps.map(({ id, step, icon, label, done }, index) => {
          const shortcut = 'Alt+Shift+' + KEYS[id].slice(3)
          const text = step.state === 'running' ? t('quick.working') : step.state === 'done' ? done : label
          const title = step.state === 'blocked' && step.reason
            ? step.reason
            : t('quick.shortcut', { action: label, keys: shortcut })
          return (
            <li key={id} data-state={step.state}>
              {index > 0 && <ChevronRight className="quick-sep" aria-hidden="true" />}
              {id === 'run' && activeRun ? (
                <button type="button" className="quick-step running" onClick={activeRun} aria-label={t('quick.aria', { action: t('quick.viewRun') })} data-testid="quick-run">
                  <LoaderCircle className="spin" aria-hidden="true" />
                  <span>{t('quick.viewRun')}</span>
                  <ExternalLink className="quick-trail" aria-hidden="true" />
                </button>
              ) : (
                <button
                  type="button"
                  className={'quick-step' + (step.state === 'next' ? ' primary' : '')}
                  disabled={step.state === 'blocked' || step.state === 'running'}
                  aria-label={t('quick.aria', { action: text })}
                  aria-keyshortcuts={shortcut}
                  aria-describedby={step.state === 'blocked' && step.reason ? 'quick-reason-' + id : undefined}
                  title={title}
                  onClick={step.onRun}
                  data-testid={'quick-' + id}
                >
                  <span className="quick-index" aria-hidden="true">
                    {step.state === 'done' ? <Check /> : step.state === 'running' ? <LoaderCircle className="spin" /> : index + 1}
                  </span>
                  {icon}
                  <span>{text}</span>
                </button>
              )}
              {step.state === 'blocked' && step.reason && (
                <span id={'quick-reason-' + id} className="sr-only">{step.reason}</span>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
