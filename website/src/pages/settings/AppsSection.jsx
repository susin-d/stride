import { SectionHeading } from '../../components/ui'
import { CalendarSection } from './CalendarSection'
import { GithubSection } from './GithubSection'
import { GmailSection } from './GmailSection'
import { GoogleChatSection } from './GoogleChatSection'
import { IcsCalendarSection } from './IcsCalendarSection'
import { McpSection } from './McpSection'
import { WorkspaceAppsSection } from './WorkspaceAppsSection'

export function AppsSection({
  user,
  onGoogleCalendarsChange,
  importedIcsCalendars,
  setImportedIcsCalendars,
  setImportedIcsEvents,
}) {
  return (
    <div className="setting-section" id="settings-apps">
      <SectionHeading
        title="Integrations"
        description="Connect Google Workspace, Calendars, Email Webhook, Google Chat, and GitHub to synchronize data across Stride."
      />

      <div className="apps-settings-stack">
        <WorkspaceAppsSection />
        <CalendarSection user={user} onGoogleCalendarsChange={onGoogleCalendarsChange} />
        <IcsCalendarSection
          importedIcsCalendars={importedIcsCalendars}
          setImportedIcsCalendars={setImportedIcsCalendars}
          setImportedIcsEvents={setImportedIcsEvents}
        />
        <GmailSection user={user} />
        <GoogleChatSection user={user} />
        <GithubSection user={user} />
        <McpSection />
      </div>
    </div>
  )
}
