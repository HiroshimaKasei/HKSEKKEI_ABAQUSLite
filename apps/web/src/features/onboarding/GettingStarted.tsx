import { useEffect, useState } from 'react'
import { CheckCircle2, Circle, Compass, X } from 'lucide-react'
import { go, request, type LibrarySummary, type RunPage, type Summary } from '../../api'
import { useI18n, type TranslationKey } from '../../i18n'
import { useSettings } from '../settings/SettingsContext'
import './onboarding.css'

const HIDDEN_KEY = 'abaqus-qol.getting-started'

function hiddenInitially() {
  try {
    return localStorage.getItem(HIDDEN_KEY) === 'hidden'
  } catch {
    return false
  }
}

export function showGettingStarted() {
  try {
    localStorage.removeItem(HIDDEN_KEY)
  } catch {
    // Best-effort.
  }
}

type Progress = { materials: boolean; model: boolean; run: boolean; result: boolean }

interface Task {
  id: string
  done: boolean
  title: TranslationKey
  hint: TranslationKey
  action: TranslationKey
  onAction: () => void
}

/**
 * First steps for a new installation, derived from the data that actually
 * exists. Nothing here is a separate record: creating a model or finishing a
 * run checks the item off by itself.
 */
export function GettingStarted({ onGuide, onNewModel }: { onGuide: () => void; onNewModel: () => void }) {
  const { t } = useI18n()
  const { capabilities } = useSettings()
  const [hidden, setHidden] = useState(hiddenInitially)
  const [progress, setProgress] = useState<Progress | null>(null)
  useEffect(() => {
    if (hidden) return
    const ac = new AbortController()
    Promise.all([
      request<LibrarySummary[]>('/api/materials', 'GET', undefined, ac.signal),
      request<Summary[]>('/api/projects', 'GET', undefined, ac.signal),
      request<RunPage>('/api/runs/page?page=1&page_size=1', 'GET', undefined, ac.signal),
      request<RunPage>('/api/runs/page?page=1&page_size=1&state=Completed', 'GET', undefined, ac.signal),
    ])
      .then(([materials, projects, runs, completed]) =>
        setProgress({
          materials: materials.some((m) => !m.archived),
          model: projects.length > 0,
          run: runs.total > 0,
          result: completed.total > 0,
        }),
      )
      .catch(() => {
        // The checklist is a guide only; the dashboard itself reports API errors.
      })
    return () => ac.abort()
  }, [hidden])
  if (hidden || !progress) return null
  const tasks: Task[] = [
    {
      id: 'solver',
      done: capabilities?.abaqus === 'Configured',
      title: 'start.solver.title',
      hint: 'start.solver.hint',
      action: 'start.solver.action',
      onAction: () => go('settings'),
    },
    {
      id: 'materials',
      done: progress.materials,
      title: 'start.materials.title',
      hint: 'start.materials.hint',
      action: 'start.materials.action',
      onAction: () => go('materials'),
    },
    {
      id: 'model',
      done: progress.model,
      title: 'start.model.title',
      hint: 'start.model.hint',
      action: 'start.model.action',
      onAction: onNewModel,
    },
    {
      id: 'run',
      done: progress.run,
      title: 'start.run.title',
      hint: 'start.run.hint',
      action: 'start.run.action',
      onAction: () => document.querySelector('[data-testid="document-list"]')?.scrollIntoView({ behavior: 'smooth' }),
    },
    {
      id: 'result',
      done: progress.result,
      title: 'start.result.title',
      hint: 'start.result.hint',
      action: 'start.result.action',
      onAction: () => document.querySelector('[data-testid="run-list"]')?.scrollIntoView({ behavior: 'smooth' }),
    },
  ]
  const finished = tasks.filter((task) => task.done).length
  const next = tasks.find((task) => !task.done)
  function hide() {
    setHidden(true)
    try {
      localStorage.setItem(HIDDEN_KEY, 'hidden')
    } catch {
      // Best-effort.
    }
  }
  return (
    <section className="card getting-started" aria-labelledby="getting-started-title" data-testid="getting-started">
      <div className="getting-started-head">
        <div>
          <h2 id="getting-started-title">{t('start.title')}</h2>
          <p>{finished === tasks.length ? t('start.allDone') : t('start.lead')}</p>
        </div>
        <div className="getting-started-meter" aria-label={t('start.progress', { done: finished, total: tasks.length })}>
          <span>{t('start.progress', { done: finished, total: tasks.length })}</span>
          <div className="getting-started-bar" aria-hidden="true">
            <i style={{ width: (100 * finished) / tasks.length + '%' }} />
          </div>
        </div>
        <button type="button" onClick={onGuide}>
          <Compass aria-hidden="true" />
          {t('onboarding.open')}
        </button>
        <button type="button" className="getting-started-hide" onClick={hide} aria-label={t('start.hide')} title={t('start.hide')}>
          <X />
        </button>
      </div>
      <ol className="getting-started-list">
        {tasks.map((task) => (
          <li key={task.id} className={(task.done ? 'done' : '') + (task === next ? ' next' : '')} data-task={task.id}>
            {task.done ? (
              <CheckCircle2 aria-hidden="true" className="getting-started-icon" />
            ) : (
              <Circle aria-hidden="true" className="getting-started-icon" />
            )}
            <div>
              <strong>
                {t(task.title)}
                {task.done && <span className="sr-only"> — {t('start.done')}</span>}
              </strong>
              <small>{t(task.hint)}</small>
            </div>
            {!task.done && (
              <button type="button" className={task === next ? 'primary' : undefined} onClick={task.onAction}>
                {t(task.action)}
              </button>
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}
