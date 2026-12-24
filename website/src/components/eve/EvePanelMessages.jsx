import { useEffect, useRef } from 'react'
import { Wrench } from 'lucide-react'
import { Markdown } from '../ui/Markdown'

export function EvePanelMessages({ messages, isSending, streamText, thinkingText, activeTool, error }) {
  const messagesListRef = useRef(null)

  /* Auto-scroll messages container only (never scrolls outer page/layout) */
  useEffect(() => {
    const container = messagesListRef.current
    if (!container) return
    container.scrollTop = container.scrollHeight
  }, [messages, isSending, streamText, thinkingText, activeTool])

  return (
    <div ref={messagesListRef} className="eve-messages" aria-live="polite" aria-label="Eve conversation">
      {messages.map((message, index) => (
        <div className={`eve-message ${message.role}`} key={`${message.role}-${index}`}>
          {message.role === 'assistant' ? (
            <div className="eve-message-md">
              <Markdown content={message.content} />
            </div>
          ) : (
            <p>{message.content}</p>
          )}
        </div>
      ))}
      {thinkingText && (
        <div className="eve-panel-thinking">
          <span className="eve-panel-thinking-label">Thinking…</span>
          <span className="eve-panel-thinking-text">{thinkingText}</span>
        </div>
      )}
      {activeTool && (
        <div className="eve-panel-tool">
          <Wrench size={12} />
          <span>Using tool: {activeTool}</span>
        </div>
      )}
      {streamText && (
        <div className="eve-message assistant">
          <div className="eve-message-md">
            <Markdown content={streamText} />
          </div>
        </div>
      )}
      {isSending && !streamText && !thinkingText && !activeTool && (
        <div className="eve-message assistant">
          <p>
            <span className="eve-typing-dots" aria-label="Eve is thinking">
              <span /><span /><span />
            </span>
          </p>
        </div>
      )}
      {error && <p className="eve-error" role="alert">{error}</p>}
    </div>
  )
}
