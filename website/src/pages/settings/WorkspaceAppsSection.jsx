import { useEffect, useState } from 'react'
import { Contact, ExternalLink, FileText, HardDrive, Presentation, Sheet } from 'lucide-react'
import { ConfirmDialog, SettingsCard } from '../../components/ui'
import {
  beginGoogleDriveOAuth,
  disconnectGoogleDrive,
  getGoogleDriveStatus,
} from '../../lib/googleDriveApi'
import { formatMessage } from '../../lib/messages'
import { settingsMessages as messages } from './settingsMessages'

const workspaceApps = [
  {
    id: 'drive',
    name: 'Google Drive',
    description: 'Upload and import your files.',
    url: 'https://drive.google.com',
    icon: HardDrive,
  },
  {
    id: 'docs',
    name: 'Google Docs',
    description: 'Create and manage documents.',
    url: 'https://docs.google.com',
    icon: FileText,
  },
  {
    id: 'sheets',
    name: 'Google Sheets',
    description: 'Open your spreadsheets.',
    url: 'https://sheets.google.com',
    icon: Sheet,
  },
  {
    id: 'slides',
    name: 'Google Slides',
    description: 'Open your presentations.',
    url: 'https://slides.google.com',
    icon: Presentation,
  },
  {
    id: 'contacts',
    name: 'Google Contacts',
    description: 'Sync and manage your address book.',
    url: 'https://contacts.google.com',
    icon: Contact,
  },
]

export function WorkspaceAppsSection() {
  const [connection, setConnection] = useState(null)
  const [manage, setManage] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [connectionError, setConnectionError] = useState('')
  const [confirmDisconnect, setConfirmDisconnect] = useState(false)

  useEffect(() => {
    let active = true
    const searchParams = new URLSearchParams(window.location.search)
    const result = searchParams.get('drive')
    const reason = searchParams.get('reason')
    if (result === 'error') {
      setConnectionError(`Google Drive connection failed: ${reason || 'OAuth authorization failed'}`)
    }
    if (result) {
      window.history.replaceState({}, '', window.location.pathname)
    }
    getGoogleDriveStatus()
      .then(({ account }) => {
        if (active) setConnection(account)
      })
      .catch((error) => {
        if (active) setConnectionError(error.message)
      })
    return () => {
      active = false
    }
  }, [])

  const connectWorkspace = async () => {
    setConnecting(true)
    setConnectionError('')
    try {
      await beginGoogleDriveOAuth()
      const { account } = await getGoogleDriveStatus()
      setConnection(account)
    } catch (error) {
      setConnectionError(error.message || 'Google Workspace could not be connected.')
    } finally {
      setConnecting(false)
    }
  }

  return (
    <>
      <SettingsCard
        icon="G"
        title="Google Workspace"
        description="Drive, Docs, Sheets, and Slides"
        action={connection ? (
          <button type="button" className="secondary-button" aria-expanded={manage} aria-controls="settings-workspace-connection" onClick={() => setManage((current) => !current)}>{formatMessage(messages.manageConnection)}</button>
        ) : (
          <button type="button" className="primary-button" onClick={connectWorkspace} disabled={connecting}>{connecting ? 'Connecting…' : 'Connect Google Workspace'}</button>
        )}
      >

        {connectionError && (
          <p className="workspace-connection-error" role="alert">
            {connectionError}
          </p>
        )}

        <div className="workspace-app-list">
          {workspaceApps.map((app) => {
            const Icon = app.icon
            return (
              <a
                href={app.url}
                target="_blank"
                rel="noreferrer"
                key={app.id}
              >
                <span><Icon size={17} /></span>
                <div>
                  <strong>{app.name}</strong>
                  <small>{app.description}</small>
                </div>
                <ExternalLink size={15} />
              </a>
            )
          })}
        </div>
        {connection && (
          <>
            <p>Connected as {connection.email}</p>
            <div id="settings-workspace-connection" hidden={!manage}>
              <p>Stride uses Google Drive access to list and import files from this account.</p>
              <button type="button" className="secondary-button" onClick={() => setConfirmDisconnect(true)}>Disconnect Google Workspace</button>
            </div>
          </>
        )}
      </SettingsCard>

      <ConfirmDialog
        isOpen={confirmDisconnect}
        title="Disconnect integration?"
        message={`Disconnect Google Workspace for ${connection?.email}? Stride will stop accessing this Drive account.`}
        confirmLabel="Disconnect"
        onCancel={() => setConfirmDisconnect(false)}
        onConfirm={async () => {
          await disconnectGoogleDrive()
          setConnection(null)
          setConfirmDisconnect(false)
        }}
      />
    </>
  )
}
