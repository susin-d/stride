import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchWhatsAppStatus } from '../lib'
import { WhatsAppChatList } from '../components/whatsapp/WhatsAppChatList'
import { WhatsAppConversation } from '../components/whatsapp/WhatsAppConversation'
import { WhatsAppQrModal } from '../components/whatsapp/WhatsAppQrModal'
import { WhatsAppInfoDrawer } from '../components/whatsapp/WhatsAppInfoDrawer'
import { WhatsAppNewChatModal } from '../components/whatsapp/WhatsAppNewChatModal'
import { WhatsAppSummaryModal } from '../components/whatsapp/WhatsAppSummaryModal'
import { useWhatsAppChatActions } from './whatsapp/useWhatsAppChatActions'
import { useWhatsAppChats } from './whatsapp/useWhatsAppChats'
import { useWhatsAppMessageActions } from './whatsapp/useWhatsAppMessageActions'
import { useWhatsAppMessages } from './whatsapp/useWhatsAppMessages'
import { useWhatsAppPairing } from './whatsapp/useWhatsAppPairing'
import { useWhatsAppSocket } from './whatsapp/useWhatsAppSocket'
import { WhatsAppEmptyPane } from './whatsapp/WhatsAppEmptyPane'
import { getNotificationPermission, requestNotificationPermission } from '../utils/browserNotifications'
import { LoadingState, PageTemplate } from '../components/ui'
import '../styles/pages/whatsapp-shell.css'
import '../styles/pages/whatsapp-sync.css'
import '../styles/pages/whatsapp-polish.css'

const TYPING_TIMEOUT_MS = 5000
const TOAST_DURATION_MS = 3000

/** A short text that clears itself. */
function useTemporaryText(durationMs) {
  const [text, setText] = useState('')
  const timerRef = useRef(null)
  const show = useCallback(
    (next) => {
      clearTimeout(timerRef.current)
      setText(next)
      if (next) timerRef.current = setTimeout(() => setText(''), durationMs)
    },
    [durationMs],
  )
  useEffect(() => () => clearTimeout(timerRef.current), [])
  return [text, show]
}

export function WhatsAppPage() {
  const [status, setStatus] = useState({ connected: false })
  const [statusLoaded, setStatusLoaded] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [isInfoDrawerOpen, setIsInfoDrawerOpen] = useState(false)
  const [isNewChatOpen, setIsNewChatOpen] = useState(false)
  const [summary, setSummary] = useState(null)
  const [typingText, showTyping] = useTemporaryText(TYPING_TIMEOUT_MS)
  const [toast, showToast] = useTemporaryText(TOAST_DURATION_MS)

  const {
    chats,
    chatsRef,
    setChats,
    isLoaded,
    loadChats,
    loadMoreChats,
    hasMoreChats,
    isLoadingMoreChats,
    selectedChatId,
    selectedChatIdRef,
    setSelectedChatId,
  } = useWhatsAppChats()

  const {
    messages,
    setMessages,
    isLoadingMessages,
    messagesFailed,
    hasMoreMessages,
    isLoadingMore,
    loadMoreMessages,
    refreshMessages,
    markRead,
  } = useWhatsAppMessages({ selectedChatId, selectedChatIdRef, setChats })

  const messageActions = useWhatsAppMessageActions({
    setMessages,
    setChats,
    refreshMessages,
    setSummary,
    onNotify: showToast,
  })
  const chatActions = useWhatsAppChatActions({ setChats, setSelectedChatId, loadChats, onNotify: showToast })

  const loadStatus = useCallback(async () => {
    try {
      const next = await fetchWhatsAppStatus({ force: true })
      setStatus(next)
      if (next?.connected) {
        loadChats()
      } else {
        setSelectedChatId(null)
        setIsInfoDrawerOpen(false)
      }
    } catch (error) {
      console.error('Could not load the WhatsApp status:', error)
    } finally {
      setStatusLoaded(true)
    }
  }, [loadChats, setSelectedChatId])

  const handleLinked = useCallback(
    (linked) => {
      setStatus(linked)
      loadChats()
    },
    [loadChats],
  )
  const pairing = useWhatsAppPairing({ isConnected: status.connected, onLinked: handleLinked })

  const setTypingState = useCallback((isComposing, text) => showTyping(isComposing ? text : ''), [showTyping])

  useWhatsAppSocket({
    chatsRef,
    selectedChatIdRef,
    setStatus,
    setChats,
    setMessages,
    setTypingState,
    loadStatus,
    loadChats,
    refreshMessages,
    markRead,
    onConnected: pairing.closePairing,
    onQrUpdate: pairing.updateCodes,
  })

  useEffect(() => {
    loadStatus()
  }, [loadStatus])

  useEffect(() => {
    if (!status.connected) {
      setSelectedChatId(null)
      setIsInfoDrawerOpen(false)
    }
  }, [status.connected, setSelectedChatId])

  useEffect(() => {
    if (getNotificationPermission() !== 'default') return
    requestNotificationPermission().catch((error) => console.error('Notifications are not available:', error))
  }, [])

  // Someone typing in the previous chat says nothing about this one.
  useEffect(() => showTyping(''), [selectedChatId, showTyping])

  const toggleInfoDrawer = useCallback(() => setIsInfoDrawerOpen((open) => !open), [])
  const closeInfoDrawer = useCallback(() => setIsInfoDrawerOpen(false), [])
  const showChatList = useCallback(() => {
    setIsInfoDrawerOpen(false)
    setSelectedChatId(null)
  }, [setSelectedChatId])

  const selectedChat = chats.find((chat) => chat.id === selectedChatId)

  return (
    <PageTemplate
      title="WhatsApp"
      variant="fill"
      overlays={
        <>
          <WhatsAppQrModal
            isOpen={pairing.isOpen}
            onClose={pairing.closePairing}
            qrCode={pairing.codes.qr_code}
            pairingCode={pairing.codes.pairing_code}
            errorText={pairing.errorText}
            onRefresh={pairing.openPairing}
            onRequestPairingCode={pairing.requestPairingCode}
            onCheckStatus={pairing.recheck}
            loading={pairing.isLoading}
          />
          <WhatsAppSummaryModal
            isOpen={Boolean(summary)}
            onClose={() => setSummary(null)}
            summary={summary}
            chatId={selectedChatId}
            chatName={selectedChat?.name || 'this conversation'}
          />
          <WhatsAppNewChatModal
            isOpen={isNewChatOpen}
            onClose={() => setIsNewChatOpen(false)}
            onNotify={showToast}
            onChatStarted={(chatId) => {
              loadChats()
              if (chatId) setSelectedChatId(chatId)
            }}
          />
        </>
      }
    >
      <div className={`whatsapp-layout ${status.connected && selectedChat ? 'has-open-chat' : ''}`}>
        {toast && (
          <div className="whatsapp-toast" role="status">
            {toast}
          </div>
        )}
        {!statusLoaded ? (
          <LoadingState message="Checking WhatsApp connection…" />
        ) : !status.connected ? (
          <WhatsAppEmptyPane connected={false} onLink={pairing.openPairing} />
        ) : (
          <>
            <WhatsAppChatList
              chats={chats}
              isLoading={!isLoaded}
              selectedChatId={selectedChatId}
              onSelectChat={setSelectedChatId}
              onOpenQrModal={pairing.openPairing}
              onOpenNewChat={() => setIsNewChatOpen(true)}
              onTogglePinChat={chatActions.togglePin}
              onToggleMuteChat={chatActions.toggleMute}
              onToggleArchiveChat={chatActions.toggleArchive}
              onDeleteChat={chatActions.deleteChat}
              onMarkChatRead={markRead}
              isConnected={status.connected}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              hasMoreChats={hasMoreChats}
              isLoadingMoreChats={isLoadingMoreChats}
              onLoadMoreChats={loadMoreChats}
            />

            {selectedChat ? (
              <WhatsAppConversation
                key={selectedChat.id}
                chat={selectedChat}
                allChats={chats}
                messages={messages}
                isLoading={isLoadingMessages}
                loadFailed={messagesFailed}
                onReload={refreshMessages}
                hasMoreMessages={hasMoreMessages}
                isLoadingMore={isLoadingMore}
                onLoadMoreMessages={loadMoreMessages}
                onSendMessage={messageActions.sendMessage}
                onRetryMessage={messageActions.retryMessage}
                onReactToMessage={messageActions.reactToMessage}
                onStarMessage={messageActions.starMessage}
                onPinMessage={messageActions.pinMessage}
                onDeleteMessage={messageActions.deleteMessage}
                onGenerateEveDraft={messageActions.generateDraft}
                onSummarizeChat={messageActions.summarizeChat}
                isDrafting={messageActions.isDrafting}
                isSummarizing={messageActions.isSummarizing}
                onOpenInfoDrawer={toggleInfoDrawer}
                onBack={showChatList}
                onNotify={showToast}
                typingText={typingText}
              />
            ) : (
              <WhatsAppEmptyPane connected={true} onLink={pairing.openPairing} />
            )}

            {isInfoDrawerOpen && selectedChat && (
              <WhatsAppInfoDrawer
                chat={selectedChat}
                messages={messages}
                onClose={closeInfoDrawer}
                onNotify={showToast}
                onSummarizeChat={messageActions.summarizeChat}
                onToggleEveAutoReply={chatActions.toggleEveAutoReply}
              />
            )}
          </>
        )}
      </div>
    </PageTemplate>
  )
}
