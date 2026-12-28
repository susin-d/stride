import { useState } from 'react'
import { Ban, Clock, Shield, Users } from 'lucide-react'
import {
  setWhatsAppDisappearing,
  updateWhatsAppBlocklist,
  updateWhatsAppGroupName,
  updateWhatsAppGroupParticipants,
  updateWhatsAppGroupTopic,
} from '../../lib/whatsappFeaturesApi'

const DISAPPEARING_OPTIONS = [
  { value: 0, label: 'Off' },
  { value: 86400, label: '24 hours' },
  { value: 604800, label: '7 days' },
  { value: 7776000, label: '90 days' },
]

export function WhatsAppDrawerControls({ chat, onNotify }) {
  const [timer, setTimer] = useState(0)
  const [groupName, setGroupName] = useState(chat.name || '')
  const [groupTopic, setGroupTopic] = useState(chat.description || '')
  const [memberInput, setMemberInput] = useState('')
  const [busy, setBusy] = useState(false)

  const run = async (task, successMsg) => {
    setBusy(true)
    try {
      await task()
      onNotify?.(successMsg)
    } catch (err) {
      onNotify?.(err.message || 'Action failed.')
    } finally {
      setBusy(false)
    }
  }

  const isEve = chat.is_eve || chat.id === 'eve'
  if (isEve) return null

  return (
    <>
      <div className="whatsapp-drawer-section">
        <h4><Clock size={13} /> Disappearing Messages</h4>
        <select
          className="whatsapp-drawer-select"
          value={timer}
          disabled={busy}
          aria-label="Disappearing messages timer"
          onChange={(e) => {
            const seconds = Number(e.target.value)
            setTimer(seconds)
            run(() => setWhatsAppDisappearing(chat.id, seconds), 'Disappearing messages updated.')
          }}
        >
          {DISAPPEARING_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
      </div>

      {chat.is_group ? (
        <div className="whatsapp-drawer-section">
          <h4><Users size={13} /> Group Management</h4>
          <div className="whatsapp-drawer-control-stack">
            <input
              type="text"
              value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              placeholder="Group name"
              aria-label="Group name"
            />
            <button
              type="button"
              className="secondary-button whatsapp-drawer-full-btn"
              disabled={busy || !groupName.trim()}
              onClick={() => run(() => updateWhatsAppGroupName(chat.id, groupName.trim()), 'Group name updated.')}
            >
              Save name
            </button>
            <input
              type="text"
              value={groupTopic}
              onChange={(e) => setGroupTopic(e.target.value)}
              placeholder="Group description"
              aria-label="Group description"
            />
            <button
              type="button"
              className="secondary-button whatsapp-drawer-full-btn"
              disabled={busy}
              onClick={() => run(() => updateWhatsAppGroupTopic(chat.id, groupTopic), 'Group description updated.')}
            >
              Save description
            </button>
            <input
              type="text"
              value={memberInput}
              onChange={(e) => setMemberInput(e.target.value)}
              placeholder="Phone number for member action"
              aria-label="Participant phone number"
            />
            <div className="whatsapp-drawer-btn-row">
              {['add', 'remove', 'promote', 'demote'].map((action) => (
                <button
                  key={action}
                  type="button"
                  className="secondary-button"
                  disabled={busy || !memberInput.trim()}
                  onClick={() =>
                    run(async () => {
                      await updateWhatsAppGroupParticipants(chat.id, [memberInput.trim()], action)
                      setMemberInput('')
                    }, `Member ${action}d.`)
                  }
                >
                  {action[0].toUpperCase() + action.slice(1)}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="whatsapp-drawer-section">
          <h4><Shield size={13} /> Contact Controls</h4>
          <div className="whatsapp-drawer-btn-row">
            <button
              type="button"
              className="secondary-button"
              disabled={busy}
              onClick={() => run(() => updateWhatsAppBlocklist(chat.id, 'block'), 'Contact blocked.')}
            >
              <Ban size={13} /> Block
            </button>
            <button
              type="button"
              className="secondary-button"
              disabled={busy}
              onClick={() => run(() => updateWhatsAppBlocklist(chat.id, 'unblock'), 'Contact unblocked.')}
            >
              Unblock
            </button>
          </div>
        </div>
      )}
    </>
  )
}
