import { useEffect, useState } from 'react'
import { Shield } from 'lucide-react'
import { Alert, SettingsCard } from '../ui'
import {
  fetchWhatsAppBlocklist,
  fetchWhatsAppPrivacy,
  updateWhatsAppBlocklist,
  updateWhatsAppPrivacy,
} from '../../lib/whatsappFeaturesApi'

const PRIVACY_FIELDS = [
  { key: 'last', label: 'Last seen', options: ['all', 'contacts', 'contact_blacklist', 'none'] },
  { key: 'profile', label: 'Profile photo', options: ['all', 'contacts', 'contact_blacklist', 'none'] },
  { key: 'status', label: 'About / status', options: ['all', 'contacts', 'contact_blacklist', 'none'] },
  { key: 'readreceipts', label: 'Read receipts', options: ['all', 'none'] },
  { key: 'groupadd', label: 'Who can add me to groups', options: ['all', 'contacts', 'contact_blacklist'] },
]

export function WhatsAppPrivacyCard({ connected }) {
  const [privacy, setPrivacy] = useState(null)
  const [blocklist, setBlocklist] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!connected) return
    let active = true
    Promise.allSettled([fetchWhatsAppPrivacy(), fetchWhatsAppBlocklist()]).then(([privRes, blockRes]) => {
      if (!active) return
      if (privRes.status === 'fulfilled') setPrivacy(privRes.value)
      if (blockRes.status === 'fulfilled') setBlocklist(blockRes.value?.jids || [])
    })
    return () => { active = false }
  }, [connected])

  if (!connected) return null

  const handleChange = async (setting, value) => {
    setBusy(true)
    setError('')
    try {
      const updated = await updateWhatsAppPrivacy(setting, value)
      setPrivacy(updated)
    } catch (err) {
      setError(err.message || 'Could not update privacy setting.')
    } finally {
      setBusy(false)
    }
  }

  const handleUnblock = async (jid) => {
    setBusy(true)
    setError('')
    try {
      const res = await updateWhatsAppBlocklist(jid, 'unblock')
      setBlocklist(res?.jids || [])
    } catch (err) {
      setError(err.message || 'Could not unblock contact.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <SettingsCard
      icon={<Shield size={19} />}
      title="Privacy & Blocked Contacts"
      description="Manage WhatsApp account privacy settings and blocked numbers."
    >
      <div className="whatsapp-settings-body">
        {error && <Alert variant="error">{error}</Alert>}
        {privacy && (
          <div className="whatsapp-automation-list">
            {PRIVACY_FIELDS.map(({ key, label, options }) => (
              <label key={key} className="whatsapp-automation-item">
                <div className="whatsapp-automation-text">
                  <strong>{label}</strong>
                </div>
                <select
                  className="whatsapp-drawer-select"
                  value={privacy[key] || ''}
                  disabled={busy}
                  onChange={(e) => handleChange(key, e.target.value)}
                >
                  {options.map((opt) => (
                    <option key={opt} value={opt}>{opt.replace('_', ' ')}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        )}
        {blocklist.length > 0 && (
          <div className="whatsapp-keywords-section">
            <div className="whatsapp-keywords-header">
              <span>Blocked Contacts ({blocklist.length})</span>
            </div>
            <div className="whatsapp-drawer-control-stack">
              {blocklist.map((jid) => (
                <div key={jid} className="whatsapp-drawer-card">
                  <span>{jid.replace(/@.*/, '')}</span>
                  <button type="button" className="secondary-button" disabled={busy} onClick={() => handleUnblock(jid)}>
                    Unblock
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </SettingsCard>
  )
}
