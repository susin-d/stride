import { ReconnectingSocket } from './reconnectingSocket'

/** WhatsApp messages, and changes made on other devices. */
export const whatsappSocket = new ReconnectingSocket('/ws/whatsapp', { announceReconnect: true })
