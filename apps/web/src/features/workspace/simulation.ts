import type { Project, SimulationKind } from '../../api'
import type { TranslationKey } from '../../i18n'

export type AnySimulation = SimulationKind | 'extrusion_preview'

/** Short names, as shown on the coloured tag of a model or a run. */
export const SIMULATION_LABEL: Record<AnySimulation, TranslationKey> = {
  compression: 'run.simulation.compression',
  insertion_force: 'insertion.name',
  holding_force: 'holding.name',
  welt_followability: 'welt.name',
  otr_followability: 'otr.name',
  clip_followability: 'clip.name',
  extrusion_preview: 'workspace.extrusionPreview',
}

/** Every type a new model can have, in the order the lists show them. */
export const SIMULATIONS: { id: SimulationKind; label: TranslationKey; hint: TranslationKey }[] = [
  { id: 'compression', label: 'welt.compression', hint: 'onboarding.flow.compression' },
  { id: 'insertion_force', label: 'insertion.name', hint: 'onboarding.flow.insertion' },
  { id: 'holding_force', label: 'holding.name', hint: 'onboarding.flow.holding' },
  { id: 'welt_followability', label: 'welt.name', hint: 'onboarding.flow.welt' },
  { id: 'otr_followability', label: 'otr.name', hint: 'onboarding.flow.otr' },
  { id: 'clip_followability', label: 'clip.name', hint: 'onboarding.flow.clip' },
]

/** The type of a saved setup; the server names runs with the same rule. */
export function simulationOf(setup: Project): AnySimulation {
  if (setup.formulation !== 'plane_stress') return setup.formulation
  const mode = setup.analysis.mode
  return mode === 'holding_force' || mode === 'insertion_force' ? mode : 'compression'
}
