export function browserTimezone() {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
}

/** The value of a datetime-local field, which has no zone: `toISOString` would show UTC and save it as local time. */
export function toLocalInput(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** All time zones by name, with the given one included even when the browser lists it under a newer name. */
export function timezoneOptions(selected) {
  const names = new Set([...Intl.supportedValuesOf('timeZone'), 'UTC', selected])
  return [...names].filter(Boolean).sort()
}
