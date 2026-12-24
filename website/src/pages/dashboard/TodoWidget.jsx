import { useState } from 'react'
import { Check, Plus } from 'lucide-react'
import { createTodo, updateTodo } from '../../lib/todosApi'
import { taskSegments, weekEndKey } from '../../dashboard/cardData'
import { calendarDateKey } from '../../utils/calendarEvents'

const MAX_VISIBLE_TODOS = 3

/**
 * Todo checklist with inline quick-add and optimistic completion toggles.
 */
export function TodoWidget({ tasks, unloadedDone = 0, setTasks, formatDate }) {
  const [draftTitle, setDraftTitle] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [pendingIds, setPendingIds] = useState(() => new Set())
  const [error, setError] = useState('')

  const openTasks = tasks.filter((task) => !task.completed)
  const taskCount = tasks.length + unloadedDone
  const completedCount = taskCount - openTasks.length
  // A task being saved stays listed, struck through, until the server confirms it
  const visibleTasks = tasks
    .filter((task) => !task.completed || pendingIds.has(task.id))
    .slice(0, MAX_VISIBLE_TODOS)

  const now = new Date()
  const segments = taskSegments(tasks, calendarDateKey(now), weekEndKey(now), unloadedDone)

  const handleAdd = async (event) => {
    event.preventDefault()
    const title = draftTitle.trim()
    if (!title || submitting) return

    setSubmitting(true)
    setError('')
    try {
      const created = await createTodo({ title, dueDate: '' })
      setTasks((current) => [created, ...current])
      setDraftTitle('')
    } catch (err) {
      setError(err?.message || 'Could not add task.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleToggle = async (task) => {
    if (pendingIds.has(task.id)) return
    const nextCompleted = !task.completed

    setError('')
    setPendingIds((current) => new Set(current).add(task.id))
    setTasks((current) =>
      current.map((entry) =>
        entry.id === task.id ? { ...entry, completed: nextCompleted } : entry,
      ),
    )

    try {
      const updated = await updateTodo(task.id, { completed: nextCompleted })
      setTasks((current) =>
        current.map((entry) => (entry.id === task.id ? updated : entry)),
      )
    } catch (err) {
      setTasks((current) =>
        current.map((entry) =>
          entry.id === task.id ? { ...entry, completed: task.completed } : entry,
        ),
      )
      setError(err?.message || 'Could not update task.')
    } finally {
      setPendingIds((current) => {
        const next = new Set(current)
        next.delete(task.id)
        return next
      })
    }
  }

  return (
    <div className="dashboard-todo-widget">
      {taskCount > 0 && (
        <div className="todo-progress">
          <p className="tile-figure"><strong>{completedCount}<small>/{taskCount}</small></strong><span>done</span></p>
          <div className="todo-segments" aria-hidden="true">
            {segments.map(({ id, count }, index) => (
              <span key={id} data-segment={id} style={{ '--count': count, '--i': index }} />
            ))}
          </div>
          <ul className="todo-legend">
            {segments.map(({ id, label, count }) => <li key={id} data-segment={id}>{label} <b>{count}</b></li>)}
          </ul>
        </div>
      )}

      {error && (
        <p className="dashboard-todo-error" role="alert">
          {error}
        </p>
      )}

      {visibleTasks.length === 0 ? (
        <p className="dashboard-widget-empty">
          {taskCount === 0 ? 'No tasks yet. Add the first one below.' : 'All tasks complete.'}
        </p>
      ) : (
        <ul className="dashboard-todo-list">
          {visibleTasks.map((task) => {
            const isBusy = pendingIds.has(task.id)
            return (
              <li key={task.id} className={`dashboard-todo-row ${task.completed ? 'is-done' : ''}`}>
                <button
                  type="button"
                  role="checkbox"
                  aria-checked={task.completed}
                  aria-label={`Mark "${task.title}" as ${task.completed ? 'incomplete' : 'complete'}`}
                  className={`dashboard-todo-check ${task.completed ? 'is-checked' : ''}`}
                  disabled={isBusy}
                  onClick={() => handleToggle(task)}
                >
                  {task.completed && <Check size={12} strokeWidth={3} />}
                </button>
                <span className="dashboard-todo-title">{task.title}</span>
                {task.dueDate && (
                  <em className="dashboard-todo-due">
                    {formatDate(`${task.dueDate}T12:00:00`)}
                  </em>
                )}
              </li>
            )
          })}
        </ul>
      )}

      {openTasks.length > MAX_VISIBLE_TODOS && (
        <p className="todo-more">{openTasks.length - MAX_VISIBLE_TODOS} more open</p>
      )}

      <form className="dashboard-todo-quickadd" onSubmit={handleAdd} aria-busy={submitting}>
        <input
          type="text"
          value={draftTitle}
          onChange={(event) => setDraftTitle(event.target.value)}
          placeholder="Add a task"
          aria-label="New task title"
          disabled={submitting}
        />
        <button
          type="submit"
          className="dashboard-todo-add-btn"
          disabled={!draftTitle.trim() || submitting}
          aria-label="Add task"
        >
          <Plus size={16} />
        </button>
      </form>
    </div>
  )
}
