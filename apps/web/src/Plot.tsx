import { useEffect, useMemo, useRef } from 'react'
import Plotly from 'plotly.js-basic-dist-min'
import { nextAxisRange, type AxisLike } from './plotAxis'
import { plotColors, useTheme } from './theme/theme'

/** Above this many samples the markers would merge into a thick line. */
const DENSE_CURVE = 400

/**
 * The curve is drawn once; the frame cursor is updated in place. Rebuilding the
 * plot on every frame used to purge Plotly and reset the reader's axis zoom.
 */
export function Plot({
  x,
  y,
  xlabel,
  ylabel,
  active,
  onPick,
  onHover,
  label,
  describedBy,
}: {
  /** Null (or NaN) marks a missing measurement; Plotly draws a gap there. */
  x: (number | null)[]
  y: (number | null)[]
  xlabel: string
  ylabel: string
  active?: number
  onPick?: (index: number) => void
  /** Station under the pointer; null when the pointer leaves the curve. */
  onHover?: (index: number | null) => void
  /** Full accessible description; the axis titles stay short enough to fit. */
  label?: string
  /** Id of the visible caption that carries the full engineering description. */
  describedBy?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  // Re-render the figure when light/dark mode changes.
  const { theme } = useTheme()
  // A missing measurement stays a gap. Plotly uses NaN, so the arrays handed to
  // it are finite-or-NaN even though the caller may pass null.
  const seriesX = useMemo(
    () => x.map((value) => (value === null || !Number.isFinite(value) ? Number.NaN : value)),
    [x],
  )
  const seriesY = useMemo(
    () => y.map((value) => (value === null || !Number.isFinite(value) ? Number.NaN : value)),
    [y],
  )
  const pick = useRef(onPick)
  pick.current = onPick
  const hover = useRef(onHover)
  hover.current = onHover
  const ready = useRef(false)
  const bound = useRef(false)
  const mounted = useRef(false)
  /** The drawing in progress. Removing the plot under it makes Plotly fail. */
  const drawing = useRef<Promise<unknown>>(Promise.resolve())
  // Previous series, used to tell a sign mirror from an ordinary frame change.
  const previous = useRef<{ x: number[]; y: number[] } | null>(null)
  const cursor = active !== undefined && seriesX[active] !== undefined ? active : -1

  // Mount: one resize observer. Click binding waits until Plotly has created the
  // plot, because the div has no `on` method before that.
  useEffect(() => {
    const el = ref.current!
    let alive = true
    mounted.current = true
    const resize = new ResizeObserver(() => {
      if (!alive || !ready.current || !el.isConnected) return
      try {
        Plotly.Plots.resize(el)
      } catch {
        // A hidden tab can briefly report a zero-sized plot; the next frame resizes it.
      }
    })
    resize.observe(el)
    return () => {
      alive = false
      mounted.current = false
      ready.current = false
      bound.current = false
      resize.disconnect()
      const remove = () => { if (!mounted.current) Plotly.purge(el) }
      drawing.current.then(remove, remove)
    }
  }, [])

  // Data or axis-title change: keep the reader's zoom if they have one. A sign
  // mirror refits an automatic axis and mirrors a deliberately zoomed one, so a
  // reversed positive-travel curve can never stay clipped to positive limits.
  useEffect(() => {
    const el = ref.current!
    const layout = (
      el as unknown as { layout?: { xaxis?: AxisLike; yaxis?: AxisLike } }
    ).layout
    const xRange = nextAxisRange(previous.current?.x, seriesX, layout?.xaxis)
    const yRange = nextAxisRange(previous.current?.y, seriesY, layout?.yaxis)
    previous.current = { x: seriesX, y: seriesY }
    const colors = plotColors()
    drawing.current = Plotly.react(
      el,
      [
        {
          x: seriesX,
          y: seriesY,
          mode: seriesX.length > DENSE_CURVE ? 'lines' : 'lines+markers',
          line: { color: colors.line, width: 2 },
          marker: { size: 4 },
          type: 'scatter',
          hovertemplate: '%{x:.3g}, %{y:.3g}<extra></extra>',
        },
        {
          x: [],
          y: [],
          mode: 'markers',
          type: 'scatter',
          marker: { size: 10 },
          line: { color: colors.mark, width: 0 },
          hovertemplate: '%{x:.3g}, %{y:.3g}<extra></extra>',
        },
      ],
      {
        autosize: true,
        margin: { l: 56, r: 15, b: 45, t: 14 },
        showlegend: false,
        font: { family: 'Segoe UI, sans-serif', size: 11, color: colors.text },
        xaxis: {
          title: { text: xlabel },
          gridcolor: colors.grid,
          zerolinecolor: colors.zero,
          range: xRange,
        },
        yaxis: {
          title: { text: ylabel },
          gridcolor: colors.grid,
          zerolinecolor: colors.zero,
          range: yRange,
        },
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
      },
      { displayModeBar: false, responsive: true },
    ).then(() => {
      if (!mounted.current) return
      ready.current = true
      if (!bound.current) {
        bound.current = true
        ;(
          el as unknown as {
            on: (
              key: string,
              fn: (e: { points: { pointIndex: number; curveNumber: number }[] }) => void,
            ) => void
          }
        ).on('plotly_click', (e) => {
          if (e.points[0]?.curveNumber === 0) pick.current?.(e.points[0].pointIndex)
        })
        ;(
          el as unknown as {
            on: (
              key: string,
              fn: (e: { points: { pointIndex: number; curveNumber: number }[] }) => void,
            ) => void
          }
        ).on('plotly_hover', (e) => {
          if (e.points[0]?.curveNumber === 0) hover.current?.(e.points[0].pointIndex)
        })
        ;(
          el as unknown as { on: (key: string, fn: () => void) => void }
        ).on('plotly_unhover', () => hover.current?.(null))
      }
      restyleCursor(el, seriesX, seriesY, cursor, xlabel, ylabel)
    })
  }, [seriesX, seriesY, xlabel, ylabel, theme])

  // Frame cursor only: Plotly.restyle never purges the plot or its axes.
  useEffect(() => {
    if (ready.current && ref.current)
      restyleCursor(ref.current, seriesX, seriesY, cursor, xlabel, ylabel)
  }, [cursor, seriesX, seriesY, xlabel, ylabel])

  return (
    <div
      ref={ref}
      className="plot"
      aria-label={label ?? ylabel + ' versus ' + xlabel}
      aria-describedby={describedBy}
    />
  )
}

/** Four significant figures, without exponent noise for ordinary values. */
export function readoutValue(value: number) {
  if (!Number.isFinite(value)) return '—'
  const abs = Math.abs(value)
  if (abs !== 0 && (abs < 1e-3 || abs >= 1e6)) return value.toExponential(3)
  return String(Number(value.toPrecision(4)))
}

/**
 * Move the frame cursor and write its values on the figure: a callout at the
 * point and a corner readout naming both axes with their units, so the current
 * result is readable without hovering. Only the cursor trace and annotations
 * change; the reader's zoom is untouched.
 */
function restyleCursor(
  el: HTMLDivElement,
  x: number[],
  y: number[],
  index: number,
  xlabel: string,
  ylabel: string,
) {
  const px = index >= 0 ? x[index] : undefined
  const py = index >= 0 ? y[index] : undefined
  const valid = px !== undefined && py !== undefined && Number.isFinite(px) && Number.isFinite(py)
  void Plotly.restyle(el, { x: [px === undefined ? [] : [px]], y: [py === undefined ? [] : [py]] }, [1])
  const colors = plotColors()
  // Keep the callout and the corner readout clear of the point: the readout
  // takes the opposite corner, the callout leans away from the nearest edges.
  const layout = (el as unknown as { layout?: { xaxis?: { range?: number[] }; yaxis?: { range?: number[] } } }).layout
  const fraction = (value: number | undefined, range?: number[]) =>
    value === undefined || !range || range.length < 2 || range[1] === range[0]
      ? 0.5
      : (value - range[0]) / (range[1] - range[0])
  const fx = fraction(px, layout?.xaxis?.range)
  const fy = fraction(py, layout?.yaxis?.range)
  const right = fx > 0.5
  const high = fy > 0.5
  const annotations = valid
    ? [
        {
          x: px,
          y: py,
          xref: 'x',
          yref: 'y',
          text: readoutValue(px) + ', ' + readoutValue(py),
          showarrow: true,
          arrowhead: 0,
          arrowwidth: 1.2,
          arrowcolor: colors.mark,
          ax: right ? -34 : 34,
          ay: high ? 26 : -26,
          font: { size: 11, color: colors.text },
          bgcolor: colors.paper,
          bordercolor: colors.mark,
          borderwidth: 1,
          borderpad: 3,
        },
        {
          xref: 'paper',
          yref: 'paper',
          x: right ? 0.01 : 0.99,
          y: high ? 0.02 : 0.98,
          xanchor: right ? 'left' : 'right',
          yanchor: high ? 'bottom' : 'top',
          align: 'left',
          showarrow: false,
          text:
            '<b>' + readoutValue(px) + '</b>  ' + escapeHtml(xlabel) +
            '<br><b>' + readoutValue(py) + '</b>  ' + escapeHtml(ylabel),
          font: { size: 11, color: colors.text },
          bgcolor: colors.paper,
          bordercolor: colors.grid,
          borderwidth: 1,
          borderpad: 5,
        },
      ]
    : []
  void Plotly.relayout(el, { annotations })
}

function escapeHtml(text: string) {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}
