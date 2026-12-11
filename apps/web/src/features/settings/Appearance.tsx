import { Monitor, Moon, Palette, Sun } from 'lucide-react'
import { useI18n } from '../../i18n'
import { useTheme, type ThemePreference } from '../../theme/theme'

const CHOICES: { id: ThemePreference; icon: typeof Sun }[] = [
  { id: 'light', icon: Sun },
  { id: 'dark', icon: Moon },
  { id: 'system', icon: Monitor },
]

/**
 * Light / dark / system. A browser display preference that applies at once;
 * it is not part of settings.json and never changes models or results.
 */
export function AppearanceSection() {
  const { t } = useI18n()
  const { preference, setPreference } = useTheme()
  return (
    <section className="card settings-card" id="settings-appearance" aria-labelledby="settings-appearance-title">
      <div className="settings-card-head">
        <Palette aria-hidden="true" />
        <div>
          <h2 id="settings-appearance-title">{t('settings.appearance.title')}</h2>
          <p>{t('settings.appearance.lead')}</p>
        </div>
      </div>
      <fieldset className="theme-choices" data-testid="theme-choices">
        <legend>{t('settings.appearance.mode')}</legend>
        {CHOICES.map(({ id, icon: Icon }) => (
          <label key={id} className={'theme-choice' + (preference === id ? ' selected' : '')}>
            <input
              type="radio"
              name="settings-theme"
              value={id}
              checked={preference === id}
              onChange={() => setPreference(id)}
            />
            <span className={'theme-preview theme-preview-' + id} aria-hidden="true">
              <i />
              <b />
              <b />
            </span>
            <span className="theme-choice-label">
              <Icon aria-hidden="true" />
              {t(('theme.' + id) as 'theme.light')}
            </span>
          </label>
        ))}
      </fieldset>
      <p className="settings-muted">{t('settings.appearance.scope')}</p>
    </section>
  )
}
