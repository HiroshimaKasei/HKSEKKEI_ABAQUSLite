import { useEffect, useRef } from 'react'
import Plotly from 'plotly.js-basic-dist-min'
import { plotColors, useTheme } from '../../theme/theme'

export interface CompareSeries {
  label: string
  x: number[]
  y: number[]
  color: string
  /** Computed model curves are dashed lines; measured points keep their markers. */
  computed?: boolean
}

/**
 * Multi-series comparison chart. Measured series are drawn as their stored
 * points joined in order; computed model curves are dashed. Nothing is fitted
 * or extrapolated here. Axis units are part of the labels and the hover text.
 */
export function ComparisonPlot({
  series,
  xlabel,
  ylabel,
  xunit = '',
  yunit = '',
  xsymbol = 'ε',
  ysymbol = 'σ',
  testId,
}: {
  series: CompareSeries[]
  xlabel: string
  ylabel: string
  xunit?: string
  yunit?: string
  xsymbol?: string
  ysymbol?: string
  testId: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  const { theme } = useTheme()

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const colors = plotColors()
    void Plotly.react(
      el,
      series.map((line) => ({
        x: line.x,
        y: line.y,
        name: line.label,
        type: 'scatter',
        mode: line.computed ? 'lines' : 'lines+markers',
        line: { color: line.color, width: line.computed ? 2.2 : 2, dash: line.computed ? 'dash' : 'solid' },
        marker: { size: 6, color: line.color },
        hovertemplate:
          xsymbol + ' = %{x:.4g}' + (xunit ? ' ' + xunit : '') + '<br>' + ysymbol + ' = %{y:.4g}' + (yunit ? ' ' + yunit : '') +
          '<extra>' + line.label + '</extra>',
      })),
      {
        autosize: true,
        margin: { l: 58, r: 12, b: 46, t: 10 },
        showlegend: true,
        legend: { orientation: 'h', y: -0.2, font: { size: 11 } },
        hoverlabel: { namelength: -1 },
        font: { family: 'Segoe UI, sans-serif', size: 11, color: colors.text },
        xaxis: { title: { text: xlabel }, gridcolor: colors.grid, zerolinecolor: colors.zero, zerolinewidth: 1.5 },
        yaxis: { title: { text: ylabel }, gridcolor: colors.grid, zerolinecolor: colors.zero, zerolinewidth: 1.5 },
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
      },
      { displayModeBar: false, responsive: true },
    )
    return () => {
      Plotly.purge(el)
    }
  }, [series, xlabel, ylabel, xunit, yunit, xsymbol, ysymbol, theme])

  return <div ref={ref} className="compare-plot" data-testid={testId} aria-label={ylabel} />
}
