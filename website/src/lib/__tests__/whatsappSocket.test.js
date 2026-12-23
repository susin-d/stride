import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { whatsappSocket } from '../whatsappSocket'

class FakeWebSocket {
  static CONNECTING = 0
  static OPEN = 1
  static CLOSED = 3
  static opened = []
  readyState = FakeWebSocket.CONNECTING
  constructor() {
    FakeWebSocket.opened.push(this)
  }
  open() {
    this.readyState = FakeWebSocket.OPEN
    this.onopen()
  }
  close() {
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.()
  }
}

let showPage
let unsubscribe
let events

beforeEach(() => {
  vi.useFakeTimers()
  FakeWebSocket.opened = []
  events = []
  vi.stubGlobal('WebSocket', FakeWebSocket)
  vi.stubGlobal('window', { setTimeout, clearTimeout })
  vi.stubGlobal('localStorage', { getItem: () => 'test-token', setItem: () => {} })
  vi.stubGlobal('document', {
    visibilityState: 'visible',
    addEventListener: (_, handler) => { showPage = handler },
    removeEventListener: () => {},
  })
  unsubscribe = whatsappSocket.subscribe((event) => events.push(event.type))
})

afterEach(() => {
  unsubscribe()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

it('does not open a second connection while the first is still being made', () => {
  showPage()
  expect(FakeWebSocket.opened).toHaveLength(1)
})

it('tells listeners to load again after a lost connection, but not on the first one', () => {
  FakeWebSocket.opened[0].open()
  expect(events).toEqual([])
  FakeWebSocket.opened[0].close()
  vi.runOnlyPendingTimers()
  FakeWebSocket.opened[1].open()
  expect(events).toEqual(['reconnected'])
})

it('keeps the new connection when the old one reports its end late', () => {
  const [first] = FakeWebSocket.opened
  first.readyState = FakeWebSocket.CLOSED
  showPage()
  const second = FakeWebSocket.opened[1]
  second.open()
  first.onclose()
  vi.runOnlyPendingTimers()
  expect(FakeWebSocket.opened).toHaveLength(2)
})
