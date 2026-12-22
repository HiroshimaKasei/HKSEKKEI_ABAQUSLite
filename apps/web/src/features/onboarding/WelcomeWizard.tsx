import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  Box,
  FileInput,
  FlaskConical,
  FolderOpen,
  HardDrive,
  Play,
  Search,
  X,
} from 'lucide-react'
import { BrandMark } from '../../Brand'
import { err, go, request, type LauncherCheck, type PickedPath, type Revision, type SimulationKind } from '../../api'
import { useI18n, type Language, type TranslationKey } from '../../i18n'
import { useSettings } from '../settings/SettingsContext'
import { SolverStatus } from '../../SettingsPage'
import { SIMULATIONS } from '../workspace/simulation'
import { DesktopShortcut } from '../settings/DesktopShortcut'
import './onboarding.css'

const KEY = 'abaqus-qol.onboarding'
const VERSION = 'v1'

export function onboardingDone() {
  try {
    return localStorage.getItem(KEY) === VERSION
  } catch {
    return true
  }
}

export const GUIDE_EVENT = 'abaqus-qol:guide'

/** Ask the application shell to open the welcome guide. */
export function openGuide() {
  window.dispatchEvent(new Event(GUIDE_EVENT))
}

function markDone() {
  try {
    localStorage.setItem(KEY, VERSION)
  } catch {
    // Storage can be denied; the guide then simply opens again next time.
  }
}

const STEPS: TranslationKey[] = [
  'onboarding.step.welcome',
  'onboarding.step.solver',
  'onboarding.step.workflow',
  'onboarding.step.files',
]

export function WelcomeWizard({ onClose }: { onClose: () => void }) {
  const { t, lang, setLang } = useI18n()
  const { view, settings, capabilities, save } = useSettings()
  const [step, setStep] = useState(0)
  const [launcher, setLauncher] = useState('')
  const [check, setCheck] = useState<LauncherCheck | null>(null)
  const [simulation, setSimulation] = useState<SimulationKind | null>(null)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const dialog = useRef<HTMLDivElement>(null)
  const chosen = simulation ?? settings?.defaults.simulation ?? 'compression'
  const solverReady = capabilities?.abaqus === 'Configured'

  // The rest of the page is inert while the guide is open.
  useEffect(() => {
    const others = [...document.querySelectorAll<HTMLElement>('.sidebar, .app-main')]
    others.forEach((element) => element.setAttribute('inert', ''))
    return () => others.forEach((element) => element.removeAttribute('inert'))
  }, [])
  useEffect(() => {
    dialog.current?.querySelector<HTMLElement>('[data-autofocus]')?.focus()
  }, [step])

  function close() {
    markDone()
    onClose()
  }

  async function saveLauncher() {
    if (!settings || !check?.ok) return
    setBusy(true)
    try {
      await save({ ...settings, solver: { ...settings.solver, launcher: check.path } })
      setLauncher('')
      setCheck(null)
    } catch (e) {
      setProblem(err(e))
    } finally {
      setBusy(false)
    }
  }

  async function browse() {
    try {
      const picked = await request<PickedPath>(
        '/api/files/pick?mode=file&title=' + encodeURIComponent(t('settings.solver.pickTitle')),
      )
      if (picked.path) {
        setLauncher(picked.path)
        setCheck(null)
      }
    } catch (e) {
      setProblem(err(e))
    }
  }

  async function runCheck() {
    try {
      setCheck(await request<LauncherCheck>('/api/settings/launcher/check', 'POST', { path: launcher }))
    } catch (e) {
      setProblem(err(e))
    }
  }

  async function next() {
    setProblem('')
    if (step === 2 && settings && simulation && simulation !== settings.defaults.simulation) {
      try {
        await save({ ...settings, defaults: { ...settings.defaults, simulation } })
      } catch (e) {
        setProblem(err(e))
        return
      }
    }
    setStep(step + 1)
  }

  async function startModel() {
    setBusy(true)
    try {
      const revision = await request<Revision>('/api/projects', 'POST', {
        name: t('file.untitled'),
        simulation: chosen,
      })
      close()
      go('workspace/' + revision.project)
    } catch (e) {
      setProblem(err(e))
      setBusy(false)
    }
  }

  const languageChoice = (id: Language, label: string, hint: string) => (
    <button
      type="button"
      className={'onboarding-lang' + (lang === id ? ' selected' : '')}
      aria-pressed={lang === id}
      lang={id}
      onClick={() => setLang(id)}
      data-autofocus={lang === id ? true : undefined}
    >
      <strong>{label}</strong>
      <small>{hint}</small>
    </button>
  )

  return (
    <div className="onboarding-backdrop" onKeyDown={(e) => e.key === 'Escape' && close()}>
      <div
        ref={dialog}
        className="onboarding"
        role="dialog"
        aria-modal="true"
        aria-label={t('onboarding.open')}
        aria-describedby="onboarding-title"
        data-testid="onboarding"
      >
        <aside className="onboarding-rail">
          <div className="onboarding-brand">
            <BrandMark size={40} />
            <div>
              <strong>Abaqus-Lite</strong>
              <span>{t('brand.tag')}</span>
            </div>
          </div>
          <ol className="onboarding-steps">
            {STEPS.map((key, index) => (
              <li
                key={key}
                className={index === step ? 'current' : index < step ? 'done' : ''}
                aria-current={index === step ? 'step' : undefined}
              >
                <span className="onboarding-dot">{index + 1}</span>
                {t(key)}
              </li>
            ))}
          </ol>
          <p className="onboarding-rail-foot">{t('onboarding.reopen')}</p>
        </aside>

        <section className="onboarding-body">
          <button type="button" className="onboarding-close" onClick={close} aria-label={t('onboarding.skip')} title={t('onboarding.skip')}>
            <X />
          </button>
          <p className="onboarding-count">
            {t('onboarding.progress', { step: step + 1, total: STEPS.length })}
          </p>

          {step === 0 && (
            <>
              <h2 id="onboarding-title">{t('onboarding.welcome.title')}</h2>
              <p className="onboarding-lead">{t('onboarding.welcome.lead')}</p>
              <ul className="onboarding-points">
                <li>
                  <FileInput aria-hidden="true" />
                  <span>{t('onboarding.welcome.point1')}</span>
                </li>
                <li>
                  <Box aria-hidden="true" />
                  <span>{t('onboarding.welcome.point2')}</span>
                </li>
                <li>
                  <Play aria-hidden="true" />
                  <span>{t('onboarding.welcome.point3')}</span>
                </li>
              </ul>
              <h3>{t('lang.label')}</h3>
              <div className="onboarding-langs">
                {languageChoice('ja', '日本語', t('onboarding.welcome.ja'))}
                {languageChoice('en', 'English', t('onboarding.welcome.en'))}
              </div>
            </>
          )}

          {step === 1 && (
            <>
              <h2 id="onboarding-title">{t('onboarding.solver.title')}</h2>
              <p className="onboarding-lead">{t('onboarding.solver.lead')}</p>
              <SolverStatus />
              {!solverReady && !view?.environment.launcher_env && (
                <div className="settings-field">
                  <label htmlFor="onboarding-launcher">{t('settings.solver.launcher')}</label>
                  <div className="settings-row">
                    <input
                      id="onboarding-launcher"
                      value={launcher}
                      placeholder={t('settings.solver.launcherPlaceholder')}
                      spellCheck={false}
                      onChange={(e) => {
                        setLauncher(e.target.value)
                        setCheck(null)
                      }}
                      data-autofocus
                    />
                    <button type="button" onClick={browse}>
                      <FolderOpen aria-hidden="true" />
                      {t('settings.solver.browse')}
                    </button>
                    <button type="button" onClick={runCheck} disabled={!launcher.trim()}>
                      <Search aria-hidden="true" />
                      {t('settings.solver.check')}
                    </button>
                  </div>
                  {check && (
                    <p role="status" className={check.ok ? 'settings-ok' : 'error-text'}>
                      {check.ok ? t('settings.solver.checkOk', { path: check.path }) : check.message}
                    </p>
                  )}
                  {check?.ok && (
                    <button type="button" className="primary onboarding-inline" onClick={saveLauncher} disabled={busy}>
                      {t('onboarding.solver.use')}
                    </button>
                  )}
                </div>
              )}
              <p className="settings-muted">{t('onboarding.solver.later')}</p>
            </>
          )}

          {step === 2 && (
            <>
              <h2 id="onboarding-title">{t('onboarding.workflow.title')}</h2>
              <p className="onboarding-lead">{t('onboarding.workflow.lead')}</p>
              <fieldset className="settings-choices onboarding-flows">
                <legend className="sr-only">{t('settings.defaults.simulation')}</legend>
                {SIMULATIONS.map((item, index) => (
                  <label key={item.id} className={'settings-choice' + (chosen === item.id ? ' selected' : '')}>
                    <input
                      type="radio"
                      name="onboarding-simulation"
                      value={item.id}
                      checked={chosen === item.id}
                      onChange={() => setSimulation(item.id)}
                      data-autofocus={index === 0 ? true : undefined}
                    />
                    <span>
                      <strong>{t(item.label)}</strong>
                      <small>{t(item.hint)}</small>
                    </span>
                  </label>
                ))}
              </fieldset>
              <ol className="onboarding-flow-steps" aria-label={t('onboarding.workflow.stepsLabel')}>
                {(
                  [
                    'onboarding.flow.import',
                    'onboarding.flow.materials',
                    'onboarding.flow.mesh',
                    'onboarding.flow.motion',
                    'onboarding.flow.run',
                    'onboarding.flow.results',
                  ] as TranslationKey[]
                ).map((key) => (
                  <li key={key}>{t(key)}</li>
                ))}
              </ol>
            </>
          )}

          {step === 3 && (
            <>
              <h2 id="onboarding-title">{t('onboarding.files.title')}</h2>
              <p className="onboarding-lead">{t('onboarding.files.lead')}</p>
              <ul className="onboarding-points">
                <li>
                  <HardDrive aria-hidden="true" />
                  <span>
                    {t('onboarding.files.data')}
                    {view && <code>{view.environment.data_path}</code>}
                  </span>
                </li>
                <li>
                  <FileInput aria-hidden="true" />
                  <span>{t('onboarding.files.portable')}</span>
                </li>
                <li>
                  <FlaskConical aria-hidden="true" />
                  <span>{t('onboarding.files.materials')}</span>
                </li>
              </ul>
              <DesktopShortcut compact />
            </>
          )}

          {problem && (
            <p role="alert" className="error-text">
              {problem}
            </p>
          )}

          <footer className="onboarding-actions">
            {step > 0 ? (
              <button type="button" onClick={() => setStep(step - 1)}>
                <ArrowLeft aria-hidden="true" />
                {t('onboarding.back')}
              </button>
            ) : (
              <button type="button" onClick={close}>
                {t('onboarding.skip')}
              </button>
            )}
            <span className="spacer" />
            {step < STEPS.length - 1 ? (
              <button type="button" className="primary" onClick={next} data-testid="onboarding-next" data-autofocus>
                {t('onboarding.next')}
                <ArrowRight aria-hidden="true" />
              </button>
            ) : (
              <>
                <button type="button" onClick={() => { close(); go('dashboard') }} data-testid="onboarding-finish">
                  {t('onboarding.finish')}
                </button>
                <button type="button" className="primary" onClick={startModel} disabled={busy} data-testid="onboarding-start" data-autofocus>
                  <Play aria-hidden="true" />
                  {t('onboarding.start', { kind: t(SIMULATIONS.find((s) => s.id === chosen)!.label) })}
                </button>
              </>
            )}
          </footer>
        </section>
      </div>
    </div>
  )
}
