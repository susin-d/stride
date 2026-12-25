import { useEffect } from 'react'
import { fetchBootstrap } from '../lib/bootstrapApi'
import { saveTimezoneIfUnset } from '../lib/schedulerApi'
import { TIMEZONE_SYNCED_PREFIX } from '../lib/storageKeys'
import { browserTimezone } from '../utils/timezones'

/** Tells the server the user's time zone the first time they open the app. */
export function useSavedTimezone(user) {
  useEffect(() => {
    if (!user?.uid) return
    const key = `${TIMEZONE_SYNCED_PREFIX}${user.uid}`
    try {
      if (localStorage.getItem(key) === '1') return
    } catch {
      // ignore storage errors
    }

    let cancelled = false
    const sync = async () => {
      try {
        const boot = await fetchBootstrap()
        if (cancelled) return
        if (boot?.scheduler_timezone) {
          try { localStorage.setItem(key, '1') } catch { /* ignore */ }
          return
        }
      } catch {
        // Fallback to direct check below if bootstrap is unavailable
      }
      if (cancelled) return
      await saveTimezoneIfUnset(browserTimezone())
      try { localStorage.setItem(key, '1') } catch { /* ignore */ }
    }

    sync().catch((error) => console.warn('Could not save the time zone; the next visit tries again.', error))
    return () => { cancelled = true }
  }, [user?.uid])
}
