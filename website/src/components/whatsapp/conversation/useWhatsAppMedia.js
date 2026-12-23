/** Media hooks — single responsibility: find an attachment's file, loading it only when needed. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { loadWhatsAppMedia, peekWhatsAppMedia } from '../../../lib'
import { mediaFilename } from './utils'

const LOAD_AHEAD = '300px'

/** Whether the element has been near the visible area. */
export function useSeen() {
  const ref = useRef(null)
  const [isSeen, setIsSeen] = useState(false)
  useEffect(() => {
    if (isSeen || !ref.current) return undefined
    const observer = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setIsSeen(true),
      { rootMargin: LOAD_AHEAD },
    )
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [isSeen])
  return [ref, isSeen]
}

/** `url` is null until the file is loaded, which happens when `isWanted` is true or `load` is called. */
export function useWhatsAppMedia(message, isWanted = false) {
  const { id, chat_id: chatId, media } = message
  const [loadedUrl, setLoadedUrl] = useState(() => peekWhatsAppMedia(chatId, id))
  const [hasFailed, setHasFailed] = useState(false)
  const url = media.url || loadedUrl
  const canLoad = !url && Boolean(media.has_data)

  const load = useCallback(async () => {
    try {
      const loaded = await loadWhatsAppMedia(chatId, id)
      setHasFailed(false)
      setLoadedUrl(loaded)
    } catch (error) {
      console.error('Could not load the WhatsApp attachment:', error)
      setHasFailed(true)
    }
  }, [chatId, id])

  useEffect(() => {
    if (isWanted && canLoad && !hasFailed) load()
  }, [canLoad, hasFailed, isWanted, load])

  return { url, load, isMissing: hasFailed || (!url && !canLoad) }
}

/** Save an attachment to the user's device. Rejects when the file is not available. */
export async function saveWhatsAppMedia(message, fallbackName) {
  const { media } = message
  if (!media.url && !media.has_data) throw new Error('This attachment is not available.')
  const link = document.createElement('a')
  link.href = media.url || (await loadWhatsAppMedia(message.chat_id, message.id))
  link.download = mediaFilename(media, fallbackName)
  document.body.appendChild(link)
  link.click()
  link.remove()
}
