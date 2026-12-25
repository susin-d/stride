import { useState } from 'react'
import { MAX_ATTACHMENTS, readAttachment } from '../../utils/eveAttachments'

export function useEveAttachments({ composerRef }) {
  const [attachments, setAttachments] = useState([])
  const [attachmentError, setAttachmentError] = useState('')
  const [readingCount, setReadingCount] = useState(0)

  const processFiles = async (fileList) => {
    const files = Array.from(fileList || [])
    if (!files.length) return
    setAttachmentError('')
    setReadingCount((count) => count + files.length)
    const results = await Promise.allSettled(files.map(readAttachment))
    setReadingCount((count) => count - files.length)
    const loaded = results.filter(({ status }) => status === 'fulfilled').map(({ value }) => value)
    const problems = results.filter(({ status }) => status === 'rejected').map(({ reason }) => reason.message)
    const room = MAX_ATTACHMENTS - attachments.length
    if (loaded.length > room) problems.push(`You can attach up to ${MAX_ATTACHMENTS} files.`)
    setAttachments((current) => [...current, ...loaded].slice(0, MAX_ATTACHMENTS))
    setAttachmentError(problems.join(' '))
    composerRef.current?.focus()
  }

  const removeAttachment = (index) => {
    setAttachments((current) => current.filter((_, itemIndex) => itemIndex !== index))
  }

  const clearAttachments = () => {
    setAttachments([])
    setAttachmentError('')
  }

  return { attachments, readingCount, attachmentError, processFiles, removeAttachment, clearAttachments }
}
