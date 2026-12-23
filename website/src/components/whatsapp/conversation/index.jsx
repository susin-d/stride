/** WhatsAppConversation — single responsibility: compose conversation UI from feature subcomponents. */
import '../../../styles/pages/whatsapp-conversation.css'
import '../../../styles/pages/whatsapp-composer.css'
import '../../../styles/pages/whatsapp-bubbles.css'
import '../../../styles/pages/whatsapp-bubbles-extra.css'
import '../../../styles/pages/whatsapp-media.css'
import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Search, X } from 'lucide-react'
import { sortByTime } from '../../../pages/whatsapp/whatsappState'
import { WhatsAppConversationHeader } from './WhatsAppConversationHeader'
import { WhatsAppMessagesFeed } from './WhatsAppMessagesFeed'
import { WhatsAppComposer } from './WhatsAppComposer'
import { WhatsAppModals } from './WhatsAppModals'
import { useParticipantInfo } from './useParticipantInfo'
import { useConversationScroll } from './useConversationScroll'
import { saveWhatsAppMedia } from './useWhatsAppMedia'
import { attachmentType } from './utils'

// The server takes requests up to 20 MB, and encoding a file makes it a third larger.
const MAX_FILE_MB = 14

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = () => reject(new Error('Could not read the file.'))
    reader.readAsDataURL(file)
  })
}

export const WhatsAppConversation = memo(function WhatsAppConversation({
  chat,
  allChats,
  messages,
  isLoading = false,
  loadFailed = false,
  onReload,
  hasMoreMessages = false,
  isLoadingMore = false,
  onLoadMoreMessages,
  onSendMessage,
  onRetryMessage,
  onOpenInfoDrawer,
  onBack,
  onGenerateEveDraft,
  onSummarizeChat,
  onReactToMessage,
  onStarMessage,
  onPinMessage,
  onDeleteMessage,
  onNotify,
  isDrafting = false,
  isSummarizing = false,
  typingText = '',
}) {
  const [inputText, setInputText] = useState('')
  const [showEmojiPicker, setShowEmojiPicker] = useState(false)
  const [replyingTo, setReplyingTo] = useState(null)
  const [openMenu, setOpenMenu] = useState(null)
  const [isSearchOpen, setIsSearchOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [infoMessage, setInfoMessage] = useState(null)
  const [mediaMessage, setMediaMessage] = useState(null)
  const [reactionMessage, setReactionMessage] = useState(null)

  const messagesEndRef = useRef(null)
  const messagesFeedRef = useRef(null)
  const menuRef = useRef(null)

  const isEve = chat.is_eve || chat.id === 'eve'
  const isTyping = Boolean(typingText)

  const { resolveReactionSender, formatParticipantsSubtitle } = useParticipantInfo({ chat, allChats, messages })

  const displayedMessages = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    const matches = query
      ? messages.filter(
          (message) => message.content?.toLowerCase().includes(query) || message.sender_name?.toLowerCase().includes(query),
        )
      : messages
    return sortByTime(matches)
  }, [messages, searchQuery])

  const { handleFeedScroll, handleContentLoad, loadOlder } = useConversationScroll({
    displayedMessages,
    isSearchOpen,
    isLoadingMore,
    hasMoreMessages,
    onLoadMoreMessages,
    messagesEndRef,
    messagesFeedRef,
  })

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) setOpenMenu(null)
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const download = useCallback(
    (message) =>
      saveWhatsAppMedia(message, 'whatsapp-file').catch((error) => {
        console.error('Could not download the WhatsApp attachment:', error)
        onNotify('This attachment is not available.')
      }),
    [onNotify],
  )

  const messageActions = useMemo(
    () => ({
      openMenu: (messageId, placement) => setOpenMenu({ messageId, placement }),
      closeMenu: () => setOpenMenu(null),
      showInfo: setInfoMessage,
      showReactions: setReactionMessage,
      openMedia: setMediaMessage,
      reply: setReplyingTo,
      copy: (message) =>
        navigator.clipboard.writeText(message.content).then(
          () => onNotify('Copied to clipboard'),
          () => onNotify('Could not copy the message'),
        ),
      forward: (message) => {
        setInputText(`Forwarded: ${message.content}`)
        onNotify('Message copied to composer for forwarding')
      },
      askEve: (message) => setInputText(`@eve What does this mean or what actions are needed? "${message.content}"`),
      togglePin: (message) => onPinMessage(message.chat_id, message.id, !message.is_pinned),
      toggleStar: (message) => onStarMessage(message.chat_id, message.id, !message.is_starred),
      react: (message, emoji) => onReactToMessage(message.chat_id, message.id, emoji),
      remove: (message) => onDeleteMessage(message.chat_id, message.id),
      retry: onRetryMessage,
      download,
    }),
    [download, onDeleteMessage, onNotify, onPinMessage, onReactToMessage, onRetryMessage, onStarMessage],
  )

  const send = (content, media = null) => {
    onSendMessage({ chatId: chat.id, content, media, replyToMessageId: replyingTo?.id || null })
    setReplyingTo(null)
    setShowEmojiPicker(false)
  }

  const handleSend = (event) => {
    event.preventDefault()
    if (!inputText.trim()) return
    send(inputText.trim())
    setInputText('')
  }

  const handleSendFile = async (file) => {
    if (file.size > MAX_FILE_MB * 1024 * 1024) {
      onNotify(`Files can be up to ${MAX_FILE_MB} MB.`)
      return
    }
    try {
      const url = await readAsDataUrl(file)
      send(file.name, {
        type: attachmentType(file.type),
        url,
        filename: file.name,
        file_size_bytes: file.size,
        mimetype: file.type,
      })
    } catch (error) {
      onNotify(error.message)
    }
  }

  const closeSearch = () => {
    setIsSearchOpen(false)
    setSearchQuery('')
  }

  return (
    <div className="whatsapp-main">
      <WhatsAppConversationHeader
        chat={chat}
        isEve={isEve}
        isTyping={isTyping}
        typingText={typingText}
        isSearchOpen={isSearchOpen}
        onToggleSearch={() => (isSearchOpen ? closeSearch() : setIsSearchOpen(true))}
        isSummarizing={isSummarizing}
        onBack={onBack}
        onOpenInfoDrawer={onOpenInfoDrawer}
        onSummarizeChat={onSummarizeChat}
        formatParticipantsSubtitle={formatParticipantsSubtitle}
      />

      {isSearchOpen && (
        <div className="whatsapp-inchat-search-bar">
          <Search size={16} className="whatsapp-inchat-search-icon" />
          <input
            type="text"
            placeholder="Search in this conversation..."
            aria-label="Search in this conversation"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            autoFocus
          />
          {searchQuery && (
            <span className="whatsapp-inchat-search-count">
              {displayedMessages.length} match{displayedMessages.length !== 1 ? 'es' : ''}
            </span>
          )}
          <button type="button" className="whatsapp-icon-btn small" onClick={closeSearch} aria-label="Close search">
            <X size={14} />
          </button>
        </div>
      )}

      <WhatsAppMessagesFeed
        chat={chat}
        isEve={isEve}
        isTyping={isTyping}
        isLoading={isLoading}
        loadFailed={loadFailed}
        onReload={onReload}
        hasMoreMessages={hasMoreMessages}
        isLoadingMore={isLoadingMore}
        displayedMessages={displayedMessages}
        messages={messages}
        openMenu={openMenu}
        menuRef={menuRef}
        messagesFeedRef={messagesFeedRef}
        messagesEndRef={messagesEndRef}
        onScroll={handleFeedScroll}
        onContentLoad={handleContentLoad}
        onLoadOlder={loadOlder}
        resolveReactionSender={resolveReactionSender}
        actions={messageActions}
      />

      <WhatsAppComposer
        isEve={isEve}
        inputText={inputText}
        setInputText={setInputText}
        replyingTo={replyingTo}
        onCancelReply={() => setReplyingTo(null)}
        showEmojiPicker={showEmojiPicker}
        setShowEmojiPicker={setShowEmojiPicker}
        isDrafting={isDrafting}
        onGenerateDraft={() => onGenerateEveDraft(chat.id)}
        onSubmit={handleSend}
        onSendExpression={send}
        onSendFile={handleSendFile}
      />

      <WhatsAppModals
        infoMessage={infoMessage}
        onCloseInfo={() => setInfoMessage(null)}
        mediaMessage={mediaMessage}
        onCloseMedia={() => setMediaMessage(null)}
        reactionMessage={reactionMessage}
        onCloseReactions={() => setReactionMessage(null)}
        resolveReactionSender={resolveReactionSender}
        onDownload={download}
      />
    </div>
  )
})
