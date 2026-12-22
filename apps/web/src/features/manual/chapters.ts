import type { AnySimulation } from '../workspace/simulation'

/** Manual chapters in reading order; the files are docs/manual/<language>/<id>.md. */
export const CHAPTERS = [
  { group: 'manual.simulations', ids: [
    '03-compression', '14-insertion-force', '04-holding-force',
    '05-welt-followability', '06-otr-followability', '11-clip-followability',
  ] },
  { group: 'manual.basics', ids: [
    '01-getting-started', '02-materials', '07-run-and-monitor', '08-results-and-exports',
    '09-troubleshooting', '10-reference', '12-step-to-mesh', '13-ai-assistant',
  ] },
] as const

export type Chapter = (typeof CHAPTERS)[number]['ids'][number]
export const CHAPTER_IDS: readonly string[] = CHAPTERS.flatMap((part) => part.ids)

export const SIMULATION_CHAPTER: Record<AnySimulation, Chapter> = {
  compression: '03-compression',
  insertion_force: '14-insertion-force',
  holding_force: '04-holding-force',
  welt_followability: '05-welt-followability',
  otr_followability: '06-otr-followability',
  clip_followability: '11-clip-followability',
  extrusion_preview: '03-compression',
}

export const MANUAL_EVENT = 'abaqus-qol:manual'
export type ManualTarget = { chapter: Chapter; section?: string }

/** Opens the manual beside the current page, at a section when one is given. */
export function openManual(chapter: Chapter, section?: string) {
  window.dispatchEvent(new CustomEvent<ManualTarget>(MANUAL_EVENT, { detail: { chapter, section } }))
}
