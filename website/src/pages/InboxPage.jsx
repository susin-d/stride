import { lazy, Suspense } from 'react'
import { LoadingState } from '../components/ui'

const MailsPage = lazy(() => import('./MailsPage').then((m) => ({ default: m.MailsPage })))
const WhatsAppPage = lazy(() => import('./WhatsAppPage').then((m) => ({ default: m.WhatsAppPage })))
const ChatsPage = lazy(() => import('./ChatsPage').then((m) => ({ default: m.ChatsPage })))
const CallsPage = lazy(() => import('./CallsPage').then((m) => ({ default: m.CallsPage })))
const ContactsPage = lazy(() => import('./ContactsPage').then((m) => ({ default: m.ContactsPage })))

export function InboxPage({
  initialTab = 'mails',
  callCenter,
  user,
  onNavigate,
}) {
  const isFillTab = initialTab === 'whatsapp' || initialTab === 'chats'

  return (
    <section className={`hub-page ${isFillTab ? 'hub-page--fill' : ''}`}>
      <div className="hub-page-panel">
        <Suspense fallback={<LoadingState message="Loading channel…" />}>
          {initialTab === 'mails' && <MailsPage onNavigate={onNavigate} />}
          {initialTab === 'whatsapp' && <WhatsAppPage />}
          {initialTab === 'chats' && <ChatsPage onNavigate={onNavigate} />}
          {initialTab === 'calls' && <CallsPage callCenter={callCenter} user={user} />}
          {initialTab === 'contacts' && <ContactsPage callCenter={callCenter} onNavigate={onNavigate} />}
        </Suspense>
      </div>
    </section>
  )
}
