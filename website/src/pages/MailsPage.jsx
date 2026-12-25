import '../styles/pages/mail-shell.css'
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Loader2,
  Mail,
  RefreshCw,
  Search,
  X,
} from 'lucide-react'
import {
  Alert,
  Badge,
  ConfirmDialog,
  EmptyState,
  LoadingState,
  UndoAction,
  PageTemplate,
} from '../components/ui'
import {
  beginGmailOAuth,
  fetchGmailMessageBody,
  fetchGmailMessages,
  getGmailAccounts,
  modifyGmailMessage,
  scheduleEveFromGmail,
  scheduleTodoFromGmail,
  sendGmailMessage,
  trashGmailMessage,
  untrashGmailMessage,
} from '../lib/gmailApi'

import { MessageReader } from './mail/MessageReader'
import { formatDate, parseSenderName } from './mail/mailPresentation'
import { toDateKey } from './todo/taskUtils'

export function MailsPage() {
  // Connection
  const [accounts, setAccounts] = useState(null) // null = loading, [] = none, [...] = connected
  const [connecting, setConnecting] = useState(false)
  const [connectError, setConnectError] = useState('')
  const [accountError, setAccountError] = useState('')

  // Message list
  const [messages, setMessages] = useState([])
  const [nextPageToken, setNextPageToken] = useState(null)
  const [loadingList, setLoadingList] = useState(false)
  const [listError, setListError] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [pendingQuery, setPendingQuery] = useState('')

  // Message detail
  const [selected, setSelected] = useState(null)
  const [detail, setDetail] = useState(null) // full body
  const [loadingDetail, setLoadingDetail] = useState(false)

  // Actions
  const [busyId, setBusyId] = useState('')
  const [toast, setToast] = useState('')
  const [trashRequested, setTrashRequested] = useState(null)
  const [undoAction, setUndoAction] = useState(null)
  const [dueDate, setDueDate] = useState(() => toDateKey(new Date()))
  const [eveScheduleAt, setEveScheduleAt] = useState('')

  // Compose / reply
  const [compose, setCompose] = useState(null) // null | { replyTo: msg | null }
  const [isSending, setIsSending] = useState(false)

  const toastTimer = useRef(null)
  const listRevision = useRef(0)
  const activeAccountId = accounts?.[0]?.id
  useEffect(() => () => clearTimeout(toastTimer.current), [])

  const showToast = useCallback((msg) => {
    setToast(msg)
    clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(''), 3000)
  }, [])

  // ---------------------------------------------------------------------------
  // Load accounts on mount
  // ---------------------------------------------------------------------------
  const loadAccounts = useCallback(async () => {
    setAccountError('')
    try {
      const data = await getGmailAccounts()
      setAccounts(data?.accounts || [])
    } catch (error) {
      setAccountError(error.message || 'Could not check Gmail connections.')
    }
  }, [])

  useEffect(() => { loadAccounts() }, [loadAccounts])

  // ---------------------------------------------------------------------------
  // Connect Gmail
  // ---------------------------------------------------------------------------
  const handleConnect = async () => {
    setConnecting(true)
    setConnectError('')
    try {
      await beginGmailOAuth()
      await loadAccounts()
    } catch (err) {
      setConnectError(err.message || 'Could not connect Gmail.')
    } finally {
      setConnecting(false)
    }
  }

  // ---------------------------------------------------------------------------
  // Load messages
  // ---------------------------------------------------------------------------
  const loadMessages = useCallback(async ({ replace = true, pageToken } = {}) => {
    const revision = ++listRevision.current
    setLoadingList(true)
    setListError('')
    try {
      const data = await fetchGmailMessages({
        maxResults: 50,
        pageToken,
        q: searchQuery || undefined,
        accountId: activeAccountId,
      })
      if (revision !== listRevision.current) return
      const list = data?.messages || []
      setMessages((prev) => replace ? list : [...prev, ...list])
      setNextPageToken(data?.nextPageToken || null)
      if (replace) {
        setSelected((current) => list.find(({ id }) => id === current?.id) ?? list[0] ?? null)
      }
    } catch (err) {
      if (revision === listRevision.current) setListError(err.message || 'Could not load Gmail messages.')
    } finally {
      if (revision === listRevision.current) setLoadingList(false)
    }
  }, [searchQuery, activeAccountId])

  useEffect(() => {
    if (accounts && accounts.length > 0) {
      loadMessages({ replace: true })
    }
  }, [accounts, loadMessages])

  // ---------------------------------------------------------------------------
  // Load message body when selection changes
  // ---------------------------------------------------------------------------
  const selectedId = selected?.id || null
  useEffect(() => {
    if (!selectedId) { setDetail(null); setLoadingDetail(false); return }
    let current = true
    setLoadingDetail(true)
    setDetail(null)
    fetchGmailMessageBody(selectedId, activeAccountId)
      .then((data) => { if (current) setDetail(data) })
      .catch(() => { if (current) setDetail(null) })
      .finally(() => { if (current) setLoadingDetail(false) })
    return () => { current = false }
  }, [selectedId, activeAccountId])

  useEffect(() => {
    if (!activeAccountId) return undefined
    const refresh = () => loadMessages({ replace: true })
    window.addEventListener('online', refresh)
    return () => window.removeEventListener('online', refresh)
  }, [activeAccountId, loadMessages])

  // ---------------------------------------------------------------------------
  // Search
  // ---------------------------------------------------------------------------
  const handleSearch = (e) => {
    e.preventDefault()
    if (pendingQuery === searchQuery) return
    setSearchQuery(pendingQuery)
  }

  // ---------------------------------------------------------------------------
  // Message actions
  // ---------------------------------------------------------------------------
  const removeMessageFromList = (id) => {
    setMessages((prev) => {
      const next = prev.filter((m) => m.id !== id)
      setSelected((cur) => (cur?.id === id ? next[0] || null : cur))
      return next
    })
  }

  const handleArchive = async (msg) => {
    setBusyId(msg.id)
    try {
      await modifyGmailMessage(msg.id, { add_label_ids: [], remove_label_ids: ['INBOX'] }, activeAccountId)
      removeMessageFromList(msg.id)
      if (msg.labelIds?.includes('INBOX')) {
        setUndoAction({ id: msg.id, message: 'Message archived.', restore: () => modifyGmailMessage(msg.id, { add_label_ids: ['INBOX'] }, activeAccountId) })
      } else {
        showToast('Archived')
      }
    } catch (err) {
      showToast(err.message || 'Archive failed.')
    } finally {
      setBusyId('')
    }
  }

  const handleToggleStar = async (msg) => {
    const isStarred = msg.labelIds?.includes('STARRED')
    setBusyId(msg.id)
    try {
      const updated = await modifyGmailMessage(msg.id, {
        add_label_ids: isStarred ? [] : ['STARRED'],
        remove_label_ids: isStarred ? ['STARRED'] : [],
      }, activeAccountId)
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, ...updated } : m)))
      if (selected?.id === msg.id) setSelected((s) => ({ ...s, ...updated }))
    } catch (err) {
      showToast(err.message || 'Could not update star.')
    } finally {
      setBusyId('')
    }
  }

  const handleToggleRead = async (msg) => {
    const isUnread = msg.labelIds?.includes('UNREAD')
    setBusyId(msg.id)
    try {
      const updated = await modifyGmailMessage(msg.id, {
        add_label_ids: isUnread ? [] : ['UNREAD'],
        remove_label_ids: isUnread ? ['UNREAD'] : [],
      }, activeAccountId)
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, ...updated } : m)))
      if (selected?.id === msg.id) setSelected((s) => ({ ...s, ...updated }))
    } catch (err) {
      showToast(err.message || 'Could not update read status.')
    } finally {
      setBusyId('')
    }
  }

  const handleTrash = async (msg) => {
    setBusyId(msg.id)
    try {
      await trashGmailMessage(msg.id, activeAccountId)
      removeMessageFromList(msg.id)
      setUndoAction({ id: msg.id, message: 'Message moved to Trash.', restore: () => untrashGmailMessage(msg.id, activeAccountId) })
      setTrashRequested(null)
    } finally {
      setBusyId('')
    }
  }

  const undoMessageAction = async () => {
    await undoAction.restore()
    setUndoAction((current) => current === undoAction ? null : current)
    await loadMessages()
    showToast('Message restored.')
  }

  const handleScheduleTodo = async (msg, target) => {
    setBusyId(msg.id)
    try {
      await scheduleTodoFromGmail({
        gmail_message_id: msg.id,
        subject: msg.subject,
        snippet: msg.snippet,
        due_date: dueDate || undefined,
        target,
      })
      showToast(target === 'calendar' ? 'Scheduled on Calendar' : 'Added to Todo List')
    } catch (err) {
      showToast(err.message || 'Could not schedule.')
    } finally {
      setBusyId('')
    }
  }

  const handleScheduleEve = async (msg) => {
    setBusyId(msg.id)
    try {
      await scheduleEveFromGmail({
        gmail_message_id: msg.id,
        subject: msg.subject,
        snippet: msg.snippet,
        sender: msg.from,
        execute_at: eveScheduleAt ? new Date(eveScheduleAt).toISOString() : undefined,
      })
      showToast('Added to Eve Scheduler')
    } catch (err) {
      showToast(err.message || 'Could not create Eve schedule.')
    } finally {
      setBusyId('')
    }
  }

  const handleSend = async (payload) => {
    setIsSending(true)
    try {
      await sendGmailMessage(payload, activeAccountId)
      setCompose(null)
      showToast('Message sent')
    } catch (err) {
      showToast(err.message || 'Send failed.')
    } finally {
      setIsSending(false)
    }
  }

  // ---------------------------------------------------------------------------
  // Loading / not-connected states
  // ---------------------------------------------------------------------------
  if (accounts === null) {
    return (
      <PageTemplate title="Mail" variant="fill">
        {accountError ? (
          <EmptyState title="Gmail connection unavailable" description={accountError}
            action={<button type="button" className="secondary-button" onClick={loadAccounts}>Retry connection check</button>} />
        ) : <LoadingState message="Loading Gmail" skeleton variant="split" />}
      </PageTemplate>
    )
  }

  if (accounts.length === 0) {
    return (
      <PageTemplate
        title="Mail"
        variant="fill"
        notices={
          <>
            {connectError && <Alert variant="error" title="Connection Error">{connectError}</Alert>}
            {accountError && <Alert variant="error" title="Gmail connection check failed">{accountError} <button type="button" className="secondary-button" onClick={loadAccounts}>Retry connection check</button></Alert>}
          </>
        }
      >
        <EmptyState
          icon={Mail}
          title="Connect your Gmail"
          description="Authorize Stride to access your Gmail inbox so you can read, reply, archive, and schedule emails directly."
          action={
            <button
              type="button"
              className="primary-button"
              onClick={handleConnect}
              disabled={connecting}
            >
              {connecting ? <Loader2 size={15} className="mail-spin" /> : <Mail size={15} />}
              {connecting ? 'Connecting…' : 'Connect Gmail'}
            </button>
          }
        />
      </PageTemplate>
    )
  }

  // ---------------------------------------------------------------------------
  // Main inbox view
  // ---------------------------------------------------------------------------
  const activeAccount = accounts[0]

  return (
    <PageTemplate
      title="Mail"
      variant="fill"
      actions={
        <>
          <span className="mail-account-chip">{activeAccount.email}</span>
          <button
            type="button"
            className="secondary-button"
            onClick={() => loadMessages({ replace: true })}
            disabled={loadingList}
          >
            <RefreshCw size={15} className={loadingList ? 'mail-spin' : ''} />
            Refresh
          </button>
        </>
      }
      notices={
        <>
          {listError && <Alert variant="error" title="Could not refresh Gmail">{listError} <button type="button" className="secondary-button" onClick={() => loadMessages()}>Retry</button></Alert>}
          {undoAction && <UndoAction key={undoAction.id} title={undoAction.message} onUndo={undoMessageAction} onDismiss={() => setUndoAction(null)} />}
        </>
      }
      toolbar={
        <form className="mail-search-bar" onSubmit={handleSearch}>
          <Search size={15} />
          <input
            type="search"
            placeholder="Search Gmail…"
            value={pendingQuery}
            onChange={(e) => setPendingQuery(e.target.value)}
          />
          <button type="submit" className="secondary-button">Search</button>
        </form>
      }
      overlays={
        <>
          <ConfirmDialog
            isOpen={Boolean(trashRequested)}
            title="Move message to Trash?"
            message={trashRequested ? `“${trashRequested.subject || 'No subject'}” will move to Trash in ${activeAccount.email}.` : ''}
            confirmLabel="Move to Trash"
            onCancel={() => setTrashRequested(null)}
            onConfirm={() => handleTrash(trashRequested)}
          />
          {toast && (
            <div className="mail-toast" role="status">
              {toast}
              <button type="button" onClick={() => setToast('')} aria-label="Dismiss">
                <X size={14} />
              </button>
            </div>
          )}
        </>
      }
    >
      {loadingList && !messages.length ? (
        <LoadingState message="Loading inbox" skeleton variant="split" />
      ) : listError && !messages.length ? null : !messages.length ? (
        <EmptyState
          icon={Mail}
          title="No messages"
          description={searchQuery ? `No results for "${searchQuery}"` : 'Your Gmail inbox is empty.'}
          action={
            searchQuery ? (
              <button type="button" className="secondary-button" onClick={() => { setPendingQuery(''); setSearchQuery('') }}>
                Clear search
              </button>
            ) : null
          }
        />
      ) : (
        <div className="mail-workspace-grid">
          {/* Left: message list */}
          <div className="mail-list-pane">
            {messages.map((msg) => (
              <button
                key={msg.id}
                type="button"
                className={`mail-list-row${selected?.id === msg.id ? ' is-selected' : ''}${msg.isUnread ? ' is-unread' : ''}`}
                aria-pressed={selected?.id === msg.id}
                onClick={() => setSelected(msg)}
              >
                <div className="mail-list-row-top">
                  <span className="mail-list-sender">{parseSenderName(msg.from)}</span>
                  <span className="mail-list-date">{formatDate(msg.date)}</span>
                </div>
                <div className="mail-list-subject">{msg.subject}</div>
                <div className="mail-list-snippet">{msg.snippet}</div>
                <div className="mail-list-badges">
                  {msg.isUnread && <Badge variant="primary">Unread</Badge>}
                  {msg.isStarred && <Badge variant="warning">★</Badge>}
                </div>
              </button>
            ))}
            {nextPageToken && (
              <button
                type="button"
                className="secondary-button mail-load-more"
                disabled={loadingList}
                onClick={() => loadMessages({ replace: false, pageToken: nextPageToken })}
              >
                {loadingList ? <Loader2 size={14} className="mail-spin" /> : null}
                Load more
              </button>
            )}
          </div>

          {selected && (
            <MessageReader
              selected={selected}
              detail={detail}
              loadingDetail={loadingDetail}
              busyId={busyId}
              compose={compose}
              isSending={isSending}
              dueDate={dueDate}
              eveScheduleAt={eveScheduleAt}
              handleToggleStar={handleToggleStar}
              handleToggleRead={handleToggleRead}
              handleArchive={handleArchive}
              setTrashRequested={setTrashRequested}
              handleSend={handleSend}
              setCompose={setCompose}
              handleScheduleTodo={handleScheduleTodo}
              handleScheduleEve={handleScheduleEve}
              setDueDate={setDueDate}
              setEveScheduleAt={setEveScheduleAt}
            />
          )}
        </div>
      )}
    </PageTemplate>
  )
}
