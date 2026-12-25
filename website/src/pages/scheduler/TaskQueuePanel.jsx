import { useRef, useState } from 'react'
import { Bot, Check, CheckCircle2, Clock3, Plus } from 'lucide-react'
import { Alert, CustomDropdown } from '../../components/ui'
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
    <section className="sched-pane" id="scheduler-task-queue" aria-label="Task queue" tabIndex={-1}>
      <div className="sched-pane-bar">
        <span className="sched-pane-meta">
          {formatMessage(messages.queueCounts, {
            unscheduled: number.format(unscheduled.length),
            open: number.format(openTodos.length),
          })}
        </span>
        <button
          type="button"
          className="sched-ghost-btn sched-ghost-btn--accent"
          disabled={planning || unscheduled.length === 0}
          onClick={onAutoPlanAll}
        >
          <Bot size={13} aria-hidden="true" />
          <span>{planning ? 'Planning…' : 'Auto-slot'}</span>
        </button>
      </div>

      <form className="sched-composer" onSubmit={handleSubmit} aria-busy={saving}>
        <div className="sched-composer-input-row">
          <input
            type="text"
            className="sched-composer-input"
            aria-label="Task name"
            placeholder="Add a task to schedule…"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            disabled={saving}
          />
          <button
            type="submit"
            className="sched-composer-submit"
            aria-label="Add task"
            disabled={saving || !title.trim()}
          >
            <Plus size={14} aria-hidden="true" />
          </button>
        </div>
        <div className="sched-composer-meta">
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
        </div>
      </form>

      {saveError && <Alert variant="error" onDismiss={() => setSaveError('')}>{saveError}</Alert>}

      {openTodos.length === 0 ? (
        <div className="sched-quiet-empty">
          <CheckCircle2 size={18} className="sched-quiet-empty-icon" aria-hidden="true" />
          <p className="sched-quiet-empty-title">Queue is clear</p>
          <p className="sched-quiet-empty-desc">
            Add a task above or pull items from your connected sources.
          </p>
        </div>
      ) : (
        <ul className="sched-list">
          {openTodos.map((todo) => {
            const schedStart = todo.scheduled_start || todo.scheduledStart
            const duration = todo.duration_minutes || todo.durationMinutes || 30
            return (
              <li key={todo.id} className="sched-task-row">
                <button
                  type="button"
                  className="sched-task-check"
                  onClick={() => onToggleTodo(todo)}
                  aria-label={`Complete ${todo.title}`}
                >
                  {todo.completed && <Check size={11} />}
                </button>
                <div className="sched-task-copy">
                  <strong className="sched-row-title">{todo.title}</strong>
                  <div className="sched-task-meta">
                    <span className="sched-task-dur">
                      <Clock3 size={11} aria-hidden="true" /> {duration}m
                    </span>
                    <span className={`sched-tag sched-tag--${todo.priority || 'medium'}`}>
                      {todo.priority || 'medium'}
                    </span>
                    {schedStart ? (
                      <span className="sched-tag is-slotted">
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
    </section>
  )
}
