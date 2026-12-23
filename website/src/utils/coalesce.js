/**
 * Wrap a loader so that calls during a load cause one more load after it, instead of
 * settling for data that was read before the call. The promise ends with fresh data.
 */
export function coalesce(load) {
  let running = null
  let again = false

  const run = async () => {
    try {
      while (again) {
        again = false
        await load()
      }
    } finally {
      running = null
    }
  }

  return () => {
    again = true
    running ??= run()
    return running
  }
}
