import { useCallback, useEffect, useRef, useState } from 'react'
import { PanelLeftClose, PanelLeftOpen, SlidersHorizontal, X } from 'lucide-react'
import { getGroupModuleKey, navigationItems, resolveNavId } from '../config/navigation'
import { StrideLogo } from './StrideLogo'
import { RAIL_MEDIA_QUERY } from './sidebarHoverIntent'
import { usePersistentState } from '../hooks/usePersistentState'
import { SIDEBAR_LAYOUT_KEY } from '../lib/storageKeys'
import { sidebarGroups } from './sidebarPreferences'
import { SidebarPreferencesDialog } from './SidebarPreferencesDialog'

const RESIZE_KEYBOARD_STEP = 12

function useRailCapable() {
  const [railCapable, setRailCapable] = useState(() =>
    typeof window === 'undefined' ? true : !window.matchMedia(RAIL_MEDIA_QUERY).matches,
  )

  useEffect(() => {
    const query = window.matchMedia(RAIL_MEDIA_QUERY)
    const update = () => setRailCapable(!query.matches)
    update()
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])

  return railCapable
}

export function Sidebar({
  activePage,
  isExpanded,
  isOpen,
  width = 244,
  minWidth = 180,
  maxWidth = 420,
  onResize,
  onResetWidth,
  onClose,
  onNavigate,
  onToggleExpand,
}) {
  const sidebarRef = useRef(null)
  const navRef = useRef(null)
  const dragStartX = useRef(null)
  const dragStartWidth = useRef(null)
  const railCapable = useRailCapable()
  const [hoveredItem, setHoveredItem] = useState(null)
  const [isResizing, setIsResizing] = useState(false)

  const [preferences, setPreferences] = usePersistentState(SIDEBAR_LAYOUT_KEY, {})
  const [editing, setEditing] = useState(false)
  const groups = sidebarGroups(navigationItems, preferences)
  const expanded = Boolean(isOpen) || !railCapable || Boolean(isExpanded)
  const resolvedActivePage = resolveNavId(activePage)

  const handleNavigate = (page) => {
    onNavigate(page)
    onClose()
    setHoveredItem(null)
  }

  const handleToggleExpand = () => {
    setHoveredItem(null)
    onToggleExpand()
  }

  // Tooltip pills are only useful on the collapsed desktop rail.
  const showTooltip = (event, label) => {
    if (!railCapable || expanded) return
    const rect = event.currentTarget.getBoundingClientRect()
    setHoveredItem({ label, top: rect.top + rect.height / 2 })
  }

  const handleResizeStart = useCallback((event) => {
    if (!onResize) return
    event.preventDefault()
    dragStartX.current = event.clientX
    dragStartWidth.current = sidebarRef.current?.offsetWidth ?? width
    setIsResizing(true)
    document.body.style.cursor = 'ew-resize'
    document.body.style.userSelect = 'none'

    const handleMouseMove = (moveEvent) => {
      const delta = moveEvent.clientX - dragStartX.current
      onResize(dragStartWidth.current + delta)
    }

    const handleMouseUp = () => {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
      document.body.style.cursor = ''
      document.body.style.userSelect = ''
      setIsResizing(false)
    }

    document.addEventListener('mousemove', handleMouseMove)
    document.addEventListener('mouseup', handleMouseUp)
  }, [onResize, width])

  const handleResizeKeyDown = useCallback((event) => {
    if (!onResize) return
    if (event.key === 'ArrowRight') {
      event.preventDefault()
      onResize(width + RESIZE_KEYBOARD_STEP)
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault()
      onResize(width - RESIZE_KEYBOARD_STEP)
    } else if (event.key === 'Home') {
      event.preventDefault()
      onResize(minWidth)
    } else if (event.key === 'End') {
      event.preventDefault()
      onResize(maxWidth)
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      onResetWidth?.()
    }
  }, [onResize, onResetWidth, width, minWidth, maxWidth])

  return (
    <>
      <aside
        ref={sidebarRef}
        className={`sidebar ${expanded ? 'expanded' : ''} ${isOpen ? 'open' : ''} ${isResizing ? 'is-resizing' : ''}`}
        onScroll={() => setHoveredItem(null)}
      >
        <div className="sidebar-header-row">
          <div
            className="sidebar-brand"
            onClick={expanded ? () => handleNavigate('dashboard') : handleToggleExpand}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => e.key === 'Enter' && (expanded ? handleNavigate('dashboard') : handleToggleExpand())}
            title={expanded ? 'Stride Dashboard' : 'Expand sidebar'}
            aria-label={expanded ? 'Stride Dashboard' : 'Expand sidebar'}
          >
            <StrideLogo size={28} />
            <span className="sidebar-brand-name">Stride</span>
          </div>

          {isOpen && (
            <button
              type="button"
              className="close-button"
              onClick={onClose}
              aria-label="Close navigation"
            >
              <X size={18} />
            </button>
          )}
        </div>

        <nav ref={navRef} aria-label="Main navigation">
          {groups.map(({ group, items }) => {
            const visible = items.filter(({ hidden }) => !hidden)
            if (!visible.length) return null
            return (
              <div className="sidebar-nav-group" key={group} data-group={getGroupModuleKey(group)}>
                <span className="sidebar-nav-group-label" aria-hidden="true">{group}</span>
                {visible
                  .map(({ id, label, icon: Icon, module: itemModule }) => {
                    const isActive = resolvedActivePage === id
                    return (
                      <button
                        key={id}
                        className={`nav-item ${isActive ? 'active' : ''}`}
                        data-module={itemModule || id}
                        onClick={() => handleNavigate(id)}
                        onMouseEnter={(e) => showTooltip(e, label)}
                        onMouseLeave={() => setHoveredItem(null)}
                        onFocus={(e) => showTooltip(e, label)}
                        onBlur={() => setHoveredItem(null)}
                        aria-current={isActive ? 'page' : undefined}
                        aria-label={label}
                      >
                        <Icon size={18} aria-hidden="true" />
                        <span className="nav-item-label">{label}</span>
                      </button>
                    )
                  })}
              </div>
            )
          })}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            className="sidebar-footer-toggle"
            onClick={() => { setHoveredItem(null); setEditing(true) }}
            aria-label="Customize sidebar"
            aria-haspopup="dialog"
            title="Customize sidebar"
          >
            <SlidersHorizontal size={18} aria-hidden="true" />
            <span className="sidebar-footer-label">Customize sidebar</span>
          </button>
          <button
            type="button"
            className="sidebar-footer-toggle"
            onClick={handleToggleExpand}
            onMouseEnter={(e) => showTooltip(e, isExpanded ? 'Collapse sidebar' : 'Expand sidebar')}
            onMouseLeave={() => setHoveredItem(null)}
            onFocus={(e) => showTooltip(e, isExpanded ? 'Collapse sidebar' : 'Expand sidebar')}
            onBlur={() => setHoveredItem(null)}
            aria-label={isExpanded ? 'Collapse sidebar' : 'Expand sidebar'}
            aria-expanded={expanded}
            aria-pressed={isExpanded}
          >
            {isExpanded ? <PanelLeftClose size={18} aria-hidden="true" /> : <PanelLeftOpen size={18} aria-hidden="true" />}
            <span className="sidebar-footer-label">{isExpanded ? 'Collapse' : 'Expand'}</span>
          </button>
        </div>

        {railCapable && isExpanded && onResize && (
          <div
            className={`sidebar-resize-handle ${isResizing ? 'is-active' : ''}`}
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize sidebar"
            aria-valuenow={width}
            aria-valuemin={minWidth}
            aria-valuemax={maxWidth}
            tabIndex={0}
            onMouseDown={handleResizeStart}
            onDoubleClick={onResetWidth}
            onKeyDown={handleResizeKeyDown}
            title="Drag to resize sidebar (double-click to reset)"
          />
        )}
      </aside>

      <SidebarPreferencesDialog
        open={editing}
        onClose={() => setEditing(false)}
        groups={groups}
        onChange={setPreferences}
      />

      {!expanded && hoveredItem && (
        <div
          className="sidebar-tooltip-pill"
          style={{ top: `${hoveredItem.top}px` }}
          role="tooltip"
        >
          {hoveredItem.label}
        </div>
      )}

      {isOpen && (
        <button
          className="backdrop"
          onClick={onClose}
          aria-label="Close navigation"
        />
      )}
    </>
  )
}
