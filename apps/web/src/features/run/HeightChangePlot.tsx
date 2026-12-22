import { useMemo } from 'react'
import { useTranslate } from '../../i18n'
import { Plot } from '../../Plot'
import type { ResultFrame, ResultInstance } from '../../viewportModel'
import { readBend, type BendSpec } from '../../weltBend'
import { originalSections, peakHeightChanges, type OtrMount } from './heightChange'

export function HeightChangePlot({ instances, frame, mount, step, localTime, bend }: {
  instances: ResultInstance[]
  frame: ResultFrame | null
  mount?: OtrMount
  step?: string
  localTime?: number
  /** Guide of a Welt result. An up or down bend carries the base along. */
  bend?: BendSpec
}) {
  const t = useTranslate()
  const sections = useMemo(() => originalSections(
    instances.find(inst => inst.name === 'WS-1')?.nodes ?? [],
  ), [instances])
  const x = useMemo(() => sections.map(([s]) => s), [sections])
  const y = useMemo(() => peakHeightChanges(sections, frame, mount, step, localTime, bend),
    [sections, frame, mount, step, localTime, bend])
  return <>
    <p>{t(mount ? 'otr.heightHelp' : bend && readBend(bend).vertical ? 'welt.heightHelpBent' : 'welt.heightHelp')}</p>
    <Plot x={x} y={y} xlabel={t('welt.station')} ylabel={t('welt.height')} label={t('welt.height')} />
  </>
}
