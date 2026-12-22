import { useI18n } from '../../i18n'
import type { Project } from '../../api'
import { add, arrowHead, pt, SetupExplainer, usePart, type Pt } from '../explainers/SetupExplainer'
import { BEND_AXIS, readBend, type BendDirection } from '../../weltBend'

/** Size of the section around the base line in mm: [lowest, highest] in X and Y. */
export interface SectionExtent { x: [number, number]; y: [number, number] }

/** The guide in the plane it bends in: from above for a sideways bend, from +X for up and down. */
export function WeltPathDiagram({ spec, section }: { spec: Project['extrusion']; section?: SectionExtent | null }) {
  const { t } = useI18n()
  const { length, radius } = spec
  const { direction, angle, bend, arc, tail, vertical } = readBend(spec)
  if (arc > length + 1e-9) {
    return <p className="notice" role="status">{t('welt.shortPath', { length: plain(arc) })}</p>
  }
  const axis = BEND_AXIS[direction]
  return (
    <SetupExplainer testId="welt-path-diagram" title={t(vertical ? 'explain.welt.sideTitle' : 'explain.welt.topTitle')}
      summary={t('explain.welt.summary')} viewBox="0 0 300 190"
      figureLabel={t('welt.pathDimensions', {
        direction: t(`welt.direction.${direction}`), bend: degrees(bend), radius: plain(radius), angle: degrees(angle), axis,
      })}
      items={[
        { part: 'bend', symbol: 'θ', label: t('welt.bendAngle'), value: degrees(bend), help: t('explain.welt.bendHelp') },
        { part: 'angle', symbol: 'α', label: t('welt.angle', { axis }), value: degrees(angle), help: t('explain.welt.angleHelp', { axis }) },
        { part: 'radius', symbol: 'R', label: t('welt.radius'), value: `${plain(radius)} mm`, help: t('explain.welt.radiusHelp') },
        { part: 'length', symbol: 'L', label: t('extrusion.length'), value: `${plain(length)} mm`, help: t('explain.welt.lengthHelp') },
        { part: 'origin', symbol: 'O', label: t('explain.welt.origin'), help: t('explain.welt.originHelp') },
      ]}
      notes={<>
        <p><strong>{bend ? t('explain.welt.derived', {
          bend: plain(bend), arc: plain(arc), tail: plain(tail),
        }) : t('welt.straightGuide')}</strong></p>
        <p>{t(vertical ? 'explain.welt.baseFollows' : 'explain.welt.baseSlides')}</p>
        <p>{t('welt.symmetryFace')}</p>
      </>}>
      <BendView spec={spec} section={section} />
    </SetupExplainer>
  )
}

/** Screen directions of the straight seal and of the side it bends to. */
const SCREEN: Record<BendDirection, { along: Pt; toward: Pt }> = {
  right: { along: [0, -1], toward: [1, 0] },
  left: { along: [0, -1], toward: [-1, 0] },
  up: { along: [1, 0], toward: [0, -1] },
  down: { along: [1, 0], toward: [0, 1] },
}
const STEPS = 24
/** An angle or a length without padded zeros. */
const plain = (value: number) => String(Number(value.toFixed(2)))
const degrees = (value: number) => plain(value) + '°'

function BendView({ spec, section }: { spec: Project['extrusion']; section?: SectionExtent | null }) {
  const { t } = useI18n()
  const cls = usePart()
  const { length, radius } = spec
  const { direction, angle, bend, turn, arc, tail, vertical } = readBend(spec)
  const { along, toward } = SCREEN[direction]
  // Base line at the tangent angle `phi`, moved by `offset` mm toward the inside of the bend.
  const path = (phi: number, offset = 0, extra = 0): Pt => [
    (radius - offset) * Math.sin(phi) + extra * Math.cos(phi),
    radius - (radius - offset) * Math.cos(phi) + extra * Math.sin(phi),
  ]
  const line = (offset: number): Pt[] => turn
    ? [...Array.from({ length: STEPS + 1 }, (_, i) => path(turn * i / STEPS, offset)), path(turn, offset, tail)]
    : [[0, offset], [length, offset]]
  // The section seen edge-on, at the scale of the guide. Its inner side cannot
  // be drawn past the centre of the bend.
  const range = section ? (vertical ? section.y : section.x) : [0, 0]
  const inner = direction === 'right' || direction === 'up' ? range[1] : -range[0]
  const outer = direction === 'right' || direction === 'up' ? range[0] : -range[1]
  const band = section ? [...line(turn ? Math.min(inner, radius * 0.97) : inner), ...line(outer).reverse()] : []
  const corner = turn ? radius * Math.tan(turn / 2) : 0
  const tip = turn ? path(turn, 0, tail) : [length, 0] as Pt
  const showCenter = turn > 0 && radius <= 1.1 * length

  const place = ([a, b]: Pt): Pt => [along[0] * a + toward[0] * b, along[1] * a + toward[1] * b]
  const all = [[0, 0] as Pt, [length, 0] as Pt, tip, ...line(0), ...band, ...(showCenter ? [[0, radius] as Pt] : [])].map(place)
  const xs = all.map(p => p[0]), ys = all.map(p => p[1])
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  // The coordinate axes stand in a strip of their own, away from the bend.
  const box = { left: direction === 'left' ? 30 : 84, top: 18, width: 186, height: 152 }
  const scale = Math.min(box.width / Math.max(1e-9, x1 - x0), box.height / Math.max(1e-9, y1 - y0))
  const screen = (p: Pt): Pt => {
    const [x, y] = place(p)
    return [box.left + box.width / 2 + (x - (x0 + x1) / 2) * scale, box.top + box.height / 2 + (y - (y0 + y1) / 2) * scale]
  }
  const ray = (phi: number): Pt => place([Math.cos(phi), Math.sin(phi)])
  const sweep = (center: Pt, size: number, from: number, to: number) => 'M ' + Array.from({ length: STEPS + 1 },
    (_, i) => pt(add(center, ray(from + (to - from) * i / STEPS), size))).join(' L ')
  const poly = (points: Pt[]) => points.map(p => pt(screen(p))).join(' L ')

  const origin = screen([0, 0])
  const joint = screen(turn ? path(turn) : [length, 0])
  const cross = screen([corner, 0])
  const end = screen(tip)
  const center = screen([0, radius])
  const middle = screen(path(turn / 2))
  const inward: Pt = [center[0] - middle[0], center[1] - middle[1]]
  const span = Math.hypot(...inward) || 1
  const leader: Pt = showCenter ? center : add(middle, [inward[0] / span, inward[1] / span], 36)
  // A label stands in its sector where that is wide enough for the words, and
  // beside a narrow one. A small bend gets a wider arc, so its arrow stays readable.
  const bendSize = Math.max(34, Math.min(90, 14 / Math.max(turn, 0.01)))
  const label = (at: Pt, from: number, to: number, least: number, beside: Pt): Pt => to - from < 26 * Math.PI / 180
    ? add(add(at, along, beside[0]), toward, beside[1])
    : add(at, ray((from + to) / 2), Math.max(least, 21 / Math.sin((to - from) / 2)))
  const bendLabel = label(cross, 0, turn, bendSize + (vertical ? 25 : 18), [bendSize * 0.7, vertical ? -15 : -30])
  const angleLabel = label(joint, turn, Math.PI / 2, 42, vertical ? [-38, 26] : [-24, 30])
  const beside = (v: Pt) => v[0] > 0.35 ? 'start' : v[0] < -0.35 ? 'end' : 'middle'
  const unbent = add(screen([length * 0.8, 0]), toward, vertical ? -8 : -6)
  const axes: Pt = [direction === 'left' ? 246 : 26, 164]
  return <>
    {band.length > 0 && <path className="band" data-testid="welt-seal-band" d={`M ${poly(band)} Z`} />}
    <g className={cls('length')}>
      <path className="reference" d={`M ${pt(origin)} L ${pt(screen([length, 0]))}`} />
      <text className="note" textAnchor="middle" {...(vertical
        ? { x: unbent[0], y: unbent[1] + (direction === 'up' ? 8 : 0) }
        : { transform: `translate(${pt(unbent)}) rotate(-90)`, dy: direction === 'left' ? 10 : 0 })}>{t('explain.welt.unbent')}</text>
      <path className="guide" data-testid="welt-plan-guide" data-direction={direction}
        data-tip={(vertical ? [tip[0], toward[1] < 0 ? tip[1] : -tip[1]] : [toward[0] * tip[1], tip[0]]).map(v => v || 0).join(',')}
        d={`M ${poly(line(0))}`} />
      <circle cx={end[0]} cy={end[1]} r="3.5" />
      <text className="symbol" x={end[0] + ray(turn)[0] * 13} y={end[1] + ray(turn)[1] * 13 + 5}
        textAnchor={beside(ray(turn))}>L</text>
    </g>
    {turn > 0 && <g className={cls('radius')}>
      <path className="dimension" d={`M ${pt(middle)} L ${pt(leader)}`} />
      {showCenter && <path className="dimension" d={`M ${center[0] - 4} ${center[1]} h8 m-4 -4 v8`} />}
      <text className="symbol" x={(middle[0] + leader[0]) / 2} y={(middle[1] + leader[1]) / 2 + 5} textAnchor="middle">R</text>
    </g>}
    <g className={cls('angle')}>
      <path className="extension" d={`M ${pt(joint)} L ${pt(add(joint, toward, 44))}`} />
      {angle > 0.5 && <path className="dimension" data-testid="welt-angle-arc" d={sweep(joint, 24, turn, Math.PI / 2)} />}
      <circle cx={joint[0]} cy={joint[1]} r="2.5" />
      <text x={angleLabel[0]} y={angleLabel[1] + 5} textAnchor="middle">α {Number(angle.toFixed(1))}°</text>
    </g>
    {turn > 0 && <g className={cls('bend')}>
      <path className="reference" d={`M ${pt(cross)} L ${pt(joint)}`} />
      <path className="motion" data-testid="welt-bend-arc" d={sweep(cross, bendSize, 0, turn)} />
      <path className="motion" d={arrowHead(add(cross, ray(turn), bendSize), ray(turn + Math.PI / 2), 7)} />
      <text className="symbol" x={bendLabel[0]} y={bendLabel[1] + 5} textAnchor="middle">θ {Number(bend.toFixed(1))}°</text>
    </g>}
    <g className={cls('origin')}>
      <circle cx={origin[0]} cy={origin[1]} r="4" />
      <text className="symbol" x={origin[0] - along[0] * 14} y={origin[1] - along[1] * 16 + (vertical ? 5 : 2)} textAnchor="middle">O</text>
    </g>
    {turn === 0 && <text className="note" x={vertical ? origin[0] + 20 : origin[0] + 12} y={origin[1] - 20}>{t('welt.straightGuide')}</text>}
    <g>
      <path className="axis" d={`M ${axes[0]} ${axes[1] - 30} V ${axes[1]} H ${axes[0] + 30}`} />
      <path className="axis" d={arrowHead([axes[0] + 30, axes[1]], [1, 0], 6)} />
      <path className="axis" d={arrowHead([axes[0], axes[1] - 30], [0, -1], 6)} />
      <text className="axis-label" x={axes[0] + 33} y={axes[1] + 14} textAnchor="end">{vertical ? '−Z' : '+X'}</text>
      <text className="axis-label" x={axes[0]} y={axes[1] - 36} textAnchor="middle">{vertical ? '+Y' : '−Z'}</text>
    </g>
  </>
}
