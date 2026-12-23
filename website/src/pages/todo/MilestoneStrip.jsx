import { CalendarDays, Pencil, Trash2 } from 'lucide-react'
import { formatDueDate, milestoneProgress } from './taskUtils'

/** Milestone cards with task progress; selecting one filters the tasks below. */
export function MilestoneStrip({ milestones, tasks, activeId, onSelect, onEdit, onDelete }) {
  return (
    <ul className="milestone-strip" aria-label="Milestones">
      {milestones.map((milestone) => {
        const { percent, label, taskLabel } = milestoneProgress(milestone, tasks)
        const isActive = milestone.id === activeId
        return (
          <li key={milestone.id} className={`milestone-card ${isActive ? 'is-active' : ''}`}>
            <button
              type="button"
              className="milestone-card-select"
              aria-pressed={isActive}
              onClick={() => onSelect(isActive ? null : milestone.id)}
            >
              <strong>{milestone.title}</strong>
              <span className="todo-progress-track"><i style={{ '--progress': `${percent}%` }} /></span>
              <small>
                <span className="milestone-card-progress">{label}</span>
                {taskLabel && <span>{taskLabel}</span>}
                {milestone.dueDate && (
                  <span className="milestone-card-date"><CalendarDays size={12} />{formatDueDate(milestone.dueDate)}</span>
                )}
              </small>
            </button>
            <div className="milestone-card-actions">
              <button className="todo-delete" type="button" onClick={() => onEdit(milestone)} aria-label={`Edit milestone ${milestone.title}`}>
                <Pencil size={14} />
              </button>
              <button className="todo-delete" type="button" onClick={() => onDelete(milestone)} aria-label={`Delete milestone ${milestone.title}`}>
                <Trash2 size={14} />
              </button>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
