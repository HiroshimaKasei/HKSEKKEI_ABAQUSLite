import {
  Activity,
  Boxes,
  CheckCircle2,
  Circle,
  FileInput,
  Grid2X2,
  Layers3,
  Link2,
  Lock,
  MoveVertical,
  Pin,
  TriangleAlert,
} from 'lucide-react'
import { useTranslate } from '../../i18n'
import type { TranslationKey } from '../../i18n'
import { STAGE_ORDER, type StageId } from './stages'
import type { StepStatus } from './workflowStates'
import { findingVars } from './readiness'

/** Labels follow `STAGE_ORDER`; the id is what routes and pickers use. */
export const STAGE_ICONS: Record<StageId, typeof FileInput> = {
  import: FileInput,
  components: Boxes,
  materials: Layers3,
  mesh: Grid2X2,
  mounting: Pin,
  contact: Link2,
  motion: MoveVertical,
  results: Activity,
}

export const STAGE_LABELS: Record<StageId, TranslationKey> = {
  import: 'workspace.step.import',
  components: 'workspace.step.components',
  materials: 'workspace.step.materials',
  mesh: 'workspace.step.mesh',
  mounting: 'workspace.step.mounting',
  contact: 'workspace.step.contact',
  motion: 'workspace.step.motion',
  results: 'workspace.step.results',
}

/** The steps of one simulation; the 3D types set their path and conditions in the mesh step. */
export function stagesFor(followability: boolean): StageId[] {
  return STAGE_ORDER.filter((id) => !followability || !['motion', 'contact', 'mounting'].includes(id))
}

export function WorkflowNavigation({
  stage,
  states,
  onSelect,
  welt = false,
}: {
  welt?: boolean
  stage: StageId
  states: Record<StageId, StepStatus>
  onSelect: (id: StageId) => void
}) {
  const t = useTranslate()
  return (
    <nav className="steps" aria-label={t('workspace.workflow')}>
      {stagesFor(welt).map((id) => {
        const Icon = STAGE_ICONS[id]
        const nameKey = STAGE_LABELS[id]
        const status = states[id] ?? { state: 'incomplete' as const }
        const state = status.state
        const label = t(nameKey)
        const current = stage === id
        const reason = status.code
          ? t(('readiness.' + status.code) as TranslationKey, status.finding ? findingVars(status.finding, t) : undefined)
          : status.hint
            ? t(status.hint)
            : undefined
        return (
          <button
            key={id}
            type="button"
            data-stage={id}
            className={current ? 'selected' : ''}
            data-state={state}
            data-warning={status.warning || undefined}
            data-current={current || undefined}
            aria-current={current ? 'step' : undefined}
            title={reason}
            onClick={() => onSelect(id)}
          >
            <Icon />
            <span className="step-name">{label}</span>
            <span className="step-state" aria-hidden="true">
              {state === 'complete' ? (
                status.warning ? (
                  <TriangleAlert className="state-warning" />
                ) : (
                  <CheckCircle2 className="state-complete" />
                )
              ) : state === 'blocked' ? (
                <Lock className="state-blocked" />
              ) : (
                <Circle className="state-open" />
              )}
            </span>
            {/* Text, not colour, carries the status for assistive technology. */}
            <span className="sr-only"> — {t(('state.step.' + state) as TranslationKey)}</span>
          </button>
        )
      })}
    </nav>
  )
}
