/** Message menu — single responsibility: list what can be done with one message. */
import { Copy, CornerUpLeft, Info, Pin, Share2, Sparkles, Star, Trash2 } from 'lucide-react'

const QUICK_REACTIONS = ['👍', '❤️', '😂', '😮', '😢', '🙏']

export function WhatsAppMessageMenu({ msg, placement, menuRef, actions }) {
  const run = (action, ...args) => {
    action(...args)
    actions.closeMenu()
  }

  return (
    <div className={`whatsapp-context-menu placement-${placement}`} ref={menuRef}>
      <button type="button" className="whatsapp-context-item" onClick={() => run(actions.showInfo, msg)}>
        <Info size={15} />
        <span>Message info</span>
      </button>
      <button type="button" className="whatsapp-context-item" onClick={() => run(actions.reply, msg)}>
        <CornerUpLeft size={15} />
        <span>Reply</span>
      </button>
      <button type="button" className="whatsapp-context-item" onClick={() => run(actions.copy, msg)}>
        <Copy size={15} />
        <span>Copy</span>
      </button>
      <div className="whatsapp-context-react-row">
        {QUICK_REACTIONS.map((emoji) => (
          <button
            key={emoji}
            type="button"
            className="whatsapp-context-react-btn"
            onClick={() => run(actions.react, msg, emoji)}
            title={`React ${emoji}`}
          >
            {emoji}
          </button>
        ))}
      </div>
      <button type="button" className="whatsapp-context-item" onClick={() => run(actions.forward, msg)}>
        <Share2 size={15} />
        <span>Forward</span>
      </button>
      <button type="button" className="whatsapp-context-item" onClick={() => run(actions.togglePin, msg)}>
        <Pin size={15} />
        <span>{msg.is_pinned ? 'Unpin' : 'Pin'}</span>
      </button>
      <button type="button" className="whatsapp-context-item eve-action" onClick={() => run(actions.askEve, msg)}>
        <Sparkles size={15} />
        <span>Ask Eve AI</span>
      </button>
      <button
        type="button"
        className="whatsapp-context-item"
        onClick={() => run(actions.toggleStar, msg)}
      >
        <Star size={15} fill={msg.is_starred ? 'currentColor' : 'none'} />
        <span>{msg.is_starred ? 'Unstar' : 'Star'}</span>
      </button>
      <button
        type="button"
        className="whatsapp-context-item danger"
        onClick={() => run(actions.remove, msg)}
      >
        <Trash2 size={15} />
        <span>Delete</span>
      </button>
    </div>
  )
}
