import { useRef, useState } from 'react'
import { Check, Clock3, Plus, Sparkles } from 'lucide-react'
import { Alert, CustomDropdown, EmptyState } from '../../components/ui'
import { formatMessage } from '../../lib/messages'
import { schedulerMessages as messages } from './schedulerMessages'

const number = new Intl.NumberFormat()

export function TaskQueuePanel({
  todos,
  onAddTodo,
  onToggleTodo,
  onAutoPlanTodo,
  onAutoPlanAll,
  planning,
}) {
  const [title, setTitle] = useState('')
  const [durationMinutes, setDurationMinutes] = useState('30')
  const [priority, setPriority] = useState('medium')
  const [preferredWindow, setPreferredWindow] = useState('any')
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const pending = useRef(false)

  const openTodos = (todos || []).filter((t) => !t.completed)
  const unscheduled = openTodos.filter((t) => !t.scheduled_start && !t.scheduledStart)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!title.trim() || pending.current) return
    pending.current = true
    setSaving(true)
    setSaveError('')
    try {
      await onAddTodo({
        title: title.trim(),
        durationMinutes: Number(durationMinutes) || 30,
        priority,
        preferredWindow,
      })
      setTitle('')
    } catch (error) {
      setSaveError(['network', 'timeout', 'service'].includes(error.category)
        ? 'The save could not be confirmed. Check the queue before trying again.'
        : error.message || 'Could not add the task.')
    } finally {
      pending.current = false
      setSaving(false)
    }
  }

  return (
    <aside className="sched-queue" id="scheduler-task-queue" aria-label="Task queue" tabIndex={-1}>
      <div className="sched-queue-head">
        <div>
          <h2>{formatMessage(messages.queueTitle)}</h2>
          <p>{formatMessage(messages.queueCounts, { unscheduled: number.format(unscheduled.length), open: number.format(openTodos.length) })}</p>
        </div>
        <button
          type="button"
          className="primary-button sched-btn-compact"
          disabled={planning || unscheduled.length === 0}
          onClick={onAutoPlanAll}
        >
          <Sparkles size={14} />
          <span>{planning ? 'Planning…' : 'Auto-slot'}</span>
        </button>
      </div>

      <form className="sched-quick-task" onSubmit={handleSubmit} aria-busy={saving}>
        <input
          type="text"
          className="form-input"
          aria-label="Task name"
          placeholder="Add task to schedule..."
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          disabled={saving}
        />
        <div className="sched-quick-task-meta">
          <CustomDropdown
            value={durationMinutes}
            onChange={setDurationMinutes}
            ariaLabel="Duration"
            options={[
              { value: '15', label: '15m' },
              { value: '30', label: '30m' },
              { value: '45', label: '45m' },
              { value: '60', label: '1h' },
              { value: '90', label: '1.5h' },
              { value: '120', label: '2h' },
            ]}
          />
          <CustomDropdown
            value={priority}
            onChange={setPriority}
            ariaLabel="Priority"
            options={[
              { value: 'urgent', label: 'Urgent' },
              { value: 'high', label: 'High' },
              { value: 'medium', label: 'Medium' },
              { value: 'low', label: 'Low' },
            ]}
          />
          <CustomDropdown
            value={preferredWindow}
            onChange={setPreferredWindow}
            ariaLabel="Preferred window"
            options={[
              { value: 'any', label: 'Any time' },
              { value: 'morning', label: 'Morning' },
              { value: 'afternoon', label: 'Afternoon' },
              { value: 'evening', label: 'Evening' },
            ]}
          />
          <button type="submit" className="secondary-button sched-btn-compact" disabled={saving || !title.trim()}>
            <Plus size={14} />
            <span>Add</span>
          </button>
        </div>
      </form>
      {saveError && <Alert variant="error" onDismiss={() => setSaveError('')}>{saveError}</Alert>}

      {openTodos.length === 0 ? (
        <EmptyState
          icon={Check}
          title="Queue is clear"
          description="Add a task above or ingest items from your sources."
        />
      ) : (
        <ul className="sched-queue-list">
          {openTodos.map((todo) => {
            const schedStart = todo.scheduled_start || todo.scheduledStart
            const duration = todo.duration_minutes || todo.durationMinutes || 30
            return (
              <li key={todo.id} className="sched-queue-item">
                <button
                  type="button"
                  className="sched-queue-check"
                  onClick={() => onToggleTodo(todo)}
                  aria-label={`Complete ${todo.title}`}
                >
                  {todo.completed && <Check size={12} />}
                </button>
                <div className="sched-queue-copy">
                  <strong>{todo.title}</strong>
                  <div className="sched-queue-tags">
                    <span><Clock3 size={11} /> {duration}m</span>
                    <span className="sched-pill">{todo.priority || 'medium'}</span>
                    {schedStart ? (
                      <span className="sched-pill is-slotted">
                        {new Date(schedStart).toLocaleString(undefined, {
                          weekday: 'short',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    ) : (
                      <button
                        type="button"
                        className="sched-slot-link"
                        onClick={() => onAutoPlanTodo(todo.id)}
                        disabled={planning}
                      >
                        Slot now
                      </button>
                    )}
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </aside>
  )
}
