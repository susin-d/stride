import { useState } from 'react'
import { Check, Clock3, Plus, Sparkles } from 'lucide-react'
import { CustomDropdown, EmptyState } from '../../components/ui'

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

  const openTodos = (todos || []).filter((t) => !t.completed)
  const unscheduled = openTodos.filter((t) => !t.scheduled_start && !t.scheduledStart)

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!title.trim() || saving) return
    setSaving(true)
    try {
      await onAddTodo({
        title: title.trim(),
        durationMinutes: Number(durationMinutes) || 30,
        priority,
        preferredWindow,
      })
      setTitle('')
    } finally {
      setSaving(false)
    }
  }

  return (
    <aside className="sched-queue" aria-label="Task queue">
      <div className="sched-queue-head">
        <div>
          <h2>Task Queue</h2>
          <p>{unscheduled.length} unscheduled · {openTodos.length} open</p>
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

      <form className="sched-quick-task" onSubmit={handleSubmit}>
        <input
          type="text"
          className="form-input"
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
