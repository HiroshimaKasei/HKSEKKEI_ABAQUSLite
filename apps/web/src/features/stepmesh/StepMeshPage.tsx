import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Box, Download, FileBox, Grid3X3, Square, Trash2, Upload } from 'lucide-react'
import { err, go, request } from '../../api'
import { useI18n, type TranslationKey } from '../../i18n'
import { NumberInput } from '../../shared/components/NumberInput'
import { useAnyInvalidField } from '../../shared/components/draftGuard'
import { Viewport, type Display } from '../../Viewport'
import './stepmesh.css'

type State = 'ready' | 'running' | 'completed' | 'failed' | 'cancelled'
type Element = 'C3D10H' | 'C3D10' | 'C3D10M' | 'C3D10MH' | 'C3D4H' | 'C3D4' | 'S3' | 'S3R' | 'R3D3'
interface Row { id: string; filename: string; created: number; state: State }
interface Part {
  id: string
  filename: string
  geometry: {
    bodies: number; solid: boolean; faces: number; edges: number; bounds: number[][]
    volume: number | null; area: number; wall: number | null
    tiny_edges: number; tiny_faces: number; suggested_size: number
  }
  request: { size: number; shortest: number; element: Element } | null
  status: { state: State; phase: string; code?: string; detail?: string }
  result: {
    healed: boolean
    parts: {
      name: string; nodes: number; elements: number; volume: number | null; cad_volume: number | null
      quality_min: number; quality_low: number; moved: number; repaired: number; slivers?: number; specks: number; crossings: number
    }[]
  } | null
  inp_bytes: number | null
}
interface SurfaceData { bodies: { name: string; points: number[][]; faces: number[][] }[] }

const SOLID: Element[] = ['C3D10H', 'C3D10', 'C3D10M', 'C3D10MH', 'C3D4H', 'C3D4']
const SHELL: Element[] = ['S3', 'S3R', 'R3D3']
const COLORS = ['#7fa8bf', '#b9a27a', '#8fb08a', '#b08aa8', '#8a94b8', '#bf8f7f']
const CODES = ['unreadable', 'no_geometry', 'surface_failed', 'open', 'crossing', 'too_many', 'solid_failed', 'stopped', 'failed']
const PHASES = ['surface', 'clean', 'check', 'fill', 'write']

const half = (value: number) => Number((value / 2).toPrecision(3))

export function StepMeshPage({ id, notify }: { id?: string; notify: (message: string) => void }) {
  const { t, formatNumber } = useI18n()
  const [rows, setRows] = useState<Row[]>([])
  const [part, setPart] = useState<Part | null>(null)
  const [picture, setPicture] = useState<{ key: string; data: SurfaceData } | null>(null)
  const [busy, setBusy] = useState<'' | 'upload' | 'other'>('')
  const [error, setError] = useState('')
  const [size, setSize] = useState(1)
  const [shortest, setShortest] = useState(0.5)
  const [element, setElement] = useState<Element>('C3D10H')
  const invalid = useAnyInvalidField()
  const file = useRef<HTMLInputElement>(null)
  const state = part?.status.state
  const running = state === 'running'

  const list = useCallback(() => {
    request<Row[]>('/api/stepmesh').then(setRows).catch((e) => setError(err(e)))
  }, [])
  useEffect(list, [list, state, part?.id])

  useEffect(() => {
    setPart(null)
    setError('')
    if (!id) return
    const ac = new AbortController()
    request<Part>('/api/stepmesh/' + id, 'GET', undefined, ac.signal)
      .then((next) => {
        setPart(next)
        const suggested = next.geometry.suggested_size
        setSize(next.request?.size ?? suggested)
        setShortest(next.request?.shortest ?? half(suggested))
        setElement(next.request?.element ?? (next.geometry.solid ? 'C3D10H' : 'S3'))
      })
      .catch((e) => { if (!ac.signal.aborted) setError(err(e)) })
    return () => ac.abort()
  }, [id])

  useEffect(() => {
    if (!running || !part) return
    const ac = new AbortController()
    const timer = setInterval(() => {
      request<Part>('/api/stepmesh/' + part.id, 'GET', undefined, ac.signal)
        .then(setPart)
        .catch((e) => { if (!ac.signal.aborted) setError(err(e)) })
    }, 1000)
    return () => { clearInterval(timer); ac.abort() }
    // Only the part and whether it runs decide the polling, not each answer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running, part?.id])

  // The finished mesh replaces the CAD picture.
  const meshed = state === 'completed'
  const pictureUrl = part ? '/api/stepmesh/' + part.id + (meshed ? '/surface' : '/surface?cad=true') : ''
  useEffect(() => {
    if (!pictureUrl) { setPicture(null); return }
    const ac = new AbortController()
    request<SurfaceData>(pictureUrl, 'GET', undefined, ac.signal)
      .then((data) => setPicture({ key: pictureUrl, data }))
      .catch(() => { if (!ac.signal.aborted) setPicture(null) })
    return () => ac.abort()
  }, [pictureUrl])
  const bounds = part?.geometry.bounds
  const display = useMemo<Display | null>(() => {
    if (!picture || picture.key !== pictureUrl) return null
    return {
      bounds: bounds?.flat() ?? [],
      primitives: picture.data.bodies.map((body, i) => ({
        id: 'body-' + i, entity: 'body-' + i, component: 'body-' + i, kind: 'face' as const,
        points: body.points, cells: body.faces, meshEdges: picture.key.endsWith('/surface'),
      })),
    }
    // Bounds belong to the same part as the picture.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [picture, pictureUrl])
  const colors = useMemo(() => Object.fromEntries(
    (display?.primitives ?? []).map((item, i) => [item.entity, COLORS[i % COLORS.length]]),
  ), [display])

  async function run(kind: 'upload' | 'other', action: () => Promise<unknown>) {
    setBusy(kind)
    setError('')
    try {
      await action()
    } catch (e) {
      setError(err(e))
    } finally {
      setBusy('')
    }
  }
  function upload(chosen: File) {
    void run('upload', async () => {
      const form = new FormData()
      form.append('file', chosen)
      const next = await request<Part>('/api/stepmesh', 'POST', form)
      go('step-mesh/' + next.id)
    })
  }
  function act(action: 'mesh' | 'cancel') {
    void run('other', async () => setPart(await request<Part>(
      '/api/stepmesh/' + part!.id + '/' + action, 'POST', action === 'mesh' ? { size, shortest, element } : {},
    )))
  }
  function remove(row: Row) {
    void run('other', async () => {
      await request('/api/stepmesh/' + row.id + '/delete', 'POST', {})
      notify(t('stepmesh.deleted', { name: row.filename }))
      if (row.id === id) go('step-mesh')
      list()
    })
  }
  const code = CODES.find((name) => part?.status.code === 'stepmesh.' + name) ?? 'failed'
  const [phase, count] = (part?.status.phase ?? '').split(' ')
  const parts = part?.result?.parts ?? []
  const total = parts.reduce((sum, item) => sum + item.elements, 0)
  const low = parts.reduce((sum, item) => sum + item.quality_low, 0)
  const geometry = part?.geometry

  return (
    <main className="page stepmesh-page">
      <div className="page-heading">
        <div>
          <h1>{t('stepmesh.title')}</h1>
          <p className="settings-lead">{t('stepmesh.lead')}</p>
        </div>
        <button type="button" className={part ? '' : 'primary'} disabled={!!busy || running} onClick={() => file.current?.click()}>
          <Upload /> {busy === 'upload' ? t('stepmesh.reading') : t('stepmesh.import')}
        </button>
        <input ref={file} type="file" accept=".stp,.step" hidden
          onChange={(event) => {
            const chosen = event.target.files?.[0]
            event.target.value = ''
            if (chosen) upload(chosen)
          }} />
      </div>
      {error && <p role="alert" className="error-text">{error}</p>}
      <div className="stepmesh-layout">
        <div className="stepmesh-side">
          {part && geometry && <>
            <section className="card stepmesh-card">
              <h2><FileBox /> {part.filename}</h2>
              <dl>
                <dt>{t('stepmesh.contents')}</dt>
                <dd>{geometry.solid ? t('stepmesh.solids', { count: geometry.bodies }) : t('stepmesh.sheet')}</dd>
                <dt>{t('stepmesh.faces')}</dt><dd>{formatNumber(geometry.faces, 0)}</dd>
                <dt>{t('stepmesh.dimensions')}</dt>
                <dd>{geometry.bounds[1].map((v, i) => (v - geometry.bounds[0][i]).toFixed(1)).join(' × ')} mm</dd>
                {geometry.wall !== null && <>
                  <dt>{t('stepmesh.wall')}</dt><dd>{Number(geometry.wall.toPrecision(2))} mm</dd>
                </>}
              </dl>
              {geometry.tiny_edges + geometry.tiny_faces > 0 && (
                <p className="stepmesh-note">{t('stepmesh.tiny', { edges: geometry.tiny_edges, faces: geometry.tiny_faces })}</p>
              )}
            </section>
            {part.result && <section className="card stepmesh-card" data-testid="stepmesh-result">
              <h2><Box /> {t('stepmesh.result')}</h2>
              <p className={'stepmesh-note ' + (low ? 'warn' : 'good')}>
                {low ? t('stepmesh.qualityLow', { count: low }) : t('stepmesh.qualityGood')}
              </p>
              <table>
                <thead><tr>
                  <th>{t('stepmesh.part')}</th><th>{t('stepmesh.elements')}</th>
                  <th>{t('stepmesh.nodes')}</th><th title={t('stepmesh.qualityHelp')}>{t('stepmesh.quality')}</th>
                </tr></thead>
                <tbody>{parts.map((item) => <tr key={item.name}>
                  <td title={item.name}>{item.name}</td><td>{formatNumber(item.elements, 0)}</td>
                  <td>{formatNumber(item.nodes, 0)}</td><td>{item.quality_min.toFixed(2)}</td>
                </tr>)}</tbody>
              </table>
              <ul className="stepmesh-facts">
                {parts.flatMap((item) => [
                  item.volume !== null && item.cad_volume
                    ? t('stepmesh.volume', { percent: (100 * Math.abs(item.volume / item.cad_volume - 1)).toFixed(2) }) : '',
                  item.repaired ? t('stepmesh.repaired', { count: item.repaired }) : '',
                  item.moved > 0 ? t('stepmesh.moved', { distance: item.moved.toFixed(3) }) : '',
                  item.slivers ? t('stepmesh.slivers', { count: item.slivers }) : '',
                  item.specks ? t('stepmesh.specks', { count: item.specks }) : '',
                  item.crossings ? t('stepmesh.crossings', { count: item.crossings }) : '',
                ].filter(Boolean).map((text) => (
                  <li key={item.name + text}>{parts.length > 1 ? item.name + ': ' : ''}{text}</li>
                )))}
              </ul>
              <a className="stepmesh-download" href={'/api/stepmesh/' + part.id + '/part.inp'} download>
                <Download /> {t('stepmesh.download')} ({((part.inp_bytes ?? 0) / 1048576).toFixed(1)} MB)
              </a>
              <p className="stepmesh-note">{t('stepmesh.howToImport')}</p>
            </section>}
            <section className="card stepmesh-card">
              <h2><Grid3X3 /> {t('stepmesh.meshSettings')}</h2>
              <fieldset disabled={running || !!busy}>
                <label>
                  {t('stepmesh.element')}
                  <select value={element} onChange={(event) => setElement(event.target.value as Element)}>
                    {geometry.solid && <optgroup label={t('stepmesh.solidMesh')}>
                      {SOLID.map((name) => <option key={name} value={name}>{name} · {t(('stepmesh.element.' + name) as TranslationKey)}</option>)}
                    </optgroup>}
                    <optgroup label={t('stepmesh.surfaceMesh')}>
                      {SHELL.map((name) => <option key={name} value={name}>{name} · {t(('stepmesh.element.' + name) as TranslationKey)}</option>)}
                    </optgroup>
                  </select>
                </label>
                <NumberInput label={t('stepmesh.size')} value={size} min={0.001} max={1000} unit="mm"
                  onChange={(value) => { setSize(value); setShortest(half(value)) }} />
                <NumberInput label={t('stepmesh.shortest')} value={shortest} min={0.0001} max={size} unit="mm"
                  rangeHint={t('stepmesh.shortestHint')} onChange={setShortest} />
              </fieldset>
              {running ? <>
                <div role="status" className="stepmesh-progress">
                  <progress aria-label={t('stepmesh.meshing')} max={PHASES.length} value={Math.max(0, PHASES.indexOf(phase)) + 0.5} />
                  <span>
                    {t(('stepmesh.phase.' + (PHASES.includes(phase) ? phase : 'surface')) as TranslationKey)}
                    {count && count !== '1/1' ? ' ' + count : ''}
                  </span>
                </div>
                <button type="button" disabled={!!busy} onClick={() => act('cancel')}><Square /> {t('stepmesh.cancel')}</button>
              </> : (
                <button type="button" className={meshed ? '' : 'primary'} disabled={!!busy || invalid} onClick={() => act('mesh')}>
                  <Grid3X3 /> {t(SOLID.includes(element) ? 'stepmesh.generateSolid' : 'stepmesh.generateSurface')}
                </button>
              )}
              {state === 'failed' && (
                <div role="alert" className="error-text">
                  {t(('stepmesh.error.' + code) as TranslationKey)}
                  {part.status.detail && <small>{part.status.detail}</small>}
                </div>
              )}
              {state === 'cancelled' && <p role="status" className="stepmesh-note">{t('stepmesh.cancelled')}</p>}
            </section>
          </>}
          {rows.length > 0 && <section className="card stepmesh-card">
            <h2>{t('stepmesh.recent')}</h2>
            <ul className="stepmesh-recent">{rows.map((row) => <li key={row.id} className={row.id === id ? 'current' : ''}>
              <button type="button" className="stepmesh-open" onClick={() => go('step-mesh/' + row.id)}>
                {row.filename}<small>{t(('stepmesh.state.' + row.state) as TranslationKey)}</small>
              </button>
              <button type="button" className="stepmesh-delete" disabled={!!busy || row.state === 'running'}
                aria-label={t('stepmesh.delete', { name: row.filename })} title={t('stepmesh.delete', { name: row.filename })}
                onClick={() => remove(row)}><Trash2 /></button>
            </li>)}</ul>
          </section>}
        </div>
        <section className="card stepmesh-view" aria-label={t('stepmesh.view')}>
          {part ? <>
            <div className="panel-title">
              <Box /> {meshed ? t('stepmesh.viewMesh', { count: formatNumber(total, 0) }) : t('stepmesh.viewCad')}
            </div>
            <div className="stepmesh-canvas">
              <Viewport dimension="3D" display={display} drawingView={part.id} mode="component" selection={null}
                pickEntities={[]} onSelect={() => {}} colors={colors} />
            </div>
          </> : (
            <div className="stepmesh-empty">
              <FileBox />
              <p>{id && !error ? t('common.openingProject') : t('stepmesh.empty')}</p>
            </div>
          )}
        </section>
      </div>
    </main>
  )
}
