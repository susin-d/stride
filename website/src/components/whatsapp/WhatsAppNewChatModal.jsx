import { useState } from 'react'
import { MessageSquarePlus, Users } from 'lucide-react'
import { Alert, FormField, Modal } from '../ui'
import { createWhatsAppGroup, startWhatsAppChat } from '../../lib/whatsappFeaturesApi'

export function WhatsAppNewChatModal({ isOpen, onClose, onChatStarted, onNotify }) {
  const [mode, setMode] = useState('dm') // 'dm' | 'group'
  const [phone, setPhone] = useState('')
  const [groupName, setGroupName] = useState('')
  const [participants, setParticipants] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'dm') {
        const result = await startWhatsAppChat(phone.trim())
        if (!result?.exists) {
          setError('That phone number is not registered on WhatsApp.')
          return
        }
        onChatStarted?.(result.chat_id)
        onNotify?.('Chat opened.')
        setPhone('')
        onClose()
      } else {
        const members = participants
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean)
        const result = await createWhatsAppGroup(groupName.trim(), members)
        onChatStarted?.(result?.id)
        onNotify?.(`Group "${groupName.trim()}" created.`)
        setGroupName('')
        setParticipants('')
        onClose()
      }
    } catch (err) {
      setError(err.message || 'Action failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={mode === 'dm' ? 'New WhatsApp Chat' : 'Create WhatsApp Group'}>
      <div className="whatsapp-drawer-tabs">
        <button
          type="button"
          className={`filter-pill whatsapp-drawer-tab ${mode === 'dm' ? 'active' : ''}`}
          onClick={() => { setMode('dm'); setError('') }}
        >
          <MessageSquarePlus size={14} /> Direct Chat
        </button>
        <button
          type="button"
          className={`filter-pill whatsapp-drawer-tab ${mode === 'group' ? 'active' : ''}`}
          onClick={() => { setMode('group'); setError('') }}
        >
          <Users size={14} /> New Group
        </button>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <form onSubmit={handleSubmit} className="whatsapp-new-chat-form">
        {mode === 'dm' ? (
          <FormField label="Phone number (with country code)">
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+1 555 123 4567"
              required
            />
          </FormField>
        ) : (
          <>
            <FormField label="Group name">
              <input
                type="text"
                value={groupName}
                onChange={(e) => setGroupName(e.target.value)}
                placeholder="Project Team"
                required
              />
            </FormField>
            <FormField label="Participants (comma-separated numbers, optional)">
              <input
                type="text"
                value={participants}
                onChange={(e) => setParticipants(e.target.value)}
                placeholder="919876543210, 15551234567"
              />
            </FormField>
          </>
        )}
        <div className="whatsapp-new-chat-actions">
          <button type="button" className="secondary-button" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="primary-button" disabled={busy}>
            {busy ? 'Working…' : mode === 'dm' ? 'Start Chat' : 'Create Group'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
