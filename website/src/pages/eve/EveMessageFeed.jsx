import { useEffect } from 'react'
import { ArrowDown } from 'lucide-react'
import { LoadingState } from '../../components/ui/LoadingState'
import { EveErrorBanner } from './EveErrorBanner'
import { EveMessage } from './EveMessage'
import { EveStarters } from './EveStarters'
import { useStickToBottom } from './useStickToBottom'

export function EveMessageFeed({ chat, error }) {
  const { messages, isBusy, isLoadingChat, isSending, streamText, thinkingText, steps, lastUserIndex } = chat
  const isEmpty = !messages.length && !isSending && !isLoadingChat
  const { scrollRef, contentRef, isAtBottom, handleScroll, scrollToBottom } = useStickToBottom({ isEnabled: !isEmpty })

  // The user's own message is always brought into view
  useEffect(() => {
    if (isSending) scrollToBottom()
  }, [isSending, scrollToBottom])

  return (
    <div className="eve-feed-frame">
      <div ref={scrollRef} className="eve-messages-feed" onScroll={handleScroll}>
        <div ref={contentRef} className="eve-feed-content" role="log" aria-live="polite" aria-busy={isSending} aria-label="Conversation with Eve">
          {isLoadingChat && <LoadingState label="Opening chat…" />}
          {messages.map((message, index) => (
            <EveMessage
              key={index}
              message={message}
              isBusy={isBusy}
              onReply={chat.reply}
              onChangePlan={chat.setDraft}
              onEdit={index === lastUserIndex ? chat.resendLast : undefined}
              onRetry={index === messages.length - 1 && message.role === 'assistant' ? () => chat.resendLast() : undefined}
            />
          ))}
          {isSending && (
            <EveMessage isLive onReply={chat.reply} onChangePlan={chat.setDraft} message={{ role: 'assistant', content: streamText, thinking: thinkingText, steps }} />
          )}
          {error && <EveErrorBanner message={error} onRetry={!isBusy && lastUserIndex >= 0 ? () => chat.resendLast() : undefined} />}
          {isEmpty && !error && <EveStarters onChoose={chat.setDraft} />}
        </div>
      </div>
      {!isAtBottom && !isEmpty && (
        <button type="button" className="eve-jump-button" onClick={scrollToBottom}>
          <ArrowDown size={14} aria-hidden="true" />
          Jump to latest
        </button>
      )}
    </div>
  )
}
