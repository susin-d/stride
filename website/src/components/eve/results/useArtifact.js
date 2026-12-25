import { useCallback, useEffect, useState } from 'react'
import { getArtifact, restoreArtifactVersion, updateArtifact } from '../../../lib/eveArtifactsApi'

/** One document or presentation. It is loaded again when Eve saves a newer version. */
export function useArtifact(id, latestVersion) {
  const [artifact, setArtifact] = useState(null)
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  useEffect(() => {
    let isCurrent = true
    getArtifact(id)
      .then((loaded) => {
        if (!isCurrent) return
        setArtifact(loaded)
        setError('')
      })
      .catch((loadError) => { if (isCurrent) setError(loadError.message) })
    return () => { isCurrent = false }
  }, [id, latestVersion])

  /** Returns whether the change was saved. */
  const change = useCallback(async (request) => {
    setIsSaving(true)
    setError('')
    try {
      setArtifact(await request)
      return true
    } catch (changeError) {
      setError(changeError.message)
      return false
    } finally {
      setIsSaving(false)
    }
  }, [])

  const save = (changes, baseVersion) => change(updateArtifact(id, { ...changes, baseVersion }))
  const restore = (version) => change(restoreArtifactVersion(id, version))

  return { artifact, error, setError, isSaving, save, restore }
}
