import type { ResultFrame } from '../../viewportModel'
import { readBend, type BendSpec } from '../../weltBend'

export interface OtrMount {
  radius: number
  tangent_angle: number
  length: number
  guide_length: number
  base_tilt: number
}

export function originalSections(nodes: number[][]) {
  const layers = new Map<number, number[][]>()
  for (const node of nodes) {
    const station = Math.abs(node[3])
    const layer = layers.get(station)
    if (layer) layer.push(node)
    else layers.set(station, [node])
  }
  return [...layers].sort(([a], [b]) => a - b)
}

/** Position of the base line at one station, and its normal within the YZ plane. */
interface Pose { y: number; z: number; cos: number; sin: number }

// Same displacement interpolation as the 40 tabulated amplitude intervals in
// integrations/abaqus/otr.py and welt.py.
function tabulated(sample: (time: number) => Pose, time: number): Pose {
  const interval = Math.max(0, Math.min(1, time)) * 40
  const left = Math.floor(interval)
  const fraction = interval - left
  const a = sample(left / 40)
  if (fraction === 0) return a
  const b = sample((left + 1) / 40)
  const mix = (x: number, y: number) => x + fraction * (y - x)
  return { y: mix(a.y, b.y), z: mix(a.z, b.z), cos: mix(a.cos, b.cos), sin: mix(a.sin, b.sin) }
}

/** An up or down Welt bend at one time: the arc tightens until it has its final radius. */
function bendingPose(spec: BendSpec, s: number, time: number) {
  const { direction, turn, arc } = readBend(spec)
  const side = direction === 'down' ? -1 : 1
  return tabulated(t => {
    const within = turn ? Math.min(s, arc) : 0
    const angle = t * within / spec.radius
    const tail = s - within
    const radius = t ? spec.radius / t : 0
    return {
      y: side * (2 * radius * Math.sin(angle / 2) ** 2 + tail * Math.sin(angle)),
      z: -(t ? radius * Math.sin(angle) : within) - tail * Math.cos(angle),
      cos: Math.cos(angle), sin: side * Math.sin(angle),
    }
  }, time)
}

// After the arc the reference continues on its tangent.
function mountingPose(mount: OtrMount, s: number, time: number) {
  const turn = (90 - mount.tangent_angle) * Math.PI / 180
  const sweep = Math.min(mount.length, mount.guide_length, mount.radius * Math.abs(turn))
  return tabulated(t => {
    const bend = Math.min(s, sweep * t ** 2 * (3 - 2 * t))
    const angle = Math.sign(turn) * bend / mount.radius
    const tail = s - bend
    return {
      y: -Math.sign(turn) * 2 * mount.radius * Math.sin(angle / 2) ** 2 - tail * Math.sin(angle),
      z: mount.radius * Math.sin(Math.abs(angle)) + tail * Math.cos(angle),
      cos: Math.cos(angle), sin: Math.sin(angle),
    }
  }, time)
}

export function peakHeightChanges(sections: ReturnType<typeof originalSections>,
  frame: ResultFrame | null, mount?: OtrMount, step?: string, localTime?: number, bend?: BendSpec) {
  const shifts = new Map(frame?.displacements?.['WS-1']?.map(row => [row[0], row]))
  const tilt = (mount?.base_tilt ?? 0) * Math.PI / 180
  const nx = -Math.sin(tilt)
  const ny = Math.cos(tilt)
  const stepId = step?.toLowerCase()
  const lifted = bend && readBend(bend).vertical ? bend : null
  const followTime = stepId === 'seating' ? 0 : stepId === 'followability' ? localTime ?? NaN : NaN
  return sections.map(([station, nodes]) => {
    if (mount && !Number.isFinite(followTime)) return null
    const pose = mount ? mountingPose(mount, station, followTime) : null
    const base = lifted ? bendingPose(lifted, station, frame?.time ?? NaN) : null
    const axisLength = pose ? Math.hypot(pose.cos, pose.sin) : 1
    let initialPeak = -Infinity
    let currentPeak = -Infinity
    for (const [label, x, y, z] of nodes) {
      const u = shifts.get(label)
      if (!u || !Number.isFinite(u[2])) return null
      const initial = nx * x + ny * y
      let current = y + u[2] // A sideways Welt bend keeps its base at global Y = 0.
      if (base) {
        if (!Number.isFinite(u[3])) return null
        current = ((y + u[2] - base.y) * base.cos + (z + u[3] - base.z) * base.sin) / Math.hypot(base.cos, base.sin)
      }
      if (pose) {
        // Use the unit normal of the moving datum, including between samples.
        if (!Number.isFinite(u[1]) || !Number.isFinite(u[3])) return null
        const dy = y + u[2] - pose.y
        const dz = station + u[3] - pose.z
        current = nx * (x + u[1]) + ny * (pose.cos * dy + pose.sin * dz) / axisLength
      }
      initialPeak = Math.max(initialPeak, initial)
      currentPeak = Math.max(currentPeak, current)
    }
    const delta = currentPeak - initialPeak
    // Below a millionth of a micrometre is rounding, which a flat curve would magnify.
    return Number.isFinite(delta) ? Math.round(delta * 1e9) / 1e9 + 0 : null
  })
}
