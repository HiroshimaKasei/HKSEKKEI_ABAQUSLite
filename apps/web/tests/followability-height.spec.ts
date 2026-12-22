import { expect, test } from '@playwright/test'
import { originalSections, peakHeightChanges } from '../src/features/run/heightChange'
import { bendMark, bendPoint, readBend } from '../src/weltBend'

test('Welt compares independent section peaks, even when the highest node changes', () => {
  const layers = originalSections([[1, 0, 5, 0], [2, 1, 3, 0], [3, 0, 8, -2], [4, 1, 6, -2]])
  const frame = (dy: number[]) => ({
    time: 0, displacements: { 'WS-1': dy.map((v, i) => [i + 1, 0, v, 0]) },
  })
  expect(peakHeightChanges(layers, frame([0, 0, 0, 0]))).toEqual([0, 0])
  expect(peakHeightChanges(layers, frame([-4, 1, 2, 0]))).toEqual([-1, 2])
  expect(peakHeightChanges(layers, frame([-4, 1, 2]))).toEqual([-1, null])
})

test('OTR separates laydown from height change on the tilted arc, tangent and free tip', () => {
  const radius = 10, tilt = Math.PI / 6, stations = [0, 3, 8, 12]
  const nodes = stations.flatMap((s, i) => [[2*i+1, 0, 0, s], [2*i+2, -4*Math.sin(tilt), 4*Math.cos(tilt), s]])
  const sections = originalSections(nodes)
  const mount = { length: 12, guide_length: 8, base_tilt: 30, tangent_angle: 60, radius }
  const zero = { time: 0, displacements: { 'WS-1': nodes.map(([id]) => [id, 0, 0, 0]) } }
  expect(peakHeightChanges(sections, zero, mount, 'Seating', 0)).toEqual([0, 0, 0, 0])
  expect(peakHeightChanges(sections, zero, mount, 'Followability')).toEqual([null, null, null, null])
  for (const sign of [1, -1]) {
    mount.tangent_angle = 90 - sign * 30
    for (const time of [0.5, 1]) {
      for (const compress of [0, 0.75]) {
        const u = nodes.map(([id, , y, s]) => {
          const arc = radius * Math.PI / 6
          const b = Math.min(s, time === 1 ? arc : arc / 2), angle = sign * b / radius
          const cy = -sign * radius * (1 - Math.cos(angle)) - (s - b) * Math.sin(angle)
          const cz = radius * Math.sin(b / radius) + (s - b) * Math.cos(angle)
          const d = id % 2 === 0 ? -compress : 0
          const rolledY = y + d * Math.cos(tilt)
          return [id, -d * Math.sin(tilt), cy + rolledY * Math.cos(angle) - y,
            cz + rolledY * Math.sin(angle) - s]
        })
        const delta = peakHeightChanges(sections, { time, displacements: { 'WS-1': u } },
          mount, 'Followability', time)
        for (const value of delta) expect(value).toBeCloseTo(-compress, 10)
      }
    }
  }
})

test('a Welt bend up or down measures the height from the bent base', () => {
  const radius = 10, stations = [0, 4, 9, 20], heights = [0, 3, 5]
  const nodes = stations.flatMap((s, i) => heights.map((y, j) => [3 * i + j + 1, j, y, -s]))
  const sections = originalSections(nodes)
  for (const direction of ['up', 'down'] as const) {
    const bend = { length: 20, radius, tangent_angle: 30, bend_direction: direction }
    const side = direction === 'up' ? 1 : -1
    for (const time of [0, 0.5, 1]) {
      const turn = time * Math.PI / 3, arc = radius * Math.PI / 3
      const u = nodes.map(([id, , y, z]) => {
        const within = Math.min(-z, arc), tail = -z - within, angle = turn * within / arc
        const r = time ? radius / time : 0
        const along = (time ? r * Math.sin(angle) : within) + tail * Math.cos(angle)
        const toward = r * (1 - Math.cos(angle)) + tail * Math.sin(angle)
        const squeezed = y === 5 ? 4.25 : y
        return [id, 0, side * toward + squeezed * Math.cos(angle) - y, -along + side * squeezed * Math.sin(angle) - z]
      })
      const frame = { time, displacements: { 'WS-1': u } }
      for (const value of peakHeightChanges(sections, frame, undefined, undefined, undefined, bend))
        expect(value).toBeCloseTo(-0.75, 9)
    }
  }
})

test('every bend direction shows the angle of the setup at true size', () => {
  const spec = { length: 100, radius: 50, tangent_angle: 40 }
  // Models saved without a direction keep their side: above 90 degrees it is -X.
  expect(readBend(spec)).toMatchObject({ direction: 'right', angle: 40, bend: 50, vertical: false })
  expect(readBend({ ...spec, tangent_angle: 140 })).toMatchObject({ direction: 'left', angle: 40, bend: 50 })
  const unit = (a: number[], b: number[]) => {
    const d = b.map((v, i) => v - a[i]), size = Math.hypot(...d)
    return d.map(v => v / size)
  }
  for (const [direction, axis] of Object.entries({ right: [1, 0, 0], left: [-1, 0, 0], up: [0, 1, 0], down: [0, -1, 0] })) {
    const mark = bendMark({ ...spec, bend_direction: direction as 'right' })!
    expect(mark.text).toBe('θ 50°')
    const from = unit(mark.corner, mark.arc[0]), to = unit(mark.corner, mark.arc[mark.arc.length - 1])
    const between = Math.acos(from.reduce((sum, v, i) => sum + v * to[i], 0)) * 180 / Math.PI
    expect(between).toBeCloseTo(50, 9)
    expect(Math.acos(to.reduce((sum, v, i) => sum + v * axis[i], 0)) * 180 / Math.PI).toBeCloseTo(40, 9)
    expect(from[2]).toBeCloseTo(-1, 12)
    expect(bendPoint(direction as 'right', 7, 2).map(v => v || 0)).toEqual([axis[0] * 2 || 0, axis[1] * 2 || 0, -7])
  }
  expect(bendMark({ ...spec, tangent_angle: 90 })).toBeNull()
})
