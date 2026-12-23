/** Chat menu — single responsibility: list what can be done with one chat. */
import { useEffect, useRef } from 'react'
import { Archive, BellOff, CheckCheck, Pin, Trash2 } from 'lucide-react'

// Room the menu needs, so it does not open outside the window.
const MENU_WIDTH_PX = 220
const MENU_HEIGHT_PX = 220

export function WhatsAppChatMenu({ chat, x, y, onClose, onTogglePin, onToggleMute, onToggleArchive, onMarkRead, onDelete }) {
  const menuRef = useRef(null)

  useEffect(() => {
    const handleOutsideClick = (event) => {
      if (!menuRef.current?.contains(event.target)) onClose()
    }
    window.addEventListener('click', handleOutsideClick)
    return () => window.removeEventListener('click', handleOutsideClick)
  }, [onClose])

  const items = [
    { Icon: Pin, label: chat.pinned ? 'Unpin chat' : 'Pin chat', run: () => onTogglePin(chat.id, !chat.pinned) },
    {
      Icon: BellOff,
      label: chat.is_muted ? 'Unmute notifications' : 'Mute notifications',
      run: () => onToggleMute(chat.id, !chat.is_muted),
    },
    {
      Icon: Archive,
      label: chat.is_archived ? 'Unarchive chat' : 'Archive chat',
      run: () => onToggleArchive(chat.id, !chat.is_archived),
    },
    { Icon: CheckCheck, label: 'Mark as read', run: () => onMarkRead(chat.id) },
    { Icon: Trash2, label: 'Delete chat', run: () => onDelete(chat), className: 'danger' },
  ]
  const position = {
    '--menu-x': `${Math.max(0, Math.min(x, window.innerWidth - MENU_WIDTH_PX))}px`,
    '--menu-y': `${Math.max(0, Math.min(y, window.innerHeight - MENU_HEIGHT_PX))}px`,
  }

  return (
    <div ref={menuRef} className="whatsapp-context-menu whatsapp-chat-menu" style={position}>
      {items.map(({ Icon, label, run, className = '' }) => (
        <button
          key={label}
          type="button"
          className={`whatsapp-context-item ${className}`}
          onClick={() => {
            run()
            onClose()
          }}
        >
          <Icon size={15} />
          <span>{label}</span>
        </button>
      ))}
    </div>
  )
}
