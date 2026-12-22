import type { AngleMark } from './viewportModel'

export type BendDirection = 'right' | 'left' | 'up' | 'down'
export const BEND_DIRECTIONS: BendDirection[] = ['left', 'right', 'up', 'down']
export const BEND_AXIS: Record<BendDirection, string> = { right: '+X', left: '−X', up: '+Y', down: '−Y' }

export interface BendSpec {
  length: number
  radius: number
  tangent_angle: number
  /** Absent in results recorded before the direction could be chosen. */
  bend_direction?: BendDirection
}

export interface Bend {
  direction: BendDirection
  /** Final tangent angle α in degrees, from the axis of the direction toward −Z. */
  angle: number
  /** Bend angle θ in degrees: 90° − α. */
  bend: number
  /** θ in radians, and the lengths of the arc and of the straight part after it. */
  turn: number
  arc: number
  tail: number
  /** The bend lies in the YZ plane, so the base leaves Y = 0. */
  vertical: boolean
}

/** Models saved before the direction existed bend to −X with an angle above 90°. */
export function readBend(spec: BendSpec): Bend {
  const stored = spec.bend_direction ?? 'right'
  const turned = stored === 'right' && spec.tangent_angle > 90
  const direction = turned ? 'left' : stored
  const angle = turned ? 180 - spec.tangent_angle : spec.tangent_angle
  const turn = (90 - angle) * Math.PI / 180
  const arc = spec.radius * turn
  return {
    direction, angle, bend: 90 - angle, turn, arc, tail: Math.max(0, spec.length - arc),
    vertical: direction === 'up' || direction === 'down',
  }
}

/** Model point `along` the straight seal (−Z) and `toward` the side it bends to. */
export function bendPoint(direction: BendDirection, along: number, toward: number): [number, number, number] {
  const side = direction === 'left' || direction === 'down' ? -toward : toward
  return direction === 'up' || direction === 'down' ? [0, side, -along] : [side, 0, -along]
}

/**
 * The bend angle at true size in the 3D view: the straight position of the seal,
 * the final tangent extended back to it, and the arc between them.
 */
export function bendMark(spec: BendSpec): AngleMark | null {
  const { direction, bend, turn, arc } = readBend(spec)
  if (!(bend > 0.05) || arc > spec.length + 1e-9) return null
  const corner = spec.radius * Math.tan(turn / 2)
  const reach = Math.max(spec.length - corner, spec.length * 0.3)
  // The arc ends on the straight part of the guide, never before it starts.
  const size = Math.max(reach * 0.45, corner * 1.2)
  const at = (angle: number, distance: number) =>
    bendPoint(direction, corner + distance * Math.cos(angle), distance * Math.sin(angle))
  return {
    straight: [bendPoint(direction, 0, 0), at(0, reach)],
    turned: [at(0, 0), at(turn, corner)],
    arc: Array.from({ length: 25 }, (_, i) => at(turn * i / 24, size)),
    label: at(turn / 2, size),
    corner: at(0, 0),
    text: 'θ ' + Number(bend.toFixed(1)) + '°',
  }
}
