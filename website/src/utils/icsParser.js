import { calendarZones, parseIcsLine, parseLocalTime } from './icsTimezones'

/**
 * Utility function to parse iCalendar (.ics) format text into event objects.
 * Handles standard VEVENT blocks, summary, dtstart, dtend, description, location, uid, etc.
 */

function parseIcsDate({ params, value }, toUtc) {
  if (/^\d{8}$/.test(value)) {
    return { dateStr: `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6, 8)}`, allDay: true }
  }
  const isUtc = value.endsWith('Z')
  const local = parseLocalTime(value.replace(/Z$/, ''))
  if (local === null) return { dateStr: '', allDay: false }
  const timestamp = isUtc ? local : toUtc(local, params.TZID)
  if (timestamp !== null) return { dateStr: new Date(timestamp).toISOString(), allDay: false }
  // Names no zone: the time is meant wherever the user is, which is how text without an offset is read
  return { dateStr: new Date(local).toISOString().slice(0, 19), allDay: false }
}

function unescapeIcsText(text = '') {
  return text
    .replace(/\\,/g, ',')
    .replace(/\\;/g, ';')
    .replace(/\\n/gi, '\n')
    .replace(/\\\\/g, '\\')
}

export function parseIcsContent(icsData, calendarName = 'Imported Calendar', calendarId = `ics-${Date.now()}`) {
  // Unfold folded lines (lines starting with space or tab)
  const unfolded = icsData.replace(/\r\n[ \t]/g, '').replace(/\n[ \t]/g, '')
  const lines = unfolded.split(/\r?\n/)
  const toUtc = calendarZones(unfolded)
  
  const events = []
  let currentEvent = null

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed) continue

    if (trimmed.toUpperCase() === 'BEGIN:VEVENT') {
      currentEvent = {
        id: '',
        calendarId,
        calendarName,
        calendarColor: 'var(--text-muted)',
        title: '(Untitled event)',
        description: '',
        location: '',
        htmlLink: '',
        start: '',
        end: '',
        allDay: false,
      }
      continue
    }

    if (trimmed.toUpperCase() === 'END:VEVENT') {
      if (currentEvent && currentEvent.start) {
        if (!currentEvent.id) {
          currentEvent.id = `ics-event-${Math.random().toString(36).substring(2, 9)}`
        }
        if (!currentEvent.end) {
          currentEvent.end = currentEvent.start
        }
        events.push(currentEvent)
      }
      currentEvent = null
      continue
    }

    if (!currentEvent) continue

    const parsedLine = parseIcsLine(trimmed)
    if (!parsedLine) continue

    const { name } = parsedLine
    const value = unescapeIcsText(parsedLine.value)

    if (name === 'SUMMARY') {
      currentEvent.title = value || '(Untitled event)'
    } else if (name === 'DTSTART') {
      const { dateStr, allDay } = parseIcsDate(parsedLine, toUtc)
      currentEvent.start = dateStr
      currentEvent.allDay = allDay
    } else if (name === 'DTEND') {
      const { dateStr } = parseIcsDate(parsedLine, toUtc)
      currentEvent.end = dateStr
    } else if (name === 'DESCRIPTION') {
      currentEvent.description = value
    } else if (name === 'LOCATION') {
      currentEvent.location = value
    } else if (name === 'UID') {
      currentEvent.id = `${calendarId}:${value}`
    }
  }

  return {
    calendar: {
      id: calendarId,
      name: calendarName,
      color: 'var(--text-muted)',
      eventCount: events.length,
    },
    events,
  }
}
