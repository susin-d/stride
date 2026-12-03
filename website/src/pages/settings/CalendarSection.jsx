import { useEffect, useState } from 'react'
import { CalendarDays, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { ConfirmDialog, SettingsCard } from '../../components/ui'
import {
  beginGoogleCalendarOAuth,
  loadGoogleCalendarData,
  removeGoogleCalendarAccount,
} from '../../lib/googleCalendar'
import { formatMessage } from '../../lib/messages'
import { settingsMessages as messages } from './settingsMessages'

export function CalendarSection({ user, onGoogleCalendarsChange }) {
  const [calendarConnections, setCalendarConnections] = useState([])
  const [calendarBusy, setCalendarBusy] = useState(false)
  const [calendarMessage, setCalendarMessage] = useState('')
  const [manage, setManage] = useState(false)
  const [removeRequested, setRemoveRequested] = useState(null)

  useEffect(() => {
    let active = true
    const searchParams = new URLSearchParams(window.location.search)
    const result = searchParams.get('calendar')
    const reason = searchParams.get('reason')
    if (result) {
      setCalendarMessage(
        result === 'connected'
          ? 'Google Calendar connected successfully.'
          : `Google Calendar connection failed: ${reason || 'OAuth authorization failed'}`,
      )
      window.history.replaceState({}, '', window.location.pathname)
    }
    loadGoogleCalendarData()
      .then((data) => {
        if (!active) return
        setCalendarConnections(data.connections)
        onGoogleCalendarsChange(data.events)
      })
      .catch((error) => {
        if (active) setCalendarMessage(error.message)
      })
    return () => {
      active = false
    }
  }, [user?.uid, onGoogleCalendarsChange])

  const addGoogleCalendarAccount = async () => {
    setCalendarBusy(true)
    setCalendarMessage('')
    try {
      await beginGoogleCalendarOAuth()
      const data = await loadGoogleCalendarData()
      setCalendarConnections(data.connections)
      onGoogleCalendarsChange(data.events)
    } catch (error) {
      setCalendarMessage(error.message || 'Google Calendar could not be connected.')
    } finally {
      setCalendarBusy(false)
    }
  }

  const refreshCalendars = async () => {
    setCalendarBusy(true)
    setCalendarMessage('')
    try {
      const result = await loadGoogleCalendarData()
      setCalendarConnections(result.connections)
      onGoogleCalendarsChange(result.events)
      setCalendarMessage('Calendar events refreshed.')
    } catch (error) {
      setCalendarMessage(error.message)
    } finally {
      setCalendarBusy(false)
    }
  }

  const removeCalendarAccount = async (connection) => {
    setCalendarBusy(true)
    setCalendarMessage('')
    try {
      await removeGoogleCalendarAccount(connection.id)
      setCalendarConnections((current) => current.filter(({ id }) => id !== connection.id))
      try {
        const result = await loadGoogleCalendarData()
        setCalendarConnections(result.connections)
        onGoogleCalendarsChange(result.events)
      } catch (error) {
        console.warn('Could not refresh calendar events after disconnecting.', error)
      }
      setCalendarMessage(`${connection.email} disconnected.`)
      setRemoveRequested(null)
    } finally {
      setCalendarBusy(false)
    }
  }

  return (
    <>
      <SettingsCard
        className="google-calendar-settings-card"
        icon={<CalendarDays size={19} />}
        title="Google Calendar"
        description="Combine calendars from multiple Google accounts"
        action={
          calendarConnections.length > 0 ? (
            <button type="button" className="secondary-button" aria-expanded={manage} aria-controls="settings-calendar-accounts" onClick={() => setManage((current) => !current)}>
              {formatMessage(messages.manageAccounts)}
            </button>
          ) : (
            <button type="button" className="primary-button" onClick={addGoogleCalendarAccount} disabled={calendarBusy}>
              {calendarBusy ? 'Connecting…' : 'Connect Google Calendar'}
            </button>
          )
        }
      >

        <p role="status">{calendarConnections.length ? formatMessage(messages.connectedCount, { count: new Intl.NumberFormat().format(calendarConnections.length) }) : ''}</p>
        <div className="google-calendar-settings-body" id="settings-calendar-accounts" hidden={calendarConnections.length > 0 && !manage}>
          <p>Read calendars and events. Calendar write access is requested only when configured.</p>
          {calendarConnections.length ? (
            <>
              <div className="google-calendar-account-list">
                {calendarConnections.map((connection) => (
                  <div className="google-calendar-account" key={connection.email}>
                    <span className="google-calendar-avatar">
                      {connection.picture ? (
                        <img src={connection.picture} alt="" />
                      ) : (
                        connection.name[0]?.toUpperCase()
                      )}
                    </span>
                    <div>
                      <strong>{connection.name}</strong>
                      <small>
                        {connection.email} · {connection.calendars.length}{' '}
                        {connection.calendars.length === 1
                          ? 'calendar'
                          : 'calendars'}
                      </small>
                      <div className="google-calendar-chips">
                        {connection.calendars.slice(0, 4).map((calendar) => (
                          <span key={calendar.id}>
                            <i style={{ background: calendar.color }} />
                            {calendar.name}
                          </span>
                        ))}
                        {connection.calendars.length > 4 && (
                          <span>+{connection.calendars.length - 4} more</span>
                        )}
                      </div>
                    </div>
                    <button
                      className="google-calendar-remove"
                      onClick={() => setRemoveRequested(connection)}
                      aria-label={`Disconnect ${connection.email}`}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}
              </div>
              <div className="google-calendar-actions">
                <button className="google-calendar-refresh" onClick={refreshCalendars} disabled={calendarBusy}>
                  <RefreshCw size={14} />
                  Refresh all calendars
                </button>
                <button className="google-calendar-add-account" onClick={addGoogleCalendarAccount} disabled={calendarBusy}>
                  <Plus size={14} />
                  Add another account
                </button>
              </div>
            </>
          ) : (
            <p className="google-calendar-empty">
              Add a Google account to import its visible calendars. Add
              another account to merge both into the Stride calendar.
            </p>
          )}
          {calendarMessage && <strong role="status">{calendarMessage}</strong>}
        </div>
      </SettingsCard>

      <ConfirmDialog
        isOpen={Boolean(removeRequested)}
        title="Disconnect integration?"
        message={removeRequested?.email
          ? `Disconnect ${removeRequested.email} from Stride? You can reconnect it later.`
          : 'Disconnect this integration from Stride? You can reconnect it later.'}
        confirmLabel="Disconnect"
        onCancel={() => setRemoveRequested(null)}
        onConfirm={() => removeCalendarAccount(removeRequested)}
      />
    </>
  )
}
