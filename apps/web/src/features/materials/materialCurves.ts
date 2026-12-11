/**
 * Stress–strain curves for the library comparison chart.
 *
 * Measured uniaxial points are returned exactly as stored (nominal stress,
 * nominal strain, optional lateral strain): nothing is fitted, sorted or
 * extrapolated. Model curves are evaluated from the card parameters and are
 * always labelled as computed:
 *
 *   linear elastic   σ = E·ε,                  ε_lat = −ν·ε          (small strain)
 *   neo-Hookean      σ = 2·C10·(λ − λ⁻²),      ε_lat = λ^(−1/2) − 1  (λ = 1 + ε,
 *                    incompressible uniaxial approximation; D1 is not used)
 *   elastic–plastic  ε = σ/E below the first yield stress, then
 *                    ε = σ_y/E + ε_p along the hardening table, flat after
 *                    its last row; mirrored in compression.
 *
 * Units follow the library convention (N-mm-s-tonne): stress and moduli in MPa
 * (N/mm²), strains dimensionless, density in tonne/mm³.
 */

export type CurveSource = 'measured' | 'linear' | 'neo_hookean' | 'elastic_plastic' | 'none'

export interface MaterialCurve {
  source: CurveSource
  strain: number[]
  stress: number[]
  /** Lateral nominal strain for the same points, when known. */
  lateral: number[] | null
  /** Small-strain modulus in MPa: E, 6·C10, or the first measured secant. */
  initialModulus: number | null
  /** First yield stress in MPa for an elastic–plastic card. */
  yieldStress: number | null
  /** Why no curve is drawn, when source is 'none'. */
  reason?: 'coefficientsOnly' | 'noData'
}

export interface CurveCard {
  model: string
  young?: number | null
  poisson?: number | null
  c10?: number | null
  test_data?: number[][] | null
  hyperfoam?: unknown
  hyperelastic?: unknown
  plastic?: unknown
}

interface Block {
  table?: number[][]
  uniaxial?: number[][]
}

const SAMPLES = 41

function finite(value: number | null | undefined): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function grid(min: number, max: number) {
  return Array.from({ length: SAMPLES }, (_, i) => min + ((max - min) * i) / (SAMPLES - 1))
}

function measured(rows: number[][]): MaterialCurve | null {
  const usable = rows.filter((row) => row.length >= 2 && finite(row[0]) && finite(row[1]))
  if (usable.length < 2) return null
  const lateral = usable.every((row) => row.length >= 3 && finite(row[2]))
    ? usable.map((row) => row[2])
    : null
  const first = usable.find((row) => row[1] !== 0)
  return {
    source: 'measured',
    strain: usable.map((row) => row[1]),
    stress: usable.map((row) => row[0]),
    lateral,
    initialModulus: first ? first[0] / first[1] : null,
    yieldStress: null,
  }
}

function elasticPlastic(young: number, table: number[][], min: number, max: number): MaterialCurve {
  const rows = table
    .filter((row) => row.length >= 2 && finite(row[0]) && finite(row[1]))
    .sort((a, b) => a[1] - b[1])
  // One branch from 0 to |ε|max, mirrored for compression.
  const reach = Math.max(Math.abs(min), Math.abs(max))
  const branch: [number, number][] = [[0, 0]]
  for (const [sigma, plastic] of rows) {
    const strain = sigma / young + plastic
    if (strain > reach) break
    branch.push([strain, sigma])
  }
  const last = branch[branch.length - 1]
  if (last[0] < reach) {
    // Elastic up to reach when there is no yield row, flat after the last row.
    branch.push(rows.length ? [reach, last[1]] : [reach, young * reach])
  }
  const compression = branch
    .filter(([e]) => e > 0 && -e >= min)
    .reverse()
    .map(([e, s]) => [-e, -s] as [number, number])
  const points = [...compression, ...branch.filter(([e]) => e <= max)]
  return {
    source: 'elastic_plastic',
    strain: points.map((p) => p[0]),
    stress: points.map((p) => p[1]),
    lateral: null,
    initialModulus: young,
    yieldStress: rows.length ? rows[0][0] : null,
  }
}

/** The curve for one card over the nominal-strain range [min, max]. */
export function materialCurve(card: CurveCard, min: number, max: number): MaterialCurve {
  const none = (reason: MaterialCurve['reason']): MaterialCurve => ({
    source: 'none',
    strain: [],
    stress: [],
    lateral: null,
    initialModulus: finite(card.young) ? card.young : null,
    yieldStress: null,
    reason,
  })
  if (card.model === 'hyperfoam_test') return measured(card.test_data ?? []) ?? none('noData')
  if (card.model === 'linear_elastic' && finite(card.young)) {
    const strain = grid(min, max)
    const nu = finite(card.poisson) ? card.poisson : null
    return {
      source: 'linear',
      strain,
      stress: strain.map((e) => card.young! * e),
      lateral: nu === null ? null : strain.map((e) => -nu * e),
      initialModulus: card.young,
      yieldStress: null,
    }
  }
  if (card.model === 'neo_hookean' && finite(card.c10)) {
    // λ must stay positive: compression is limited to 95 %.
    const strain = grid(Math.max(min, -0.95), max)
    return {
      source: 'neo_hookean',
      strain,
      stress: strain.map((e) => 2 * card.c10! * (1 + e - 1 / (1 + e) ** 2)),
      lateral: strain.map((e) => 1 / Math.sqrt(1 + e) - 1),
      initialModulus: 6 * card.c10,
      yieldStress: null,
    }
  }
  if (card.model === 'cae_law') {
    for (const key of ['hyperfoam', 'hyperelastic'] as const) {
      const block = card[key] as Block | null | undefined
      const curve = block?.uniaxial?.length ? measured(block.uniaxial) : null
      if (curve) return curve
    }
    const plastic = card.plastic as Block | null | undefined
    if (plastic?.table?.length && finite(card.young) && card.young > 0) {
      return elasticPlastic(card.young, plastic.table, min, max)
    }
    if (finite(card.young) && card.young > 0) {
      return materialCurve({ ...card, model: 'linear_elastic' }, min, max)
    }
    return none(card.hyperfoam || card.hyperelastic ? 'coefficientsOnly' : 'noData')
  }
  return none('noData')
}
