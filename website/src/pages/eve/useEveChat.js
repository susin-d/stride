import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createEveSession,
  getEveSession,
  resumeEveStream,
  sendEveMessage,
  streamEveMessage,
} from '../../lib/eveApi'
import { buildApiMessages, toVisibleMessages, untilLastUserMessage } from '../../utils/eveMessages'
import { dispatchEveActions } from '../../utils/eveActions'
import { useEveQueue } from './useEveQueue'
import { useEveReply } from './useEveReply'
import { rememberChat } from './useEveViewSync'

const DEFAULT_FILE_PROMPT = 'Please review the attached file(s).'

/** The open Eve chat: its messages, the reply being written, and the messages waiting to be sent. */
export function useEveChat({
  chatId,
  chatResetKey,
  callCenter,
  onNavigate,
  onOpenChat,
  onWorkspaceChanged,
  refreshSidebar,
  setActiveSessionId,
  setError,
}) {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const reply = useEveReply()
  const { isSending, follow, settle, detach } = reply
  const [isLoadingChat, setIsLoadingChat] = useState(false)
  const activeSessionRef = useRef(null)
  const {
    queue, isPaused, enqueue, remove: removeFromQueue, reset: resetQueue, pause: pauseQueue, resume: resumeQueue,
  } = useEveQueue({ isBusy: isSending || isLoadingChat, send: (...args) => sendMessage(...args) })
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
    resetQueue()
    selectSession(null)
  }, [detach, resetQueue, selectSession, setError])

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

  /** Sends a message as the answer to `baseMessages`; what came after them is replaced. */
  const sendMessage = async (content, attachments = [], baseMessages = messages) => {
    const text = content.trim() || (attachments.length ? DEFAULT_FILE_PROMPT : '')
    if (!text || isSending || isLoadingChat) return
    try {
      await sendPrompt(text, baseMessages, attachments)
    } catch (requestError) {
      setError(requestError.message || 'Failed to send message to Eve.')
      pauseQueue()
    }
  }

  const runNonStreamedTurn = async (apiMessages, nextMessages) => {
    let sessionId = activeSessionRef.current
    if (!sessionId) {
      const created = await createEveSession(nextMessages)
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

  const commitTurn = (baseMessages, { text, actions, changedResources, thinking, steps }) => {
    handleActions(actions, changedResources)
    refreshSidebar()
    const content = typeof text === 'string' ? text.trim() : ''
    // A stopped reply without text still shows what Eve did
    if (!content && !steps?.length) return
    setMessages([...baseMessages, { role: 'assistant', content, thinking, steps }])
  }

  const sendPrompt = async (content, baseMessages, attachments) => {
    const nextMessages = [...baseMessages, { role: 'user', content, ...(attachments.length ? { attachments } : {}) }]
    setMessages(nextMessages)
    setError('')

    const apiMessages = buildApiMessages(nextMessages)
    const result = await follow(({ begin, ...handlers }) => {
      begin()
      return streamEveMessage({
        messages: apiMessages,
        sessionId: activeSessionRef.current,
        onSession: openChat,
        ...handlers,
      })
    })
    await finishReply(result, nextMessages, apiMessages)
  }

  /** Stores a finished, stopped or failed reply, unless another chat was opened meanwhile. */
  const finishReply = async (result, baseMessages, apiMessages = null) => {
    if (result.detached) return
    const { text, thinking, steps, done, error: failure } = result
    if (failure) pauseQueue()
    try {
      if (failure && !failure.aborted) {
        const isRateLimit = failure.code === 'rate_limit' || failure.status === 429
        const canRetry = apiMessages && !text && !thinking && !steps.length && !isRateLimit
        if (canRetry) {
          // The stream produced nothing: use the classic endpoint once.
          const response = await runNonStreamedTurn(apiMessages, baseMessages)
          commitTurn(baseMessages, {
            text: response.message,
            actions: response.actions,
            changedResources: response.changed_resources,
          })
          resumeQueue()
          return
        }
        setError(failure.message || 'Eve response was interrupted.')
      }
      commitTurn(baseMessages, {
        text: done?.message ?? text,
        actions: done?.actions,
        changedResources: done?.changed_resources,
        thinking,
        steps: done?.steps ?? steps.map((step) => ({ ...step, status: 'done' })),
      })
    } catch (restError) {
      setError(restError.message || 'Eve request failed.')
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
      const result = await follow(({ begin, ...handlers }) => resumeEveStream({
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
      if (result.detached) return
      if (running) {
        await finishReply(result, running)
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

  const submit = (attachments = []) => {
    const content = draft.trim()
    if (!content && !attachments.length) return
    setDraft('')
    resumeQueue()
    if (isSending || isLoadingChat || queue.length) enqueue(content, attachments)
    else sendMessage(content, attachments)
  }

  const lastUserIndex = messages.findLastIndex(({ role }) => role === 'user')

  /** Asks the last question again, with other words when `content` is given. */
  const resendLast = (content) => {
    const last = messages[lastUserIndex]
    if (last) sendMessage(content ?? last.content, last.attachments, messages.slice(0, lastUserIndex))
  }

  return {
    ...reply,
    messages,
    draft,
    setDraft,
    isLoadingChat,
    isBusy: isSending || isLoadingChat,
    lastUserIndex,
    submit,
    send: sendMessage,
    resendLast,
    clearChat,
    queue,
    isQueuePaused: isPaused,
    removeFromQueue,
    resumeQueue,
  }
}
