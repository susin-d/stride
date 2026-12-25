import { useSyncExternalStore } from 'react'

/**
 * The result of Eve that is open beside the chat, such as `{ type: 'artifact', id, version }`.
 * It lives outside of the page because Eve's tabs are pages of their own, and the side panel opens it too.
 */
let current = null
const listeners = new Set()

function subscribe(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function openResult(result) {
  current = result
  listeners.forEach((listener) => listener())
}

// On smaller screens the panel covers the chat
const HAS_ROOM = '(min-width: 1100px)'

export function hasRoomBesideChat() {
  return window.matchMedia(HAS_ROOM).matches
}

export function closeResult() {
  openResult(null)
}

export function useOpenedResult() {
  return useSyncExternalStore(subscribe, () => current)
}
