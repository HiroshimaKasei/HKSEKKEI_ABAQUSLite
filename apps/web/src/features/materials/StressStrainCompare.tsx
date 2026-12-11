import { useMemo, useState } from 'react'
import { ChartSpline, Eraser, ListChecks } from 'lucide-react'
import { useI18n, type TranslationKey } from '../../i18n'
import { NumberInput } from '../../shared/components/NumberInput'
import { ComparisonPlot, type CompareSeries } from './ComparisonPlot'
import './compare.css'
import { materialCurve, type CurveCard, type CurveSource } from './materialCurves'

export interface ComparedCard {
  key: string
  label: string
  card: CurveCard & { color: string; density?: number | null; d1?: number | null; family?: string }
}

export interface PickableMaterial {
  key: string
  name: string
  color: string
  selected: boolean
  toggle: () => void
}

type Range = 'compression' | 'both' | 'tension'

const SOURCE_LABEL: Record<CurveSource, TranslationKey> = {
  measured: 'compare.sourceMeasured',
  linear: 'compare.sourceLinear',
  neo_hookean: 'compare.sourceNeoHookean',
  elastic_plastic: 'compare.sourceElasticPlastic',
  none: 'compare.sourceNone',
}

const MODEL_LABEL: Record<string, TranslationKey> = {
  linear_elastic: 'materials.modelLinear',
  hyperfoam_test: 'materials.modelHyperfoam',
  neo_hookean: 'materials.modelNeoHookean',
  cae_law: 'compare.modelCae',
}

function fmt(value: number | null | undefined, digits = 4) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  const abs = Math.abs(value)
  return abs !== 0 && (abs < 1e-3 || abs >= 1e5) ? value.toExponential(2) : String(Number(value.toPrecision(digits)))
}

/**
 * Stress–strain comparison of any library materials. Measured test points are
 * drawn as stored; linear-elastic, neo-Hookean and elastic–plastic cards are
 * evaluated from their parameters over the chosen strain range and drawn
 * dashed. Every axis, column and hover value carries its unit.
 */
export function StressStrainCompare({
  compared,
  materials,
  onSelectAll,
  onClear,
}: {
  compared: ComparedCard[]
  materials: PickableMaterial[]
  onSelectAll: () => void
  onClear: () => void
}) {
  const { t } = useI18n()
  const [range, setRange] = useState<Range>('both')
  const [reach, setReach] = useState(0.5)
  const [min, max] = range === 'compression' ? [-reach, 0] : range === 'tension' ? [0, reach] : [-reach, reach]

  const rows = useMemo(
    () => compared.map((item) => ({ item, curve: materialCurve(item.card, min, max) })),
    [compared, min, max],
  )
  const stress: CompareSeries[] = rows
    .filter(({ curve }) => curve.source !== 'none')
    .map(({ item, curve }) => ({
      label: item.label + (curve.source === 'measured' ? '' : ' · ' + t('compare.computed')),
      color: item.card.color,
      x: curve.strain,
      y: curve.stress,
      computed: curve.source !== 'measured',
    }))
  const lateral: CompareSeries[] = rows
    .filter(({ curve }) => curve.lateral)
    .map(({ item, curve }) => ({
      label: item.label + (curve.source === 'measured' ? '' : ' · ' + t('compare.computed')),
      color: item.card.color,
      x: curve.strain,
      y: curve.lateral!,
      computed: curve.source !== 'measured',
    }))

  return (
    <section className="card comparison-card" data-testid="material-comparison">
      <div className="card-heading">
        <h2>
          <ChartSpline size={18} aria-hidden="true" /> {t('materialsLibrary.comparison')}
        </h2>
        <small>{t('materialsLibrary.compared', { count: compared.length })}</small>
      </div>

      <div className="compare-picker" role="group" aria-label={t('compare.pick')}>
        {materials.map((material) => (
          <button
            key={material.key}
            type="button"
            className={'compare-chip' + (material.selected ? ' selected' : '')}
            aria-pressed={material.selected}
            onClick={material.toggle}
          >
            <span className="swatch" style={{ background: material.color }} aria-hidden="true" />
            {material.name}
          </button>
        ))}
        <span className="compare-picker-actions">
          <button type="button" onClick={onSelectAll} data-testid="compare-all">
            <ListChecks /> {t('compare.all')}
          </button>
          <button type="button" onClick={onClear} disabled={!compared.length}>
            <Eraser /> {t('compare.clear')}
          </button>
        </span>
      </div>

      <div className="compare-controls">
        <fieldset className="segment compare-range">
          <legend>{t('compare.range')}</legend>
          {(['compression', 'both', 'tension'] as Range[]).map((id) => (
            <label key={id} className={range === id ? 'selected' : undefined}>
              <input type="radio" name="compare-range" checked={range === id} onChange={() => setRange(id)} />
              {t(('compare.range.' + id) as 'compare.range.both')}
            </label>
          ))}
        </fieldset>
        <NumberInput
          label={t('compare.reach')}
          unit="–"
          min={0.01}
          max={0.95}
          value={reach}
          onChange={setReach}
        />
        <small className="field-hint">
          {t('compare.reachHint', { percent: Math.round(reach * 100) })}
        </small>
      </div>

      {stress.length ? (
        <div className="compare-plots">
          <figure>
            <figcaption>{t('materialsLibrary.stressStrain')}</figcaption>
            <ComparisonPlot
              series={stress}
              xlabel={t('compare.axisStrain')}
              ylabel={t('compare.axisStress')}
              xunit="(–)"
              yunit="MPa"
              testId="compare-stress"
            />
          </figure>
          {lateral.length > 0 && (
            <figure>
              <figcaption>{t('materialsLibrary.lateralAxial')}</figcaption>
              <ComparisonPlot
                series={lateral}
                xlabel={t('compare.axisStrain')}
                ylabel={t('compare.axisLateral')}
                xunit="(–)"
                yunit="(–)"
                ysymbol="ε_lat"
                testId="compare-lateral"
              />
            </figure>
          )}
        </div>
      ) : (
        <p className="empty-line">{t('compare.empty')}</p>
      )}

      {rows.length > 0 && (
        <div className="table-scroll">
          <table className="compare-table" data-testid="compare-table">
            <thead>
              <tr>
                <th scope="col">{t('compare.col.material')}</th>
                <th scope="col">{t('compare.col.model')}</th>
                <th scope="col">{t('compare.col.curve')}</th>
                <th scope="col">ρ <span className="unit">t/mm³</span></th>
                <th scope="col">E / E₀ <span className="unit">MPa</span></th>
                <th scope="col">ν <span className="unit">–</span></th>
                <th scope="col">C10 <span className="unit">MPa</span></th>
                <th scope="col">D1 <span className="unit">MPa⁻¹</span></th>
                <th scope="col">σ<sub>y</sub> <span className="unit">MPa</span></th>
                <th scope="col">{t('compare.col.points')}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ item, curve }) => (
                <tr key={item.key}>
                  <th scope="row">
                    <span className="swatch" style={{ background: item.card.color }} aria-hidden="true" />
                    {item.label}
                  </th>
                  <td>{t(MODEL_LABEL[item.card.model] ?? 'compare.modelCae')}</td>
                  <td>
                    {t(SOURCE_LABEL[curve.source])}
                    {curve.reason && <small> · {t(curve.reason === 'coefficientsOnly' ? 'compare.reasonCoefficients' : 'compare.reasonNoData')}</small>}
                  </td>
                  <td>{fmt(item.card.density, 3)}</td>
                  <td>{fmt(curve.initialModulus)}</td>
                  <td>{fmt(item.card.poisson ?? null)}</td>
                  <td>{fmt(item.card.c10 ?? null)}</td>
                  <td>{fmt(item.card.d1 ?? null)}</td>
                  <td>{fmt(curve.yieldStress)}</td>
                  <td>{curve.source === 'measured' ? curve.strain.length : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ul className="compare-notes">
        <li>{t('compare.noteMeasured')}</li>
        <li>{t('compare.noteComputed')}</li>
        <li>{t('compare.noteUnits')}</li>
      </ul>
    </section>
  )
}
