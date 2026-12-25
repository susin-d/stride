import { useCallback, useEffect, useRef, useState } from 'react'
import { getStudioProject, openStudioPreview } from '../../../lib/studioApi'
import { loadFileTree } from '../../../lib/workspaceFilesApi'

/** A website or app with its files and preview. Loaded again when `change` is another one. */
export function useProjectPreview(id, change) {
  const [state, setState] = useState({ project: null, preview: null, files: [], loadCount: 0 })
  const [error, setError] = useState('')

  const latestLoadRef = useRef(0)

  const reload = useCallback(async () => {
    latestLoadRef.current += 1
    const load = latestLoadRef.current
    try {
      const [project, preview, nodes] = await Promise.all([getStudioProject(id), openStudioPreview(id), loadFileTree(id, { useCache: false })])
      // Eve wrote more files meanwhile, so a newer load is on its way
      if (load !== latestLoadRef.current) return
      const files = nodes.filter((node) => !node.is_directory).map((node) => node.path).sort()
      // The address stays the same, so the count tells the frame to load it again
      setState(({ loadCount }) => ({ project, preview, files, loadCount: loadCount + 1 }))
      setError('')
    } catch (loadError) {
      setError(loadError.message)
    }
  }, [id])

  useEffect(() => { reload() }, [reload, change])

  return { ...state, error, setError, reload }
}
