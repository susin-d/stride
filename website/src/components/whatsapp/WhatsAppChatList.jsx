/** Chat list — single responsibility: search, filter and scroll through the chats. */
import '../../styles/pages/whatsapp-shell.css'
import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Archive, MessageSquarePlus, QrCode } from 'lucide-react'
import { ConfirmDialog, SearchBar } from '../ui'
import { visibleChats } from './chatFilters'
import { WhatsAppChatMenu } from './WhatsAppChatMenu'
import { WhatsAppChatRow } from './WhatsAppChatRow'

const LOAD_MORE_WITHIN_PX = 120
const PILLS = [
  { id: 'all', label: 'All' },
  { id: 'unread', label: 'Unread' },
  { id: 'favourites', label: 'Favourites' },
  { id: 'groups', label: 'Groups' },
]

function emptyText({ isLoading, searchQuery, filter }) {
  if (isLoading) return 'Loading conversations...'
  if (searchQuery) return 'No matching conversations'
  return filter === 'all' ? 'No chats yet' : `No ${filter} chats`
}

export const WhatsAppChatList = memo(function WhatsAppChatList({
  chats,
  isLoading = false,
  selectedChatId = null,
  onSelectChat,
  onOpenQrModal,
  onOpenNewChat,
  onTogglePinChat,
  onToggleMuteChat,
  onToggleArchiveChat,
  onDeleteChat,
  onMarkChatRead,
  isConnected = false,
  searchQuery = '',
  onSearchChange,
  hasMoreChats = false,
  isLoadingMoreChats = false,
  onLoadMoreChats,
}) {
  const [filter, setFilter] = useState('all')
  const [menu, setMenu] = useState(null)
  const [chatToDelete, setChatToDelete] = useState(null)
  const listRef = useRef(null)

  const openMenu = useCallback((chatId, x, y) => setMenu({ chatId, x, y }), [])
  const closeMenu = useCallback(() => setMenu(null), [])

  const unreadTotal = useMemo(
    () => chats.reduce((total, chat) => (chat.is_archived ? total : total + (chat.unread_count || 0)), 0),
    [chats],
  )
  const hasArchived = useMemo(() => chats.some((chat) => chat.is_archived), [chats])
  const shownChats = useMemo(() => visibleChats(chats, filter, searchQuery), [chats, filter, searchQuery])

  const loadMoreIfNearEnd = useCallback(() => {
    const list = listRef.current
    if (!hasMoreChats || isLoadingMoreChats || !list) return
    if (list.scrollHeight - list.scrollTop - list.clientHeight < LOAD_MORE_WITHIN_PX) onLoadMoreChats()
  }, [hasMoreChats, isLoadingMoreChats, onLoadMoreChats])

  // A search or filter can leave too few chats to scroll, so look for matches in later pages too.
  useEffect(loadMoreIfNearEnd, [loadMoreIfNearEnd, shownChats])

  const menuChat = menu && chats.find((chat) => chat.id === menu.chatId)
  const linkLabel = isConnected ? 'Device settings & QR' : 'Link WhatsApp'

  return (
    <div className="whatsapp-sidebar">
      <div className="whatsapp-sidebar-header">
        <div className="whatsapp-sidebar-spacer" aria-hidden="true" />
        <h2 className="whatsapp-sidebar-centered-title">Chats</h2>
        <div className="whatsapp-sidebar-actions">
          {onOpenNewChat && (
            <button type="button" className="whatsapp-icon-btn" onClick={onOpenNewChat} title="New chat or group" aria-label="New chat or group">
              <MessageSquarePlus size={18} />
            </button>
          )}
          <button type="button" className="whatsapp-icon-btn" onClick={onOpenQrModal} title={linkLabel} aria-label={linkLabel}>
            <QrCode size={18} />
          </button>
        </div>
      </div>

      <div className="whatsapp-search-wrapper">
        <SearchBar
          placeholder="Search or start a new chat"
          ariaLabel="Search WhatsApp chats"
          value={searchQuery}
          onChange={onSearchChange}
        />
      </div>

      <div className="whatsapp-filter-pills">
        {PILLS.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            className={`whatsapp-filter-pill ${filter === id ? 'active' : ''}`}
            onClick={() => setFilter(id)}
          >
            {label} {id === 'unread' && unreadTotal > 0 && <span className="whatsapp-pill-count">{unreadTotal}</span>}
          </button>
        ))}
        {(hasArchived || filter === 'archived') && (
          <button
            type="button"
            className={`whatsapp-filter-pill ${filter === 'archived' ? 'active' : ''}`}
            onClick={() => setFilter('archived')}
          >
            <Archive size={12} className="whatsapp-filter-archived-icon" />
            Archived
          </button>
        )}
      </div>

      <div className="whatsapp-chat-list" ref={listRef} onScroll={loadMoreIfNearEnd}>
        {shownChats.length === 0 && !isLoadingMoreChats && (
          <div className="whatsapp-chat-list-empty">{emptyText({ isLoading, searchQuery, filter })}</div>
        )}
        {shownChats.map((chat) => (
          <WhatsAppChatRow
            key={chat.id}
            chat={chat}
            isActive={selectedChatId === chat.id}
            onSelect={onSelectChat}
            onOpenMenu={openMenu}
          />
        ))}
        {isLoadingMoreChats && <div className="whatsapp-chat-list-loading">Loading more conversations...</div>}
      </div>

      {menuChat && (
        <WhatsAppChatMenu
          chat={menuChat}
          x={menu.x}
          y={menu.y}
          onClose={closeMenu}
          onTogglePin={onTogglePinChat}
          onToggleMute={onToggleMuteChat}
          onToggleArchive={onToggleArchiveChat}
          onMarkRead={onMarkChatRead}
          onDelete={setChatToDelete}
        />
      )}

      <ConfirmDialog
        isOpen={Boolean(chatToDelete)}
        title="Delete chat?"
        message={`Delete the conversation with ${chatToDelete?.name || 'this contact'} from Stride?`}
        confirmLabel="Delete chat"
        onConfirm={() => {
          onDeleteChat(chatToDelete.id)
          setChatToDelete(null)
        }}
        onCancel={() => setChatToDelete(null)}
      />
    </div>
  )
})
