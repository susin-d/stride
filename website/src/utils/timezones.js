export function browserTimezone() {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
}

/** All time zones by name, with the given one included even when the browser lists it under a newer name. */
export function timezoneOptions(selected) {
  const names = new Set([...Intl.supportedValuesOf('timeZone'), 'UTC', selected])
  return [...names].filter(Boolean).sort()
}
