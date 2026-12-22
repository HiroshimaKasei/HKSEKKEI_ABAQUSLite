import { useEffect, useRef, type ReactNode } from 'react'
import { ChevronRight, Info } from 'lucide-react'
import { useI18n } from '../../i18n'
import './setupPanel.css'

/**
 * Explanations and read-only facts, folded away below the inputs of a setup
 * step. Something that needs attention opens the block by itself.
 */
export function More({ title, open = false, testId, children }: {
  title?: string
  open?: boolean
  testId?: string
  children: ReactNode
}) {
  const { t } = useI18n()
  const ref = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    if (open && ref.current) ref.current.open = true
  }, [open])
  return (
    <details className="setup-more" ref={ref} data-testid={testId}>
      <summary><Info aria-hidden="true" />{title ?? t('workspace.more')}</summary>
      <div className="setup-more-body">{children}</div>
    </details>
  )
}

/** Tabs inside one setup step, for the long 3D setups. */
export function SetupTabs<Id extends string>({ label, tabs, value, onChange }: {
  label: string
  tabs: { id: Id; name: string }[]
  value: Id
  onChange: (id: Id) => void
}) {
  return (
    <div className="setup-tabs" role="tablist" aria-label={label}>
      {tabs.map(({ id, name }) => (
        <button key={id} type="button" role="tab" aria-selected={value === id} data-setup-tab={id}
          onClick={() => onChange(id)}>{name}</button>
      ))}
    </div>
  )
}

/** The fixed top of the setup panel: the step, its manual and the way onward. */
export function SetupHead({ title, manual, next, onNext }: {
  title: string
  manual: ReactNode
  next: string | null
  onNext: () => void
}) {
  const { t } = useI18n()
  return (
    <div className="setup-head">
      <div className="eyebrow">{title}</div>
      <span className="spacer" />
      {manual}
      {next && (
        <button type="button" className="setup-next" data-testid="next-step" onClick={onNext}
          title={t('workspace.nextStepTo', { step: next })}>
          {t('workspace.nextStep')}<ChevronRight aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
