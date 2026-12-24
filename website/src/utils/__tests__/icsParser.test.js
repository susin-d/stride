import { describe, expect, it } from 'vitest'
import { parseIcsContent } from '../icsParser'

const CUSTOM_EASTERN = `BEGIN:VTIMEZONE
TZID:Custom Eastern
BEGIN:STANDARD
DTSTART:16010101T020000
TZOFFSETFROM:-0400
TZOFFSETTO:-0500
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=1SU;BYMONTH=11
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:16010101T020000
TZOFFSETFROM:-0500
TZOFFSETTO:-0400
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=2SU;BYMONTH=3
END:DAYLIGHT
END:VTIMEZONE
BEGIN:VTIMEZONE
TZID:(UTC+05:30) Chennai, Kolkata
BEGIN:STANDARD
DTSTART:16010101T000000
TZOFFSETFROM:+0530
TZOFFSETTO:+0530
END:STANDARD
END:VTIMEZONE
`

function readStart(start) {
  const ics = `BEGIN:VCALENDAR\n${CUSTOM_EASTERN}BEGIN:VEVENT\nUID:1\nSUMMARY:Class\nDTSTART${start}\nEND:VEVENT\nEND:VCALENDAR`
  const { start: read, allDay } = parseIcsContent(ics).events[0]
  return { start: read, allDay }
}

describe('imported calendar files', () => {
  it.each([
    [':20260115T100000Z', '2026-01-15T10:00:00.000Z'],
    [';TZID=Asia/Kolkata:20260115T100000', '2026-01-15T04:30:00.000Z'],
    [';TZID=America/New_York:20260115T100000', '2026-01-15T15:00:00.000Z'],
    [';TZID=America/New_York:20260715T100000', '2026-07-15T14:00:00.000Z'],
    [';TZID=/mozilla.org/20050126_1/Europe/Berlin:20260115T100000', '2026-01-15T09:00:00.000Z'],
    [';TZID="(UTC+05:30) Chennai, Kolkata":20260115T100000', '2026-01-15T04:30:00.000Z'],
    [';TZID=Custom Eastern:20260307T100000', '2026-03-07T15:00:00.000Z'],
    [';TZID=Custom Eastern:20260309T100000', '2026-03-09T14:00:00.000Z'],
    [';TZID=Custom Eastern:20261102T100000', '2026-11-02T15:00:00.000Z'],
  ])('reads DTSTART%s in its zone', (start, expected) => {
    expect(readStart(start)).toEqual({ start: expected, allDay: false })
  })

  it('leaves times without a zone to the browser', () => {
    expect(readStart(':20260115T100000').start).toBe('2026-01-15T10:00:00')
    expect(readStart(';TZID=Nobody Knows:20260115T100000').start).toBe('2026-01-15T10:00:00')
  })

  it('reads whole days', () => {
    expect(readStart(';VALUE=DATE:20260115')).toEqual({ start: '2026-01-15', allDay: true })
  })
})
