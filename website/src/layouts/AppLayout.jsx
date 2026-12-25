import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { Header } from '../components/Header'
import { Sidebar } from '../components/Sidebar'
import { MobileTabBar } from '../components/MobileTabBar'
import { NetworkStatus } from '../components/NetworkStatus'
import { AiGlobeIcon, HeaderTabsContext } from '../components/ui'
import '../App.css'
import { EVE_PANEL_WIDTH_KEY, SIDEBAR_EXPANDED_KEY, SIDEBAR_WIDTH_KEY } from '../lib/storageKeys'

const EveAssistantPanel = lazy(() =>
  import('../components/EveAssistantPanel').then((m) => ({ default: m.EveAssistantPanel })),
)
const EveOverlayAssistant = lazy(() =>
  import('../components/EveOverlayAssistant').then((m) => ({ default: m.EveOverlayAssistant })),
)

const SIDEBAR_DEFAULT_WIDTH = 244
const SIDEBAR_MIN_WIDTH = 180
const SIDEBAR_MAX_WIDTH = 420

const EVE_PANEL_DEFAULT_WIDTH = 480
const EVE_PANEL_MIN_WIDTH = 300
const EVE_PANEL_MAX_WIDTH = 760

// Shell gutters for pages that use PageTemplate variant="fill"; others scroll.
const LAYOUT_MODES = {
  whatsapp: 'layout-fullscreen',
  workspace: 'layout-fullscreen',
  dashboard: 'layout-fixed',
  scheduler: 'layout-fixed',
  eve: 'layout-fixed',
  'eve-chat': 'layout-fixed',
  chats: 'layout-fixed',
  calendar: 'layout-fixed',
  mails: 'layout-fixed',
  inbox: 'layout-fixed',
}

export function AppLayout({
  activePage,
  children,
  onNavigate,
  onCreate,
  callCenter,
  notifications,
  setNotifications,
  notificationsOpen,
  setNotificationsOpen,
  user,
  notificationsCanLoadMore,
  notificationsLoading,
  onLoadMoreNotifications,
  onWorkspaceChanged,
  onEveNewChat,
  onSignOut,
  onOpenSearch,
  workspaceData,
}) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarExpanded, setSidebarExpanded] = useState(
    () => localStorage.getItem(SIDEBAR_EXPANDED_KEY) !== 'false',
  )
  const [sidebarWidth, setSidebarWidth] = useState(() => {
    const saved = parseInt(localStorage.getItem(SIDEBAR_WIDTH_KEY), 10)
    return saved >= SIDEBAR_MIN_WIDTH && saved <= SIDEBAR_MAX_WIDTH ? saved : SIDEBAR_DEFAULT_WIDTH
  })
  const [eveOpen, setEveOpen] = useState(false)
  const [eveMounted, setEveMounted] = useState(false)
  const [overlayOpen, setOverlayOpen] = useState(false)
  const [overlayMounted, setOverlayMounted] = useState(false)
  const [eveResizing, setEveResizing] = useState(false)
  const [evePanelWidth, setEvePanelWidth] = useState(() => {
    const saved = parseInt(localStorage.getItem(EVE_PANEL_WIDTH_KEY), 10)
    return saved >= EVE_PANEL_MIN_WIDTH && saved <= EVE_PANEL_MAX_WIDTH ? saved : EVE_PANEL_DEFAULT_WIDTH
  })
  const [headerTabsSlot, setHeaderTabsSlot] = useState(null)
  const contentRef = useRef(null)
  const isSidebarExpanded = sidebarExpanded

  useEffect(() => {
    contentRef.current?.focus({ preventScroll: true })
  }, [activePage])

  useEffect(() => {
    localStorage.setItem(SIDEBAR_EXPANDED_KEY, String(sidebarExpanded))
  }, [sidebarExpanded])

  useEffect(() => {
    localStorage.setItem(SIDEBAR_WIDTH_KEY, String(sidebarWidth))
  }, [sidebarWidth])

  useEffect(() => {
    localStorage.setItem(EVE_PANEL_WIDTH_KEY, String(evePanelWidth))
  }, [evePanelWidth])

  useEffect(() => {
    if (eveOpen) {
      setEveMounted(true)
      setOverlayOpen(false)
    }
  }, [eveOpen])

  useEffect(() => {
    if (overlayOpen) setOverlayMounted(true)
  }, [overlayOpen])

  // Global Alt+E shortcut toggles the floating overlay assistant
  useEffect(() => {
    const handleShortcut = (event) => {
      if (event.altKey && event.key.toLowerCase() === 'e') {
        event.preventDefault()
        setOverlayOpen((open) => !open)
      }
    }
    document.addEventListener('keydown', handleShortcut)
    return () => document.removeEventListener('keydown', handleShortcut)
  }, [])

  // Listen for the global eve open event (from search palette etc.)
  useEffect(() => {
    const handleOpenEve = () => setEveOpen(true)
    window.addEventListener('stride:open-eve', handleOpenEve)
    return () => window.removeEventListener('stride:open-eve', handleOpenEve)
  }, [])

  const handleSidebarResize = useCallback((newWidth) => {
    const clamped = Math.min(SIDEBAR_MAX_WIDTH, Math.max(SIDEBAR_MIN_WIDTH, Math.round(newWidth)))
    setSidebarWidth(clamped)
  }, [])

  const handleSidebarResetWidth = useCallback(() => {
    setSidebarWidth(SIDEBAR_DEFAULT_WIDTH)
  }, [])

  const handleEveResize = useCallback((newWidth) => {
    const clamped = Math.min(EVE_PANEL_MAX_WIDTH, Math.max(EVE_PANEL_MIN_WIDTH, newWidth))
    setEvePanelWidth(clamped)
  }, [])

  return (
    <div
      className={`app-shell ${isSidebarExpanded ? 'sidebar-expanded' : ''} ${eveOpen ? 'eve-panel-open' : ''}`}
      style={{ '--sidebar-width': `${sidebarWidth}px`, '--eve-panel-width': `${evePanelWidth}px` }}
    >
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <NetworkStatus />
      <Sidebar
        activePage={activePage}
        isExpanded={isSidebarExpanded}
        isOpen={sidebarOpen}
        width={sidebarWidth}
        minWidth={SIDEBAR_MIN_WIDTH}
        maxWidth={SIDEBAR_MAX_WIDTH}
        onResize={handleSidebarResize}
        onResetWidth={handleSidebarResetWidth}
        onNavigate={onNavigate}
        onClose={() => setSidebarOpen(false)}
        onToggleExpand={() => setSidebarExpanded((expanded) => !expanded)}
        onWorkspaceChanged={onWorkspaceChanged}
      />
      <div className="app-main-wrapper">
        <Header
          activePage={activePage}
          onNavigate={onNavigate}
          onOpenSidebar={() => setSidebarOpen(true)}
          onCreate={onCreate}
          callCenter={callCenter}
          notifications={notifications}
          setNotifications={setNotifications}
          notificationsOpen={notificationsOpen}
          setNotificationsOpen={setNotificationsOpen}
          user={user}
          notificationsCanLoadMore={notificationsCanLoadMore}
          notificationsLoading={notificationsLoading}
          onLoadMoreNotifications={onLoadMoreNotifications}
          onWorkspaceChanged={onWorkspaceChanged}
          onEveOpen={() => setEveOpen((open) => !open)}
          onEveNewChat={onEveNewChat}
          onSignOut={onSignOut}
          onOpenSearch={onOpenSearch}
          workspaceData={workspaceData}
          onTabsSlotChange={setHeaderTabsSlot}
        />
        <main
          ref={contentRef}
          id="main-content"
          className={`app-main content ${LAYOUT_MODES[activePage] || 'layout-flow'}`}
          tabIndex={-1}
        >
          <HeaderTabsContext value={headerTabsSlot}>{children}</HeaderTabsContext>
        </main>
        <MobileTabBar activePage={activePage} onNavigate={onNavigate} />
      </div>
      <div
        className={`eve-panel-slot ${eveOpen ? 'is-open' : ''} ${eveResizing ? 'is-resizing' : ''}`}
        aria-hidden={!eveOpen}
      >
        {eveMounted && (
          <Suspense fallback={null}>
            <EveAssistantPanel
              isOpen={eveOpen}
              activePage={activePage}
              onClose={() => setEveOpen(false)}
              onNavigate={onNavigate}
              onWorkspaceChanged={onWorkspaceChanged}
              callCenter={callCenter}
              width={evePanelWidth}
              onResize={handleEveResize}
              onResizeStateChange={setEveResizing}
              minWidth={EVE_PANEL_MIN_WIDTH}
              maxWidth={EVE_PANEL_MAX_WIDTH}
            />
          </Suspense>
        )}
      </div>
      {!eveOpen && !String(activePage || '').startsWith('eve') && (
        <div className="eve-overlay-root">
          {overlayMounted && (
            <Suspense fallback={null}>
              <EveOverlayAssistant
                isOpen={overlayOpen}
                activePage={activePage}
                onClose={() => setOverlayOpen(false)}
                onDockSide={() => setEveOpen(true)}
                onNavigate={onNavigate}
                onWorkspaceChanged={onWorkspaceChanged}
                callCenter={callCenter}
              />
            </Suspense>
          )}
          <button
            type="button"
            className={`eve-overlay-fab ${overlayOpen ? 'is-open' : ''}`}
            onClick={() => setOverlayOpen((open) => !open)}
            aria-label={overlayOpen ? 'Close Eve overlay assistant' : 'Open Eve overlay assistant'}
            aria-expanded={overlayOpen}
            title="Eve AI Assistant (Alt+E)"
          >
            <AiGlobeIcon size={32} showRing={false} />
          </button>
        </div>
      )}
    </div>
  )
}
