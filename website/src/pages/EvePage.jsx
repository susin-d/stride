import "../styles/pages/eve-shell.css"
import "../styles/pages/eve-messages.css"
import "../styles/pages/eve-thoughts.css"
import "../styles/pages/eve-composer.css"
import "../styles/pages/eve-composer-box.css"
import "../styles/pages/eve-subpages.css"
import "../styles/pages/eve-schedules.css"
import "../styles/pages/eve-call-stage.css"
import "../styles/pages/eve-call-live.css"
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createEveSession,
  getEveSession,
  resumeEveStream,
  sendEveMessage,
  streamEveMessage,
} from '../lib/eveApi'
import { useEveReply } from './eve/useEveReply'
import { useEveLibrary } from './eve/useEveLibrary'
import { useEveAvatar } from '../components/eve/avatar/useEveAvatar'
import { EveActiveView } from './eve/EveActiveView'
import { rememberChat, useEveActiveTab, useEveCompanionBroadcast } from './eve/useEveViewSync'
import { buildApiMessages, toVisibleMessages, untilLastUserMessage } from '../utils/eveMessages'
import { dispatchEveActions } from '../utils/eveActions'

export function EvePage({
  activeSubpage = 'chat',
  callCenter,
  onNavigate,
  onWorkspaceChanged,
  chatResetKey,
  chatId = null,
  onOpenChat,
}) {
  const [activeTab, setActiveTab] = useState(activeSubpage)

  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const {
    isSending, streamText, thinkingText, toolCalls, activeTool,
    follow, settle, stop: stopGenerating, detach,
  } = useEveReply()
  const [error, setError] = useState('')
  const [promptQueue, setPromptQueue] = useState([])
  const { prefs: avatarPrefs, activeModel: avatarModel, setPrefs: setAvatarPrefs } = useEveAvatar()
  const {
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
    addMemory,
    removeMemory,
  } = useEveLibrary({ notifyError: setError, onActiveSessionDeleted: () => startNewChat() })

  const [isLoadingChat, setIsLoadingChat] = useState(false)
  const activeSessionRef = useRef(null)
  const isMountedRef = useRef(false)
  useEffect(() => {
    isMountedRef.current = true
    return () => { isMountedRef.current = false }
  }, [])

  const selectSession = useCallback((sessionId) => {
    activeSessionRef.current = sessionId
    setActiveSessionId(sessionId)
  }, [setActiveSessionId])

  const clearChat = useCallback(() => {
    detach()
    setMessages([])
    setDraft('')
    setError('')
    setPromptQueue([])
    selectSession(null)
  }, [detach, selectSession])

  useEffect(() => {
    clearChat()
    refreshSidebar()
  }, [chatResetKey, clearChat, refreshSidebar])

  const handleActions = (actions, changedResources = []) => {
    dispatchEveActions(actions, changedResources, {
      onNavigate,
      onWorkspaceChanged,
      callCenter,
      refreshSidebar,
    })
  }

  const sendMessage = async (customContent, attachments = []) => {
    const content = (customContent ?? draft).trim()
    if ((!content && (!attachments || attachments.length === 0)) || isSending || isLoadingChat) return
    try {
      await sendPrompt(content, messages, attachments)
    } catch (requestError) {
      setError(requestError.message || 'Failed to send message to Eve.')
    }
  }

  const runNonStreamedTurn = async (apiMessages, nextMessages) => {
    let sessionId = activeSessionRef.current
    if (!sessionId) {
      const created = await createEveSession(nextMessages.map(({ role, content }) => ({ role, content })))
      sessionId = created.session.id
      openChat(sessionId)
    }
    return sendEveMessage(apiMessages, sessionId)
  }

  /** Makes a chat the open one and puts its id in the URL, so a reload returns to it. */
  const openChat = (sessionId) => {
    if (activeSessionRef.current === sessionId) return
    selectSession(sessionId)
    rememberChat(sessionId)
    if (isMountedRef.current) onOpenChat?.(sessionId, { replace: true })
  }

  const commitTurn = (
    baseMessages,
    assistantContent,
    changedResources,
    actions,
    turnThinking = '',
    turnToolCalls = [],
  ) => {
    const hasAssistantContent = typeof assistantContent === 'string' && assistantContent.trim().length > 0
    if (!hasAssistantContent) {
      handleActions(actions, changedResources)
      refreshSidebar()
      return baseMessages
    }
    const finalMessages = [
      ...baseMessages,
      {
        role: 'assistant',
        content: assistantContent.trim(),
        thinking: turnThinking || undefined,
        toolCalls: turnToolCalls?.length ? turnToolCalls : undefined,
      },
    ]
    setMessages(finalMessages)
    handleActions(actions, changedResources)
    refreshSidebar()
    return finalMessages
  }

  const sendPrompt = async (content, baseMessages, attachments = []) => {
    const userMessage = {
      role: 'user',
      content: content || 'Please review the attached file(s).',
      attachments: attachments.map((a) => ({
        id: a.id,
        name: a.name,
        size: a.size,
        type: a.type,
        isImage: a.isImage,
        dataUrl: a.dataUrl,
      })),
    }
    const nextMessages = [...baseMessages, userMessage]
    setMessages(nextMessages)
    setDraft('')
    setError('')

    const apiMessages = buildApiMessages(nextMessages)
    const reply = await follow(({ begin, ...handlers }) => {
      begin()
      return streamEveMessage({
        messages: apiMessages,
        sessionId: activeSessionRef.current,
        onSession: openChat,
        ...handlers,
      })
    })
    return finishReply(reply, nextMessages, apiMessages)
  }

  /** Stores a finished, stopped or failed reply. Returns the conversation so far,
   *  or null when another chat was opened meanwhile. */
  const finishReply = async (reply, baseMessages, apiMessages = null) => {
    if (reply.detached) return null
    const { text, thinking, toolCalls: tools, done, error: failure } = reply
    try {
      if (failure && !failure.aborted) {
        const isRateLimit = failure.code === 'rate_limit' || failure.status === 429
        const canRetry = apiMessages && !text && !thinking && !isRateLimit
        if (canRetry) {
          // The stream produced nothing: use the classic endpoint once.
          const response = await runNonStreamedTurn(apiMessages, baseMessages)
          return commitTurn(baseMessages, response.message, response.changed_resources, response.actions)
        }
        setError(failure.message || 'Eve response was interrupted.')
      }
      return commitTurn(baseMessages, done?.message ?? text, done?.changed_resources, done?.actions, thinking, tools)
    } catch (restError) {
      setError(restError.message || 'Eve request failed.')
      return commitTurn(baseMessages, '', [], [], thinking, tools)
    } finally {
      settle()
    }
  }

  /** Opens a saved chat, rejoining Eve's reply when it is still being written. */
  const loadChat = async (sessionId) => {
    clearChat()
    selectSession(sessionId)
    rememberChat(sessionId)
    setIsLoadingChat(true)
    const isOpen = () => activeSessionRef.current === sessionId
    const readSaved = async () => toVisibleMessages((await getEveSession(sessionId))?.session?.messages)
    let running = null
    try {
      const reply = await follow(({ begin, ...handlers }) => resumeEveStream({
        sessionId,
        onOpen: async () => {
          running = untilLastUserMessage(await readSaved())
          if (!isOpen()) return
          setMessages(running)
          setIsLoadingChat(false)
          begin()
        },
        ...handlers,
      }))
      if (reply.detached) return
      if (running) {
        await finishReply(reply, running)
        return
      }
      settle()
      const saved = await readSaved()
      if (!isOpen()) return
      setMessages(saved)
      if (saved.at(-1)?.role === 'user') setError('Eve did not finish this reply. Send your message again to retry.')
    } catch (loadError) {
      if (!isOpen()) return
      // Forget the id: sending now must start a new chat, not overwrite the one that failed to load.
      selectSession(null)
      setError(loadError.status === 404 ? 'This chat no longer exists.' : loadError.message || 'Could not load that Eve chat.')
      if (loadError.status === 404) {
        rememberChat(null)
        onNavigate?.('eve')
      }
    } finally {
      if (isOpen() || !activeSessionRef.current) setIsLoadingChat(false)
    }
  }

  const loadChatRef = useRef(loadChat)
  useEffect(() => { loadChatRef.current = loadChat })

  // The URL decides which chat is open: on reload, back/forward, and links.
  useEffect(() => {
    if ((chatId ?? null) === activeSessionRef.current) return
    if (chatId) loadChatRef.current(chatId)
    else clearChat()
  }, [chatId, chatResetKey, clearChat])

  const startNewChat = () => {
    clearChat()
    rememberChat(null)
    setActiveTab('chat')
    onNavigate?.('eve')
  }

  const resumeSession = (session) => {
    setActiveTab('chat')
    onOpenChat?.(session.id)
  }

  const handleSubmit = (e, attachments = []) => {
    e?.preventDefault()
    const content = draft.trim()
    if (!content && (!attachments || attachments.length === 0)) return
    if (isSending) {
      setPromptQueue((current) => [...current, content])
      setDraft('')
      return
    }
    sendMessage(content, attachments)
  }

  const addToQueue = () => {
    const content = draft.trim()
    if (!content) return
    setPromptQueue((current) => [...current, content])
    setDraft('')
  }

  const removeFromQueue = (index) => {
    setPromptQueue((current) => current.filter((_, itemIndex) => itemIndex !== index))
  }

  const clearQueue = () => {
    setPromptQueue([])
  }

  const runQueue = async () => {
    if (isSending || isLoadingChat || !promptQueue.length) return
    const queuedPrompts = [...promptQueue]
    setPromptQueue([])
    setError('')
    let conversation = messages
    for (const prompt of queuedPrompts) {
      try {
        conversation = await sendPrompt(prompt, conversation)
        if (!conversation) break
      } catch (requestError) {
        setError(requestError.message || 'Failed to send message to Eve.')
        break
      }
    }
  }

  useEveCompanionBroadcast({ isSending, streamText, thinkingText, activeTool, error })
  const { switchTab } = useEveActiveTab({ activeSubpage, setActiveTab, onNavigate, onOpenChat })

  return (
    <EveActiveView
      activeTab={activeTab}
      onTabChange={switchTab}
      avatarPrefs={avatarPrefs}
      setAvatarPrefs={setAvatarPrefs}
      avatarModel={avatarModel}
      messages={messages}
      draft={draft}
      setDraft={setDraft}
      isSending={isSending}
      isLoadingChat={isLoadingChat}
      streamText={streamText}
      thinkingText={thinkingText}
      toolCalls={toolCalls}
      activeTool={activeTool}
      stopGenerating={stopGenerating}
      error={error}
      promptQueue={promptQueue}
      addToQueue={addToQueue}
      removeFromQueue={removeFromQueue}
      clearQueue={clearQueue}
      runQueue={runQueue}
      handleSubmit={handleSubmit}
      aiProviders={aiProviders}
      activeModel={activeModel}
      onSelectAiModel={handleSelectAiModel}
      callCenter={callCenter}
      sessions={sessions}
      activeSessionId={activeSessionId}
      isLoadingSidebar={isLoadingSidebar}
      resumeSession={resumeSession}
      removeSession={removeSession}
      startNewChat={startNewChat}
      memories={memories}
      addMemory={addMemory}
      removeMemory={removeMemory}
      memoryDraft={memoryDraft}
      setMemoryDraft={setMemoryDraft}
      isAddingMemory={isAddingMemory}
      refreshSidebar={refreshSidebar}
    />
  )
}
