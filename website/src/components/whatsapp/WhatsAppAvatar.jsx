/** Avatar — single responsibility: a chat's or person's picture, initial or icon. */
import { useState } from 'react'
import { Bot, User, Users } from 'lucide-react'
import { getSenderInitial, isPlaceholderName } from './conversation/utils'

export function WhatsAppAvatar({ name, url, isEve = false, isGroup = false, iconSize = 20, className = '' }) {
  const [brokenUrl, setBrokenUrl] = useState(null)
  const kind = isEve ? 'is-eve' : isGroup ? 'is-group' : ''
  const FallbackIcon = isGroup ? Users : User

  let content
  if (isEve) {
    content = <Bot size={iconSize + 2} />
  } else if (url && url !== brokenUrl) {
    content = (
      <img
        src={url}
        alt=""
        className="whatsapp-avatar-img"
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        onError={() => setBrokenUrl(url)}
      />
    )
  } else {
    content = (
      <div className="whatsapp-avatar-fallback">
        {isPlaceholderName(name) || name.includes('@') ? (
          <FallbackIcon size={iconSize} />
        ) : (
          <span className="whatsapp-avatar-initial">{getSenderInitial(name)}</span>
        )}
      </div>
    )
  }
  return <div className={`whatsapp-avatar ${kind} ${className}`}>{content}</div>
}
