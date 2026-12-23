/** Message actions hook — single responsibility: send, react to, mark and delete messages. */
import { useCallback, useRef, useState } from 'react'
import {
  deleteWhatsAppMessage,
  generateEveWhatsAppDraft,
  pinWhatsAppMessage,
  reactToWhatsAppMessage,
  retryWhatsAppMessage,
  sendWhatsAppMessage,
  starWhatsAppMessage,
  summarizeWhatsAppChat,
} from '../../lib'
import { applyMessageToChats, applyReaction, replaceOptimistic } from './whatsappState'

function patchMessage(messages, messageId, changes) {
  return messages.map((message) => (message.id === messageId ? { ...message, ...changes } : message))
}

/** Handlers are stable, so message bubbles do not render again when the page does. */
export function useWhatsAppMessageActions({ setMessages, setChats, refreshMessages, setSummary, onNotify }) {
  const inFlightRef = useRef(new Set())
  const sentCountRef = useRef(0)
  const [isDrafting, setIsDrafting] = useState(false)
  const [isSummarizing, setIsSummarizing] = useState(false)

  const sendMessage = useCallback(
    async ({ chatId, content, media = null, replyToMessageId = null }) => {
      const requestKey = JSON.stringify([chatId, content, replyToMessageId, media?.type, media?.filename])
      if (inFlightRef.current.has(requestKey)) return
      inFlightRef.current.add(requestKey)
      sentCountRef.current += 1
      const tempId = `temp-${Date.now()}-${sentCountRef.current}`
      setMessages((prev) => [
        ...prev,
        {
          id: tempId,
          chat_id: chatId,
          sender_id: 'me',
          sender_name: 'Me',
          is_from_me: true,
          content,
          media,
          reply_to_message_id: replyToMessageId,
          timestamp: new Date().toISOString(),
          status: 'pending',
          is_optimistic: true,
        },
      ])
      try {
        const sent = await sendWhatsAppMessage({ chatId, content, media, replyToMessageId })
        setMessages((prev) => replaceOptimistic(prev, tempId, sent))
        setChats((prev) => applyMessageToChats(prev, sent, true))
      } catch (error) {
        console.error('Could not send the WhatsApp message:', error)
        setMessages((prev) => patchMessage(prev, tempId, { status: 'failed' }))
      } finally {
        inFlightRef.current.delete(requestKey)
      }
    },
    [setChats, setMessages],
  )

  const retryMessage = useCallback(
    async (message) => {
      // The server never confirmed this one, so it has to be sent from the start.
      if (message.is_optimistic) {
        setMessages((prev) => prev.filter((item) => item.id !== message.id))
        await sendMessage({
          chatId: message.chat_id,
          content: message.content,
          media: message.media,
          replyToMessageId: message.reply_to_message_id,
        })
        return
      }
      setMessages((prev) => patchMessage(prev, message.id, { status: 'pending' }))
      try {
        const sent = await retryWhatsAppMessage(message.chat_id, message.id)
        setMessages((prev) => patchMessage(prev, message.id, { status: sent.status }))
      } catch (error) {
        console.error('Could not send the WhatsApp message again:', error)
        setMessages((prev) => patchMessage(prev, message.id, { status: 'failed' }))
      }
    },
    [sendMessage, setMessages],
  )

  /** Show a change at once, and go back to what the server has when it cannot be saved. */
  const saveChange = useCallback(
    async (update, request) => {
      setMessages(update)
      try {
        await request()
      } catch (error) {
        console.error('Could not change the WhatsApp message:', error)
        onNotify(error.message)
        refreshMessages()
      }
    },
    [onNotify, refreshMessages, setMessages],
  )

  const reactToMessage = useCallback(
    (chatId, messageId, emoji) =>
      saveChange(
        (prev) => applyReaction(prev, { message_id: messageId, sender: 'me', emoji }),
        () => reactToWhatsAppMessage(chatId, messageId, emoji),
      ),
    [saveChange],
  )

  const starMessage = useCallback(
    (chatId, messageId, isStarred) =>
      saveChange(
        (prev) => patchMessage(prev, messageId, { is_starred: isStarred }),
        () => starWhatsAppMessage(chatId, messageId, isStarred),
      ),
    [saveChange],
  )

  const pinMessage = useCallback(
    (chatId, messageId, isPinned) =>
      saveChange(
        (prev) => patchMessage(prev, messageId, { is_pinned: isPinned }),
        () => pinWhatsAppMessage(chatId, messageId, isPinned),
      ),
    [saveChange],
  )

  const deleteMessage = useCallback(
    (chatId, messageId) => {
      const remove = (prev) => prev.filter((message) => message.id !== messageId)
      // Only this page knows about a message that never reached the server.
      if (messageId.startsWith('temp-')) setMessages(remove)
      else saveChange(remove, () => deleteWhatsAppMessage(chatId, messageId))
    },
    [saveChange, setMessages],
  )

  const generateDraft = useCallback(
    async (chatId) => {
      setIsDrafting(true)
      try {
        return (await generateEveWhatsAppDraft(chatId)).draft
      } catch (error) {
        console.error('Could not draft with Eve:', error)
        onNotify(error.message)
        return null
      } finally {
        setIsDrafting(false)
      }
    },
    [onNotify],
  )

  const summarizeChat = useCallback(
    async (chatId) => {
      setIsSummarizing(true)
      try {
        setSummary((await summarizeWhatsAppChat(chatId)).summary)
      } catch (error) {
        console.error('Could not summarize the chat:', error)
        onNotify('Could not summarize conversation at this time.')
      } finally {
        setIsSummarizing(false)
      }
    },
    [onNotify, setSummary],
  )

  return {
    sendMessage,
    retryMessage,
    reactToMessage,
    starMessage,
    pinMessage,
    deleteMessage,
    generateDraft,
    summarizeChat,
    isDrafting,
    isSummarizing,
  }
}
