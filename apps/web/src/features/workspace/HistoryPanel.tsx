import { Redo2, Undo2 } from 'lucide-react'
import { useI18n, type TranslationKey } from '../../i18n'
import type { HistoryEntry, ModelHistory } from './modelHistory'

/** Undo, redo and the list of changes. Choosing a line goes straight to that state. */
export function HistoryPanel({ history, disabled, go }: {
  history: ModelHistory
  disabled: boolean
  go: (index: number) => void
}) {
  const { t } = useI18n()
  const { entries, at } = history
  const label = (entry: HistoryEntry) =>
    t(('history.' + entry.kind) as TranslationKey) + (entry.name ? ' · ' + entry.name : '')
  return (
    <section className="history-block" data-testid="model-history" aria-label={t('history.title')}>
      <h3>{t('history.title')}</h3>
      <div className="actions">
        <button type="button" data-testid="history-undo" disabled={disabled || at < 1}
          title={at > 0 ? label(entries[at]) : undefined} onClick={() => go(at - 1)}>
          <Undo2 /> {t('history.undo')}
        </button>
        <button type="button" data-testid="history-redo" disabled={disabled || at >= entries.length - 1}
          title={at < entries.length - 1 ? label(entries[at + 1]) : undefined} onClick={() => go(at + 1)}>
          <Redo2 /> {t('history.redo')}
        </button>
      </div>
      {entries.length > 1 && (
        <ol reversed>
          {entries.map((entry, index) => (
            <li key={index}>
              <button type="button" className={index === at ? 'current' : index > at ? 'undone' : ''}
                aria-current={index === at ? 'step' : undefined}
                disabled={disabled || index === at} onClick={() => go(index)}>
                <span>{label(entry)}</span>
                <time>{new Date(entry.time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</time>
              </button>
            </li>
          )).reverse()}
        </ol>
      )}
    </section>
  )
}
