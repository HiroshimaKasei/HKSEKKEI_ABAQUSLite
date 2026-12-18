import { useEffect, useMemo, useState } from 'react'
import {
  Palette,
  CheckCircle2,
  Compass,
  Cpu,
  FileInput,
  FolderOpen,
  HardDrive,
  Info,
  Layers3,
  RotateCcw,
  Save,
  Search,
  Settings as SettingsIcon,
  TriangleAlert,
} from 'lucide-react'
import { err, request, type LauncherCheck, type PickedPath, type Settings, type SimulationKind } from './api'
import { useI18n, type TranslationKey } from './i18n'
import { useSettings } from './features/settings/SettingsContext'
import { DesktopShortcut } from './features/settings/DesktopShortcut'
import { AppearanceSection } from './features/settings/Appearance'
import { showGettingStarted } from './features/onboarding/GettingStarted'
import './features/settings/settings.css'

export const SIMULATIONS: { id: SimulationKind; label: TranslationKey; hint: TranslationKey }[] = [
  { id: 'compression', label: 'welt.compression', hint: 'onboarding.flow.compression' },
  { id: 'holding_force', label: 'holding.name', hint: 'onboarding.flow.holding' },
  { id: 'welt_followability', label: 'welt.name', hint: 'onboarding.flow.welt' },
  { id: 'otr_followability', label: 'otr.name', hint: 'onboarding.flow.otr' },
  { id: 'clip_followability', label: 'clip.name', hint: 'onboarding.flow.clip' },
]

/** Built-in starting values used when a default is left blank. */
const BUILT_IN = { mesh2d: 0.5, mesh3d: 1.0, axial3d: 1.0 }

type Draft = {
  launcher: string
  cpus: string
  simulation: SimulationKind
  mesh2d: string
  mesh3d: string
  axial3d: string
  joinTolerance: string
  checkOnLaunch: boolean
}

function toDraft(s: Settings): Draft {
  const text = (value: number | null | undefined) => (value === null || value === undefined ? '' : String(value))
  return {
    launcher: s.solver.launcher,
    cpus: String(s.solver.cpus),
    simulation: s.defaults.simulation,
    mesh2d: text(s.defaults.mesh_size_2d),
    mesh3d: text(s.defaults.mesh_size_3d),
    axial3d: text(s.defaults.axial_size_3d),
    joinTolerance: String(s.imports.join_tolerance),
    checkOnLaunch: s.updates.check_on_launch,
  }
}

function cpuError(raw: string) {
  const value = Number(raw)
  return raw.trim() === '' || !Number.isInteger(value) || value < 1 || value > 32
}

function sizeError(raw: string) {
  if (raw.trim() === '') return false
  const value = Number(raw)
  return !Number.isFinite(value) || value < 0.01 || value > 10000
}

/** Largest gap between drawing curve ends that an import closes (mm). */
const JOIN_DEFAULT = 0.02
function joinError(raw: string) {
  const value = Number(raw)
  return raw.trim() === '' || !Number.isFinite(value) || value < 0.000001 || value > 0.1
}

function optionalSize(raw: string) {
  return raw.trim() === '' ? null : Number(raw)
}

export function SolverStatus() {
  const { t } = useI18n()
  const { capabilities } = useSettings()
  if (!capabilities) return <p className="settings-muted">{t('settings.solver.checking')}</p>
  const ready = capabilities.abaqus === 'Configured'
  const source =
    capabilities.abaqusSource === 'settings'
      ? t('settings.solver.sourceSettings')
      : capabilities.abaqusSource.startsWith('override')
        ? t('settings.solver.sourceEnv')
        : ready
          ? t('settings.solver.sourceAuto')
          : ''
  return (
    <div className={'solver-status ' + (ready ? 'ok' : 'missing')} data-testid="solver-status">
      {ready ? <CheckCircle2 aria-hidden="true" /> : <TriangleAlert aria-hidden="true" />}
      <div>
        <strong>{ready ? t('settings.solver.ready') : t('settings.solver.missing')}</strong>
        {ready ? (
          <>
            <code>{capabilities.abaqusPath}</code>
            <span>{source}</span>
          </>
        ) : (
          <span>{capabilities.abaqusDetail}</span>
        )}
      </div>
    </div>
  )
}

export default function SettingsPage({ notify, onGuide }: { notify: (s: string) => void; onGuide: () => void }) {
  const { t } = useI18n()
  const { view, error, save, reload } = useSettings()
  const [draft, setDraft] = useState<Draft | null>(null)
  const [busy, setBusy] = useState(false)
  const [check, setCheck] = useState<LauncherCheck | null>(null)
  useEffect(() => {
    if (view && !draft) setDraft(toDraft(view.settings))
  }, [view, draft])
  const saved = useMemo(() => (view ? toDraft(view.settings) : null), [view])
  const dirty = !!draft && !!saved && JSON.stringify(draft) !== JSON.stringify(saved)
  const invalid =
    !!draft && (cpuError(draft.cpus) || sizeError(draft.mesh2d) || sizeError(draft.mesh3d) || sizeError(draft.axial3d) || joinError(draft.joinTolerance))

  if (!view || !draft) {
    return (
      <main className="page settings-page">
        <p role={error ? 'alert' : undefined} className={error ? 'error-text' : undefined}>
          {error || t('settings.loading')}
        </p>
        {error && <button onClick={() => void reload()}>{t('settings.retry')}</button>}
      </main>
    )
  }
  const env = view.environment
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => {
    setDraft({ ...draft, [key]: value })
    if (key === 'launcher') setCheck(null)
  }

  async function browse() {
    try {
      const picked = await request<PickedPath>(
        '/api/files/pick?mode=file&title=' + encodeURIComponent(t('settings.solver.pickTitle')),
      )
      if (picked.path) set('launcher', picked.path)
    } catch (e) {
      notify(err(e))
    }
  }

  async function checkLauncher() {
    if (!draft?.launcher.trim()) return
    try {
      setCheck(await request<LauncherCheck>('/api/settings/launcher/check', 'POST', { path: draft.launcher }))
    } catch (e) {
      notify(err(e))
    }
  }

  async function submit() {
    if (!draft || !view || invalid) return
    setBusy(true)
    try {
      const next: Settings = {
        ...view.settings,
        solver: { launcher: draft.launcher.trim(), cpus: Number(draft.cpus) },
        defaults: {
          simulation: draft.simulation,
          mesh_size_2d: optionalSize(draft.mesh2d),
          mesh_size_3d: optionalSize(draft.mesh3d),
          axial_size_3d: optionalSize(draft.axial3d),
        },
        updates: { check_on_launch: draft.checkOnLaunch },
        imports: { join_tolerance: Number(draft.joinTolerance) },
      }
      const result = await save(next)
      setDraft(toDraft(result.settings))
      setCheck(null)
      notify(t('settings.saved'))
    } catch (e) {
      notify(err(e))
    } finally {
      setBusy(false)
    }
  }

  async function openDataFolder() {
    try {
      await request('/api/settings/open-data-folder', 'POST', {})
    } catch (e) {
      notify(err(e))
    }
  }

  const sizeField = (key: 'mesh2d' | 'mesh3d' | 'axial3d', label: TranslationKey, builtIn: number) => {
    const bad = sizeError(draft[key])
    const id = 'settings-' + key
    return (
      <div className="settings-field">
        <label htmlFor={id}>{t(label)}</label>
        <div className="settings-unit">
          <input
            id={id}
            inputMode="decimal"
            value={draft[key]}
            placeholder={String(builtIn)}
            aria-invalid={bad}
            aria-describedby={id + '-hint'}
            onChange={(e) => set(key, e.target.value)}
          />
          <span>mm</span>
        </div>
        <small id={id + '-hint'} className={bad ? 'error-text' : undefined}>
          {bad ? t('settings.defaults.sizeInvalid') : t('settings.defaults.blankHint', { value: builtIn })}
        </small>
      </div>
    )
  }

  return (
    <main className="page settings-page" data-testid="settings-page">
      <header className="page-heading">
        <div>
          <div className="eyebrow">
            <SettingsIcon aria-hidden="true" />
            {t('settings.eyebrow')}
          </div>
          <h1>{t('settings.title')}</h1>
          <p className="settings-lead">{t('settings.lead')}</p>
        </div>
      </header>

      <div className="settings-layout">
        <nav className="settings-index" aria-label={t('settings.index')}>
          <a href="#settings" onClick={(e) => { e.preventDefault(); document.getElementById('settings-solver')?.scrollIntoView({ behavior: 'smooth' }) }}>
            <Cpu aria-hidden="true" />
            {t('settings.solver.title')}
          </a>
          <a href="#settings" onClick={(e) => { e.preventDefault(); document.getElementById('settings-defaults')?.scrollIntoView({ behavior: 'smooth' }) }}>
            <Layers3 aria-hidden="true" />
            {t('settings.defaults.title')}
          </a>
          <a href="#settings" onClick={(e) => { e.preventDefault(); document.getElementById('settings-appearance')?.scrollIntoView({ behavior: 'smooth' }) }}>
            <Palette aria-hidden="true" />
            {t('settings.appearance.title')}
          </a>
          <a href="#settings" onClick={(e) => { e.preventDefault(); document.getElementById('settings-data')?.scrollIntoView({ behavior: 'smooth' }) }}>
            <HardDrive aria-hidden="true" />
            {t('settings.data.title')}
          </a>
        </nav>

        <div className="settings-sections">
          <section className="card settings-card" id="settings-solver" aria-labelledby="settings-solver-title">
            <div className="settings-card-head">
              <Cpu aria-hidden="true" />
              <div>
                <h2 id="settings-solver-title">{t('settings.solver.title')}</h2>
                <p>{t('settings.solver.lead')}</p>
              </div>
            </div>
            <SolverStatus />
            {env.launcher_env && (
              <p className="settings-note" role="note">
                <Info aria-hidden="true" />
                {t('settings.solver.envOverride', { name: env.launcher_env, value: env.launcher_env_value })}
              </p>
            )}
            <div className="settings-field">
              <label htmlFor="settings-launcher">{t('settings.solver.launcher')}</label>
              <div className="settings-row">
                <input
                  id="settings-launcher"
                  value={draft.launcher}
                  placeholder={t('settings.solver.launcherPlaceholder')}
                  spellCheck={false}
                  onChange={(e) => set('launcher', e.target.value)}
                  aria-describedby="settings-launcher-hint"
                />
                <button type="button" onClick={browse}>
                  <FolderOpen aria-hidden="true" />
                  {t('settings.solver.browse')}
                </button>
                <button type="button" onClick={checkLauncher} disabled={!draft.launcher.trim()}>
                  <Search aria-hidden="true" />
                  {t('settings.solver.check')}
                </button>
                {draft.launcher && (
                  <button type="button" onClick={() => set('launcher', '')}>
                    <RotateCcw aria-hidden="true" />
                    {t('settings.solver.auto')}
                  </button>
                )}
              </div>
              <small id="settings-launcher-hint">{t('settings.solver.launcherHint')}</small>
              {check && (
                <p role="status" className={check.ok ? 'settings-ok' : 'error-text'} data-testid="launcher-check">
                  {check.ok ? t('settings.solver.checkOk', { path: check.path }) : check.message}
                </p>
              )}
            </div>
            <div className="settings-field settings-narrow">
              <label htmlFor="settings-cpus">{t('settings.solver.cpus')}</label>
              <input
                id="settings-cpus"
                inputMode="numeric"
                value={draft.cpus}
                aria-invalid={cpuError(draft.cpus)}
                aria-describedby="settings-cpus-hint"
                onChange={(e) => set('cpus', e.target.value)}
              />
              <small id="settings-cpus-hint" className={cpuError(draft.cpus) ? 'error-text' : undefined}>
                {cpuError(draft.cpus) ? t('settings.solver.cpusInvalid') : t('settings.solver.cpusHint')}
              </small>
            </div>
          </section>

          <section className="card settings-card" id="settings-defaults" aria-labelledby="settings-defaults-title">
            <div className="settings-card-head">
              <Layers3 aria-hidden="true" />
              <div>
                <h2 id="settings-defaults-title">{t('settings.defaults.title')}</h2>
                <p>{t('settings.defaults.lead')}</p>
              </div>
            </div>
            <fieldset className="settings-choices">
              <legend>{t('settings.defaults.simulation')}</legend>
              {SIMULATIONS.map((item) => (
                <label key={item.id} className={'settings-choice' + (draft.simulation === item.id ? ' selected' : '')}>
                  <input
                    type="radio"
                    name="settings-simulation"
                    value={item.id}
                    checked={draft.simulation === item.id}
                    onChange={() => set('simulation', item.id)}
                  />
                  <span>
                    <strong>{t(item.label)}</strong>
                    <small>{t(item.hint)}</small>
                  </span>
                </label>
              ))}
            </fieldset>
            <div className="settings-grid">
              {sizeField('mesh2d', 'settings.defaults.mesh2d', BUILT_IN.mesh2d)}
              {sizeField('mesh3d', 'settings.defaults.mesh3d', BUILT_IN.mesh3d)}
              {sizeField('axial3d', 'settings.defaults.axial3d', BUILT_IN.axial3d)}
            </div>
            <p className="settings-muted">{t('settings.defaults.scope')}</p>
          </section>

          <section className="card settings-card" id="settings-import" aria-labelledby="settings-import-title">
            <div className="settings-card-head">
              <FileInput aria-hidden="true" />
              <div>
                <h2 id="settings-import-title">{t('settings.import.title')}</h2>
                <p>{t('settings.import.lead')}</p>
              </div>
            </div>
            <div className="settings-grid">
              <div className="settings-field">
                <label htmlFor="settings-join">{t('settings.import.join')}</label>
                <div className="settings-unit">
                  <input
                    id="settings-join"
                    inputMode="decimal"
                    value={draft.joinTolerance}
                    aria-invalid={joinError(draft.joinTolerance)}
                    aria-describedby="settings-join-hint"
                    onChange={(e) => set('joinTolerance', e.target.value)}
                  />
                  <span>mm</span>
                </div>
                <small id="settings-join-hint" className={joinError(draft.joinTolerance) ? 'error-text' : undefined}>
                  {joinError(draft.joinTolerance) ? t('settings.import.joinInvalid') : t('settings.import.joinHint', { value: JOIN_DEFAULT })}
                </small>
              </div>
            </div>
            <p className="settings-muted">{t('settings.import.scope')}</p>
          </section>

          <AppearanceSection />

          <section className="card settings-card" id="settings-data" aria-labelledby="settings-data-title">
            <div className="settings-card-head">
              <HardDrive aria-hidden="true" />
              <div>
                <h2 id="settings-data-title">{t('settings.data.title')}</h2>
                <p>{t('settings.data.lead')}</p>
              </div>
            </div>
            <DesktopShortcut />
            <dl className="settings-facts">
              <div>
                <dt>{t('settings.data.folder')}</dt>
                <dd>
                  <code data-testid="data-path">{env.data_path}</code>
                  <span className="settings-muted">
                    {env.data_source === 'default'
                      ? t('settings.data.sourceDefault')
                      : t('settings.data.sourceEnv', { name: env.data_source })}
                  </span>
                </dd>
              </div>
              <div>
                <dt>{t('settings.data.settingsFile')}</dt>
                <dd>
                  <code>{env.settings_path}</code>
                </dd>
              </div>
              <div>
                <dt>{t('settings.about.version')}</dt>
                <dd>
                  <code>
                    {env.version}
                    {env.git ? ' · ' + env.git : ''}
                  </code>
                </dd>
              </div>
              <div>
                <dt>{t('settings.about.release')}</dt>
                <dd>
                  <code>
                    {env.release || '—'} · API {env.api}
                  </code>
                </dd>
              </div>
            </dl>
            <div className="settings-row settings-actions-row">
              <button type="button" onClick={openDataFolder}>
                <FolderOpen aria-hidden="true" />
                {t('settings.data.open')}
              </button>
              <button type="button" onClick={() => { showGettingStarted(); onGuide() }}>
                <Compass aria-hidden="true" />
                {t('settings.about.guide')}
              </button>
            </div>
            <label className="settings-check">
              <input
                type="checkbox"
                checked={draft.checkOnLaunch}
                onChange={(e) => set('checkOnLaunch', e.target.checked)}
              />
              <span>
                <strong>{t('settings.updates.check')}</strong>
                <small>{t('settings.updates.hint')}</small>
              </span>
            </label>
          </section>
        </div>
      </div>

      <div className={'settings-savebar' + (dirty ? ' visible' : '')} role="region" aria-label={t('settings.saveBar')}>
        <span>{invalid ? t('settings.invalid') : dirty ? t('settings.unsaved') : t('settings.upToDate')}</span>
        <button type="button" onClick={() => { setDraft(saved); setCheck(null) }} disabled={!dirty || busy}>
          {t('settings.discard')}
        </button>
        <button type="button" className="primary" onClick={submit} disabled={!dirty || invalid || busy} data-testid="settings-save">
          <Save aria-hidden="true" />
          {t('settings.save')}
        </button>
      </div>
    </main>
  )
}
