/** Chat actions hook — single responsibility: pin, mute, archive and delete whole chats. */
import { useCallback } from 'react'
import { deleteWhatsAppChat, updateWhatsAppChat } from '../../lib'
import { patchChat } from './whatsappState'

export function useWhatsAppChatActions({ setChats, setSelectedChatId, loadChats, onNotify }) {
  /** Show a change at once, and go back to what the server has when it cannot be saved. */
  const saveChange = useCallback(
    async (update, request) => {
      setChats(update)
      try {
        await request()
      } catch (error) {
        console.error('Could not change the WhatsApp chat:', error)
        onNotify(error.message)
        loadChats()
      }
    },
    [loadChats, onNotify, setChats],
  )

  const updateChat = useCallback(
    (chatId, changes) =>
      saveChange(
        (prev) => patchChat(prev, chatId, changes),
        () => updateWhatsAppChat(chatId, changes),
      ),
    [saveChange],
  )

  const closeChat = useCallback(
    (chatId) => setSelectedChatId((current) => (current === chatId ? null : current)),
    [setSelectedChatId],
  )

  const togglePin = useCallback((chatId, pinned) => updateChat(chatId, { pinned }), [updateChat])
  const toggleMute = useCallback((chatId, isMuted) => updateChat(chatId, { is_muted: isMuted }), [updateChat])
  const toggleEveAutoReply = useCallback(
    (chatId, enabled) => updateChat(chatId, { eve_auto_reply: enabled }),
    [updateChat],
  )
  const toggleArchive = useCallback(
    (chatId, isArchived) => {
      if (isArchived) closeChat(chatId)
      return updateChat(chatId, { is_archived: isArchived })
    },
    [closeChat, updateChat],
  )
  const deleteChat = useCallback(
    (chatId) => {
      closeChat(chatId)
      return saveChange(
        (prev) => prev.filter((chat) => chat.id !== chatId),
        () => deleteWhatsAppChat(chatId),
      )
    },
    [closeChat, saveChange],
  )

  return { togglePin, toggleMute, toggleArchive, toggleEveAutoReply, deleteChat }
}
