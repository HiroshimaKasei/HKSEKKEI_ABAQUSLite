import { useI18n } from '../../i18n'
import type { Project } from '../../api'
import { add, arcPath, heading, pt, SetupExplainer, usePart, type Pt } from '../explainers/SetupExplainer'

/** XZ plan view of the guide in mm, with the initial tangent along −Z. */
export function WeltPathDiagram({ spec }: { spec: Project['extrusion'] }) {
  const { t, formatNumber } = useI18n()
  const { length, radius, tangent_angle: angle } = spec
  const beta = (90 - angle) * Math.PI / 180
  const turn = Math.abs(beta)
  const arcLength = radius * turn
  if (arcLength > length + 1e-9) {
    return <p className="notice" role="status">{t('welt.shortPath', { length: formatNumber(arcLength) })}</p>
  }
  const bend = turn * 180 / Math.PI
  return (
    <SetupExplainer testId="welt-path-diagram" title={t('explain.welt.title')} summary={t('explain.welt.summary')}
      viewBox="0 0 300 206" figureLabel={t('welt.pathDimensions', { radius: formatNumber(radius), angle: formatNumber(angle) })}
      items={[
        { part: 'origin', symbol: 'O', label: t('explain.welt.origin'), help: t('explain.welt.originHelp') },
        { part: 'length', symbol: 'L', label: t('extrusion.length'), value: `${formatNumber(length)} mm`, help: t('explain.welt.lengthHelp') },
        { part: 'radius', symbol: 'R', label: t('welt.radius'), value: `${formatNumber(radius)} mm`, help: t('explain.welt.radiusHelp') },
        { part: 'angle', symbol: 'α', label: t('welt.angle'), value: `${formatNumber(angle)}°`, help: t('explain.welt.angleHelp') },
      ]}
      notes={<>
        <p><strong>{turn ? t('explain.welt.derived', {
          bend: formatNumber(Number(bend.toFixed(2))),
          arc: formatNumber(Number(arcLength.toFixed(2))),
          tail: formatNumber(Number(Math.max(0, length - arcLength).toFixed(2))),
        }) : t('welt.straightGuide')}</strong></p>
        <p>{t('welt.symmetryFace')}</p>
      </>}>
      <PlanView spec={spec} />
    </SetupExplainer>
  )
}

function PlanView({ spec }: { spec: Project['extrusion'] }) {
  const { t } = useI18n()
  const cls = usePart()
  const { length, radius, tangent_angle: angle } = spec
  const beta = (90 - angle) * Math.PI / 180
  const turn = Math.abs(beta)
  const side = Math.sign(beta)
  const arcLength = radius * turn
  // World (X, −Z) points on an equal scale. A distant curvature centre is
  // clipped so a nearly straight guide stays legible.
  const arcPoint = (phi: number) => [side * 2 * radius * Math.sin(phi / 2) ** 2, radius * Math.sin(phi)]
  const tangent = arcPoint(turn)
  const tail = Math.max(0, length - arcLength)
  const end = [tangent[0] + tail * Math.sin(beta), tangent[1] + tail * Math.cos(beta)]
  const centerX = side * radius
  const showCenter = turn > 0 && radius <= 1.35 * length
  const minX = Math.min(0, end[0], showCenter ? centerX : 0)
  const maxX = Math.max(0, end[0], showCenter ? centerX : 0)
  const top = Math.max(length, end[1])
  const scale = Math.min(170 / Math.max(1e-12, maxX - minX), 150 / Math.max(1e-12, top))
  const ox = 118 - (minX + maxX) * scale / 2
  const oy = 178
  const screen = ([x, z]: number[]): Pt => [ox + x * scale, oy - z * scale]
  const origin = screen([0, 0])
  const joint = screen(tangent)
  const tip = screen(end)
  const mid = screen(arcPoint(turn / 2))
  const center = screen([centerX, 0])
  const leaderEnd: Pt = showCenter ? center : [mid[0] + side * 30, mid[1] + 6]
  const straightTop = screen([0, length])
  const alphaLabel = add(joint, heading(angle / 2), 34)
  return <>
    <g className={cls('length')}>
      <path className="reference" d={`M ${pt(origin)} L ${pt(straightTop)}`} />
      <text className="note" textAnchor="middle"
        transform={`translate(${(origin[0] - 7).toFixed(2)} ${((origin[1] + straightTop[1]) / 2).toFixed(2)}) rotate(-90)`}>{t('explain.welt.unbent')}</text>
      <path className="guide" data-testid="welt-plan-guide" data-tip={end.join(',')}
        d={`M ${pt(origin)} ${turn ? `A ${radius * scale} ${radius * scale} 0 0 ${side > 0 ? 1 : 0} ${pt(joint)}` : ''} L ${pt(tip)}`} />
      <circle cx={tip[0]} cy={tip[1]} r="3.5" />
      <text className="symbol" x={tip[0] + (tip[0] >= origin[0] ? 8 : -8)} y={tip[1] - 4}
        textAnchor={tip[0] >= origin[0] ? 'start' : 'end'}>L</text>
    </g>
    {turn > 0 && <g className={cls('radius')}>
      <path className="dimension" d={`M ${pt(mid)} L ${pt(leaderEnd)}`} />
      {showCenter && <path className="dimension" d={`M ${center[0] - 4} ${center[1]} h8 m-4 -4 v8`} />}
      <text className="symbol" x={(mid[0] + leaderEnd[0]) / 2} y={(mid[1] + leaderEnd[1]) / 2 + 16} textAnchor="middle">R</text>
    </g>}
    <g className={cls('angle')}>
      <path className="reference" d={`M ${pt(joint)} h 40`} />
      {Math.abs(angle) > 0.5 && <path className="dimension" d={arcPath(joint, 22, 0, angle)} />}
      <circle cx={joint[0]} cy={joint[1]} r="2.5" />
      <text className="symbol" x={alphaLabel[0]} y={alphaLabel[1] + 5} textAnchor="middle">α</text>
    </g>
    <g className={cls('origin')}>
      <circle cx={origin[0]} cy={origin[1]} r="4" />
      <text className="symbol" x={origin[0] - 10} y={origin[1] + 5} textAnchor="end">O</text>
    </g>
    {turn === 0 && <text className="note" x={origin[0] + 10} y={origin[1] - 20}>{t('welt.straightGuide')}</text>}
    <g>
      <path className="axis" d="M 252 186 H 288 M 252 186 V 150" />
      <text className="axis-label" x="290" y="198" textAnchor="end">+X</text>
      <text className="axis-label" x="252" y="144" textAnchor="middle">−Z</text>
      <text className="axis-label" x="252" y="202" textAnchor="middle">Y = 0</text>
    </g>
  </>
}
