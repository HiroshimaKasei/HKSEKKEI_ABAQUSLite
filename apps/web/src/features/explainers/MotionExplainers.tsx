import { useI18n } from '../../i18n'
import {
  add, arrowHead, DirectionGauge, heading, normal, pt, SetupExplainer, usePart,
  type ExplainerItem, type Pt,
} from './SetupExplainer'

type Move = { stroke: number; angle: number; duration: number }

/** Grows a bounding box over points, for figures whose layout follows the angle. */
function bounds(points: Pt[]) {
  const xs = points.map(p => p[0]), ys = points.map(p => p[1])
  return { minX: Math.min(...xs), maxX: Math.max(...xs), minY: Math.min(...ys), maxY: Math.max(...ys) }
}

/** Viewbox around the schematic, with a column on the right for the direction gauges. */
function frame(points: Pt[], gauges: number) {
  const b = bounds(points)
  const left = b.minX - 16, top = b.minY - 16
  const width = b.maxX - b.minX + 32 + 118
  const height = Math.max(b.maxY - b.minY + 32, gauges * 112 + 8)
  const gauge = (index: number): Pt => [b.maxX + 16 + 62, top + 56 + index * 112]
  return { viewBox: `${left.toFixed(1)} ${top.toFixed(1)} ${width.toFixed(1)} ${height.toFixed(1)}`, gauge }
}

/** A rigid panel approaching the seal centre along its motion direction. */
function approach(angle: number, gap: number, travel: number, half: number, side: number) {
  const v = heading(angle), n = normal(v)
  const end = add([0, 0], v, -gap)
  const start = add(end, v, -travel)
  const dim = (p: Pt) => add(p, n, side * (half + 14))
  return { v, n, start, end, half, side, dimStart: dim(start), dimEnd: dim(end),
    edge: (p: Pt, k: number): Pt => add(p, n, k * half) }
}

function Seal({ fixedPart }: { fixedPart: string }) {
  const cls = usePart()
  return <g>
    <path className="ground" d="M -50 44 H 50" />
    {[-46, -34, -22, -10, 2, 14, 26, 38].map(x => <path key={x} className="ground" d={`M ${x + 8} 44 l -7 8`} />)}
    <path className="rubber" d="M -34 22 H 34 V 36 H -34 Z" />
    <circle className="rubber" cx="0" cy="0" r="26" />
    <circle className="cavity" cx="0" cy="0" r="15" />
    <g className={cls(fixedPart)}>
      {[-24, -12, 0, 12, 24].map(x => <path key={x} className="fixed" d={`M ${x - 4.5} 44 L ${x} 36.5 L ${x + 4.5} 44 Z`} />)}
    </g>
  </g>
}

function PanelMove({ geo, stroke, symbol, part, label, body }: {
  geo: ReturnType<typeof approach>; stroke: number; symbol: string; part: string; label: string; body?: boolean
}) {
  const cls = usePart()
  const { start, end, v, n, side } = geo
  const mid: Pt = [(geo.dimStart[0] + geo.dimEnd[0]) / 2, (geo.dimStart[1] + geo.dimEnd[1]) / 2]
  const tag = add(add(start, v, -16), n, -side * 6)
  return <g>
    <path className={'panel' + (body ? ' body' : '')} d={`M ${pt(geo.edge(start, 1))} L ${pt(geo.edge(start, -1))}`} />
    <text x={tag[0]} y={tag[1] + 4} textAnchor="middle" className="note">{label}</text>
    {stroke > 0 ? <g className={cls(part)}>
      <path className={'panel after' + (body ? ' body' : '')} d={`M ${pt(geo.edge(end, 1))} L ${pt(geo.edge(end, -1))}`} />
      <path className="extension" d={`M ${pt(geo.edge(start, side))} L ${pt(add(geo.dimStart, n, side * 5))} M ${pt(geo.edge(end, side))} L ${pt(add(geo.dimEnd, n, side * 5))}`} />
      <path className={'motion' + (body ? ' second' : '')} d={`M ${pt(geo.dimStart)} L ${pt(geo.dimEnd)}`} />
      <path className={'motion' + (body ? ' second' : '')} d={arrowHead(geo.dimEnd, v)} />
      <text className="symbol" x={add(mid, n, side * 13)[0]} y={add(mid, n, side * 13)[1] + 5} textAnchor="middle">{symbol}</text>
    </g> : <text className={cls(part, 'note')} x={add(start, n, side * (geo.half + 10))[0]} y={add(start, n, side * (geo.half + 10))[1]}
      textAnchor="middle">{symbol} = 0</text>}
  </g>
}

export function CompressionExplainer({ door, body, reportingWidth, perMm, fixedCount }: {
  door: Move; body?: Move; reportingWidth: number; perMm: boolean; fixedCount: number
}) {
  const { t, formatNumber } = useI18n()
  const two = !!body
  const doorGeo = approach(door.angle, 22, 64, 36, 1)
  const bodyGeo = body ? approach(body.angle, 30, 40, 30, -1) : null
  const pts: Pt[] = [[-52, -28], [52, 54]]
  for (const g of [doorGeo, bodyGeo]) if (g) pts.push(
    g.edge(g.start, 1), g.edge(g.start, -1), add(g.dimStart, g.n, g.side * 20), add(g.dimEnd, g.n, g.side * 20), add(g.start, g.v, -26))
  const { viewBox, gauge } = frame(pts, two ? 2 : 1)
  const s = (k: string) => (two ? k + '₂' : k)
  const items: ExplainerItem[] = [
    ...(body ? [
      { part: 'bodyStroke', symbol: 'S₁', label: t('motion.bodyStroke'), value: `${formatNumber(body.stroke)} mm`, help: t('explain.compression.bodyStrokeHelp') },
      { part: 'bodyAngle', symbol: 'θ₁', label: t('motion.bodyAngle'), value: `${formatNumber(body.angle)}°`, help: t('explain.angleHelp') },
      { part: 'bodyTime', symbol: 't₁', label: t('motion.bodyDuration'), value: `${formatNumber(body.duration)} s`, help: t('explain.timeHelp') },
    ] : []),
    { part: 'stroke', symbol: s('S'), label: t('motion.doorStroke'), value: `${formatNumber(door.stroke)} mm`, help: t('explain.compression.strokeHelp') },
    { part: 'angle', symbol: s('θ'), label: t('motion.doorAngle'), value: `${formatNumber(door.angle)}°`, help: t('explain.angleHelp') },
    { part: 'time', symbol: s('t'), label: t('motion.duration'), value: `${formatNumber(door.duration)} s`, help: t('explain.timeHelp') },
    { part: 'fixed', symbol: '▲', label: t('explain.fixedNodes'), value: String(fixedCount), help: t('explain.compression.fixedHelp') },
    { part: 'width', symbol: 'W', label: t('review.reportingWidth'),
      value: perMm ? t('explain.perMm') : `${formatNumber(reportingWidth)} mm`, help: t('explain.compression.widthHelp') },
  ]
  return (
    <SetupExplainer testId="compression-explainer" title={t('explain.compression.title')}
      summary={t(two ? 'explain.compression.summaryTwoStep' : 'explain.compression.summary')}
      viewBox={viewBox} figureLabel={t('explain.compression.figure')} items={items}
      notes={<p>{t('explain.schematic')}</p>}>
      <Seal fixedPart="fixed" />
      <text className="note" x="0" y="66" textAnchor="middle">{t('explain.seal')}</text>
      {bodyGeo && body && <PanelMove geo={bodyGeo} stroke={body.stroke} symbol="S₁" part="bodyStroke" label={t('explain.body')} body />}
      <PanelMove geo={doorGeo} stroke={door.stroke} symbol={s('S')} part="stroke" label={t('explain.door')} />
      {body && <DirectionGauge at={gauge(0)} angle={body.angle} symbol="θ₁" part="bodyAngle" />}
      <DirectionGauge at={gauge(two ? 1 : 0)} angle={door.angle} symbol={s('θ')} part="angle" />
    </SetupExplainer>
  )
}

/** Panel insertion, with the withdrawal that measures the holding force or without it (`withdrawal` null). */
export function HoldingExplainer({ insertion, withdrawal, transverse, wallCount, restraintCount }: {
  insertion: Move; withdrawal: { stroke: number; duration: number } | null
  transverse: 'free' | 'guided'; wallCount: number; restraintCount: number
}) {
  const { t, formatNumber } = useI18n()
  return (
    <SetupExplainer testId="holding-explainer" title={t(withdrawal ? 'explain.holding.title' : 'explain.insertion.title')}
      summary={t(withdrawal ? 'explain.holding.summary' : 'explain.insertion.summary')}
      viewBox={holdingFrame(insertion.angle).viewBox} figureLabel={t('explain.holding.figure')}
      items={[
        { part: 'stroke', symbol: withdrawal ? 'S₁' : 'S', label: t('holding.insertionStroke'), value: `${formatNumber(insertion.stroke)} mm`, help: t('explain.holding.insertHelp') },
        { part: 'angle', symbol: 'θ', label: t('holding.angle'), value: `${formatNumber(insertion.angle)}°`, help: t('explain.angleHelp') },
        { part: 'time', symbol: withdrawal ? 't₁' : 't', label: t('motion.duration'), value: `${formatNumber(insertion.duration)} s`, help: t('explain.timeHelp') },
        ...(withdrawal ? [
          { part: 'withdraw', symbol: 'S₂', label: t('holding.withdrawalStroke'), value: `${formatNumber(withdrawal.stroke)} mm`, help: t('explain.holding.withdrawHelp') },
          { part: 'withdrawTime', symbol: 't₂', label: t('holding.withdrawalDuration'), value: `${formatNumber(withdrawal.duration)} s`, help: t('explain.timeHelp') },
        ] : []),
        { part: 'transverse', symbol: '↔', label: t('holding.transverse'),
          value: t(transverse === 'free' ? 'explain.holding.free' : 'explain.holding.guided'), help: t('explain.holding.transverseHelp') },
        ...(withdrawal || wallCount ? [
          { part: 'walls', symbol: '‖', label: t('holding.walls'), value: withdrawal ? `${wallCount} / 2` : String(wallCount),
            help: t(withdrawal ? 'explain.holding.wallsHelp' : 'insertion.wallHelp') },
        ] : []),
        { part: 'restraint', symbol: '▲', label: t(withdrawal ? 'holding.fixture' : 'insertion.fixture'), value: String(restraintCount),
          help: t(withdrawal ? 'explain.holding.restraintHelp' : 'explain.insertion.restraintHelp') },
      ]}
      notes={<>
        {withdrawal && <p>{t('explain.holding.final', { value: formatNumber(insertion.stroke - withdrawal.stroke) })}</p>}
        <p>{t('explain.schematic')}</p>
      </>}>
      <HoldingFigure insertion={insertion} withdrawal={withdrawal} transverse={transverse} walls={!!withdrawal || wallCount > 0} />
    </SetupExplainer>
  )
}

/**
 * The channel is drawn opening upward (insertion at −90°) and turned so its
 * opening always faces the insertion direction. SVG rotation is clockwise.
 */
function holdingGeometry(angle: number) {
  const v = heading(angle), n = normal(v)
  const turn = -angle - 90
  const c = Math.cos(turn * Math.PI / 180), s = Math.sin(turn * Math.PI / 180)
  const rot = ([x, y]: Pt): Pt => [x * c - y * s, x * s + y * c]
  const mouth = rot([0, -18])
  const tip = add(mouth, v, -26)
  const back = add(tip, v, -50)
  const inserted = add(tip, v, 40)
  const lane = add(tip, v, -50)
  return { v, n, tip, back, inserted, lane, turn, rot }
}

function holdingFrame(angle: number) {
  const g = holdingGeometry(angle)
  const box: Pt[] = [[-52, -30], [52, -30], [52, 62], [-52, 62]]
  const far = add(g.tip, g.v, -4 - 38 * 1.5)
  // Room for the restraint note, which runs outward from the channel base.
  const tag = g.rot([0, 52]), out = g.rot([0, 1])
  const note: Pt[] = out[0] > 0.5 ? [[tag[0] + 130, tag[1]]] : out[0] < -0.5 ? [[tag[0] - 130, tag[1]]]
    : [[tag[0] - 66, tag[1] + 14], [tag[0] + 66, tag[1] + 14]]
  return frame([...box.map(g.rot), ...note, g.back, add(g.tip, g.n, 40), add(g.tip, g.n, -40),
    add(far, g.n, 40), add(far, g.n, -40), add(g.lane, g.n, 22), add(g.lane, g.n, -22)], 1)
}

function HoldingFigure({ insertion, withdrawal, transverse, walls }: {
  insertion: Move; withdrawal: { stroke: number } | null; transverse: 'free' | 'guided'; walls: boolean
}) {
  const { t } = useI18n()
  const cls = usePart()
  const g = holdingGeometry(insertion.angle)
  const { v, n } = g
  const ratio = withdrawal && insertion.stroke > 0 ? Math.min(1.5, Math.max(0.2, withdrawal.stroke / insertion.stroke)) : 1
  // Both arrows stay outside the walls, beside the panel's starting position:
  // S₁ toward the seal, S₂ back out (drawn to the ratio of the two strokes).
  const near = add(g.tip, v, -4)
  const a1 = add(add(g.tip, v, -42), n, 24), b1 = add(near, n, 24)
  const a2 = add(near, n, -24), b2 = add(add(near, v, -38 * ratio), n, -24)
  const label = (a: Pt, b: Pt, k: number): Pt => add([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], n, k)
  const l1 = label(a1, b1, 13), l2 = label(a2, b2, -13)
  const q = g.lane
  const outward = g.rot([0, 1])
  const anchor = outward[0] > 0.5 ? 'start' : outward[0] < -0.5 ? 'end' : 'middle'
  const tag = g.rot([0, 52])
  return <>
    <g transform={`rotate(${g.turn.toFixed(3)})`}>
      {/* As in the wall-drawing example: the channel opens toward the panel
          and the two walls lie across the opening, one each side of the
          panel's path, so they hold the seal back during withdrawal. */}
      <path className="rubber" d="M -28 -18 V 36 H 28 V -18 H 18 V 26 H -18 V -18 Z M -18 -18 L -7 -10 L -18 -7 Z M 18 -18 L 7 -10 L 18 -7 Z" />
      <path className="core" d="M -23 -14 V 31 H 23 V -14" />
      {walls && <g className={cls('walls')}>
        <path className="wall" d="M -48 -25 H -11 M 11 -25 H 48" />
      </g>}
      <g className={cls('restraint')}>
        {[-14, 0, 14].map(x => <path key={x} className="fixed" d={`M ${x - 4.5} 44 L ${x} 36.5 L ${x + 4.5} 44 Z`} />)}
      </g>
    </g>
    <text className={cls('restraint', 'note')} x={tag[0]} y={tag[1] + (anchor === 'middle' ? (outward[1] > 0 ? 8 : -2) : 4)}
      textAnchor={anchor}>{t(withdrawal ? 'explain.holding.restraintTag' : 'explain.insertion.restraintTag')}</text>
    <path className="panel" d={`M ${pt(g.tip)} L ${pt(g.back)}`} />
    <g className={cls('stroke')}>
      <path className="panel after" d={`M ${pt(g.inserted)} L ${pt(add(g.inserted, v, -50))}`} />
      <path className="motion" d={`M ${pt(a1)} L ${pt(b1)}`} />
      <path className="motion" d={arrowHead(b1, v)} />
      <text className="symbol" x={l1[0]} y={l1[1] + 5} textAnchor="middle">{withdrawal ? 'S₁' : 'S'}</text>
    </g>
    {withdrawal && <g className={cls('withdraw')}>
      <path className="motion second" d={`M ${pt(a2)} L ${pt(b2)}`} />
      <path className="motion second" d={arrowHead(b2, [-v[0], -v[1]])} />
      <text className="symbol" x={l2[0]} y={l2[1] + 5} textAnchor="middle">S₂</text>
    </g>}
    <g className={cls('transverse')}>
      {transverse === 'free' ? <>
        <path className="motion second" d={`M ${pt(add(q, n, -18))} L ${pt(add(q, n, 18))}`} />
        <path className="motion second" d={arrowHead(add(q, n, 18), n, 6)} />
        <path className="motion second" d={arrowHead(add(q, n, -18), [-n[0], -n[1]], 6)} />
      </> : <path className="rail" d={`M ${pt(add(add(q, n, 7), v, -16))} L ${pt(add(add(q, n, 7), v, 16))} M ${pt(add(add(q, n, -7), v, -16))} L ${pt(add(add(q, n, -7), v, 16))}`} />}
    </g>
    <DirectionGauge at={holdingFrame(insertion.angle).gauge(0)} angle={insertion.angle} symbol="θ" part="angle" />
  </>
}
