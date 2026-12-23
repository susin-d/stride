import { describe, expect, it } from 'vitest'
import {
  MESSAGE_PAGE_SIZE,
  addOlderPage,
  applyMessageToChats,
  applyReaction,
  applyReceipts,
  mergeFirstChatPage,
  mergeNewestPage,
  patchChat,
  replaceOptimistic,
  upsertMessage,
} from './whatsappState'

const at = (minute) => new Date(Date.UTC(2026, 0, 1, 10, minute)).toISOString()
const message = (id, minute = 0, extra = {}) => ({ id, chat_id: 'a@s.whatsapp.net', content: id, timestamp: at(minute), ...extra })
const pending = (id, extra = {}) =>
  message(id, 1, { is_from_me: true, is_optimistic: true, status: 'pending', content: 'hi', ...extra })
const ids = (items) => items.map((item) => item.id)

describe('sending', () => {
  it('shows a message once when the socket announces it before the request ends', () => {
    const sent = message('real', 1, { is_from_me: true, content: 'hi', status: 'sent' })
    const afterSocket = upsertMessage([pending('temp-1')], sent)
    expect(ids(afterSocket)).toEqual(['real'])
    expect(ids(replaceOptimistic(afterSocket, 'temp-1', sent))).toEqual(['real'])
  })

  it('does not replace a failed message with a later one that has the same text', () => {
    const sent = message('real', 2, { is_from_me: true, content: 'hi' })
    expect(ids(upsertMessage([pending('temp-1', { status: 'failed' })], sent))).toEqual(['temp-1', 'real'])
  })

  it('keeps the photo on screen when the server only says that it has one', () => {
    const optimistic = pending('temp-1', { media: { type: 'image', url: 'data:image/png;base64,AA' } })
    const sent = message('real', 1, { media: { type: 'image', url: '', has_data: true } })
    expect(replaceOptimistic([optimistic], 'temp-1', sent)[0].media.url).toBe('data:image/png;base64,AA')
  })
})

describe('loading messages', () => {
  const page = Array.from({ length: MESSAGE_PAGE_SIZE }, (_, index) => message(`new-${index}`, index))

  it('keeps older pages when the newest page overlaps them', () => {
    const merged = mergeNewestPage([message('old'), page[0]], page)
    expect(ids(merged)).toEqual(['old', ...ids(page)])
  })

  it('drops older messages when some in between are missing, but keeps unsent and newer ones', () => {
    const current = [message('old'), pending('temp-1'), message('just-arrived', 59)]
    expect(ids(mergeNewestPage(current, page))).toEqual(['temp-1', 'just-arrived', ...ids(page)])
  })

  it('adds an older page without repeating messages', () => {
    expect(ids(addOlderPage([message('b')], [message('a'), message('b')]))).toEqual(['a', 'b'])
  })
})

describe('chat list', () => {
  const chat = { id: 'a@s.whatsapp.net', unread_count: 1, last_message: message('first', 5) }

  it('counts a message from someone else as unread once', () => {
    const once = applyMessageToChats([chat], message('second', 6), false)
    expect(once[0]).toMatchObject({ unread_count: 2, last_message: { id: 'second' }, updated_at: at(6) })
    expect(applyMessageToChats(once, message('second', 6), false)[0].unread_count).toBe(2)
  })

  it('does not count messages that are read, from the user or from Eve', () => {
    expect(applyMessageToChats([chat], message('m', 6), true)[0].unread_count).toBe(0)
    expect(applyMessageToChats([chat], message('m', 6, { is_from_me: true }), false)[0].unread_count).toBe(0)
    expect(applyMessageToChats([chat], message('m', 6, { is_eve: true }), false)[0].unread_count).toBe(1)
  })

  it('keeps the newest message as preview when an older one arrives late', () => {
    expect(applyMessageToChats([chat], message('late', 1), false)[0].last_message.id).toBe('first')
  })

  it('leaves other chats untouched, so their rows do not render again', () => {
    const other = { id: 'b@g.us' }
    expect(applyMessageToChats([chat, other], message('m', 6), false)[1]).toBe(other)
    expect(patchChat([chat, other], 'a', { pinned: true })).toEqual([{ ...chat, pinned: true }, other])
  })

  it('refreshes the first page without losing the pages after it', () => {
    const loaded = [{ id: 'a' }, { id: 'b' }, { id: 'c' }]
    expect(ids(mergeFirstChatPage(loaded, { items: [{ id: 'd' }, { id: 'a' }], has_more: true }))).toEqual(['d', 'a', 'b', 'c'])
    expect(ids(mergeFirstChatPage(loaded, { items: [{ id: 'a' }], has_more: false }))).toEqual(['a'])
  })
})

describe('receipts and reactions', () => {
  it('marks only the messages in the receipt', () => {
    const messages = [message('a'), message('b')]
    const updated = applyReceipts(messages, { messageIds: ['b'], status: 'read', timestamp: at(9) })
    expect(updated[0]).toBe(messages[0])
    expect(updated[1]).toMatchObject({ status: 'read', read_at: at(9), delivered_at: at(9) })
    expect(applyReceipts(messages, { messageIds: ['x'], status: 'read' })).toBe(messages)
  })

  it('replaces a reaction by the same person and removes it when empty', () => {
    const liked = applyReaction([message('a')], { messageId: 'a', senderId: 'p', emoji: '👍' })
    const loved = applyReaction(liked, { message_id: 'a', sender: 'p', emoji: '❤️' })
    expect(loved[0].reactions.map((reaction) => reaction.emoji)).toEqual(['❤️'])
    expect(applyReaction(loved, { message_id: 'a', sender: 'p', emoji: '' })[0].reactions).toEqual([])
  })
})
