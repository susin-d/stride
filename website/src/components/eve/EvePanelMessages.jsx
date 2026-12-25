import { useEffect, useRef } from 'react'
import { Markdown } from '../ui/Markdown'
import { EveSources } from './EveSources'
import { EveSteps } from './EveSteps'

export function EvePanelMessages({ messages, isSending, streamText, thinkingText, steps, error, ...resultHandlers }) {
  const messagesListRef = useRef(null)

  /* Auto-scroll messages container only (never scrolls outer page/layout) */
  useEffect(() => {
    const container = messagesListRef.current
    if (!container) return
    container.scrollTop = container.scrollHeight
  }, [messages, isSending, streamText, thinkingText, steps])

  return (
    <div ref={messagesListRef} className="eve-messages" aria-live="polite" aria-label="Eve conversation">
      {messages.map((message, index) => (
        <div className={`eve-message ${message.role}`} key={`${message.role}-${index}`}>
          {message.role === 'assistant' ? (
            <>
              <EveSteps steps={message.steps} {...resultHandlers} />
              <div className="eve-message-md">
                <Markdown content={message.content} />
              </div>
              <EveSources steps={message.steps} />
            </>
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
      <EveSteps steps={steps} {...resultHandlers} />
      {streamText && (
        <div className="eve-message assistant">
          <div className="eve-message-md">
            <Markdown content={streamText} />
          </div>
        </div>
      )}
      {isSending && !streamText && !thinkingText && !steps.length && (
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
