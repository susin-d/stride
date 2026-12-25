import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createEveSession,
  getEveSession,
  resumeEveStream,
  sendEveMessage,
  streamEveMessage,
} from '../../lib/eveApi'
import { buildApiMessages, toVisibleMessages, untilLastUserMessage } from '../../utils/eveMessages'
import { readSkillCommand } from '../../utils/eveSkills'
import { dispatchEveActions } from '../../utils/eveActions'
import { useEveQueue } from './useEveQueue'
import { useEveReply } from './useEveReply'
import { rememberChat, rememberedSkill, rememberSkill } from './useEveViewSync'

const DEFAULT_FILE_PROMPT = 'Please review the attached file(s).'

function defaultPrompt(attachments, skill) {
  if (attachments.length) return DEFAULT_FILE_PROMPT
  return skill ? `Use the skill "${skill.name}".` : ''
}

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
  skills,
}) {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [skill, setSkillState] = useState(null)
  const [isTemporary, setIsTemporary] = useState(false)
  const reply = useEveReply()
  const { isSending, follow, settle, detach } = reply
  const [isLoadingChat, setIsLoadingChat] = useState(false)
  const activeSessionRef = useRef(null)
  const {
    queue, isPaused, enqueue, remove: removeFromQueue, reset: resetQueue, pause: pauseQueue, resume: resumeQueue,
  } = useEveQueue({ isBusy: isSending || isLoadingChat, send: (message) => sendMessage(message) })
  const isMountedRef = useRef(false)
  useEffect(() => {
    isMountedRef.current = true
    return () => { isMountedRef.current = false }
  }, [])

  const setSkill = useCallback((chosen) => {
    rememberSkill(chosen)
    setSkillState(chosen)
  }, [])

  const selectSession = useCallback((sessionId) => {
    activeSessionRef.current = sessionId
    setActiveSessionId(sessionId)
  }, [setActiveSessionId])

  const clearChat = useCallback(() => {
    detach()
    setMessages([])
    setIsTemporary(false)
    setDraft('')
    setSkill(null)
    setError('')
    resetQueue()
    selectSession(null)
  }, [detach, resetQueue, selectSession, setError, setSkill])

  useEffect(() => {
    const chosen = rememberedSkill()
    clearChat()
    setSkill(chosen)
    refreshSidebar()
  }, [chatResetKey, clearChat, refreshSidebar, setSkill])

  const handleActions = (actions, changedResources = []) => {
    dispatchEveActions(actions, changedResources, {
      onNavigate,
      onWorkspaceChanged,
      callCenter,
      refreshSidebar,
    })
  }

  /** Sends a message as the answer to `baseMessages`; what came after them is replaced. */
  const sendMessage = async ({ content, attachments = [], skill: usedSkill = null }, baseMessages = messages) => {
    const text = content.trim() || defaultPrompt(attachments, usedSkill)
    if (!text || isSending || isLoadingChat) return
    try {
      await sendPrompt({ content: text, attachments, skill: usedSkill }, baseMessages)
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

  const sendPrompt = async ({ content, attachments, skill: usedSkill }, baseMessages) => {
    const nextMessages = [...baseMessages, {
      role: 'user',
      content,
      ...(attachments.length ? { attachments } : {}),
      ...(usedSkill ? { skill: { id: usedSkill.id, name: usedSkill.name } } : {}),
    }]
    setMessages(nextMessages)
    setError('')

    const apiMessages = buildApiMessages(nextMessages)
    const result = await follow(({ begin, ...handlers }) => {
      begin()
      return streamEveMessage({
        messages: apiMessages,
        sessionId: activeSessionRef.current,
        skillId: usedSkill?.id,
        isTemporary,
        onSession: isTemporary ? undefined : openChat,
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
        // The classic endpoint knows no skills, and it saves the chat
        const usesSkill = Boolean(baseMessages.at(-1)?.skill)
        const canRetry = apiMessages && !text && !thinking && !steps.length && !isRateLimit && !usesSkill && !isTemporary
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

  /** Sends the message now, or after what is already waiting. */
  const post = (message) => {
    resumeQueue()
    if (isSending || isLoadingChat || queue.length) enqueue(message)
    else sendMessage(message)
  }

  const submit = (attachments = []) => {
    const command = skill ? { skill, text: draft } : readSkillCommand(draft.trim(), skills)
    const message = { content: command.text.trim(), attachments, skill: command.skill }
    if (!message.content && !attachments.length && !message.skill) return
    setDraft('')
    setSkill(null)
    post(message)
  }

  const lastUserIndex = messages.findLastIndex(({ role }) => role === 'user')

  /** Asks the last question again, with other words when `content` is given. */
  const resendLast = (content) => {
    const last = messages[lastUserIndex]
    if (!last) return
    // A skill that was deleted or turned off since then would make every retry fail
    const isSkillGone = skills.length > 0 && !skills.some(({ id, enabled }) => enabled && id === last.skill?.id)
    sendMessage(
      { ...last, content: content ?? last.content, skill: isSkillGone ? null : last.skill },
      messages.slice(0, lastUserIndex),
    )
  }

  return {
    ...reply,
    messages,
    draft,
    setDraft,
    skill,
    setSkill,
    isLoadingChat,
    isTemporary,
    setIsTemporary,
    isBusy: isSending || isLoadingChat,
    lastUserIndex,
    submit,
    reply: (content, attachments = []) => post({ content, attachments }),
    resendLast,
    clearChat,
    queue,
    isQueuePaused: isPaused,
    removeFromQueue,
    resumeQueue,
  }
}
