import { useEffect, useRef } from 'react'
import { Globe, ImagePlus, ListChecks, Play, Send, Square, X } from 'lucide-react'
import { ModelSelectorDropdown } from '../ui/ModelSelectorDropdown'

const MAX_CHARS = 20_000

/** Message field of the Eve side panel & overlay, with image paste, mode toggles, and prompt queue. */
export function EvePanelComposer({ chat, isOpen }) {
  const {
    activeSkillId,
    addImages,
    attachments = [],
    clearQueue,
    draft,
    isSending,
    promptQueue,
    removeAttachment,
    removeFromQueue,
    runQueue,
    selectedModel,
    setDraft,
    setSelectedModel,
    stopGenerating,
    toggleSkill,
  } = chat
  const composerRef = useRef(null)
  const fileInputRef = useRef(null)

  /* Focus composer when panel opens without scrolling ancestors */
  useEffect(() => {
    if (!isOpen) return
    const frame = window.requestAnimationFrame(() => composerRef.current?.focus({ preventScroll: true }))
    return () => window.cancelAnimationFrame(frame)
  }, [isOpen])

  const handlePaste = (event) => {
    const items = Array.from(event.clipboardData?.items || [])
    const imageFiles = items
      .filter((item) => item.kind === 'file' && item.type.startsWith('image/'))
      .map((item) => item.getAsFile())
      .filter(Boolean)
    if (imageFiles.length) {
      event.preventDefault()
      addImages?.(imageFiles)
    }
  }

  const canSubmit = Boolean(draft.trim() || attachments.length > 0)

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
        {attachments.length > 0 && (
          <div className="eve-attach-strip" aria-label="Attached images">
            {attachments.map((att, idx) => (
              <div key={`${att.name}-${idx}`} className="eve-attach-thumb">
                <img src={att.data_url} alt={att.name} />
                <button
                  type="button"
                  className="eve-attach-remove"
                  aria-label={`Remove ${att.name}`}
                  onClick={() => removeAttachment?.(idx)}
                >
                  <X size={11} />
                </button>
              </div>
            ))}
          </div>
        )}
        <textarea
          ref={composerRef}
          id="eve-message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onPaste={handlePaste}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }
          }}
          placeholder="Ask anything or paste an image…"
          rows="2"
          maxLength={MAX_CHARS}
        />
        <div className="eve-composer-footer">
          <div className="eve-composer-meta">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif"
              multiple
              hidden
              onChange={(event) => {
                if (event.target.files?.length) addImages?.(event.target.files)
                event.target.value = ''
              }}
            />
            <button
              type="button"
              className="eve-mode-btn"
              onClick={() => fileInputRef.current?.click()}
              aria-label="Attach image"
              title="Attach image (or Ctrl+V)"
              disabled={isSending}
            >
              <ImagePlus size={14} aria-hidden="true" />
            </button>
            <button
              type="button"
              className={`eve-mode-btn ${activeSkillId === 'research' ? 'is-active' : ''}`}
              onClick={() => toggleSkill?.('research')}
              aria-pressed={activeSkillId === 'research'}
              title="Deep research mode"
              disabled={isSending}
            >
              <Globe size={13} aria-hidden="true" />
              <span>Research</span>
            </button>
            <button
              type="button"
              className={`eve-mode-btn ${activeSkillId === 'plan' ? 'is-active' : ''}`}
              onClick={() => toggleSkill?.('plan')}
              aria-pressed={activeSkillId === 'plan'}
              title="Plan & execute mode"
              disabled={isSending}
            >
              <ListChecks size={13} aria-hidden="true" />
              <span>Plan</span>
            </button>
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
            <button className="eve-send-button" type="submit" disabled={!canSubmit} aria-label={isSending ? 'Queue message' : 'Send message'}>
              <Send size={15} />
            </button>
          </div>
        </div>
        <div className="eve-char-bar" style={{ '--char-progress': draft.length / MAX_CHARS }} />
      </div>
    </form>
  )
}
