import "../styles/pages/settings-shell.css"
import "../styles/pages/settings-integrations.css"
import "../styles/pages/settings-ai.css"
import "../styles/pages/settings-sources.css"
import "../styles/pages/settings-account-danger.css"
import "../styles/pages/settings-account-profile.css"
import "../styles/pages/settings-whatsapp.css"
import "../styles/pages/settings-whatsapp-eve.css"
import { lazy, Suspense, useEffect, useLayoutEffect, useState } from 'react'
import { ChartNoAxesColumn, Palette, Plug, Shield, SlidersHorizontal, UserRound, Workflow } from 'lucide-react'
import { LoadingState, TabNav, PageTemplate } from '../components/ui'
import { formatMessage } from '../lib/messages'
import { settingsMessages as messages } from './settings/settingsMessages'
import { isTauri } from '../lib/desktopUpdater'
import { isNative as isCapacitorNative } from '../lib/otaUpdater'
import { AccountSection } from './settings/AccountSection'
import { AiModelsSection } from './settings/AiModelsSection'
import { AppsSection } from './settings/AppsSection'
import { AutoMemorySection } from './settings/AutoMemorySection'
import { CodingSection } from './settings/CodingSection'
import { AppearanceSection } from './settings/AppearanceSection'
import { DeviceSection } from './settings/DeviceSection'
import { EveAvatarSection } from './settings/EveAvatarSection'
import { EveVoiceSection } from './settings/EveVoiceSection'
import { HackathonSourcesSection } from './settings/HackathonSourcesSection'
import { ProfileSection } from './settings/ProfileSection'
import { ThemeSection } from './settings/ThemeSection'
import { UpdateSection } from './settings/UpdateSection'
import { WhatsAppSection } from './settings/WhatsAppSection'

const ThemesPage = lazy(() => import('./ThemesPage').then((m) => ({ default: m.ThemesPage })))
const UsagePage = lazy(() => import('./UsagePage').then((m) => ({ default: m.UsagePage })))

const SETTINGS_CATEGORIES = [
  { id: 'settings-category-profile', icon: UserRound, label: formatMessage(messages.profile), sections: ['settings-profile'] },
  { id: 'settings-category-themes', icon: Palette, label: 'Themes', sections: ['settings-themes-gallery'] },
  { id: 'settings-category-usage', icon: ChartNoAxesColumn, label: 'Usage', sections: ['settings-usage'] },
  { id: 'settings-category-integrations', icon: Plug, label: formatMessage(messages.integrations), sections: ['settings-apps', 'settings-whatsapp', 'settings-ai-models'] },
  { id: 'settings-category-sources', icon: Workflow, label: formatMessage(messages.sources), sections: ['settings-coding', 'settings-hackathons'] },
  { id: 'settings-category-appearance', icon: SlidersHorizontal, label: formatMessage(messages.appearance), sections: ['settings-themes', 'settings-appearance', 'settings-eve-voice', 'settings-eve-avatar'] },
  { id: 'settings-category-account', icon: Shield, label: formatMessage(messages.account), sections: ['settings-eve-memory', 'settings-devices', 'settings-updates', 'settings-account'] },
].map((category) => ({ ...category, panelId: `${category.id}-panel` }))

function getSettingsCategory(target) {
  return SETTINGS_CATEGORIES.find(({ id, sections }) => id === target || sections.includes(target)) ?? SETTINGS_CATEGORIES[0]
}

export function SettingPage({
  initialCategory = '',
  user,
  onNavigate,
  onGoogleCalendarsChange,
  onHackathonsChange,
  onContestSitesChange,
  importedIcsCalendars = [],
  setImportedIcsCalendars,
  setImportedIcsEvents,
  onSignOut,
}) {
  const [target, setTarget] = useState(() => window.location.hash.slice(1) || initialCategory)
  const category = getSettingsCategory(target)

  useEffect(() => {
    if (initialCategory) setTarget(initialCategory)
  }, [initialCategory])

  useEffect(() => {
    const handleHash = () => setTarget(window.location.hash.slice(1))
    window.addEventListener('hashchange', handleHash)
    return () => window.removeEventListener('hashchange', handleHash)
  }, [])

  useLayoutEffect(() => {
    if (category.sections.includes(target)) document.getElementById(target)?.scrollIntoView({ block: 'start' })
  }, [category, target])

  const selectCategory = (id) => {
    window.history.replaceState(null, '', `#${id}`)
    setTarget(id)
  }

  const panels = {
    'settings-category-profile': <ProfileSection user={user} />,
    'settings-category-themes': (
      <Suspense fallback={<LoadingState message="Loading themes…" />}>
        {category.id === 'settings-category-themes' && <ThemesPage />}
      </Suspense>
    ),
    'settings-category-usage': (
      <Suspense fallback={<LoadingState message="Loading usage…" />}>
        {category.id === 'settings-category-usage' && <UsagePage />}
      </Suspense>
    ),
    'settings-category-integrations': <>
      <AppsSection
        user={user}
        onGoogleCalendarsChange={onGoogleCalendarsChange}
        importedIcsCalendars={importedIcsCalendars}
        setImportedIcsCalendars={setImportedIcsCalendars}
        setImportedIcsEvents={setImportedIcsEvents}
      />
      <WhatsAppSection />
      <AiModelsSection />
    </>,
    'settings-category-sources': <>
      <CodingSection user={user} onContestSitesChange={onContestSitesChange} />
      <HackathonSourcesSection user={user} onHackathonsChange={onHackathonsChange} />
    </>,
    'settings-category-appearance': <>
      <ThemeSection onNavigate={onNavigate} />
      <AppearanceSection />
      <EveVoiceSection />
      <EveAvatarSection />
    </>,
    'settings-category-account': <>
      <AutoMemorySection />
      <DeviceSection />
      {(isTauri() || isCapacitorNative()) && <UpdateSection />}
      <AccountSection user={user} onSignOut={onSignOut} />
    </>,
  }

  return (
    <PageTemplate
      title="Settings"
      tabs={
        <TabNav
          tabs={SETTINGS_CATEGORIES}
          activeTab={category.id}
          onChange={selectCategory}
          ariaLabel={formatMessage(messages.navigation)}
        />
      }
    >
      {SETTINGS_CATEGORIES.map(({ id, panelId }) => (
        <div key={id} id={panelId} role="tabpanel" aria-labelledby={id} hidden={id !== category.id}>
          {panels[id]}
        </div>
      ))}
    </PageTemplate>
  )
}
