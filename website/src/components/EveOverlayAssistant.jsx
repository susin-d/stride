import { useEffect, useId } from 'react'
import { Maximize2, PanelRightOpen, Plus, X } from 'lucide-react'
import { AiGlobeIcon } from './ui/AiGlobeIcon'
import { EvePanelComposer } from './eve/EvePanelComposer'
import { EvePanelMessages } from './eve/EvePanelMessages'
import { openResult } from './eve/results/openResult'
import { useEvePanelChat } from './eve/useEvePanelChat'

const QUICK_PROMPTS = [
  'Plan my day around open slots',
  'Summarize my pending tasks',
  'Check for schedule conflicts',
]

/**
 * EveOverlayAssistant — floating Notion AI–style assistant popover anchored
 * to the bottom-right corner of the workspace.
 */
export function EveOverlayAssistant({
  isOpen,
  onClose,
  onDockSide,
  onNavigate,
  onWorkspaceChanged,
  callCenter,
}) {
  const chat = useEvePanelChat({ onNavigate, onWorkspaceChanged, callCenter })
  const titleId = useId()

  useEffect(() => {
    if (!isOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  if (!isOpen) return null

  const showResult = (result) => {
    openResult(result)
    onClose()
    onNavigate?.('eve')
  }

  const hasUserMessages = chat.messages.some((m) => m.role === 'user')

  const handleQuickPrompt = (prompt) => {
    chat.setDraft(prompt)
    window.requestAnimationFrame(() => {
      const form = document.querySelector('.eve-overlay-panel .eve-composer')
      form?.requestSubmit()
    })
  }

  return (
    <section
      className="eve-overlay-panel"
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
    >
      <header className="eve-overlay-header">
        <div className="eve-overlay-brand">
          <span className="eve-overlay-badge" aria-hidden="true">
            <AiGlobeIcon size={24} showRing={false} thinking={chat.isSending} />
          </span>
          <div className="eve-overlay-titles">
            <h2 id={titleId}>Eve</h2>
            <span>{chat.isSending ? 'Thinking…' : 'Workspace assistant'}</span>
          </div>
        </div>

        <div className="eve-overlay-controls">
          <button
            type="button"
            className="eve-overlay-icon-btn"
            onClick={chat.startNewChat}
            aria-label="New conversation"
            title="New conversation"
          >
            <Plus size={15} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="eve-overlay-icon-btn"
            onClick={() => {
              onClose()
              onDockSide?.()
            }}
            aria-label="Dock to side panel"
            title="Dock to side panel"
          >
            <PanelRightOpen size={15} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="eve-overlay-icon-btn"
            onClick={() => {
              onClose()
              onNavigate?.('eve')
            }}
            aria-label="Open full Eve page"
            title="Open full Eve page"
          >
            <Maximize2 size={14} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="eve-overlay-icon-btn"
            onClick={onClose}
            aria-label="Close overlay assistant"
            title="Close (Esc)"
          >
            <X size={15} aria-hidden="true" />
          </button>
        </div>
      </header>

      <div className="eve-overlay-body">
        {!hasUserMessages && (
          <div className="eve-overlay-starters">
            <p className="eve-overlay-starters-label">Try asking</p>
            <div className="eve-overlay-starters-list">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="eve-overlay-starter-chip"
                  onClick={() => handleQuickPrompt(prompt)}
                  disabled={chat.isSending}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        <EvePanelMessages
          messages={chat.messages}
          isSending={chat.isSending}
          streamText={chat.streamText}
          thinkingText={chat.thinkingText}
          steps={chat.steps}
          error={chat.error}
          onOpenArtifact={showResult}
          onOpenProject={showResult}
        />
      </div>

      <div className="eve-overlay-composer">
        <EvePanelComposer chat={chat} isOpen={isOpen} />
      </div>
    </section>
  )
}
