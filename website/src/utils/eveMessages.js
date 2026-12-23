import { buildSiteContextPrefix } from './eveSiteContext'

const CONTEXT_LINES = /^(?:\[Context\][^\n]*\n*)+/

const hasText = (message) => typeof message.content === 'string' && message.content.trim().length > 0

/** Saved chats as shown to the user, without page context stored by older versions. */
export function toVisibleMessages(messages) {
  if (!Array.isArray(messages)) return []
  return messages
    .filter(hasText)
    .map((message) => (message.role === 'user'
      ? { ...message, content: message.content.replace(CONTEXT_LINES, '') || message.content }
      : message))
}

/** The conversation up to the user's last message, which a running reply is answering. */
export function untilLastUserMessage(messages) {
  return messages.slice(0, messages.findLastIndex(({ role }) => role === 'user') + 1)
}

function describeAttachment(attachment) {
  return attachment.textContent
    ? `[Attached file: ${attachment.name}]\n\`\`\`\n${attachment.textContent}\n\`\`\``
    : `[Attached file: ${attachment.name} (${attachment.type || 'file'})]`
}

/** Messages in the shape the API expects, with file contents and page context added. */
export function buildApiMessages(messages) {
  const formatted = messages
    .map((message) => (message.role === 'user' && message.attachments?.length
      ? {
          role: 'user',
          content: `${message.attachments.map(describeAttachment).join('\n\n')}\n\n${message.content || 'Please review the attached file(s).'}`,
        }
      : { role: message.role, content: message.content }))
    .filter(hasText)
    .map(({ role, content }) => ({ role, content: content.trim() }))

  const contextPrefix = buildSiteContextPrefix()
  const last = formatted.at(-1)
  if (contextPrefix && last?.role === 'user') {
    formatted[formatted.length - 1] = { ...last, content: `${contextPrefix}\n\n${last.content}` }
  }
  return formatted
}
