import { useCallback, useEffect, useState } from 'react'
import { deleteMilestone, loadMilestones, restoreMilestone, saveMilestone } from '../../lib/milestonesApi'

export function useMilestones() {
  const [milestones, setMilestones] = useState([])
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const refresh = async () => {
      try {
        const records = await loadMilestones()
        if (!active) return
        setMilestones(records)
        setLoaded(true)
        setError('')
      } catch (failure) {
        if (active) setError(failure.message)
      }
    }
    void refresh()
    window.addEventListener('stride:sync-invalidate', refresh)
    return () => {
      active = false
      window.removeEventListener('stride:sync-invalidate', refresh)
    }
  }, [])

  const upsert = useCallback((saved) => {
    setMilestones((current) =>
      current.some((item) => item.id === saved.id)
        ? current.map((item) => (item.id === saved.id ? saved : item))
        : [saved, ...current],
    )
  }, [])

  const save = async (values) => upsert(await saveMilestone(values))
  const restore = async (id) => upsert(await restoreMilestone(id))
  const remove = async (id) => {
    await deleteMilestone(id)
    setMilestones((current) => current.filter((item) => item.id !== id))
  }

  return { milestones, loaded, error, clearError: () => setError(''), save, remove, restore }
}
