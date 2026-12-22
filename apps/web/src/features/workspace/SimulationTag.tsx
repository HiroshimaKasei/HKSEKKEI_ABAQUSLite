import { useI18n } from '../../i18n'
import { SIMULATION_LABEL, type AnySimulation } from './simulation'
import './simulationTag.css'

/** The simulation type, large and coloured so it is seen at once. */
export function SimulationTag({ kind: given, compact = false }: { kind: string; compact?: boolean }) {
  const { t } = useI18n()
  const kind = (given in SIMULATION_LABEL ? given : 'compression') as AnySimulation
  const steps = kind === 'holding_force' ? t('insertion.both') : kind === 'insertion_force' ? t('insertion.only') : ''
  return (
    <div className={'simulation-tag' + (compact ? ' compact' : '')} data-simulation={kind} data-testid="simulation-type">
      {!compact && <span className="simulation-tag-kind">{t('run.simulation.label')}</span>}
      <strong>{t(SIMULATION_LABEL[kind])}</strong>
      {steps && <span className="simulation-tag-steps">{steps}</span>}
    </div>
  )
}
