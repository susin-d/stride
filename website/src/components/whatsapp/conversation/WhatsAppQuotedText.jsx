/** Quoted text — single responsibility: one-line summary of a message that is replied to. */
import { describeMedia } from './utils'

export function WhatsAppQuotedText({ message }) {
  const { content, media } = message
  if (!media) return content || 'Message'
  const { icon, label } = describeMedia(media)
  return (
    <span>
      <span className="whatsapp-quoted-media-tag">{content ? `${icon} ` : `${icon} ${label}`}</span>
      {content}
    </span>
  )
}
