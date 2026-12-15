/**
 * Rigid placement used by clip followability, matching the server
 * (packages/engineering/clip.py): rotate about the part's local origin about
 * global X, then Y, then Z (degrees), then translate (mm).
 */
export type Vec3 = [number, number, number]
export interface Placement {
  translate: Vec3
  rotate: Vec3
}
type Matrix = [Vec3, Vec3, Vec3]

export function rotationMatrix(rotate: readonly number[]): Matrix {
  const [ax, ay, az] = rotate.map(a => (a * Math.PI) / 180)
  const [cx, sx, cy, sy, cz, sz] = [Math.cos(ax), Math.sin(ax), Math.cos(ay), Math.sin(ay), Math.cos(az), Math.sin(az)]
  // Rz · Ry · Rx
  return [
    [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
    [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
    [-sy, cy * sx, cy * cx],
  ]
}

export function apply(m: Matrix, v: readonly number[]): Vec3 {
  return [0, 1, 2].map(i => m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2]) as Vec3
}

function transposeApply(m: Matrix, v: readonly number[]): Vec3 {
  return [0, 1, 2].map(i => m[0][i] * v[0] + m[1][i] * v[1] + m[2][i] * v[2]) as Vec3
}

export function place(p: Placement, local: readonly number[]): Vec3 {
  const r = apply(rotationMatrix(p.rotate), local)
  return [r[0] + p.translate[0], r[1] + p.translate[1], r[2] + p.translate[2]]
}

export function unplace(p: Placement, global: readonly number[]): Vec3 {
  const shifted = [global[0] - p.translate[0], global[1] - p.translate[1], global[2] - p.translate[2]]
  return transposeApply(rotationMatrix(p.rotate), shifted)
}

/** New placement with ``rotate`` that keeps the local ``pivot`` where it is now. */
export function rotateAbout(p: Placement, rotate: Vec3, pivot: readonly number[]): Placement {
  const fixed = place(p, pivot)
  const turned = apply(rotationMatrix(rotate), pivot)
  return { rotate, translate: [fixed[0] - turned[0], fixed[1] - turned[1], fixed[2] - turned[2]] }
}

/** XYZ angles (degrees) of a matrix built as Rz · Ry · Rx. */
export function anglesOf(m: Matrix): Vec3 {
  const deg = (a: number) => (a * 180) / Math.PI
  const sy = Math.max(-1, Math.min(1, -m[2][0]))
  const ay = Math.asin(sy)
  if (Math.abs(sy) > 0.999999) {
    // Gimbal lock: fold the X angle into Z.
    return [0, deg(ay), deg(Math.atan2(-m[0][1], m[1][1]))]
  }
  return [deg(Math.atan2(m[2][1], m[2][2])), deg(ay), deg(Math.atan2(m[1][0], m[0][0]))]
}

function multiply(a: Matrix, b: Matrix): Matrix {
  return [0, 1, 2].map(i => [0, 1, 2].map(j => a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j])) as Matrix
}

/** Rotation by an angle in degrees about a unit axis (Rodrigues). */
export function axisRotation(axis: readonly number[], angle: number): Matrix {
  const size = Math.hypot(axis[0], axis[1], axis[2]) || 1
  const [x, y, z] = [axis[0] / size, axis[1] / size, axis[2] / size]
  const a = (angle * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a), k = 1 - c
  return [
    [c + x * x * k, x * y * k - z * s, x * z * k + y * s],
    [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
    [z * x * k - y * s, z * y * k + x * s, c + z * z * k],
  ]
}

/** Smallest rotation that turns one unit vector onto another. */
export function alignment(from: readonly number[], to: readonly number[]): Matrix {
  const dot = Math.max(-1, Math.min(1, from[0] * to[0] + from[1] * to[1] + from[2] * to[2]))
  let axis = [from[1] * to[2] - from[2] * to[1], from[2] * to[0] - from[0] * to[2], from[0] * to[1] - from[1] * to[0]]
  if (Math.hypot(axis[0], axis[1], axis[2]) < 1e-9) {
    if (dot > 0) return axisRotation([0, 0, 1], 0)
    // Opposite vectors: turn half a revolution about any perpendicular axis.
    axis = Math.abs(from[0]) < 0.9 ? [0, -from[2], from[1]] : [-from[2], 0, from[0]]
  }
  return axisRotation(axis, (Math.acos(dot) * 180) / Math.PI)
}

/** Rotation angles after turning a placement by a global rotation matrix. */
export function turned(rotate: readonly number[], turn: Matrix): Vec3 {
  return anglesOf(multiply(turn, rotationMatrix(rotate)))
}

export const round =(v: number, digits = 6) => Math.round(v * 10 ** digits) / 10 ** digits
export const roundVec = (v: readonly number[], digits = 6) => v.map(x => round(x, digits)) as Vec3
