import { useEffect, useId, useMemo } from 'react'
import { Eye, EyeOff, Maximize2, PanelRightOpen, Plus, X } from 'lucide-react'
import { AiGlobeIcon } from './ui/AiGlobeIcon'
import { EvePanelComposer } from './eve/EvePanelComposer'
import { EvePanelMessages } from './eve/EvePanelMessages'
import { openResult } from './eve/results/openResult'
import { useEvePanelChat } from './eve/useEvePanelChat'
import { buildActivePageContext } from '../utils/imageAttachments'

/**
 * EveOverlayAssistant — floating Notion AI–style assistant popover anchored
 * to the bottom-right corner of the workspace.
 */
export function EveOverlayAssistant({
  isOpen,
  activePage,
  onClose,
  onDockSide,
  onNavigate,
  onWorkspaceChanged,
  callCenter,
}) {
  const pageContext = useMemo(() => buildActivePageContext(activePage), [activePage])
  const chat = useEvePanelChat({ isOpen, onNavigate, onWorkspaceChanged, callCenter, pageContext })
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
            {pageContext ? (
              <button
                type="button"
                className={`eve-context-pill ${chat.contextEnabled ? 'is-on' : ''}`}
                onClick={chat.toggleContext}
                title={chat.contextEnabled ? 'Screen context active — click to pause' : 'Screen context paused — click to enable'}
              >
                {chat.contextEnabled ? <Eye size={10} aria-hidden="true" /> : <EyeOff size={10} aria-hidden="true" />}
                <span>{chat.isSending ? 'Thinking…' : pageContext.title}</span>
              </button>
            ) : (
              <span>{chat.isSending ? 'Thinking…' : 'Workspace assistant'}</span>
            )}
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
