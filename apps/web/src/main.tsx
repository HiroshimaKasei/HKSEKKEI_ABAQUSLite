import { useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { X } from 'lucide-react'
import Dashboard from './Dashboard'
import MaterialsPage from './MaterialsPage'
import Workspace from './Workspace'
import SettingsPage from './SettingsPage'
import { StepMeshPage } from './features/stepmesh/StepMeshPage'
import { RunView } from './RunView'
import { err, go, rememberModel, replaceRouteSilent, request, workspaceTarget, type Revision, type Summary, type Job } from './api'
import { I18nProvider, useI18n } from './i18n'
import { CompatibilityBanner, CompatibilityProvider } from './Compat'
import { Sidebar, type Section } from './shell/Sidebar'
import { SettingsProvider } from './features/settings/SettingsContext'
import { GUIDE_EVENT, WelcomeWizard, onboardingDone } from './features/onboarding/WelcomeWizard'
import { ManualDrawer, ManualPage } from './features/manual/Manual'
import './theme/tokens.css'
import './style.css'
import './theme/shell.css'
import { applyTheme } from './theme/theme'

// Before the first render, so the page never flashes the other mode.
applyTheme()

// Routes that are pages of their own rather than an opened model.
const PAGES = ['dashboard', 'diagnostics', 'results', 'materials', 'settings', 'step-mesh', 'manual']

function App() {
  const { t } = useI18n()
  // A cold start with no route opens the Dashboard, the file entry point.
  const [route, setRoute] = useState(location.hash.slice(1) || 'dashboard'),
    [rev, setRev] = useState<Revision | null>(null),
    [job, setJob] = useState<Job | undefined>()
  const [message, toast] = useState(''),
    [loadingError, setError] = useState('')
  const notify = useCallback((s: string) => toast(s), [])
  // The welcome guide opens once per browser profile, and again from the sidebar or Settings.
  // First run opens the guide on the Dashboard only; a shared deep link opens undisturbed.
  const [guide, setGuide] = useState(
    () => !onboardingDone() && (location.hash.slice(1) || 'dashboard').split('/')[0] === 'dashboard',
  )
  useEffect(() => {
    const open = () => setGuide(true)
    window.addEventListener(GUIDE_EVENT, open)
    return () => window.removeEventListener(GUIDE_EVENT, open)
  }, [])
  useEffect(() => {
    const handler = () => {
      setRoute(location.hash.slice(1))
      toast('')
    }
    window.addEventListener('hashchange', handler)
    window.addEventListener('abaqus-qol:route', handler)
    return () => {
      window.removeEventListener('hashchange', handler)
      window.removeEventListener('abaqus-qol:route', handler)
    }
  }, [])
  const [view, id, option] = route.split('/')
  const section: Section =
    view === 'dashboard' || view === 'diagnostics' || view === 'results'
      ? 'dashboard'
      : view === 'materials' || view === 'settings' || view === 'step-mesh' || view === 'manual'
        ? view
        : 'workspace'
  const requestedMultiplier = view === 'results' && option ? Number(option) : 1
  useEffect(() => {
    const ac = new AbortController()
    async function open() {
      setRev(null)
      setJob(undefined)
      setError('')
      if (PAGES.includes(view)) return
      let rid = id
      if (view === 'setup') {
        const j = await request<Job>('/api/jobs/' + id, 'GET', undefined, ac.signal)
        rid = j.revision
        setJob(j)
      } else if (!rid) {
        // A workspace route without a model is not an invitation to pick one.
        go('dashboard')
        return
      }
      const r = await request<Revision>((view === 'setup' ? '/api/revisions/' : '/api/workspace/') + rid, 'GET', undefined, ac.signal)
      // Only an explicitly opened, editable model becomes the Workspace target.
      if (view !== 'setup') {
        rememberModel(r.project)
        replaceRouteSilent('workspace/' + r.project + (route.endsWith('/save-as') ? '/save-as' : ''))
      }
      setRev(r)
    }
    void open().catch((e) => {
      if (!ac.signal.aborted) {
        setError(err(e) + (id ? ' · ' + id : ''))
      }
    })
    return () => ac.abort()
  }, [view, id])
  function dashboard() {
    go('dashboard')
    toast('')
  }
  async function workspace() {
    try {
      const ps = await request<Summary[]>('/api/projects')
      // The tab's own document first, then the last explicitly opened model.
      // Never silently open whichever model happens to sort first, and never
      // reopen a document this tab deliberately closed. A tab document is
      // remembered by its working head, so match either identity.
      const target = workspaceTarget()
      const found = target
        ? ps.find((p) => p.id === target || p.revision === target)
        : undefined
      go(found ? 'workspace/' + found.id : 'dashboard')
    } catch (e) {
      notify(err(e))
    }
  }
  return (
    <>
      <Sidebar
        section={section}
        onDashboard={dashboard}
        onWorkspace={workspace}
        onMaterials={() => go('materials')}
        onSettings={() => go('settings')}
        onStepMesh={() => go('step-mesh')}
        onManual={() => go('manual')}
        onGuide={() => setGuide(true)}
        dense={section === 'workspace' || view === 'diagnostics' || view === 'results'}
      />
      <div className="app-main">
        <CompatibilityBanner />
        {view === 'settings' ? (
          <SettingsPage notify={notify} onGuide={() => setGuide(true)} />
        ) : view === 'materials' ? (
          <MaterialsPage notify={notify} />
        ) : view === 'manual' ? (
          <ManualPage chapter={id} section={option} />
        ) : view === 'step-mesh' ? (
          <StepMeshPage id={id} notify={notify} />
        ) : view === 'dashboard' ? (
          <Dashboard notify={notify} />
        ) : view === 'diagnostics' || view === 'results' ? (
          <RunView key={route} id={id} resultView={view === 'results'} notify={notify}
            initialMultiplier={Number.isFinite(requestedMultiplier) && requestedMultiplier >= 0 ? requestedMultiplier : 1} />
        ) : rev ? (
          <Workspace
            key={route + rev.id}
            initial={rev}
            locked={job}
            startSaveAs={view === 'workspace' && route.endsWith('/save-as')}
            notify={notify}
          />
        ) : (
          <main className="page">
            <p role="alert" className={loadingError ? 'error-text' : undefined}>
              {loadingError || t('common.openingProject')}
            </p>
            {loadingError && (
              <button onClick={() => go('dashboard')}>{t('workspace.backToProjects')}</button>
            )}
          </main>
        )}
        {message && (
          <div role="alert" className="toast">
            {message}
            <button aria-label={t('nav.dismiss')} onClick={() => toast('')}>
              <X />
            </button>
          </div>
        )}
      </div>
      <ManualDrawer />
      {guide && <WelcomeWizard onClose={() => setGuide(false)} />}
    </>
  )
}
createRoot(document.getElementById('root')!).render(
  <I18nProvider>
    <CompatibilityProvider>
      <SettingsProvider>
        <App />
      </SettingsProvider>
    </CompatibilityProvider>
  </I18nProvider>,
)
