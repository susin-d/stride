import { ReconnectingSocket } from './reconnectingSocket'

/** Signals of in-app calls. */
export const callsSocket = new ReconnectingSocket('/ws/calls', { pauseWhileHidden: true })
