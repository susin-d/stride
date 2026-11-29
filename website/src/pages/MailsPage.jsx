import '../styles/pages/mail-shell.css'
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Archive,
  Bot,
  CalendarPlus,
  ListTodo,
  Loader2,
  Mail,
  RefreshCw,
  Reply,
  Search,
  Send,
  Star,
  Trash2,
  X,
} from 'lucide-react'
import {
  Alert,
  Badge,
  EmptyState,
  LoadingState,
  PageHeader,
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
} from '../lib/gmailApi'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function parseSenderName(from = '') {
  const match = from.match(/^"?([^"<]+?)"?\s*</)
  return match ? match[1].trim() : from.split('@')[0] || from
}

function formatDate(dateStr = '') {
  if (!dateStr) return ''
  try {
    const d = new Date(dateStr)
    const now = new Date()
    if (d.toDateString() === now.toDateString()) {
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
    return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
  } catch {
    return dateStr
  }
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function ComposePanel({ replyTo, onSend, onClose, isSending }) {
  const [to, setTo] = useState(replyTo?.from || '')
  const [subject, setSubject] = useState(replyTo ? `Re: ${replyTo.subject}` : '')
  const [body, setBody] = useState('')

  const handleSend = () => {
    if (!to.trim() || !subject.trim() || !body.trim()) return
    onSend({
      to: to.trim(),
      subject: subject.trim(),
      body: body.trim(),
      reply_to_message_id: replyTo?.id,
      thread_id: replyTo?.threadId,
    })
  }

  return (
    <div className="mail-compose-panel">
      <div className="mail-compose-header">
        <span className="mail-compose-title">{replyTo ? 'Reply' : 'New Message'}</span>
        <button type="button" className="icon-button" onClick={onClose} title="Close">
          <X size={16} />
        </button>
      </div>
      <div className="mail-compose-fields">
        <label className="mail-compose-field">
          <span>To</span>
          <input value={to} onChange={(e) => setTo(e.target.value)} placeholder="recipient@example.com" />
        </label>
        <label className="mail-compose-field">
          <span>Subject</span>
          <input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Subject" />
        </label>
        <textarea
          className="mail-compose-body"
          placeholder="Write your message…"
          value={body}
          onChange={(e) => setBody(e.target.value)}
          rows={6}
        />
      </div>
      <div className="mail-compose-actions">
        <button
          type="button"
          className="primary-button"
          onClick={handleSend}
          disabled={isSending || !to.trim() || !body.trim()}
        >
          {isSending ? <Loader2 size={14} className="mail-spin" /> : <Send size={14} />}
          {isSending ? 'Sending…' : 'Send'}
        </button>
        <button type="button" className="secondary-button" onClick={onClose}>
          Cancel
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function MailsPage() {
  // Connection
  const [accounts, setAccounts] = useState(null) // null = loading, [] = none, [...] = connected
  const [connecting, setConnecting] = useState(false)
  const [connectError, setConnectError] = useState('')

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
  const [dueDate, setDueDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [eveScheduleAt, setEveScheduleAt] = useState('')

  // Compose / reply
  const [compose, setCompose] = useState(null) // null | { replyTo: msg | null }
  const [isSending, setIsSending] = useState(false)

  const toastTimer = useRef(null)

  const showToast = useCallback((msg) => {
    setToast(msg)
    clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(''), 3000)
  }, [])

  // ---------------------------------------------------------------------------
  // Load accounts on mount
  // ---------------------------------------------------------------------------
  const loadAccounts = useCallback(async () => {
    setAccounts(null)
    try {
      const data = await getGmailAccounts()
      setAccounts(data?.accounts || [])
    } catch {
      setAccounts([])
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
    setLoadingList(true)
    setListError('')
    try {
      const data = await fetchGmailMessages({
        maxResults: 50,
        pageToken,
        q: searchQuery || undefined,
      })
      const list = data?.messages || []
      setMessages((prev) => replace ? list : [...prev, ...list])
      setNextPageToken(data?.nextPageToken || null)
      if (replace) {
        setSelected(list[0] || null)
        setDetail(null)
      }
    } catch (err) {
      setListError(err.message || 'Could not load Gmail messages.')
    } finally {
      setLoadingList(false)
    }
  }, [searchQuery])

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
    if (!selectedId) { setDetail(null); return }
    setLoadingDetail(true)
    setDetail(null)
    fetchGmailMessageBody(selectedId)
      .then((d) => setDetail(d))
      .catch(() => setDetail(null))
      .finally(() => setLoadingDetail(false))
  }, [selectedId])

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
      await modifyGmailMessage(msg.id, { add_label_ids: [], remove_label_ids: ['INBOX'] })
      removeMessageFromList(msg.id)
      showToast('Archived')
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
      })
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
      })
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
      await trashGmailMessage(msg.id)
      removeMessageFromList(msg.id)
      showToast('Moved to Trash')
    } catch (err) {
      showToast(err.message || 'Trash failed.')
    } finally {
      setBusyId('')
    }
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
      await sendGmailMessage(payload)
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
      <div className="mail-page-container">
        <PageHeader />
        <LoadingState message="Loading Gmail…" />
      </div>
    )
  }

  if (accounts.length === 0) {
    return (
      <div className="mail-page-container">
        <PageHeader />
        {connectError && <Alert variant="error" title="Connection Error">{connectError}</Alert>}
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
      </div>
    )
  }

  // ---------------------------------------------------------------------------
  // Main inbox view
  // ---------------------------------------------------------------------------
  const activeAccount = accounts[0]

  return (
    <div className="mail-page-container">
      <PageHeader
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
      />

      {/* Search bar */}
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

      {listError && <Alert variant="error" title="Error">{listError}</Alert>}

      {loadingList && !messages.length ? (
        <LoadingState message="Loading inbox…" />
      ) : !messages.length ? (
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

          {/* Right: message reader */}
          {selected && (
            <div className="mail-reader-pane">
              <div className="mail-reader-header">
                <div>
                  <h2>{selected.subject}</h2>
                  <p className="mail-reader-meta">
                    From <strong>{selected.from}</strong>
                    {selected.date ? ` · ${formatDate(selected.date)}` : ''}
                  </p>
                </div>
                <div className="mail-reader-status-actions">
                  <button
                    type="button"
                    className="secondary-button"
                    title={selected.isStarred ? 'Unstar' : 'Star'}
                    disabled={busyId === selected.id}
                    onClick={() => handleToggleStar(selected)}
                  >
                    <Star size={14} fill={selected.isStarred ? 'currentColor' : 'none'} />
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    title={selected.isUnread ? 'Mark read' : 'Mark unread'}
                    disabled={busyId === selected.id}
                    onClick={() => handleToggleRead(selected)}
                  >
                    <Mail size={14} />
                    {selected.isUnread ? 'Mark Read' : 'Mark Unread'}
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    title="Archive"
                    disabled={busyId === selected.id}
                    onClick={() => handleArchive(selected)}
                  >
                    <Archive size={14} /> Archive
                  </button>
                  <button
                    type="button"
                    className="secondary-button"
                    title="Move to Trash"
                    disabled={busyId === selected.id}
                    onClick={() => handleTrash(selected)}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>

              {/* Body */}
              <div className="mail-reader-body">
                {loadingDetail ? (
                  <div className="mail-state">
                    <Loader2 size={20} className="mail-spin" />
                  </div>
                ) : detail?.bodyHtml ? (
                  <iframe
                    className="mail-reader-iframe"
                    srcDoc={detail.bodyHtml}
                    title="Email body"
                    sandbox="allow-same-origin"
                  />
                ) : (
                  <pre className="mail-reader-plaintext">
                    {detail?.bodyText || selected.snippet || '(No content)'}
                  </pre>
                )}
              </div>

              {/* Reply compose */}
              {compose?.replyTo?.id === selected.id ? (
                <ComposePanel
                  replyTo={selected}
                  onSend={handleSend}
                  onClose={() => setCompose(null)}
                  isSending={isSending}
                />
              ) : (
                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => setCompose({ replyTo: selected })}
                >
                  <Reply size={14} /> Reply
                </button>
              )}

              {/* Schedule controls */}
              <div className="mail-scheduler-controls">
                <label className="mail-scheduler-field">
                  <span>Due Date (Todo / Calendar)</span>
                  <input
                    type="date"
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                  />
                </label>
                <label className="mail-scheduler-field">
                  <span>Eve Schedule Time (optional)</span>
                  <input
                    type="datetime-local"
                    value={eveScheduleAt}
                    onChange={(e) => setEveScheduleAt(e.target.value)}
                  />
                </label>
              </div>

              <div className="mail-scheduler-actions">
                <button
                  type="button"
                  className="primary-button"
                  disabled={busyId === selected.id}
                  onClick={() => handleScheduleTodo(selected, 'calendar')}
                >
                  <CalendarPlus size={14} /> Schedule on Calendar
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={busyId === selected.id}
                  onClick={() => handleScheduleTodo(selected, 'todo')}
                >
                  <ListTodo size={14} /> Add to Todo
                </button>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={busyId === selected.id}
                  onClick={() => handleScheduleEve(selected)}
                >
                  <Bot size={14} /> Add to Eve Scheduler
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div className="mail-toast" role="status">
          {toast}
          <button type="button" onClick={() => setToast('')} aria-label="Dismiss">
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  )
}
