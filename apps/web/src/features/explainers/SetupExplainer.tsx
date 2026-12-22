import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { ChevronDown, ChevronUp, Info, Maximize2, X } from 'lucide-react'
import { useI18n } from '../../i18n'
import './explainers.css'

/** One mark in the figure, explained in words beside it. */
export interface ExplainerItem {
  /** Matches `data-explain-part` on the related input and `part()` in the figure. */
  part: string
  symbol: string
  label: string
  value?: string
  help: string
}

const COLLAPSED_KEY = 'abaqus-qol.explainers'
const ActivePart = createContext<string | null>(null)

/**
 * Class names for a figure element tied to a legend row. The active row is
 * emphasised and the other tied elements fade, so the eye goes to one mark.
 */
export function usePart() {
  const active = useContext(ActivePart)
  return (part: string, base = '') =>
    [base, active === part ? 'is-active' : active ? 'is-dim' : ''].filter(Boolean).join(' ')
}

/** Wraps an input so focusing it highlights `part` in the explainer figure. */
export function ExplainField({ part, children }: { part: string; children: ReactNode }) {
  return <div className="explain-field" data-explain-part={part}>{children}</div>
}

/** Drops a trailing "(mm)" or "（mm）": the legend shows the unit with the value. */
function plainLabel(label: string) {
  return label.replace(/\s*[(（][^()（）]*[)）]\s*$/, '')
}

function readCollapsed() {
  try { return localStorage.getItem(COLLAPSED_KEY) === 'collapsed' } catch { return false }
}

export function SetupExplainer({ testId, className, title, summary, viewBox, figureLabel, items, notes, children }: {
  testId?: string
  className?: string
  title: string
  summary?: ReactNode
  viewBox: string
  figureLabel: string
  items: ExplainerItem[]
  notes?: ReactNode
  /** SVG content drawn in `viewBox` units. */
  children: ReactNode
}) {
  const { t } = useI18n()
  const titleId = useId()
  const [open, setOpen] = useState(() => !readCollapsed())
  const [large, setLarge] = useState(false)
  const [hovered, setHovered] = useState<string | null>(null)
  const [focused, setFocused] = useState<string | null>(null)
  const parts = items.map(item => item.part).join('|')

  useEffect(() => {
    const known = new Set(parts.split('|'))
    const onFocus = (event: FocusEvent) => {
      const owner = (event.target as Element | null)?.closest?.('[data-explain-part]')
      const part = owner?.getAttribute('data-explain-part') ?? null
      setFocused(part && known.has(part) ? part : null)
    }
    const onBlur = (event: FocusEvent) => { if (!event.relatedTarget) setFocused(null) }
    document.addEventListener('focusin', onFocus)
    document.addEventListener('focusout', onBlur)
    return () => {
      document.removeEventListener('focusin', onFocus)
      document.removeEventListener('focusout', onBlur)
    }
  }, [parts])

  useEffect(() => {
    if (!large) return
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') setLarge(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [large])

  const active = hovered ?? focused
  const activeItem = items.find(item => item.part === active)
  const toggle = () => {
    const next = !open
    setOpen(next)
    try {
      if (next) localStorage.removeItem(COLLAPSED_KEY)
      else localStorage.setItem(COLLAPSED_KEY, 'collapsed')
    } catch { /* display preference only */ }
  }

  const figure = (
    <ActivePart.Provider value={active}>
      <div className="explainer-figure">
        <ScaledSvg viewBox={viewBox} label={figureLabel}>{children}</ScaledSvg>
      </div>
    </ActivePart.Provider>
  )
  // Beside the inputs: one chip per mark, and the words for the active one only.
  const chips = (
    <ul className="explainer-chips" aria-label={t('explain.legend')}>
      {items.map(item => (
        <li key={item.part} className={active === item.part ? 'is-active' : undefined} tabIndex={0}
          data-part={item.part} title={plainLabel(item.label)}
          onMouseEnter={() => setHovered(item.part)} onMouseLeave={() => setHovered(null)}
          onFocus={() => setHovered(item.part)} onBlur={() => setHovered(null)}>
          <span className="explainer-symbol">{item.symbol}</span>
          <span className="explainer-value">{item.value ?? plainLabel(item.label)}</span>
        </li>
      ))}
    </ul>
  )
  const legend = (
    <ul className="explainer-legend" aria-label={t('explain.legend')}>
      {items.map(item => (
        <li key={item.part} className={active === item.part ? 'is-active' : undefined} tabIndex={0}
          data-part={item.part}
          onMouseEnter={() => setHovered(item.part)} onMouseLeave={() => setHovered(null)}
          onFocus={() => setHovered(item.part)} onBlur={() => setHovered(null)}>
          <span className="explainer-symbol">{item.symbol}</span>
          <div>
            <div className="explainer-row-head">
              <strong>{plainLabel(item.label)}</strong>
              {item.value !== undefined && <span className="explainer-value">{item.value}</span>}
            </div>
            <p>{item.help}</p>
          </div>
        </li>
      ))}
    </ul>
  )

  // The slot takes the height that the inputs leave, so a figure never pushes a control out of sight.
  return (
    <div className={'explainer-slot' + (open ? '' : ' is-collapsed')}>
    <section className={'setup-explainer' + (className ? ' ' + className : '')} data-testid={testId} aria-labelledby={titleId}>
      <header>
        <Info aria-hidden="true" />
        <h4 id={titleId}>{title}</h4>
        <button type="button" className="explainer-icon" onClick={() => setLarge(true)}
          aria-label={t('explain.enlarge')} title={t('explain.enlarge')}>
          <Maximize2 aria-hidden="true" />
        </button>
        <button type="button" className="explainer-icon explainer-toggle" onClick={toggle} aria-expanded={open}
          aria-label={t(open ? 'explain.hide' : 'explain.show')} title={t(open ? 'explain.hide' : 'explain.show')}>
          {open ? <ChevronUp aria-hidden="true" /> : <ChevronDown aria-hidden="true" />}
        </button>
      </header>
      {open && <>
        {figure}
        {chips}
        <p className="explainer-hint">
          {activeItem ? <><strong>{plainLabel(activeItem.label)}</strong>{' '}{activeItem.help}</> : t('explain.hint')}
        </p>
      </>}
      {large && createPortal(
        <div className="dialog-backdrop" onClick={() => setLarge(false)}>
          <div className="dialog card explainer-dialog" role="dialog" aria-modal="true" aria-labelledby={titleId + '-large'}
            onClick={event => event.stopPropagation()}>
            <header>
              <h2 id={titleId + '-large'}>{title}</h2>
              <button type="button" className="explainer-icon" onClick={() => setLarge(false)} aria-label={t('explain.close')} autoFocus>
                <X aria-hidden="true" />
              </button>
            </header>
            {summary && <p className="explainer-summary">{summary}</p>}
            <div className="explainer-dialog-body">
              {figure}
              <div>{legend}{notes && <div className="explainer-notes">{notes}</div>}</div>
            </div>
          </div>
        </div>,
        document.body,
      )}
    </section>
    </div>
  )
}

/**
 * An SVG whose text keeps the same on-screen size at any width: `--u` is the
 * number of viewBox units per CSS pixel, and the stylesheet multiplies font
 * sizes by it. A narrow property pane therefore shrinks the drawing, not the words.
 */
function ScaledSvg({ viewBox, label, children }: { viewBox: string; label: string; children: ReactNode }) {
  const observer = useRef<ResizeObserver | null>(null)
  const [unit, setUnit] = useState(1)
  const [, , units = 1, tall = 1] = viewBox.split(/\s+/).map(Number)
  const ref = useCallback((node: SVGSVGElement | null) => {
    observer.current?.disconnect()
    observer.current = null
    if (!node) return
    const measure = () => {
      const { width, height } = node.getBoundingClientRect()
      if (width > 0 && height > 0) setUnit(Math.max(0.5, Math.min(2.5, Math.max(units / width, tall / height))))
    }
    measure()
    observer.current = new ResizeObserver(measure)
    observer.current.observe(node)
  }, [units, tall])
  return <svg ref={ref} viewBox={viewBox} role="img" aria-label={label}
    style={{ '--u': unit.toFixed(3) } as CSSProperties}>{children}</svg>
}

/** Shared geometry for the schematic figures (SVG y runs down the page). */
export type Pt = [number, number]
export const DEG = Math.PI / 180
/** Screen direction of an in-plane model angle (counterclockwise from +X). */
export function heading(degrees: number): Pt {
  return [Math.cos(degrees * DEG), -Math.sin(degrees * DEG)]
}
export const add = (a: Pt, b: Pt, k = 1): Pt => [a[0] + b[0] * k, a[1] + b[1] * k]
export const normal = (v: Pt): Pt => [-v[1], v[0]]
export const pt = (p: Pt) => `${p[0].toFixed(2)} ${p[1].toFixed(2)}`

/** Arc from angle `from` sweeping `sweep` degrees counterclockwise on screen. */
export function arcPath(center: Pt, radius: number, from: number, sweep: number) {
  const start = add(center, heading(from), radius)
  const end = add(center, heading(from + sweep), radius)
  return `M ${pt(start)} A ${radius} ${radius} 0 ${Math.abs(sweep) > 180 ? 1 : 0} ${sweep > 0 ? 0 : 1} ${pt(end)}`
}

/** Arrow head at `tip` pointing along `v`. */
export function arrowHead(tip: Pt, v: Pt, size = 7) {
  const n = normal(v)
  const back = add(tip, v, -size)
  return `M ${pt(add(back, n, size * 0.55))} L ${pt(tip)} L ${pt(add(back, n, -size * 0.55))}`
}

/** A small compass showing the in-plane direction angle measured from +X. */
export function DirectionGauge({ at, angle, symbol, part, xLabel = '+X', yLabel = '+Y' }: {
  at: Pt; angle: number; symbol: string; part: string; xLabel?: string; yLabel?: string
}) {
  const cls = usePart()
  const v = heading(angle)
  const tip = add(at, v, 30)
  const wrapped = ((angle % 360) + 540) % 360 - 180
  return <g className={cls(part, 'gauge')}>
    <path className="axis" d={`M ${pt(add(at, [-30, 0]))} H ${at[0] + 34} M ${pt(add(at, [0, 30]))} V ${at[1] - 34}`} />
    <text className="axis-label" x={at[0] + 37} y={at[1] + 4}>{xLabel}</text>
    <text className="axis-label" x={at[0]} y={at[1] - 38} textAnchor="middle">{yLabel}</text>
    {Math.abs(wrapped) > 0.5 && <path className="dimension" d={arcPath(at, 15, 0, wrapped)} />}
    <path className="motion" d={`M ${pt(at)} L ${pt(tip)}`} />
    <path className="motion head" d={arrowHead(tip, v)} />
    <circle cx={at[0]} cy={at[1]} r="2.5" />
    <text x={at[0]} y={at[1] + 50} textAnchor="middle">{symbol} = {Number(angle.toFixed(2))}°</text>
  </g>
}
