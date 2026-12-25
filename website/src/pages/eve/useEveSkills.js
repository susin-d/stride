import { useCallback, useEffect, useState } from 'react'
import { deleteEveSkill, installEveSkill, loadEveSkills, saveEveSkill, setEveSkillEnabled } from '../../lib/eveSkillsApi'

export function useEveSkills() {
  const [skills, setSkills] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    try {
      setSkills(await loadEveSkills())
      setError('')
    } catch (loadError) {
      setError(loadError.message)
    } finally {
      setIsLoading(false)
    }
  }, [])
  useEffect(() => { reload() }, [reload])

  const toggle = async (skill) => {
    const setEnabled = (enabled) => setSkills((current) => current.map((item) => (item.id === skill.id ? { ...item, enabled } : item)))
    setEnabled(!skill.enabled)
    try {
      await setEveSkillEnabled(skill.id, !skill.enabled)
      setError('')
    } catch (toggleError) {
      setEnabled(skill.enabled)
      setError(toggleError.message)
    }
  }

  const save = async (values) => {
    await saveEveSkill(values)
    await reload()
  }

  const install = async (payload) => {
    await installEveSkill(payload)
    await reload()
  }

  const remove = async (skill) => {
    await deleteEveSkill(skill.id)
    await reload()
  }

  return { skills, isLoading, error, toggle, save, install, remove }
}
