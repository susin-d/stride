import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { callsSocket } from '../callsSocket'
import { whatsappSocket } from '../whatsappSocket'

class FakeWebSocket {
  static CONNECTING = 0
  static OPEN = 1
  static CLOSED = 3
  static opened = []
  readyState = FakeWebSocket.CONNECTING
  sent = []
  constructor(url) {
    this.url = url
    FakeWebSocket.opened.push(this)
  }
  send(text) {
    this.sent.push(JSON.parse(text))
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

describe.each([['whatsapp', whatsappSocket], ['calls', callsSocket]])('the %s connection', (name, connection) => {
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
    unsubscribe = connection.subscribe((event) => events.push(event.type))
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
    expect(events).toEqual(name === 'whatsapp' ? ['reconnected'] : [])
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

  it('answers pings and passes on everything else', () => {
    const [socket] = FakeWebSocket.opened
    expect(socket.url).toContain(`/ws/${name}?token=test-token`)
    socket.open()
    for (const data of ['{"type":"ping"}', 'not JSON', '{"type":"news"}']) socket.onmessage({ data })
    expect(socket.sent).toEqual([{ type: 'pong' }])
    expect(events).toEqual(['news'])
  })

  it('stays closed when nobody listens any more', () => {
    FakeWebSocket.opened[0].open()
    unsubscribe()
    unsubscribe()
    vi.runOnlyPendingTimers()
    expect(FakeWebSocket.opened).toHaveLength(1)
    expect(FakeWebSocket.opened[0].readyState).toBe(FakeWebSocket.CLOSED)
  })

  it('reconnects in a hidden tab only where messages must keep coming', () => {
    FakeWebSocket.opened[0].open()
    document.visibilityState = 'hidden'
    FakeWebSocket.opened[0].close()
    vi.runOnlyPendingTimers()
    expect(FakeWebSocket.opened).toHaveLength(name === 'whatsapp' ? 2 : 1)
    document.visibilityState = 'visible'
    showPage()
    expect(FakeWebSocket.opened).toHaveLength(2)
  })
})
