/** Lightbox — single responsibility: show one photo or video in full size. */
import { useEffect } from 'react'
import { Download, X } from 'lucide-react'
import { useWhatsAppMedia } from './useWhatsAppMedia'

export function WhatsAppLightbox({ message, onClose, onDownload }) {
  const { media } = message
  const { url, isMissing } = useWhatsAppMedia(message, true)
  const isVideo = media.type === 'video' || media.type === 'gif'

  useEffect(() => {
    const handleKeyDown = (event) => event.key === 'Escape' && onClose()
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  return (
    <div className="whatsapp-lightbox-backdrop" onClick={onClose}>
      <div
        className="whatsapp-lightbox-container"
        role="dialog"
        aria-modal="true"
        aria-label={media.filename || 'Attachment'}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="whatsapp-lightbox-header">
          <div className="whatsapp-lightbox-meta">
            <span className="whatsapp-lightbox-sender">{message.is_from_me ? 'You' : message.sender_name || 'Contact'}</span>
            <span className="whatsapp-lightbox-time">{new Date(message.timestamp).toLocaleString()}</span>
          </div>
          <div className="whatsapp-lightbox-actions">
            <button type="button" onClick={() => onDownload(message)} className="whatsapp-icon-btn small" title="Download media" aria-label="Download media">
              <Download size={16} />
            </button>
            <button type="button" className="whatsapp-icon-btn small" onClick={onClose} title="Close viewer" aria-label="Close viewer">
              <X size={18} />
            </button>
          </div>
        </div>
        <div className="whatsapp-lightbox-body">
          {isVideo && url ? (
            <video src={url} controls autoPlay loop={media.type === 'gif'} className="whatsapp-lightbox-media" />
          ) : (
            <>
              {(url || media.thumbnail_base64) && (
                <img src={url || media.thumbnail_base64} alt={media.filename || 'Attachment'} className="whatsapp-lightbox-media" />
              )}
              {!url && (
                <span className="whatsapp-lightbox-note" role="status">
                  {isMissing ? 'The full file is not available.' : 'Loading...'}
                </span>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
