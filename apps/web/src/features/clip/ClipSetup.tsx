import { useRef, useState, type ReactNode } from 'react'
import type { Project } from '../../api'
import { request } from '../../api'
import { useI18n } from '../../i18n'
import type { TranslationKey } from '../../i18n'
import { NumberInput } from '../../shared/components/NumberInput'
import { More } from '../workspace/SetupPanel'
import type { Display } from '../../viewportModel'
import {
  alignment, apply, axisRotation, place, rotateAbout, rotationMatrix, roundVec, turned as turnBy, unplace,
  type Placement, type Vec3,
} from './placement'
import './clip.css'

type ClipSettings = NonNullable<Project['extrusion']['clip']>
type ClipItem = ClipSettings['clips'][number]

export type ClipTab = 'panel' | 'seal' | 'clips' | 'step'
export type ClipTool =
  | { kind: 'hole'; clip: string }
  | { kind: 'seal' }
  | { kind: 'add' }

export interface ClipHole {
  id: string
  /** Panel file coordinates. */
  centre: number[]
  global: number[]
  global_normal: number[]
  length: number
  width: number
  shape: 'round' | 'slot'
  thickness: number
}

export interface ClipView {
  clips: {
    id: string
    issue: string | null
    start?: number[]
    target?: number[]
    displacement?: number[]
    projected?: number[] | null
  }[]
  frame: {
    origin: number[]
    direction: number[]
    normal: number[]
    half_width: number
    global_normal: number[]
    global_axis: number[]
  } | null
  mount_edges: string[]
  holes?: ClipHole[]
}

export function clipView(display: Display | null): ClipView | null {
  return ((display as unknown as { clip?: ClipView } | null)?.clip) ?? null
}

const AXES = ['X', 'Y', 'Z'] as const
const FRICTION_PRESETS = [0.3, 0.7, 0.9]

const dist = (a: readonly number[], b: readonly number[]) => Math.hypot(...a.map((v, i) => v - b[i]))

/** The hole a picked point belongs to: inside or just around its opening. */
export function holeNear(view: ClipView | null, point: readonly number[], entity?: string): ClipHole | null {
  let best: ClipHole | null = null
  let gap = Infinity
  for (const hole of view?.holes ?? []) {
    const d = dist(hole.global, point)
    const reach = entity === 'clip-holes' ? Infinity : Math.max(hole.length, 6)
    if (d <= reach && d < gap) { best = hole; gap = d }
  }
  return best
}

/** The hole whose centre lies closest to the clip's straight-ahead line (in front of it). */
function aheadDistance(hole: ClipHole, start: readonly number[], normal: readonly number[]) {
  const d = hole.global.map((v, i) => v - start[i])
  const along = d[0] * normal[0] + d[1] * normal[1] + d[2] * normal[2]
  const side = Math.sqrt(Math.max(0, d[0] ** 2 + d[1] ** 2 + d[2] ** 2 - along ** 2))
  return along < -1 ? Infinity : side
}

/** Pair clips with holes, closest pairs first, each hole used once. */
export function nearestHoles(view: ClipView | null, clips: readonly { id: string }[]) {
  const normal = view?.frame?.global_normal
  const result = new Map<string, ClipHole>()
  if (!view?.holes?.length || !normal) return result
  const starts = new Map(view.clips.filter(c => c.start).map(c => [c.id, c.start!]))
  const pairs = clips.flatMap(c => {
    const start = starts.get(c.id)
    return start ? view.holes!.map(h => ({ clip: c.id, hole: h, gap: aheadDistance(h, start, normal) })) : []
  }).filter(pair => Number.isFinite(pair.gap)).sort((a, b) => a.gap - b.gap)
  const used = new Set<string>()
  for (const pair of pairs) {
    if (result.has(pair.clip) || used.has(pair.hole.id)) continue
    result.set(pair.clip, pair.hole)
    used.add(pair.hole.id)
  }
  return result
}

/** Clip stations at a fixed pitch, centred on the seal, inside the end margins. */
export function pitchStations(length: number, pitch: number, margin: number) {
  if (!(pitch > 0) || !(length > 0)) return []
  const room = length - 2 * margin
  if (room < 0) return []
  const count = Math.min(64, Math.floor(room / pitch + 1e-9) + 1)
  const first = (length - (count - 1) * pitch) / 2
  return Array.from({ length: count }, (_, i) => Math.round((first + i * pitch) * 1000) / 1000)
}

function nextId(clips: ClipItem[]) {
  let i = clips.length + 1
  while (clips.some(c => c.id === `clip${i}`)) i++
  return `clip${i}`
}

function panelCentre(spec: ClipSettings): Vec3 {
  const [lo, hi] = spec.panel!.bounds
  return [0, 1, 2].map(i => (lo[i] + hi[i]) / 2) as Vec3
}

/** Global direction of the clip face's outward normal for the current seal rotation. */
function clipNormal(spec: ClipSettings, view: ClipView | null): Vec3 | null {
  const local = view?.frame?.normal
  if (!local) return null
  return apply(rotationMatrix(spec.seal.rotate), [local[0], local[1], 0])
}

function sealPivot(p: Project, view: ClipView | null): Vec3 {
  const origin = view?.frame?.origin ?? [0, 0]
  return [origin[0], origin[1], p.extrusion.length / 2]
}

/**
 * Apply a viewport pick to the draft for the armed clip tool. Returns true when
 * the pick was consumed. ``point`` is the model-space point on the picked face.
 */
export function applyClipPick(
  n: Project,
  tool: ClipTool,
  entity: string | undefined,
  point: number[],
  view: ClipView | null,
  standoff: number,
  normal?: number[],
): boolean {
  const spec = n.extrusion.clip
  if (!spec) return false
  if (tool.kind === 'hole') {
    if ((entity !== 'clip-panel' && entity !== 'clip-holes') || !spec.panel) return false
    const item = spec.clips.find(c => c.id === tool.clip)
    if (!item) return false
    // A click in or beside a detected hole binds the clip to the hole centre;
    // elsewhere it takes the picked point on the panel surface.
    const hole = holeNear(view, point, entity)
    item.target = hole ? roundVec(hole.centre) : roundVec(unplace(spec.panel.placement as Placement, point))
    return true
  }
  if (tool.kind === 'seal') {
    if (entity !== 'clip-panel' || !view?.frame) return false
    const outward = clipNormal(spec, view)
    if (normal && outward) {
      // Turn the seal so its clips face into the panel, from the side the
      // panel was clicked on, keeping the length direction as close as possible.
      spec.seal.rotate = roundVec(turnBy(spec.seal.rotate, alignment(outward, normal.map(v => -v))), 4)
    }
    const anchor = sealPivot(n, view)
    const lift = standoff + spec.clip_thickness
    const local: Vec3 = [
      anchor[0] + view.frame.normal[0] * lift,
      anchor[1] + view.frame.normal[1] * lift,
      anchor[2],
    ]
    const turned = place({ translate: [0, 0, 0], rotate: spec.seal.rotate as Vec3 }, local)
    spec.seal.translate = roundVec([point[0] - turned[0], point[1] - turned[1], point[2] - turned[2]])
    return true
  }
  // Add a clip where the seal was clicked.
  if (!entity || entity.startsWith('clip-') || !view?.frame) return false
  const local = unplace(spec.seal as Placement, point)
  const { origin, direction, half_width } = view.frame
  const halfLength = spec.clip_length / 2
  const station = Math.min(Math.max(local[2], halfLength), n.extrusion.length - halfLength)
  const across = (local[0] - origin[0]) * direction[0] + (local[1] - origin[1]) * direction[1]
  const room = Math.max(0, half_width - spec.clip_width / 2)
  const id = nextId(spec.clips)
  spec.clips.push({
    id,
    name: `Clip ${spec.clips.length + 1}`,
    station: Math.round(station * 1000) / 1000,
    offset: Math.round(Math.min(Math.max(across, -room), room) * 1000) / 1000,
    target: null,
  })
  return true
}

interface Props {
  p: Project
  /** The group of settings to show. */
  tab: ClipTab
  /** The seal length field, shown with the seal position. */
  length: ReactNode
  edit: (fn: (next: Project) => void) => void
  display: Display | null
  disabled: boolean
  tool: ClipTool | null
  setTool: (tool: ClipTool | null) => void
  standoff: number
  setStandoff: (value: number) => void
  notify: (message: string) => void
}

function Vector({ label, value, unit, onChange, disabled, testId }: {
  label: string
  value: readonly number[]
  unit: string
  onChange: (value: Vec3) => void
  disabled?: boolean
  testId: string
}) {
  return (
    <fieldset className="clip-vector" data-testid={testId}>
      <legend>{label}</legend>
      {AXES.map((axis, i) => (
        <NumberInput key={axis} label={axis} unit={unit} value={value[i]} min={-1e6} max={1e6}
          disabled={disabled}
          onChange={v => onChange(value.map((x, j) => (j === i ? v : x)) as Vec3)} />
      ))}
    </fieldset>
  )
}

export function ClipSetup({ p, tab, length, edit, display, disabled, tool, setTool, standoff, setStandoff, notify }: Props) {
  const { t } = useI18n()
  const spec = p.extrusion.clip
  const view = clipView(display)
  // The flat section view has no clip frame, so only the edges tell whether a face was found.
  const noFace = !!view && !view.mount_edges.length
  const file = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [count, setCount] = useState(4)
  const [endMargin, setEndMargin] = useState(10)
  const [pitch, setPitch] = useState(100)
  const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toFixed(1) : v.toFixed(2))
  if (!spec) return null
  const setClip = (fn: (c: ClipSettings) => void) => edit(n => { if (n.extrusion.clip) fn(n.extrusion.clip) })
  const clipFacts = new Map(view?.clips.map(c => [c.id, c]) ?? [])
  const toggle = (next: ClipTool) =>
    setTool(tool && JSON.stringify(tool) === JSON.stringify(next) ? null : next)
  const exterior = p.edges.filter(e => e.kind === 'line' &&
    p.faces.some(f => !f.cavity && f.loops[0]?.some(id => id.replace(/^-/, '') === e.id)))

  async function upload(chosen: File) {
    const form = new FormData()
    form.append('file', chosen)
    setUploading(true)
    try {
      const panel = await request<{
        kind: 'stl' | 'step'; filename: string; digest: string; triangles: number; bounds: number[][]
      }>('/api/panels', 'POST', form)
      setClip(c => {
        c.panel = {
          kind: panel.kind, filename: panel.filename, digest: panel.digest, triangles: panel.triangles,
          bounds: panel.bounds as [Vec3, Vec3],
          placement: c.panel?.digest === panel.digest ? c.panel.placement : { translate: [0, 0, 0], rotate: [0, 0, 0] },
        }
      })
      notify(t('clip.panelImported', { count: panel.triangles }))
    } catch (e) {
      notify(e instanceof Error ? e.message : String(e))
    } finally {
      setUploading(false)
      if (file.current) file.current.value = ''
    }
  }

  function spaceEvenly() {
    const n = Math.max(1, Math.min(64, Math.round(count)))
    setClip(c => {
      const half = c.clip_length / 2
      const first = Math.max(half, endMargin)
      const last = Math.max(first, p.extrusion.length - Math.max(half, endMargin))
      c.clips = Array.from({ length: n }, (_, i) => ({
        id: `clip${i + 1}`,
        name: `Clip ${i + 1}`,
        station: Math.round((n === 1 ? (first + last) / 2 : first + ((last - first) * i) / (n - 1)) * 1000) / 1000,
        offset: 0,
        target: null,
      }))
    })
  }

  function layOutAtPitch() {
    const margin = Math.max(spec!.clip_length / 2, endMargin)
    const stations = pitchStations(p.extrusion.length, pitch, margin)
    if (!stations.length) { notify(t('clip.pitchNone')); return }
    setClip(c => {
      c.clips = stations.map((station, i) => ({
        id: `clip${i + 1}`, name: `Clip ${i + 1}`, station, offset: 0, target: null,
      }))
    })
    notify(t('clip.pitchDone', { count: stations.length, pitch: fmt(pitch) }))
  }

  function bindNearest(only?: string) {
    if (!spec) return
    const chosen = nearestHoles(view, only ? spec.clips.filter(c => c.id === only) : spec.clips)
    if (!chosen.size) { notify(t('clip.nearestNone')); return }
    setClip(c => {
      for (const item of c.clips) {
        const hole = chosen.get(item.id)
        if (hole) item.target = roundVec(hole.centre)
      }
    })
    if (!only) notify(t('clip.nearestDone', { count: chosen.size, total: spec.clips.length }))
  }

  function projectAll() {
    if (!view || !spec) return
    // Count from the current list: the updater below runs later.
    const missing = spec.clips.filter(item => !clipFacts.get(item.id)?.projected).length
    setClip(c => {
      for (const item of c.clips) {
        const projected = clipFacts.get(item.id)?.projected
        if (projected) item.target = roundVec(projected)
      }
    })
    notify(missing ? t('clip.projectMissing', { count: missing }) : t('clip.projectDone'))
  }

  const size = spec.panel ? spec.panel.bounds[1].map((v, i) => v - spec.panel!.bounds[0][i]) : null
  const holes = view?.holes ?? []
  const boundHole = (target: readonly number[] | null | undefined) =>
    target ? holes.find(h => dist(h.centre, target) < 1e-3) ?? null : null
  const holeSize = (h: ClipHole) => h.shape === 'round' ? `Ø${fmt(h.width)}` : `${fmt(h.length)} × ${fmt(h.width)}`
  const order = [...spec.clips].sort((a, b) => a.station - b.station)

  return (
    <div className="clip-setup" data-testid="clip-setup">
      {tab === 'panel' && <section className="clip-section" data-testid="clip-panel">
        <h4>{t('clip.panelTitle')}</h4>
        <input ref={file} type="file" accept=".stl,.step,.stp" hidden data-testid="clip-panel-file"
          onChange={e => { const f = e.target.files?.[0]; if (f) void upload(f) }} />
        {spec.panel ? (
          <p className="clip-file" title={spec.panel.digest}>
            <strong>{spec.panel.filename}</strong>
            <span>{t('clip.panelFacts', {
              kind: spec.panel.kind.toUpperCase(), count: spec.panel.triangles,
              size: size!.map(fmt).join(' × '),
            })}</span>
            <span data-testid="clip-hole-count">{holes.length
              ? t('clip.holesFound', { count: holes.length })
              : t('clip.holesNone')}</span>
          </p>
        ) : <p className="clip-empty">{t('clip.panelMissing')}</p>}
        <button type="button" disabled={disabled || uploading} onClick={() => file.current?.click()}>
          {uploading ? t('clip.panelReading') : spec.panel ? t('clip.panelReplace') : t('clip.panelImport')}
        </button>
        {spec.panel && <>
          <Vector testId="clip-panel-move" label={t('clip.panelMove')} unit="mm" disabled={disabled}
            value={spec.panel.placement.translate}
            onChange={v => setClip(c => { c.panel!.placement.translate = v })} />
          <Vector testId="clip-panel-turn" label={t('clip.panelTurn')} unit="°" disabled={disabled}
            value={spec.panel.placement.rotate}
            onChange={v => setClip(c => {
              c.panel!.placement = rotateAbout(c.panel!.placement as Placement, v, panelCentre(c))
            })} />
          <div className="clip-grid">
            <NumberInput label={t('clip.facetSize')} unit="mm" min={0.01} max={10000} value={spec.facet_size}
              disabled={disabled} onChange={v => setClip(c => { c.facet_size = v })} />
            <NumberInput label={t('clip.cropMargin')} unit="mm" min={0} max={10000} value={spec.crop_margin}
              disabled={disabled} onChange={v => setClip(c => { c.crop_margin = v })} />
          </div>
        </>}
        <More><p>{t('clip.intro')}</p><p>{t('clip.panelTurnHelp')}</p></More>
      </section>}

      {tab === 'seal' && <section className="clip-section" data-testid="clip-seal">
        <h4>{t('clip.sealTitle')}</h4>
        <div className="field-grid three">
          {length}
          <NumberInput label={t('clip.standoff')} unit="mm" min={0} max={1000} value={standoff}
            onChange={setStandoff} disabled={disabled} />
          <button type="button" className={tool?.kind === 'seal' ? 'armed' : ''}
            disabled={disabled || !spec.panel || !view?.frame} data-testid="clip-place-seal"
            onClick={() => toggle({ kind: 'seal' })}>
            {tool?.kind === 'seal' ? t('clip.clickPanel') : t('clip.placeSeal')}
          </button>
        </div>
        <Vector testId="clip-seal-move" label={t('clip.sealMove')} unit="mm" disabled={disabled}
          value={spec.seal.translate} onChange={v => setClip(c => { c.seal.translate = v })} />
        <Vector testId="clip-seal-turn" label={t('clip.sealTurn')} unit="°" disabled={disabled}
          value={spec.seal.rotate}
          onChange={v => setClip(c => { c.seal = rotateAbout(c.seal as Placement, v, sealPivot(p, view)) })} />
        <div className="clip-spin" data-testid="clip-seal-spin">
          <span>{t('clip.spin')}</span>
          {[-90, -15, 15, 90].map(angle => (
            <button key={angle} type="button" disabled={disabled || !view?.frame}
              onClick={() => setClip(c => {
                const axis = clipNormal(c, view)
                if (!axis) return
                const rotate = roundVec(turnBy(c.seal.rotate, axisRotation(axis, angle)), 4)
                c.seal = rotateAbout(c.seal as Placement, rotate, sealPivot(p, view))
              })}>{angle > 0 ? '+' : '−'}{Math.abs(angle)}°</button>
          ))}
        </div>
        <More><p>{t('clip.sealHelp')}</p><p>{t('clip.sealTurnHelp')}</p></More>
      </section>}

      {tab === 'clips' && <More title={t('clip.faceTitle')} open={noFace} testId="clip-face">
        <label>{t('clip.face')}
          <select value={spec.mount_edges[0] ?? ''} disabled={disabled}
            onChange={e => { const id = e.target.value; setClip(c => { c.mount_edges = id ? [id] : [] }) }}>
            <option value="">{t('clip.autoFace')}</option>
            {exterior.map(e => <option key={e.id} value={e.id}>{e.name} · {e.id}</option>)}
          </select>
        </label>
        {noFace && <p className="clip-issue">{t('clip.faceMissing')}</p>}
        <div className="field-grid">
          {([
            ['clip_length', 'clip.plateLength', 'mm', 0.01, 1000],
            ['clip_width', 'clip.plateWidth', 'mm', 0.01, 1000],
            ['clip_thickness', 'clip.plateThickness', 'mm', 0.01, 100],
            ['clip_young', 'clip.young', 'MPa', 1e-6, 1e9],
            ['clip_poisson', 'clip.poisson', '', -0.99, 0.499],
            ['clip_density', 'clip.density', 't/mm³', 1e-15, 1],
          ] as const).map(([key, label, unit, min, max]) => (
            <NumberInput key={key} label={t(label)} unit={unit} min={min} max={max} value={spec[key]}
              disabled={disabled} onChange={v => setClip(c => { c[key] = v })} />
          ))}
        </div>
      </More>}

      {tab === 'clips' && <section className="clip-section" data-testid="clip-list">
        <h4>{t('clip.clipsTitle')}</h4>
        <div className="field-grid three">
          <NumberInput label={t('clip.count')} step="1" min={1} max={64} value={count} onChange={setCount} disabled={disabled} />
          <NumberInput label={t('clip.endMargin')} unit="mm" min={0} max={100000} value={endMargin} onChange={setEndMargin} disabled={disabled} />
          <button type="button" disabled={disabled} onClick={spaceEvenly} data-testid="clip-space">{t('clip.space')}</button>
        </div>
        <div className="field-grid three">
          <NumberInput label={t('clip.pitch')} unit="mm" min={1} max={100000} value={pitch} onChange={setPitch} disabled={disabled} />
          <button type="button" disabled={disabled} onClick={layOutAtPitch} data-testid="clip-pitch">{t('clip.layOutPitch')}</button>
          <small data-testid="clip-pitch-fit">{t('clip.pitchFits', {
            count: pitchStations(p.extrusion.length, pitch, Math.max(spec.clip_length / 2, endMargin)).length,
          })}</small>
        </div>
        <div className="field-grid clip-actions">
          <button type="button" className={tool?.kind === 'add' ? 'armed' : ''} disabled={disabled}
            onClick={() => toggle({ kind: 'add' })} data-testid="clip-add-pick">
            {tool?.kind === 'add' ? t('clip.clickSeal') : t('clip.addByClick')}
          </button>
          <button type="button" disabled={disabled}
            onClick={() => setClip(c => {
              const id = nextId(c.clips)
              c.clips.push({ id, name: `Clip ${c.clips.length + 1}`, station: p.extrusion.length / 2, offset: 0, target: null })
            })}>{t('clip.add')}</button>
          <button type="button" disabled={disabled || !spec.panel || !spec.clips.length} onClick={projectAll}
            data-testid="clip-project-all">{t('clip.projectAll')}</button>
          <button type="button" disabled={disabled || !holes.length || !spec.clips.length} onClick={() => bindNearest()}
            title={t('clip.nearestHelp')} data-testid="clip-nearest-all">{t('clip.nearestAll')}</button>
        </div>
        {spec.clips.length === 0 ? <p className="clip-empty">{t('clip.none')}</p> : (
          <ol className="clip-rows">
            {spec.clips.map((item, index) => {
              const fact = clipFacts.get(item.id)
              const armed = tool?.kind === 'hole' && tool.clip === item.id
              const hole = boundHole(item.target)
              const before = order[order.indexOf(item) - 1]
              return (
                <li key={item.id} data-testid={`clip-row-${item.id}`} className={armed ? 'armed' : ''}>
                  <div className="clip-row-head">
                    <strong>{item.name}</strong>
                    {before && <small data-testid={`clip-gap-${item.id}`}>
                      {t('clip.gap', { distance: fmt(item.station - before.station) })}</small>}
                    <button type="button" className="link" disabled={disabled}
                      onClick={() => setClip(c => { c.clips.splice(index, 1) })}>{t('clip.remove')}</button>
                  </div>
                  <div className="clip-grid">
                    <NumberInput label={t('clip.station')} unit="mm" min={0} max={100000} value={item.station}
                      disabled={disabled} onChange={v => setClip(c => { c.clips[index].station = v })} />
                    <NumberInput label={t('clip.offset')} unit="mm" min={-1e6} max={1e6} value={item.offset}
                      disabled={disabled} onChange={v => setClip(c => { c.clips[index].offset = v })} />
                  </div>
                  {fact?.issue && <p className="clip-issue">{fact.issue}</p>}
                  <p className="clip-hole" data-testid={`clip-hole-${item.id}`}>
                    {hole
                      ? t('clip.boundHole', { id: hole.id, size: holeSize(hole) })
                      : item.target
                        ? t('clip.holeAt', { point: item.target.map(fmt).join(', ') })
                        : t('clip.holeMissing')}
                    {fact?.displacement && <span> · {t('clip.travel', {
                      distance: fmt(Math.hypot(...fact.displacement)),
                    })}</span>}
                  </p>
                  <div className="clip-tool-row">
                    <button type="button" className={armed ? 'armed' : ''} disabled={disabled || !spec.panel}
                      onClick={() => toggle({ kind: 'hole', clip: item.id })} data-testid={`clip-pick-${item.id}`}>
                      {armed ? t('clip.clickPanel') : t('clip.pickHole')}
                    </button>
                    <button type="button" disabled={disabled || !fact?.projected}
                      title={t('clip.straightHelp')}
                      onClick={() => setClip(c => { c.clips[index].target = roundVec(fact!.projected!) })}>
                      {t('clip.straight')}
                    </button>
                    {holes.length > 0 && <button type="button" disabled={disabled || !fact?.start}
                      title={t('clip.nearestHelp')} data-testid={`clip-nearest-${item.id}`}
                      onClick={() => bindNearest(item.id)}>{t('clip.nearest')}</button>}
                  </div>
                </li>
              )
            })}
          </ol>
        )}
        <More><p>{t('clip.clipsHelp')}</p></More>
      </section>}

      {tab === 'step' && <section className="clip-section" data-testid="clip-contact">
        <h4>{t('clip.contactTitle')}</h4>
        <div className="clip-tool-row">
          <NumberInput label={t('clip.friction')} min={0} max={5} value={spec.friction} disabled={disabled}
            onChange={v => setClip(c => { c.friction = v })} />
          {FRICTION_PRESETS.map(value => (
            <button key={value} type="button" disabled={disabled}
              className={spec.friction === value ? 'armed' : ''}
              onClick={() => setClip(c => { c.friction = value })}>μ = {value}</button>
          ))}
        </div>
      </section>}

      {tab === 'step' && <section className="clip-section" data-testid="clip-step">
        <h4>{t('clip.stepTitle')}</h4>
        <div className="field-grid">
          {([
            ['duration', 'clip.duration', 's', 1e-9, 1e9, undefined],
            ['initial_increment', 'clip.initialIncrement', 's', 1e-15, 1, undefined],
            ['minimum_increment', 'clip.minimumIncrement', 's', 1e-20, 1, undefined],
            ['max_increments', 'clip.maxIncrements', '', 1, 1000000, '1'],
            ['frames', 'clip.frames', '', 1, 1000, '1'],
          ] as const).map(([key, label, unit, min, max, step]) => (
            <NumberInput key={key} label={t(label as TranslationKey)} unit={unit} min={min} max={max} step={step}
              value={spec[key]} disabled={disabled} onChange={v => setClip(c => { c[key] = v })} />
          ))}
        </div>
        <More><p>{t('clip.contactHelp')}</p><p>{t('clip.stepHelp')}</p><p>{t('clip.bcHelp')}</p></More>
      </section>}
    </div>
  )
}
