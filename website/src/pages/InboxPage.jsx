import { lazy, Suspense, useEffect, useState } from 'react'
import { Contact, Mail, MessageCircle, MessageSquare, Phone } from 'lucide-react'
import { LoadingState, TabNav } from '../components/ui'

const MailsPage = lazy(() => import('./MailsPage').then((m) => ({ default: m.MailsPage })))
const WhatsAppPage = lazy(() => import('./WhatsAppPage').then((m) => ({ default: m.WhatsAppPage })))
const ChatsPage = lazy(() => import('./ChatsPage').then((m) => ({ default: m.ChatsPage })))
const CallsPage = lazy(() => import('./CallsPage').then((m) => ({ default: m.CallsPage })))
const ContactsPage = lazy(() => import('./ContactsPage').then((m) => ({ default: m.ContactsPage })))

const INBOX_TABS = [
  { id: 'mails', label: 'Mail', icon: Mail },
  { id: 'whatsapp', label: 'WhatsApp', icon: MessageCircle },
  { id: 'chats', label: 'Team Chats', icon: MessageSquare },
  { id: 'calls', label: 'Calls', icon: Phone },
  { id: 'contacts', label: 'Contacts', icon: Contact },
]

export function InboxPage({
  initialTab = 'mails',
  callCenter,
  user,
  onNavigate,
}) {
  const [activeTab, setActiveTab] = useState(initialTab)

  useEffect(() => {
    setActiveTab(initialTab)
  }, [initialTab])

  const handleTabChange = (tabId) => {
    setActiveTab(tabId)
    onNavigate?.(tabId)
  }

  const isFillTab = activeTab === 'whatsapp' || activeTab === 'chats'

  return (
    <section className={`hub-page ${isFillTab ? 'hub-page--fill' : ''}`}>
      <TabNav
        tabs={INBOX_TABS}
        activeTab={activeTab}
        onChange={handleTabChange}
        className="hub-page-tabs"
        ariaLabel="Inbox channels"
      />
      <div className="hub-page-panel">
        <Suspense fallback={<LoadingState message="Loading channel…" />}>
          {activeTab === 'mails' && <MailsPage onNavigate={onNavigate} />}
          {activeTab === 'whatsapp' && <WhatsAppPage />}
          {activeTab === 'chats' && <ChatsPage onNavigate={onNavigate} />}
          {activeTab === 'calls' && <CallsPage callCenter={callCenter} user={user} />}
          {activeTab === 'contacts' && <ContactsPage callCenter={callCenter} onNavigate={onNavigate} />}
        </Suspense>
      </div>
    </section>
  )
}
