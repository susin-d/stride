import { Archive, Bot, CalendarPlus, ListTodo, Loader2, Mail, Reply, Star, Trash2 } from 'lucide-react'
import { ComposePanel } from './ComposePanel'
import { formatDate } from './mailPresentation'

export function MessageReader({
  selected, detail, loadingDetail, busyId, compose, isSending, dueDate, eveScheduleAt,
  handleToggleStar, handleToggleRead, handleArchive, setTrashRequested, handleSend, setCompose,
  handleScheduleTodo, handleScheduleEve, setDueDate, setEveScheduleAt,
}) {
  return (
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
            onClick={() => setTrashRequested(selected)}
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
  )
}
