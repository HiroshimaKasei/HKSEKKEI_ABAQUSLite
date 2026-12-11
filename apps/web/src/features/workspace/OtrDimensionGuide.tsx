import type { Project } from '../../api'
import { useI18n } from '../../i18n'
import { SetupExplainer, usePart, type ExplainerItem } from '../explainers/SetupExplainer'
import './otrDimensions.css'

type Spec = Project['extrusion']
type Panel = NonNullable<Spec['otr']>
type Point = [number, number]
type View = 'baseline' | 'panel' | 'seating' | 'bond'
const rad = Math.PI / 180

// Model angles are counterclockwise. SVG ordinates increase down the page.
function ray([x, y]: Point, degrees: number, length: number): Point {
  return [x + length * Math.cos(degrees * rad), y - length * Math.sin(degrees * rad)]
}

function fit(points: Point[], width: number, height: number, x: number, y: number) {
  const xs = points.map(p => p[0]), ys = points.map(p => p[1])
  const xmin = Math.min(...xs), xmax = Math.max(...xs)
  const ymin = Math.min(...ys), ymax = Math.max(...ys)
  const scale = Math.min(width / Math.max(1e-8, xmax - xmin), height / Math.max(1e-8, ymax - ymin))
  return (p: Point): Point => [
    x + width / 2 + (p[0] - (xmin + xmax) / 2) * scale,
    y + height / 2 + (p[1] - (ymin + ymax) / 2) * scale,
  ]
}

function Line({ a, b, kind }: { a: Point; b: Point; kind: string }) {
  return <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} className={kind} />
}

function Angle({ at, from, sweep, radius }: { at: Point; from: number; sweep: number; radius: number }) {
  if (Math.abs(sweep) < 0.01) return null
  return <path className="dimension" d={`M${ray(at, from, radius)} A${radius},${radius} 0 0 ${sweep > 0 ? 0 : 1} ${ray(at, from + sweep, radius)}`} />
}

function Dimension({ a, b, offset, label }: { a: Point; b: Point; offset: Point; label: string }) {
  const start: Point = [a[0] + offset[0], a[1] + offset[1]]
  const end: Point = [b[0] + offset[0], b[1] + offset[1]]
  return <g>
    <Line a={a} b={start} kind="extension" /><Line a={b} b={end} kind="extension" />
    <Line a={start} b={end} kind="dimension" />
    <text x={(start[0] + end[0]) / 2} y={(start[1] + end[1]) / 2 + 4} textAnchor="middle">{label}</text>
  </g>
}

function AngleGauge({ angle, down, symbol, xAxis, part }: { angle: number; down: boolean; symbol: string; xAxis: string; part: string }) {
  const cls = usePart()
  const at: Point = [242, 67]
  const start = down ? -90 : 0
  return <g className={cls(part)}>
    <Line a={[209, 67]} b={[276, 67]} kind="reference" />
    <Line a={[242, 29]} b={[242, 106]} kind="reference" />
    <text x="279" y="71">{xAxis}</text>
    <text x="242" y={down ? 121 : 24} textAnchor="middle">{down ? '−Y' : '+Y'}</text>
    <Line a={at} b={ray(at, start + angle, 32)} kind="guide" />
    <Angle at={at} from={start} sweep={angle} radius={16} />
    <circle cx="242" cy="67" r="2.5" />
    <text x="242" y="143" textAnchor="middle">{symbol} {Number(angle.toFixed(2))}°</text>
  </g>
}

function Baseline({ spec, panel }: { spec: Spec; panel: Panel }) {
  const turn = (90 - spec.tangent_angle) * rad, sign = Math.sign(turn)
  const arcLength = Math.min(panel.guide_length, spec.radius * Math.abs(turn))
  const phi = arcLength / spec.radius
  const arcPoint = (v: number): Point => [spec.radius * Math.sin(v), sign * 2 * spec.radius * Math.sin(v / 2) ** 2]
  const arc = Array.from({ length: 33 }, (_, i) => arcPoint(phi * i / 32))
  const join = arc[arc.length - 1], tail = panel.guide_length - arcLength
  const tip: Point = [join[0] + tail * Math.cos(phi), join[1] + sign * tail * Math.sin(phi)]
  const originalTip: Point = [spec.length, 0]
  const screen = fit([...arc, tip, originalTip], 155, 81, 22, 36)
  const origin = screen([0, 0]), end = screen(tip), middle = screen(arcPoint(phi / 2))
  const radiusEnd = ray(middle, -sign * (90 + phi / rad / 2), 22)
  const cls = usePart()
  return <>
    <g className={cls('length')}>
      <Line a={origin} b={screen(originalTip)} kind="reference" />
      <Dimension a={origin} b={screen(originalTip)} offset={[0, -14]} label="L" />
    </g>
    <g className={cls('supported')}>
      <polyline className="guide" points={[...arc, tip].map(p => screen(p).join(',')).join(' ')} />
      <circle cx={end[0]} cy={end[1]} r="3" /><text x={end[0] + 5} y={end[1] + 8}>S</text>
    </g>
    <circle cx={origin[0]} cy={origin[1]} r="3" /><text x={origin[0] - 5} y={origin[1] + 16}>O</text>
    {phi > 0 && <g className={cls('radius')}><Line a={middle} b={radiusEnd} kind="dimension" /><text x={radiusEnd[0]} y={radiusEnd[1]+5}>R</text></g>}
    <AngleGauge angle={spec.tangent_angle} down symbol="α" xAxis="+Z" part="angle" />
  </>
}

function section(panel: Panel) {
  const side = panel.wall_offset < 0 ? -1 : 1
  const tilt = panel.base_tilt, inward = tilt + (side > 0 ? 180 : 0)
  const toe = ray([0, 0], tilt, panel.wall_offset)
  return { side, tilt, inward, toe, edge: ray(toe, inward, panel.floor_width),
    tip: ray(toe, inward - side * panel.wall_angle, panel.wall_height) }
}

function CrossSection({ panel }: { panel: Panel }) {
  const { side, tilt, inward, toe, edge, tip } = section(panel)
  const screen = fit([toe, edge, tip, [0, 0]], 145, 84, 24, 18)
  const o = screen([0, 0]), a = screen(edge), b = screen(toe), c = screen(tip)
  const wallAngle = inward - side * panel.wall_angle
  const beta = ray(b, inward - side * panel.wall_angle / 2, 22)
  const cls = usePart()
  return <>
    <polyline className="tool" points={[a,b,c].join(' ')} />
    <g className={cls('wallAngle')}>
      <Angle at={b} from={inward} sweep={-side * panel.wall_angle} radius={14} />
      <text x={beta[0]} y={beta[1]} textAnchor="middle">β</text>
    </g>
    <g className={cls('offset')}><Dimension a={o} b={b} offset={ray([0,0], tilt - 90, 13)} label="d" /></g>
    <g className={cls('width')}><Dimension a={a} b={b} offset={ray([0,0], tilt - 90, 30)} label="W" /></g>
    <g className={cls('height')}><Dimension a={b} b={c} offset={ray([0,0], wallAngle - side * 90, 14)} label="h" /></g>
    <circle cx={o[0]} cy={o[1]} r="3" /><text x={o[0] - 5} y={o[1] - 8}>O</text>
    <AngleGauge angle={tilt} down={false} symbol="γ" xAxis="+X" part="tilt" />
  </>
}

function Seating({ panel, calculated }: { panel: Panel; calculated?: number }) {
  const { toe, edge, tip } = section(panel)
  const distance = panel.wall_start_distance ?? calculated
  const direction = -90 + panel.wall_start_angle
  const firstToe = ray(toe, direction, distance ?? 0), firstTip = ray(tip, direction, distance ?? 0)
  const screen = fit([toe, edge, tip, firstToe, firstTip], 155, 96, 18, 18)
  const a = screen(toe), b = screen(firstToe)
  const cls = usePart()
  return <>
    <Line a={screen(edge)} b={a} kind="tool" /><Line a={a} b={screen(tip)} kind="tool" />
    <circle cx={a[0]} cy={a[1]} r="3" />
    <text x={a[0] - 4} y={a[1] - 7} textAnchor="end">{distance === 0 ? 'P₀ = P₁' : 'P₁'}</text>
    <g className={cls('distance')}>
      {distance !== undefined && distance > 0 && <>
        <Line a={b} b={screen(firstTip)} kind="start-wall" /><Line a={a} b={b} kind="dimension" />
        <circle cx={b[0]} cy={b[1]} r="3" className="initial" />
        <text x={b[0] + 4} y={b[1] + 12}>P₀</text>
      </>}
      {distance !== undefined && <text x="96" y="143" textAnchor="middle">D {Number(distance.toFixed(3))} mm</text>}
    </g>
    <AngleGauge angle={panel.wall_start_angle} down symbol="θ" xAxis="+X" part="startAngle" />
  </>
}

function Bond() {
  const cls = usePart()
  return <>
    <path d="M 55 96 Q 52 91 62 86 C 42 70 53 25 85 19 C 124 10 149 37 135 67
      Q 127 80 148 67 L 161 59 Q 165 61 160 69 Q 153 82 129 90 Q 124 93 132 99
      L 131 110 L 117 110 L 111 103 L 77 103 L 72 110 L 57 110 Z
      M 70 80 C 54 63 66 33 87 30 C 111 24 132 39 125 58 Q 122 69 113 72 Z"
      fill="#d5e5e9" fillRule="evenodd" stroke="#416679" strokeWidth="2" />
    <Line a={[30,110]} b={[174,110]} kind="tool" />
    <g className={cls('bond')}>
      <Line a={[77,103]} b={[111,103]} kind="bond" />
      <path d="M110 103 L143 89 H169" className="dimension" /><text x="172" y="92">B</text>
    </g>
    <circle cx="94" cy="110" r="3" /><text x="94" y="126" textAnchor="middle">O (0,0)</text>
    <path d="M211 91 H269 M211 91 V40" className="dimension" />
    <text x="272" y="95">+X</text><text x="204" y="32">+Y</text>
  </>
}

export function OtrDimensionGuide({ view, spec, calculated, bondLabel }: {
  view: View; spec: Spec; calculated?: number; bondLabel?: string
}) {
  const { t, formatNumber } = useI18n()
  if (!spec.otr) return null
  const panel = spec.otr
  const mm = (value: number) => `${formatNumber(value)} mm`
  const deg = (value: number) => `${formatNumber(value)}°`
  const items: Record<View, ExplainerItem[]> = {
    baseline: [
      { part: 'length', symbol: 'L', label: t('extrusion.length'), value: mm(spec.length), help: t('explain.otr.lengthHelp') },
      { part: 'supported', symbol: 'S', label: t('otr.guideLength'), value: mm(panel.guide_length), help: t('explain.otr.supportedHelp') },
      { part: 'radius', symbol: 'R', label: t('otr.radius'), value: mm(spec.radius), help: t('explain.otr.radiusHelp') },
      { part: 'angle', symbol: 'α', label: t('otr.angle'), value: deg(spec.tangent_angle), help: t('explain.otr.angleHelp') },
    ],
    panel: [
      { part: 'offset', symbol: 'd', label: t('otr.wallOffset'), value: mm(panel.wall_offset), help: t('explain.otr.offsetHelp') },
      { part: 'width', symbol: 'W', label: t('otr.floorWidth'), value: mm(panel.floor_width), help: t('explain.otr.widthHelp') },
      { part: 'height', symbol: 'h', label: t('otr.wallLength'), value: mm(panel.wall_height), help: t('explain.otr.heightHelp') },
      { part: 'wallAngle', symbol: 'β', label: t('otr.wallAngle'), value: deg(panel.wall_angle), help: t('explain.otr.wallAngleHelp') },
      { part: 'tilt', symbol: 'γ', label: t('otr.baseTilt'), value: deg(panel.base_tilt), help: t('explain.otr.tiltHelp') },
    ],
    seating: [
      { part: 'distance', symbol: 'D', label: t('otr.startDistance'),
        value: panel.wall_start_distance != null ? mm(panel.wall_start_distance)
          : calculated !== undefined ? `${mm(Number(calculated.toFixed(3)))} · ${t('explain.auto')}` : t('explain.auto'),
        help: t('explain.otr.distanceHelp') },
      { part: 'startAngle', symbol: 'θ', label: t('otr.startAngle'), value: deg(panel.wall_start_angle), help: t('explain.otr.startAngleHelp') },
    ],
    bond: [
      { part: 'bond', symbol: 'B', label: t('otr.bond'), value: bondLabel ?? t('explain.auto'), help: t('explain.otr.bondHelp') },
    ],
  }
  const titles = { baseline: 'otr.guide.baseline', panel: 'otr.guide.panel', seating: 'otr.guide.seating', bond: 'otr.guide.bond' } as const
  const summaries = { baseline: 'explain.otr.baseline', panel: 'explain.otr.panel', seating: 'explain.otr.seating', bond: 'explain.otr.bond' } as const
  return <SetupExplainer testId={`otr-guide-${view}`} className="otr-dimension-guide" title={t(titles[view])}
    summary={t(summaries[view])} viewBox="0 0 305 152" figureLabel={t(titles[view])} items={items[view]}>
    {view === 'baseline' && <Baseline spec={spec} panel={panel} />}
    {view === 'panel' && <CrossSection panel={panel} />}
    {view === 'seating' && <Seating panel={panel} calculated={calculated} />}
    {view === 'bond' && <Bond />}
  </SetupExplainer>
}
