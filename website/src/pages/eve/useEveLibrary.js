import { useCallback, useEffect, useRef, useState } from 'react'
import { loadAiModels, saveAiModelPreference } from '../../lib/aiModelsApi'
import {
  createEveMemory,
  deleteEveMemory,
  deleteEveSession,
  listEveMemories,
  listEveSessions,
  updateEveSession,
} from '../../lib/eveApi'

const DEFAULT_MODEL = { provider: 'openrouter', model: 'openrouter/free', label: 'Free Models Router' }

export function useEveLibrary({ activeTab = 'chat', notifyError, onActiveSessionDeleted }) {
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [memories, setMemories] = useState([])
  const [memoryDraft, setMemoryDraft] = useState('')
  const [isAddingMemory, setIsAddingMemory] = useState(false)
  const [isLoadingSidebar, setIsLoadingSidebar] = useState(false)
  const [aiProviders, setAiProviders] = useState([])
  const [activeModel, setActiveModel] = useState(DEFAULT_MODEL)
  const loadedTabsRef = useRef({ models: false, sessions: false, memories: false })

  const refreshModels = useCallback(async () => {
    try {
      const modelsData = await loadAiModels().catch(() => null)
      loadedTabsRef.current.models = true
      if (modelsData?.providers) {
        const available = modelsData.providers.filter((p) => p.available)
        setAiProviders(available)
        const pref = modelsData.preference
        const selectedProv = available.find((p) => p.id === (pref?.provider || '')) || available[0]
        if (selectedProv) {
          const modelObj = selectedProv.models?.find((m) => m.id === (pref?.model || '')) || selectedProv.models?.[0]
          setActiveModel({
            provider: selectedProv.id,
            model: modelObj?.id || pref?.model || selectedProv.default_model || 'openrouter/free',
            label: modelObj?.label || modelObj?.id || 'Free Models Router',
          })
        }
      }
    } catch (err) {
      console.warn('Could not load AI models:', err)
    }
  }, [])

  const refreshSessions = useCallback(async () => {
    setIsLoadingSidebar(true)
    try {
      const sessionData = await listEveSessions().catch(() => ({ sessions: [] }))
      setSessions(sessionData.sessions ?? [])
      loadedTabsRef.current.sessions = true
    } catch (sidebarError) {
      notifyError?.(sidebarError.message || 'Could not load Eve sessions.')
    } finally {
      setIsLoadingSidebar(false)
    }
  }, [notifyError])

  const refreshMemories = useCallback(async () => {
    setIsLoadingSidebar(true)
    try {
      const memoryData = await listEveMemories().catch(() => ({ memories: [] }))
      setMemories(memoryData.memories ?? [])
      loadedTabsRef.current.memories = true
    } catch (sidebarError) {
      notifyError?.(sidebarError.message || 'Could not load Eve memory.')
    } finally {
      setIsLoadingSidebar(false)
    }
  }, [notifyError])

  // Called by useEveChat on mount / after a chat turn: always ensure models are loaded,
  // and only refresh sessions/memories if those tabs have been opened.
  const refreshSidebar = useCallback(async () => {
    const tasks = [refreshModels()]
    if (loadedTabsRef.current.sessions || activeTab === 'sessions') tasks.push(refreshSessions())
    if (loadedTabsRef.current.memories || activeTab === 'memory') tasks.push(refreshMemories())
    await Promise.all(tasks)
  }, [activeTab, refreshModels, refreshSessions, refreshMemories])

  // Lazy-load sessions or memories only when the user actually opens those tabs.
  useEffect(() => {
    if (activeTab === 'sessions' && !loadedTabsRef.current.sessions) {
      void refreshSessions()
    } else if (activeTab === 'memory' && !loadedTabsRef.current.memories) {
      void refreshMemories()
    }
  }, [activeTab, refreshSessions, refreshMemories])

  const handleSelectAiModel = async (providerId, modelId, modelLabel) => {
    setActiveModel({ provider: providerId, model: modelId, label: modelLabel })
    try {
      await saveAiModelPreference({ provider: providerId, model: modelId })
    } catch (err) {
      console.warn('Could not save model preference:', err)
    }
  }

  const removeSession = async (sessionId) => {
    try {
      await deleteEveSession(sessionId)
      if (activeSessionId === sessionId) onActiveSessionDeleted?.()
      await refreshSessions()
    } catch (sessionError) {
      notifyError?.(sessionError.message || 'Could not delete that Eve session.')
    }
  }

  const changeSession = async (sessionId, changes) => {
    try {
      await updateEveSession(sessionId, changes)
      await refreshSessions()
    } catch (sessionError) {
      notifyError?.(sessionError.message || 'Could not change that chat.')
    }
  }

  const addMemory = async (e) => {
    e.preventDefault()
    const content = memoryDraft.trim()
    if (!content || isAddingMemory) return
    setIsAddingMemory(true)
    notifyError?.('')
    try {
      const memoryData = await createEveMemory(content)
      setMemories(memoryData.memories ?? [])
      setMemoryDraft('')
    } catch (memoryError) {
      notifyError?.(memoryError.message || 'Could not save that memory.')
    } finally {
      setIsAddingMemory(false)
    }
  }

  const removeMemory = async (memoryId) => {
    try {
      await deleteEveMemory(memoryId)
      setMemories((current) => current.filter((memory) => memory.id !== memoryId))
    } catch (memoryError) {
      notifyError?.(memoryError.message || 'Could not delete that memory.')
    }
  }

  return {
    sessions,
    activeSessionId,
    setActiveSessionId,
    memories,
    memoryDraft,
    setMemoryDraft,
    isAddingMemory,
    isLoadingSidebar,
    aiProviders,
    activeModel,
    refreshSidebar,
    handleSelectAiModel,
    removeSession,
    changeSession,
    addMemory,
    removeMemory,
  }
}
