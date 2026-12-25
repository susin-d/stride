import { useEffect, useRef } from 'react'
import { Play, Send, Square, X } from 'lucide-react'
import { ModelSelectorDropdown } from '../ui/ModelSelectorDropdown'

const MAX_CHARS = 20_000

/** Message field of the Eve side panel, with the prompts waiting for the current answer. */
export function EvePanelComposer({ chat, isOpen }) {
  const { clearQueue, draft, isSending, promptQueue, removeFromQueue, runQueue } = chat
  const { selectedModel, setDraft, setSelectedModel, stopGenerating } = chat
  const composerRef = useRef(null)

  /* Focus composer when panel opens without scrolling ancestors */
  useEffect(() => {
    if (!isOpen) return
    const frame = window.requestAnimationFrame(() => composerRef.current?.focus({ preventScroll: true }))
    return () => window.cancelAnimationFrame(frame)
  }, [isOpen])

  return (
    <form className="eve-composer" onSubmit={chat.handleSubmit}>
      {promptQueue.length > 0 && (
        <div className="eve-queue-strip" aria-label="Queued messages">
          <div className="eve-queue-list">
            {promptQueue.map((queuedPrompt, index) => (
              <span className="eve-queue-item" key={`${queuedPrompt}-${index}`}>
                <span className="eve-queue-item-text">{queuedPrompt}</span>
                <button
                  className="eve-queue-item-remove"
                  type="button"
                  onClick={() => removeFromQueue(index)}
                  aria-label="Remove queued message"
                >
                  <X size={12} />
                </button>
              </span>
            ))}
          </div>
          <button className="eve-queue-clear" type="button" onClick={clearQueue}>
            Clear queue
          </button>
        </div>
      )}
      <div className="eve-composer-field">
        <label className="eve-composer-label" htmlFor="eve-message">Message Eve</label>
        <textarea
          ref={composerRef}
          id="eve-message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }
          }}
          placeholder="Ask anything…"
          rows="2"
          maxLength={MAX_CHARS}
        />
        <div className="eve-composer-footer">
          <div className="eve-composer-meta">
            <ModelSelectorDropdown
              className="eve-panel-model-selector"
              value={selectedModel?.model || ''}
              onChange={(selection) => setSelectedModel(
                selection?.model ? { provider: selection.provider, model: selection.model } : null,
              )}
              direction="up"
              showIcon={false}
              placeholder="Default model"
              disabled={isSending}
            />
            <span className="eve-composer-hint">{isSending ? '⏎ to queue' : '⏎ to send'}</span>
          </div>
          <div className="eve-composer-actions">
            {promptQueue.length > 0 && (
              <button className="eve-queue-run" type="button" onClick={runQueue} disabled={isSending}>
                <Play size={13} />
                Run queue ({promptQueue.length})
              </button>
            )}
            {isSending && (
              <button className="eve-stop-button" type="button" onClick={stopGenerating} aria-label="Stop generating" title="Stop">
                <Square size={13} />
              </button>
            )}
            <button className="eve-send-button" type="submit" disabled={!draft.trim()} aria-label={isSending ? 'Queue message' : 'Send message'}>
              <Send size={15} />
            </button>
          </div>
        </div>
        <div className="eve-char-bar" style={{ '--char-progress': draft.length / MAX_CHARS }} />
      </div>
    </form>
  )
}
