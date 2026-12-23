/** Attachment — single responsibility: show a message's photo, video, voice message or document. */
import { useState } from 'react'
import { Download, FileText, Play } from 'lucide-react'
import { WhatsAppAudio } from './WhatsAppAudio'
import { useSeen, useWhatsAppMedia } from './useWhatsAppMedia'

const PICTURE_TYPES = ['image', 'sticker']
const VISUAL_TYPES = [...PICTURE_TYPES, 'gif', 'video']

function VisualAttachment({ message, onOpen }) {
  const { media } = message
  const isPicture = PICTURE_TYPES.includes(media.type)
  const isSticker = media.type === 'sticker'
  const [ref, isSeen] = useSeen()
  const { url } = useWhatsAppMedia(message, isPicture && isSeen)
  const [brokenSrc, setBrokenSrc] = useState(null)

  // A video cannot be drawn by <img>, so it is shown by its thumbnail until it is opened.
  const sources = isPicture ? [url, media.thumbnail_base64] : [media.thumbnail_base64]
  const src = sources.find((source) => source && source !== brokenSrc)

  const content = src ? (
    <div className="whatsapp-media-wrapper-relative">
      <img
        src={src}
        alt={media.filename || 'Media attachment'}
        className={`whatsapp-media-preview-img ${src === media.thumbnail_base64 ? 'is-thumbnail' : ''}`}
        decoding="async"
        onError={() => setBrokenSrc(src)}
      />
      {media.type === 'gif' && <span className="whatsapp-gif-badge">GIF</span>}
      {media.type === 'video' && (
        <div className="whatsapp-video-overlay">
          <Play size={20} fill="white" />
        </div>
      )}
    </div>
  ) : (
    <div className="whatsapp-media-placeholder">
      {media.type === 'gif' && <span className="whatsapp-gif-badge">GIF</span>}
      {media.type === 'video' && <Play size={20} />}
      {isPicture && <FileText size={20} />}
      <span>{media.filename || `${media.type.toUpperCase()} Attachment`}</span>
    </div>
  )

  if (isSticker) {
    return (
      <div ref={ref} className="whatsapp-media-preview-container is-sticker">
        {content}
      </div>
    )
  }
  return (
    <button
      type="button"
      ref={ref}
      className="whatsapp-media-preview-container is-clickable"
      onClick={() => onOpen(message)}
      title="Click to open fullscreen"
    >
      {content}
    </button>
  )
}

export function WhatsAppAttachment({ message, onOpen, onDownload }) {
  const { media } = message
  if (media.type === 'audio') return <WhatsAppAudio message={message} />
  if (VISUAL_TYPES.includes(media.type)) return <VisualAttachment message={message} onOpen={onOpen} />
  return (
    <button
      type="button"
      className="whatsapp-doc-card"
      onClick={() => onDownload(message)}
      title="Click to download document"
    >
      <FileText size={18} />
      <span className="whatsapp-doc-name">{(media.filename || 'Document').replace(/\.enc$/i, '')}</span>
      <Download size={14} className="whatsapp-doc-icon-muted" />
    </button>
  )
}
