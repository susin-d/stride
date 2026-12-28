/** Socket hook — single responsibility: apply live WhatsApp events to the page. */
import { useEffect, useRef } from 'react'
import { fetchWhatsAppSettings, whatsappSocket } from '../../lib'
import { notify } from '../../utils/browserNotifications'
import { applyMessageToChats, applyReaction, applyReceipts, isSameChat, patchChat, upsertMessage } from './whatsappState'

function notifyIncoming(message, chat, notificationsEnabled) {
  if (!notificationsEnabled || message.is_from_me || chat?.is_muted) return
  if (typeof document === 'undefined' || !document.hidden) return
  notify(
    `WhatsApp: ${message.sender_name || 'WhatsApp Contact'}`,
    message.content || (message.media ? `[${message.media.type}]` : 'New message'),
    `wa-msg-${message.chat_id || message.id || 'incoming'}`,
    { icon: '/icons/icon-192.png' },
  )
}

function useNotificationSetting() {
  const enabledRef = useRef(true)
  useEffect(() => {
    let active = true
    fetchWhatsAppSettings()
      .then((settings) => {
        if (active && typeof settings?.notifications_enabled === 'boolean') {
          enabledRef.current = settings.notifications_enabled
        }
      })
      .catch((error) => console.error('Could not load WhatsApp settings:', error))

    const handleSettingsChange = (event) => {
      if (typeof event?.detail?.notifications_enabled === 'boolean') {
        enabledRef.current = event.detail.notifications_enabled
      }
    }
    window.addEventListener('stride:whatsapp-settings-change', handleSettingsChange)
    return () => {
      active = false
      window.removeEventListener('stride:whatsapp-settings-change', handleSettingsChange)
    }
  }, [])
  return enabledRef
}

/** Subscribe to the WhatsApp socket. Every callback must be stable, or the socket is opened again. */
export function useWhatsAppSocket({
  chatsRef,
  selectedChatIdRef,
  setStatus,
  setChats,
  setMessages,
  setTypingState,
  loadStatus,
  loadChats,
  refreshMessages,
  markRead,
  onConnected,
  onQrUpdate,
}) {
  const notificationsEnabledRef = useNotificationSetting()

  useEffect(() => {
    const isOpen = (chatId) => Boolean(chatId) && isSameChat(chatId, selectedChatIdRef.current)

    const receiveMessage = (message) => {
      const chat = chatsRef.current.find((item) => isSameChat(item.id, message.chat_id))
      notifyIncoming(message, chat, notificationsEnabledRef.current)
      const isRead = isOpen(message.chat_id) && !document.hidden
      if (isOpen(message.chat_id)) setMessages((prev) => upsertMessage(prev, message))
      if (!chat) {
        loadChats()
        return
      }
      setChats((prev) => applyMessageToChats(prev, message, isRead))
      if (isRead && !message.is_from_me) markRead(chat.id)
    }

    const handlers = {
      connection_state: (event) => {
        setStatus((prev) => ({
          ...prev,
          connected: event.connected,
          phone_number: event.phone_number,
          push_name: event.push_name,
        }))
        if (event.connected) {
          onConnected()
          loadChats()
        }
      },
      reconnected: () => {
        loadStatus()
        loadChats()
        refreshMessages()
      },
      chats_synced: loadChats,
      chat_updated: (event) => setChats((prev) => patchChat(prev, event.chat_id, event.changes)),
      chat_read: (event) => setChats((prev) => patchChat(prev, event.chat_id, { unread_count: 0 })),
      chat_deleted: (event) => setChats((prev) => prev.filter((chat) => chat.id !== event.chat_id)),
      qr_update: (event) => onQrUpdate(event.qr_code, event.pairing_code),
      new_message: (event) => event.message && receiveMessage(event.message),
      presence: (event) => {
        const chatId = event.chatId || event.chat_id
        if (!isOpen(chatId)) return
        const isComposing = Boolean(event.isTyping || event.state === 'composing')
        setTypingState(isComposing, event.senderName ? `${event.senderName} is typing...` : 'typing...')
      },
      message_reaction: (event) => {
        if (isOpen(event.chat_id || event.chatId)) setMessages((prev) => applyReaction(prev, event))
      },
      receipt_update: (event) => setMessages((prev) => applyReceipts(prev, event)),
      message_deleted: (event) => {
        const messageId = event.message_id || event.messageId
        setMessages((prev) => prev.filter((message) => message.id !== messageId))
      },
      message_updated: (event) => {
        const messageId = event.message_id || event.messageId
        if (!messageId || !event.content) return
        setMessages((prev) => prev.map((m) => (m.id === messageId ? { ...m, content: event.content } : m)))
      },
    }
    handlers.status_update = handlers.connection_state
    handlers.typing_indicator = handlers.presence

    return whatsappSocket.subscribe((event) => handlers[event?.type]?.(event))
  }, [
    chatsRef,
    loadChats,
    loadStatus,
    markRead,
    notificationsEnabledRef,
    onConnected,
    onQrUpdate,
    refreshMessages,
    selectedChatIdRef,
    setChats,
    setMessages,
    setStatus,
    setTypingState,
  ])

  // Messages that came in while the tab was hidden are read once the user returns to it.
  useEffect(() => {
    const handleVisibility = () => {
      const open = chatsRef.current.find((chat) => chat.id === selectedChatIdRef.current)
      if (!document.hidden && open?.unread_count > 0) markRead(open.id)
    }
    document.addEventListener('visibilitychange', handleVisibility)
    return () => document.removeEventListener('visibilitychange', handleVisibility)
  }, [chatsRef, markRead, selectedChatIdRef])
}
