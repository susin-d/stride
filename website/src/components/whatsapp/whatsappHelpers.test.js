import { describe, expect, it } from 'vitest'
import { visibleChats } from './chatFilters'
import { attachmentType, chatDisplayName, formatDuration, formatMessageContent, mediaFilename } from './conversation/utils'

const ids = (chats) => chats.map((chat) => chat.id)

describe('visibleChats', () => {
  const chats = [
    { id: 'contact', name: 'Amy' },
    { id: 'old', name: 'Bob', last_message: { content: 'hello', timestamp: '2026-01-01T10:00:00Z' } },
    { id: 'photo', name: 'Cara', unread_count: 2, last_message: { content: '', media: { type: 'image' }, timestamp: '2026-01-02T10:00:00Z' } },
    { id: 'pinned', name: 'Dan', pinned: true, is_group: true },
    { id: 'archived', name: 'Eli', is_archived: true },
  ]

  it('puts pinned chats first, then the latest message, also when that is a photo without text', () => {
    expect(ids(visibleChats(chats, 'all', ''))).toEqual(['pinned', 'photo', 'old', 'contact'])
  })

  it('applies the filters and the search', () => {
    expect(ids(visibleChats(chats, 'unread', ''))).toEqual(['photo'])
    expect(ids(visibleChats(chats, 'groups', ''))).toEqual(['pinned'])
    expect(ids(visibleChats(chats, 'archived', ''))).toEqual(['archived'])
    expect(ids(visibleChats(chats, 'all', ' HELLO '))).toEqual(['old'])
  })
})

describe('message helpers', () => {
  it('keeps line breaks and paragraphs', () => {
    expect(formatMessageContent('one\n\ntwo   three')).toBe('one\n\ntwo three')
  })

  it('hides numbers that stand in for a name', () => {
    expect(chatDisplayName({ id: '1', name: '+15550001111' })).toBe('')
    expect(chatDisplayName({ id: '1', name: '15550001111@g.us', is_group: true })).toBe('Group conversation')
    expect(chatDisplayName({ id: '1', name: 'Amy' })).toBe('Amy')
  })

  it('gives downloads an extension', () => {
    expect(mediaFilename({ type: 'document', filename: 'plan.pdf.enc' })).toBe('plan.pdf')
    expect(mediaFilename({ type: 'document', filename: 'plan', mimetype: 'application/pdf' })).toBe('plan.pdf')
    expect(mediaFilename({ type: 'video' }, 'clip')).toBe('clip.mp4')
  })

  it('sends only the types WhatsApp can show as photo or video', () => {
    expect(['image/png', 'image/svg+xml', 'video/mp4', 'video/webm', ''].map(attachmentType)).toEqual([
      'image',
      'document',
      'video',
      'document',
      'document',
    ])
  })

  it('formats a duration, and nothing when it is unknown', () => {
    expect([formatDuration(8), formatDuration(75.4), formatDuration(null)]).toEqual(['0:08', '1:15', ''])
  })
})
