import { useEffect, useState, type ReactNode } from 'react'
import {
  BookOpen,
  Compass,
  FileBox,
  FlaskConical,
  Languages,
  LayoutDashboard,
  Monitor,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  PanelTop,
  Settings as SettingsIcon,
  Sun,
} from 'lucide-react'
import { BrandMark } from '../Brand'
import { useI18n, type Language } from '../i18n'
import { useTheme } from '../theme/theme'

const COLLAPSE_KEY = 'abaqus-qol.sidebar'

export type Section = 'dashboard' | 'workspace' | 'materials' | 'settings' | 'step-mesh' | 'manual'

type Preference = 'auto' | 'collapsed' | 'expanded'

function storedPreference(): Preference {
  try {
    const stored = localStorage.getItem(COLLAPSE_KEY)
    if (stored === 'collapsed' || stored === 'expanded') return stored
  } catch {
    // Storage can be denied; the automatic choice still applies.
  }
  return 'auto'
}

function useNarrow(limit: number) {
  const [narrow, setNarrow] = useState(() => window.innerWidth < limit)
  useEffect(() => {
    const query = window.matchMedia(`(max-width: ${limit - 1}px)`)
    const update = () => setNarrow(query.matches)
    update()
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [limit])
  return narrow
}

export function LanguageButton() {
  const { t, lang, setLang } = useI18n()
  const next: Language = lang === 'ja' ? 'en' : 'ja'
  // The visible label names the destination language, so one activation is enough.
  const label = next === 'en' ? t('lang.en') : t('lang.ja')
  return (
    <button
      type="button"
      className="lang-button sidebar-item"
      lang={next === 'en' ? 'en' : 'ja'}
      aria-label={t('lang.switchTo', { language: label })}
      title={t('lang.switchTo', { language: label })}
      onClick={() => setLang(next)}
    >
      <Languages aria-hidden="true" />
      <span className="sidebar-label">{label}</span>
    </button>
  )
}

export function ThemeButton() {
  const { t } = useI18n()
  const { theme, setPreference } = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'
  const label = t(next === 'dark' ? 'theme.toDark' : 'theme.toLight')
  return (
    <button
      type="button"
      className="sidebar-item theme-button"
      aria-label={label}
      title={label}
      data-testid="theme-toggle"
      onClick={() => setPreference(next)}
    >
      {next === 'dark' ? <Moon aria-hidden="true" /> : <Sun aria-hidden="true" />}
      <span className="sidebar-label">{t(next === 'dark' ? 'theme.dark' : 'theme.light')}</span>
    </button>
  )
}

function Item({
  active,
  icon,
  label,
  onClick,
  testId,
}: {
  active: boolean
  icon: ReactNode
  label: string
  onClick: () => void
  testId: string
}) {
  return (
    <button
      type="button"
      className={'sidebar-item' + (active ? ' here' : '')}
      aria-current={active ? 'page' : undefined}
      title={label}
      onClick={onClick}
      data-testid={testId}
    >
      {icon}
      <span className="sidebar-label">{label}</span>
    </button>
  )
}

export function Sidebar({
  section,
  onDashboard,
  onWorkspace,
  onMaterials,
  onSettings,
  onStepMesh,
  onManual,
  onGuide,
  dense,
}: {
  section: Section
  onDashboard: () => void
  onWorkspace: () => void
  onMaterials: () => void
  onSettings: () => void
  onStepMesh: () => void
  onManual: () => void
  onGuide: () => void
  /** Dense engineering screens (Workspace, run views) start with an icon-only sidebar. */
  dense: boolean
}) {
  const { t } = useI18n()
  const [preference, setPreference] = useState<Preference>(storedPreference)
  const narrow = useNarrow(1200)
  const collapsed = preference === 'auto' ? dense || narrow : preference === 'collapsed'
  useEffect(() => {
    document.documentElement.dataset.sidebar = collapsed ? 'collapsed' : 'expanded'
  }, [collapsed])
  function toggle() {
    const next: Preference = collapsed ? 'expanded' : 'collapsed'
    setPreference(next)
    try {
      localStorage.setItem(COLLAPSE_KEY, next)
    } catch {
      // Best-effort persistence.
    }
  }
  return (
    <aside className="sidebar" data-collapsed={collapsed ? 'true' : 'false'}>
      <button className="brand" onClick={onWorkspace} aria-label={t('nav.brandAria')}>
        <BrandMark size={34} />
        <span className="brand-text sidebar-label">
          <span className="brand-wordmark">Abaqus-Lite</span>
          <span className="brand-tag">{t('brand.tag')}</span>
        </span>
        <span className="brand-name sr-only">{t('app.name')}</span>
      </button>
      {/* The file entry point comes first: Dashboard owns New/Open/Close, and
          Workspace is reached from an open document. */}
      <nav aria-label={t('nav.main')} className="sidebar-nav">
        <span className="sidebar-heading sidebar-label">{t('nav.sectionWork')}</span>
        <Item
          active={section === 'dashboard'}
          icon={<LayoutDashboard />}
          label={t('nav.dashboard')}
          onClick={onDashboard}
          testId="nav-dashboard"
        />
        <Item
          active={section === 'workspace'}
          icon={<PanelTop />}
          label={t('nav.workspace')}
          onClick={onWorkspace}
          testId="nav-workspace"
        />
        <Item
          active={section === 'materials'}
          icon={<FlaskConical />}
          label={t('nav.materials')}
          onClick={onMaterials}
          testId="nav-materials"
        />
        <Item
          active={section === 'step-mesh'}
          icon={<FileBox />}
          label={t('nav.stepMesh')}
          onClick={onStepMesh}
          testId="nav-step-mesh"
        />
        <Item
          active={section === 'manual'}
          icon={<BookOpen />}
          label={t('nav.manual')}
          onClick={onManual}
          testId="nav-manual"
        />
        <span className="sidebar-heading sidebar-label">{t('nav.sectionSystem')}</span>
        <Item
          active={section === 'settings'}
          icon={<SettingsIcon />}
          label={t('nav.settings')}
          onClick={onSettings}
          testId="nav-settings"
        />
      </nav>
      <div className="sidebar-footer">
        <button type="button" className="sidebar-item" onClick={onGuide} title={t('onboarding.open')} data-testid="nav-guide">
          <Compass />
          <span className="sidebar-label">{t('onboarding.open')}</span>
        </button>
        <LanguageButton />
        <ThemeButton />
        <span className="local sidebar-item" title={t('nav.localSession')}>
          <Monitor />
          <span className="sidebar-label">{t('nav.localSession')}</span>
        </span>
        <button
          type="button"
          className="sidebar-item sidebar-toggle"
          onClick={toggle}
          aria-expanded={!collapsed}
          aria-label={collapsed ? t('nav.expand') : t('nav.collapse')}
          title={collapsed ? t('nav.expand') : t('nav.collapse')}
        >
          {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          <span className="sidebar-label">{t('nav.collapse')}</span>
        </button>
      </div>
    </aside>
  )
}
