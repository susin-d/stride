import { useEffect } from 'react'
import { saveTimezoneIfUnset } from '../lib/schedulerApi'
import { browserTimezone } from '../utils/timezones'

/** Tells the server the user's time zone the first time they open the app. */
export function useSavedTimezone(user) {
  useEffect(() => {
    if (!user?.uid) return
    saveTimezoneIfUnset(browserTimezone())
      .catch((error) => console.warn('Could not save the time zone; the next visit tries again.', error))
  }, [user?.uid])
}
