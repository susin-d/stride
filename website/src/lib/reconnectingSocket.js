/**
 * One shared WebSocket connection to the server.
 *
 * It is open while somebody is subscribed, and comes back by itself with growing pauses.
 */

import { getWsBase } from './request'
import { getStoredAuthToken } from './authStorage'

const BACKOFF_INITIAL_MS = 500
const BACKOFF_MAX_MS = 30_000
const BACKOFF_FACTOR = 2

export class ReconnectingSocket {
  /**
   * @param {string} path on the server, for example `/ws/calls`
   * @param {object} [options]
   * @param {boolean} [options.pauseWhileHidden] do not reconnect until the tab is visible again
   * @param {boolean} [options.announceReconnect] send `{ type: 'reconnected' }` to subscribers: events
   *   from the time without a connection are gone, so they have to load again
   */
  constructor(path, { pauseWhileHidden = false, announceReconnect = false } = {}) {
    this._path = path
    this._pauseWhileHidden = pauseWhileHidden
    this._announceReconnect = announceReconnect
    this._handlers = new Set()
    this._socket = null
    this._wasOpen = false
    this._reconnectTimer = null
    this._backoffMs = BACKOFF_INITIAL_MS
    this._onVisibilityChange = () => {
      if (document.visibilityState === 'visible') this._connect()
    }
  }

  /** True while the underlying WebSocket is currently open. */
  isConnected() {
    return this._socket?.readyState === WebSocket.OPEN
  }

  /** Returns a function that ends the subscription. */
  subscribe(handler) {
    this._handlers.add(handler)
    if (this._handlers.size === 1) {
      document.addEventListener('visibilitychange', this._onVisibilityChange)
      this._connect()
    }
    return () => {
      if (this._handlers.delete(handler) && this._handlers.size === 0) this._disconnect()
    }
  }

  _connect() {
    this._clearReconnectTimer()
    const state = this._socket?.readyState
    if (state === WebSocket.OPEN || state === WebSocket.CONNECTING || this._handlers.size === 0) return
    const token = getStoredAuthToken()
    if (!token) {
      this._scheduleReconnect()
      return
    }

    const socket = new WebSocket(`${getWsBase()}${this._path}?token=${encodeURIComponent(token)}`)
    this._socket = socket
    socket.onopen = () => {
      this._backoffMs = BACKOFF_INITIAL_MS
      if (this._announceReconnect && this._wasOpen) this._dispatch({ type: 'reconnected' })
      this._wasOpen = true
    }
    socket.onmessage = (message) => this._receive(socket, message.data)
    // An error is always followed by onclose
    socket.onclose = () => {
      // A replaced socket can close late; it must not take the new one with it.
      if (this._socket !== socket) return
      this._socket = null
      this._scheduleReconnect()
    }
  }

  _receive(socket, text) {
    let event
    try {
      event = JSON.parse(text)
    } catch {
      return // every message of the server is JSON
    }
    if (event.type === 'ping') {
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'pong' }))
      return
    }
    this._dispatch(event)
  }

  _dispatch(event) {
    for (const handler of this._handlers) {
      try {
        handler(event)
      } catch (error) {
        console.error(`A listener of ${this._path} failed:`, error)
      }
    }
  }

  _disconnect() {
    document.removeEventListener('visibilitychange', this._onVisibilityChange)
    this._clearReconnectTimer()
    this._wasOpen = false
    const socket = this._socket
    this._socket = null
    if (!socket) return
    socket.onmessage = null
    socket.onclose = null
    if (socket.readyState === WebSocket.CONNECTING) {
      // Closing now would make the browser log 'WebSocket closed before connection established'
      socket.onopen = () => socket.close()
    } else {
      socket.close()
    }
  }

  _scheduleReconnect() {
    this._clearReconnectTimer()
    if (this._handlers.size === 0 || (this._pauseWhileHidden && document.visibilityState === 'hidden')) return
    this._reconnectTimer = window.setTimeout(() => this._connect(), this._backoffMs)
    this._backoffMs = Math.min(this._backoffMs * BACKOFF_FACTOR, BACKOFF_MAX_MS)
  }

  _clearReconnectTimer() {
    window.clearTimeout(this._reconnectTimer)
    this._reconnectTimer = null
  }
}
