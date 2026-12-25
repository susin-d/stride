import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import { Maximize2, Minimize2, ShieldCheck, X } from 'lucide-react'
import { AiGlobeIcon } from './ui/AiGlobeIcon'
import { ConfirmDialog } from './ui/ConfirmDialog'
import { EveModalSessions } from './eve/EveModalSessions'
import { EvePanelComposer } from './eve/EvePanelComposer'
import { EvePanelMessages } from './eve/EvePanelMessages'
import { openResult } from './eve/results/openResult'
import { useEvePanelChat } from './eve/useEvePanelChat'
import { buildActivePageContext } from '../utils/imageAttachments'

/**
 * EveAssistantPanel — inline side panel that sits in the app-shell flex row
 * and pushes page content. Resizable via a drag handle on the left edge.
 */
export function EveAssistantPanel({
  isOpen = true,
  activePage,
  onClose,
  onNavigate,
  onWorkspaceChanged,
  callCenter,
  width,
  onResize,
  onResizeStateChange,
  maxWidth,
}) {
  const pageContext = useMemo(() => buildActivePageContext(activePage), [activePage])
  const chat = useEvePanelChat({ isOpen, onNavigate, onWorkspaceChanged, callCenter, pageContext })
  const [isExpanded, setIsExpanded] = useState(false)
  const panelRef = useRef(null)
  const dragStartX = useRef(null)
  const dragStartWidth = useRef(null)
  const titleId = useId()

  /* Escape closes panel */
  useEffect(() => {
    if (!isOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  /* ── Drag resize ── */
  const handleDragStart = useCallback((event) => {
    event.preventDefault()
    dragStartX.current = event.clientX
    dragStartWidth.current = panelRef.current?.offsetWidth ?? width
    onResizeStateChange?.(true)

    const handleMouseMove = (moveEvent) => {
      const delta = dragStartX.current - moveEvent.clientX
      onResize(dragStartWidth.current + delta)
    }

    const handleMouseUp = () => {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
      onResizeStateChange?.(false)
    }

    document.body.style.cursor = 'ew-resize'
    document.body.style.userSelect = 'none'
    document.addEventListener('mousemove', handleMouseMove)
    document.addEventListener('mouseup', handleMouseUp)
  }, [onResize, onResizeStateChange, width])

  const handleToggleWide = () => {
    const nextExpanded = !isExpanded
    setIsExpanded(nextExpanded)
    onResize(nextExpanded ? Math.min(maxWidth, Math.round(window.innerWidth * 0.65)) : 480)
  }

  // Results open beside the chat of the full page
  const showResult = (result) => {
    openResult(result)
    onNavigate?.('eve')
  }

  return (
    <aside
      ref={panelRef}
      className="eve-assistant-panel eve-assistant-panel--inline"
      role="complementary"
      aria-label="Eve AI assistant"
      aria-labelledby={titleId}
    >
      {/* ── Drag resize handle ── */}
      <div
        className="eve-panel-resize-handle"
        onMouseDown={handleDragStart}
        role="separator"
        aria-label="Drag to resize Eve panel"
        aria-orientation="vertical"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === 'ArrowLeft') onResize(width + 20)
          if (e.key === 'ArrowRight') onResize(width - 20)
        }}
      />

      {/* ── Header ── */}
      <header className="eve-panel-header">
        <div className="eve-panel-heading">
          <div className="eve-panel-avatar" aria-hidden="true"><AiGlobeIcon size={28} showRing={false} thinking={chat.isSending} /></div>
          <div>
            <h2 id={titleId}>Eve</h2>
            <p>AI workspace assistant</p>
          </div>
        </div>
        <div className="eve-panel-controls">
          <span className="eve-status"><span className="eve-status-dot" />Connected</span>
          <button
            className="icon-button"
            type="button"
            onClick={handleToggleWide}
            aria-label={isExpanded ? 'Reduce Eve assistant width' : 'Expand Eve assistant'}
          >
            {isExpanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </button>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close Eve assistant">
            <X size={16} />
          </button>
        </div>
      </header>

      <EveModalSessions
        sessions={chat.sessions}
        activeSessionId={chat.activeSessionId}
        isLoadingSessions={chat.isLoadingSessions}
        onNewChat={chat.startNewChat}
        onSelectSession={chat.selectSession}
        onDeleteSession={chat.setSessionToDelete}
      />

      {/* ── Context Banner ── */}
      <div className="eve-context-banner" aria-label="Eve workspace access">
        <ShieldCheck size={14} />
        <span>Private workspace access — your integrations and secrets stay protected.</span>
      </div>

      {/* ── Conversation Body ── */}
      <div className="eve-panel-body">
        <EvePanelMessages
          messages={chat.messages}
          isSending={chat.isSending}
          streamText={chat.streamText}
          thinkingText={chat.thinkingText}
          steps={chat.steps}
          error={chat.error}
          onOpen={showResult}
          onReply={chat.reply}
          onChangePlan={chat.setDraft}
        />
      </div>

      <EvePanelComposer chat={chat} isOpen={isOpen} />

      <ConfirmDialog
        isOpen={Boolean(chat.sessionToDelete)}
        title="Delete Eve conversation"
        message={`Delete "${chat.sessionToDelete?.title ?? ''}"? This conversation will be permanently removed.`}
        confirmLabel="Delete conversation"
        onConfirm={chat.confirmDeleteSession}
        onCancel={() => chat.setSessionToDelete(null)}
      />
    </aside>
  )
}
