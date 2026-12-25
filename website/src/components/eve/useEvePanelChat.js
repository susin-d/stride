import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createEveSession,
  deleteEveSession,
  getEveSession,
  listEveSessions,
  sendEveMessage,
  streamEveMessage,
} from '../../lib/eveApi'
import { buildApiMessages, toVisibleMessages } from '../../utils/eveMessages'
import { previewFor } from '../../utils/evePreview'
import { dispatchEveActions } from '../../utils/eveActions'
import { imageFileToAttachment } from '../../utils/imageAttachments'

const FILE_TOOLS = ['write_workspace_file', 'delete_workspace_file', 'run_workspace_command']

/** Conversations of the Eve side panel: saved sessions, the answer being streamed and queued prompts. */
export function useEvePanelChat({ isOpen = true, onNavigate, onWorkspaceChanged, callCenter, pageContext = null }) {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [attachments, setAttachments] = useState([])
  const [activeSkillId, setActiveSkillId] = useState(null)
  const [contextEnabled, setContextEnabled] = useState(true)
  const [error, setError] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [thinkingText, setThinkingText] = useState('')
  const [steps, setSteps] = useState([])
  const [selectedModel, setSelectedModel] = useState(null)
  const [sessions, setSessions] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [isOpening, setIsOpening] = useState(false)
  const [isLoadingSessions, setIsLoadingSessions] = useState(false)
  const [sessionToDelete, setSessionToDelete] = useState(null)
  const [promptQueue, setPromptQueue] = useState([])
  const abortRef = useRef(null)
  const shownConversation = useRef(0)

  /* Marks that another conversation is on screen now. The returned check tells an answer that took
     long whether its conversation is still the one shown. */
  const showConversation = useCallback(() => {
    shownConversation.current += 1
    const mine = shownConversation.current
    setIsOpening(false)
    return () => mine === shownConversation.current
  }, [])

  const openSession = useCallback(async (sessionId) => {
    const isCurrent = showConversation()
    setIsOpening(true)
    setError('')
    setActiveSessionId(sessionId)
    setMessages([])
    try {
      const { session } = await getEveSession(sessionId)
      if (isCurrent()) setMessages(toVisibleMessages(session.messages))
    } catch (requestError) {
      if (!isCurrent()) return
      // Without its messages the conversation could only be continued as if it were empty
      setActiveSessionId(null)
      setError(requestError.message)
    } finally {
      if (isCurrent()) setIsOpening(false)
    }
  }, [showConversation])

  /* Load saved sessions on mount for the session picker, starting on a fresh chat. */
  useEffect(() => {
    let cancelled = false
    setIsLoadingSessions(true)
    setError('')
    listEveSessions()
      .then(({ sessions: savedSessions }) => {
        if (cancelled) return
        setSessions((current) => [
          ...current,
          ...savedSessions.filter((saved) => !current.some((session) => session.id === saved.id)),
        ])
      })
      .catch((loadError) => {
        if (!cancelled) setError(loadError.message)
      })
      .finally(() => {
        if (!cancelled) setIsLoadingSessions(false)
      })

    return () => { cancelled = true }
  }, [])

  /* Reset to a fresh chat whenever the panel/overlay is reopened (unless Eve is mid-reply). */
  const wasOpenRef = useRef(isOpen)
  const isSendingRef = useRef(isSending)
  isSendingRef.current = isSending
  useEffect(() => {
    const reopened = isOpen && !wasOpenRef.current
    wasOpenRef.current = isOpen
    if (!reopened || isSendingRef.current) return
    showConversation()
    setError('')
    setActiveSessionId(null)
    setMessages([])
    setDraft('')
    setAttachments([])
    setPromptQueue([])
  }, [isOpen, showConversation])

  /* ── Session management ── */
  const startNewChat = () => {
    if (isSending) return
    showConversation()
    setError('')
    setActiveSessionId(null)
    setMessages([])
    setDraft('')
    setAttachments([])
    setPromptQueue([])
  }

  const selectSession = async (sessionId) => {
    if (sessionId === activeSessionId || isSending) return
    setDraft('')
    setPromptQueue([])
    await openSession(sessionId)
  }

  const confirmDeleteSession = async () => {
    const sessionId = sessionToDelete?.id
    setSessionToDelete(null)
    if (!sessionId) return
    try {
      await deleteEveSession(sessionId)
    } catch (requestError) {
      setError(requestError.message)
      return
    }
    const remaining = sessions.filter((session) => session.id !== sessionId)
    setSessions(remaining)
    if (sessionId !== activeSessionId) return
    showConversation()
    setActiveSessionId(null)
    setMessages([])
  }

  const reply = async (content) => {
    // Until its messages are here, nothing can be added to the conversation
    if (!content || isOpening) return
    if (isSending) {
      setPromptQueue((current) => [...current, content])
      setDraft('')
      return
    }
    setError('')
    setIsSending(true)
    try {
      await sendPrompt(content, messages, activeSessionId)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSending(false)
    }
  }

  const addImages = async (files) => {
    const list = Array.from(files || []).filter((f) => String(f?.type || '').startsWith('image/'))
    if (!list.length) return
    const converted = (await Promise.all(list.slice(0, 4).map(imageFileToAttachment))).filter(Boolean)
    if (converted.length) {
      setAttachments((current) => [...current, ...converted].slice(0, 4))
    }
  }

  const removeAttachment = (index) => {
    setAttachments((current) => current.filter((_, i) => i !== index))
  }

  const toggleSkill = (skillId) => {
    setActiveSkillId((current) => (current === skillId ? null : skillId))
  }

  const toggleContext = () => setContextEnabled((current) => !current)

  const handleSubmit = (event) => {
    event.preventDefault()
    const trimmed = draft.trim()
    if (!trimmed && !attachments.length) return undefined
    return reply(trimmed || 'Describe this image.')
  }

  const stopGenerating = () => {
    abortRef.current?.abort()
  }

  const sendPrompt = async (content, baseMessages, sessionIdOverride = null) => {
    const trimmed = typeof content === 'string' ? content.trim() : content
    if (!trimmed) return { messages: baseMessages, sessionId: sessionIdOverride }
    const sanitizedBase = Array.isArray(baseMessages)
      ? baseMessages.filter((m) => typeof m.content === 'string' && m.content.trim().length > 0)
      : baseMessages
    showConversation()
    const pendingAttachments = attachments
    const nextUserMsg = {
      role: 'user',
      content: trimmed,
      ...(pendingAttachments.length ? { attachments: pendingAttachments } : {}),
    }
    const nextMessages = [...sanitizedBase, nextUserMsg]
    setMessages(nextMessages)
    setDraft('')
    setAttachments([])
    setError('')
    setStreamText('')
    setThinkingText('')
    setSteps([])

    let nextSessionId = sessionIdOverride
    let sessionTitle = sessions.find((session) => session.id === nextSessionId)?.title ?? 'New chat'
    if (!nextSessionId) {
      const created = await createEveSession(nextMessages)
      nextSessionId = created.session.id
      sessionTitle = created.session.title
      setActiveSessionId(nextSessionId)
      setSessions((current) => [
        { id: nextSessionId, title: sessionTitle, updated_at: created.session.updated_at, preview: previewFor(nextMessages) },
        ...current,
      ])
    }

    const apiMessages = buildApiMessages(nextMessages)

    const controller = new AbortController()
    abortRef.current = controller
    let receivedText = ''
    let donePayload = null
    let fallbackToRest = false
    const touchedTools = new Set()
    let turnSteps = []

    try {
      try {
        await streamEveMessage({
          messages: apiMessages,
          sessionId: nextSessionId,
          skillId: activeSkillId,
          modelSelection: selectedModel,
          pageContext: contextEnabled ? pageContext : null,
          signal: controller.signal,
          onSession: (sessionId) => {
            nextSessionId = sessionId
            setActiveSessionId(sessionId)
          },
          onDelta: (delta) => {
            receivedText += delta
            setStreamText((current) => current + delta)
          },
          onThinking: (delta) => {
            setThinkingText((current) => current + delta)
          },
          onToolStart: (name, args, callId) => {
            touchedTools.add(name)
            turnSteps = [...turnSteps, { id: callId, name, arguments: args, status: 'running' }]
            setSteps(turnSteps)
          },
          onToolEnd: (name, output, callId) => {
            turnSteps = turnSteps.map((step) => (step.id === callId ? { ...step, output, status: 'done' } : step))
            setSteps(turnSteps)
          },
          onDone: (payload) => {
            donePayload = payload
          },
        })
      } catch (streamError) {
        if (controller.signal.aborted || streamError.aborted) {
          donePayload = { message: receivedText, changed_resources: [], actions: [], session_id: nextSessionId }
        } else if (!receivedText) {
          if (streamError.code === 'rate_limit' || streamError.status === 429) {
            throw streamError
          }
          fallbackToRest = true
        } else {
          setError(String(streamError.message || 'Eve response was interrupted.'))
          donePayload = { message: receivedText, changed_resources: [], actions: [], session_id: nextSessionId }
        }
      }

      if (fallbackToRest) {
        const response = await sendEveMessage(
          apiMessages,
          nextSessionId,
          selectedModel,
          contextEnabled ? pageContext : null,
        )
        donePayload = response
      }

      const finalSessionId = donePayload?.session_id ?? nextSessionId
      if (finalSessionId && finalSessionId !== nextSessionId) {
        nextSessionId = finalSessionId
        setActiveSessionId(finalSessionId)
      }

      const assistantText = typeof (donePayload?.message ?? receivedText) === 'string'
        ? (donePayload?.message ?? receivedText).trim()
        : ''
      const assistantMessage = assistantText
        ? { role: 'assistant', content: assistantText, steps: donePayload?.steps ?? turnSteps }
        : null
      const finalMessages = assistantMessage ? [...nextMessages, assistantMessage] : nextMessages
      setMessages(finalMessages)
      setSessions((current) => [
        { id: nextSessionId, title: sessionTitle, updated_at: new Date().toISOString(), preview: previewFor(finalMessages) },
        ...current.filter((session) => session.id !== nextSessionId),
      ])

      const changedResources = [...(donePayload?.changed_resources ?? [])]
      if (FILE_TOOLS.some((tool) => touchedTools.has(tool)) && !changedResources.includes('workspace-files')) {
        changedResources.push('workspace-files')
      }

      await dispatchEveActions(donePayload?.actions ?? [], changedResources, {
        onNavigate,
        onWorkspaceChanged,
        callCenter,
      })

      return { messages: finalMessages, sessionId: nextSessionId }
    } finally {
      abortRef.current = null
      setStreamText('')
      setThinkingText('')
      setSteps([])
    }
  }

  const removeFromQueue = (index) => {
    setPromptQueue((current) => current.filter((_, itemIndex) => itemIndex !== index))
  }

  const clearQueue = () => setPromptQueue([])

  const runQueue = async () => {
    if (isSending || isOpening || !promptQueue.length) return
    const queuedPrompts = [...promptQueue]
    setPromptQueue([])
    setError('')
    setIsSending(true)
    let conversation = messages
    let nextSessionId = activeSessionId
    try {
      for (const prompt of queuedPrompts) {
        const result = await sendPrompt(prompt, conversation, nextSessionId)
        conversation = result.messages
        nextSessionId = result.sessionId
      }
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSending(false)
    }
  }

  return {
    activeSessionId,
    activeSkillId,
    addImages,
    attachments,
    clearQueue,
    confirmDeleteSession,
    contextEnabled,
    draft,
    error,
    handleSubmit,
    isLoadingSessions,
    isSending,
    messages,
    pageContext,
    promptQueue,
    removeAttachment,
    removeFromQueue,
    reply,
    runQueue,
    selectSession,
    selectedModel,
    sessionToDelete,
    sessions,
    setDraft,
    setSelectedModel,
    setSessionToDelete,
    startNewChat,
    steps,
    stopGenerating,
    streamText,
    thinkingText,
    toggleContext,
    toggleSkill,
  }
}
