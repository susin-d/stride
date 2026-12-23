/** Messages feed — single responsibility: render scrollable message list. */
import { memo, useMemo } from 'react'
import { Bot, User, Users } from 'lucide-react'
import { WhatsAppMessageBubble } from './WhatsAppMessageBubble'

function EmptyFeed({ chat, isEve, isLoading, loadFailed, onReload }) {
  if (isLoading) {
    return (
      <div className="whatsapp-loading-older" role="status">
        <div className="whatsapp-loading-spinner" />
        <span>Loading messages...</span>
      </div>
    )
  }
  if (loadFailed) {
    return (
      <div className="whatsapp-feed-empty" role="alert">
        <p className="whatsapp-feed-empty-title">Could not load the messages</p>
        <button type="button" className="secondary-button" onClick={onReload}>
          Try again
        </button>
      </div>
    )
  }
  const Icon = isEve ? Bot : chat.is_group ? Users : User
  return (
    <div className="whatsapp-feed-empty">
      <div className="whatsapp-feed-empty-icon">
        <Icon size={20} />
      </div>
      <p className="whatsapp-feed-empty-title">No messages in this conversation yet</p>
      <p className="whatsapp-feed-empty-text">
        {isEve ? 'Ask Eve anything to get started.' : `Send a message below to start chatting with ${chat.name || 'this contact'}.`}
      </p>
    </div>
  )
}

/** Memoised, so typing in the composer does not touch the messages. */
export const WhatsAppMessagesFeed = memo(function WhatsAppMessagesFeed({
  chat,
  isEve,
  isTyping,
  isLoading,
  loadFailed,
  onReload,
  hasMoreMessages,
  isLoadingMore,
  displayedMessages,
  messages,
  openMenu,
  menuRef,
  messagesFeedRef,
  messagesEndRef,
  onScroll,
  onContentLoad,
  onLoadOlder,
  resolveReactionSender,
  actions,
}) {
  const messagesById = useMemo(() => new Map(messages.map((message) => [message.id, message])), [messages])

  return (
    // Load events do not bubble; the capture handler sees every photo that finishes loading.
    <div className="whatsapp-messages-feed" ref={messagesFeedRef} onScroll={onScroll} onLoadCapture={onContentLoad}>
      {displayedMessages.length === 0 && (
        <EmptyFeed chat={chat} isEve={isEve} isLoading={isLoading} loadFailed={loadFailed} onReload={onReload} />
      )}
      {isLoadingMore && (
        <div className="whatsapp-loading-older" role="status">
          <div className="whatsapp-loading-spinner" />
          <span>Loading earlier messages...</span>
        </div>
      )}
      {!isLoadingMore && hasMoreMessages && displayedMessages.length > 0 && (
        <div className="whatsapp-loading-older-wrapper">
          <button type="button" className="whatsapp-load-more-btn" onClick={onLoadOlder}>
            Load earlier messages
          </button>
        </div>
      )}

      {displayedMessages.map((msg) => {
        const isMenuOpen = openMenu?.messageId === msg.id
        const reactionTitle = (msg.reactions || [])
          .map((reaction) => `${resolveReactionSender(reaction).name}: ${reaction.emoji}`)
          .join('\n')
        return (
          <WhatsAppMessageBubble
            key={msg.id}
            msg={msg}
            isGroup={chat.is_group}
            quotedMsg={messagesById.get(msg.reply_to_message_id)}
            isMenuOpen={isMenuOpen}
            menuPlacement={isMenuOpen ? openMenu.placement : undefined}
            menuRef={menuRef}
            reactionTitle={reactionTitle}
            actions={actions}
          />
        )
      })}

      {isTyping && (
        <div className="whatsapp-message-row incoming is-typing-row">
          <div className="whatsapp-message-wrapper incoming">
            <div className="whatsapp-message-bubble whatsapp-typing-bubble">
              <span className="whatsapp-typing-dot-anim" />
              <span className="whatsapp-typing-dot-anim" />
              <span className="whatsapp-typing-dot-anim" />
            </div>
          </div>
        </div>
      )}
      <div ref={messagesEndRef} />
    </div>
  )
})
