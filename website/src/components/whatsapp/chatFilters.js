/** Chat list helpers — single responsibility: choose and order the chats to show. */

const FILTERS = {
  unread: (chat) => chat.unread_count > 0,
  favourites: (chat) => chat.pinned || chat.is_starred,
  groups: (chat) => chat.is_group,
}

const nameCollator = new Intl.Collator()

function matchesSearch(chat, query) {
  const fields = [chat.name, chat.phone_number, chat.description, chat.last_message?.content, ...(chat.participants || [])]
  return fields.some((field) => field && String(field).toLowerCase().includes(query))
}

/** Pinned chats first, then the latest message, then contacts by name. */
export function visibleChats(chats, filter, searchQuery) {
  const query = searchQuery.trim().toLowerCase()
  const showsArchived = filter === 'archived'
  return chats
    .filter(
      (chat) =>
        Boolean(chat.is_archived) === showsArchived &&
        (!FILTERS[filter] || FILTERS[filter](chat)) &&
        (!query || matchesSearch(chat, query)),
    )
    .map((chat) => ({
      chat,
      isPinned: Boolean(chat.pinned || chat.id === 'eve'),
      time: chat.last_message ? Date.parse(chat.last_message.timestamp) : 0,
    }))
    .sort(
      (a, b) =>
        b.isPinned - a.isPinned || b.time - a.time || nameCollator.compare(a.chat.name || '', b.chat.name || ''),
    )
    .map(({ chat }) => chat)
}
