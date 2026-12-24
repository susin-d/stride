/**
 * Time zones of calendar files: known names such as "Asia/Kolkata", or rules that the file itself defines.
 * Local times are handled as the UTC timestamp with the same clock reading.
 */

const MS_PER_MINUTE = 60_000
const DAYS_PER_WEEK = 7
const WEEKDAYS = ['SU', 'MO', 'TU', 'WE', 'TH', 'FR', 'SA']

/** NAME;PARAM=value:content, where a quoted parameter may contain a colon. */
export function parseIcsLine(line) {
  const match = /^((?:[^":]|"[^"]*")+):(.*)$/.exec(line)
  if (!match) return null
  const [name, ...parts] = match[1].split(';')
  const params = {}
  for (const part of parts) {
    const [key, ...value] = part.split('=')
    params[key.trim().toUpperCase()] = value.join('=').trim().replace(/^"|"$/g, '')
  }
  return { name: name.trim().toUpperCase(), params, value: match[2].trim() }
}

/** The clock reading of YYYYMMDDTHHMM[SS], or null. */
export function parseLocalTime(text) {
  const match = /^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)?$/.exec(text)
  if (!match) return null
  const [year, month, day, hour, minute, second = 0] = match.slice(1).map((part) => Number(part ?? 0))
  return new Date(0).setUTCFullYear(year, month - 1, day) + ((hour * 60 + minute) * 60 + second) * 1000
}

function knownZone(name) {
  // Some programs put a path in front, as in "/mozilla.org/20050126_1/Europe/Berlin"
  const parts = name.replace(/^\/+/, '').split('/')
  for (let start = 0; start < parts.length; start += 1) {
    try {
      return new Intl.DateTimeFormat('en-US', {
        timeZone: parts.slice(start).join('/'), hourCycle: 'h23',
        year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric',
      })
    } catch {
      // Not a zone name; try without the first part
    }
  }
  return null
}

function knownOffset(formatter, timestamp) {
  const parts = Object.fromEntries(formatter.formatToParts(timestamp).map(({ type, value }) => [type, Number(value)]))
  return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second) - timestamp
}

function knownToUtc(formatter, local) {
  // The offset depends on the moment that is looked for, so the first result is only near it
  const near = local - knownOffset(formatter, local)
  return local - knownOffset(formatter, near)
}

function parseOffset(text) {
  const match = /^([+-])(\d\d)(\d\d)/.exec(text ?? '')
  return match && (match[1] === '-' ? -1 : 1) * (Number(match[2]) * 60 + Number(match[3])) * MS_PER_MINUTE
}

function parseObservance(kind, body) {
  const fields = Object.fromEntries(
    body.split(/\r?\n/).map(parseIcsLine).filter(Boolean).map(({ name, value }) => [name, value]),
  )
  const rule = Object.fromEntries((fields.RRULE ?? '').toUpperCase().split(';').map((part) => part.split('=')))
  return {
    isStandard: kind === 'STANDARD',
    firstStart: parseLocalTime(fields.DTSTART ?? ''),
    offset: parseOffset(fields.TZOFFSETTO),
    rule: fields.RRULE ? rule : null,
  }
}

/** When standard or daylight saving time begins in a year, or null. */
function startInYear({ firstStart, rule }, year) {
  const first = new Date(firstStart)
  if (year < first.getUTCFullYear() || (!rule && year !== first.getUTCFullYear())) return null
  if (rule?.UNTIL && year > Number(rule.UNTIL.slice(0, 4))) return null
  const month = rule?.BYMONTH ? Number(rule.BYMONTH) - 1 : first.getUTCMonth()
  const weekday = /^([+-]?\d)(SU|MO|TU|WE|TH|FR|SA)$/.exec(rule?.BYDAY ?? '')
  let day = first.getUTCDate()
  if (weekday) {
    const firstWeekday = new Date(Date.UTC(year, month, 1)).getUTCDay()
    const dayCount = new Date(Date.UTC(year, month + 1, 0)).getUTCDate()
    const days = []
    const earliest = 1 + ((WEEKDAYS.indexOf(weekday[2]) - firstWeekday + DAYS_PER_WEEK) % DAYS_PER_WEEK)
    for (let next = earliest; next <= dayCount; next += DAYS_PER_WEEK) days.push(next)
    const position = Number(weekday[1])
    day = days.at(position > 0 ? position - 1 : position)
  }
  return Date.UTC(year, month, day, first.getUTCHours(), first.getUTCMinutes())
}

function definedOffset(observances, local) {
  const year = new Date(local).getUTCFullYear()
  const latest = (starts) => starts
    .filter(({ start }) => start !== null && start <= local)
    .sort((a, b) => b.start - a.start)[0]
  const current = latest(observances.flatMap((observance) => (
    [year - 1, year].map((each) => ({ start: startInYear(observance, each), offset: observance.offset }))
  )))
    // Rules without repetition began long ago; the latest one still applies
    ?? latest(observances.map(({ firstStart, offset }) => ({ start: firstStart, offset })))
    ?? observances.find(({ isStandard }) => isStandard)
    ?? observances[0]
  return current.offset
}

/** Returns a function giving the UTC timestamp of a local time, or null when its zone is not known. */
export function calendarZones(unfoldedIcs) {
  const defined = new Map()
  for (const [, definition] of unfoldedIcs.matchAll(/BEGIN:VTIMEZONE([\s\S]*?)END:VTIMEZONE/g)) {
    const name = definition.split(/\r?\n/).map(parseIcsLine).find((line) => line?.name === 'TZID')?.value
    const observances = [...definition.matchAll(/BEGIN:(STANDARD|DAYLIGHT)([\s\S]*?)END:\1/g)]
      .map(([, kind, body]) => parseObservance(kind, body))
      .filter(({ firstStart, offset }) => firstStart !== null && offset !== null)
    if (observances.length) defined.set(name, observances)
  }
  return (local, zoneName) => {
    if (!zoneName) return null
    const formatter = knownZone(zoneName)
    if (formatter) return knownToUtc(formatter, local)
    return defined.has(zoneName) ? local - definedOffset(defined.get(zoneName), local) : null
  }
}
