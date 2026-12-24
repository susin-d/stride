import { Check, Pencil, Trash2 } from 'lucide-react'
import { ShowInSteps } from './ShowInSteps'
import { TaskMeta } from './TaskMeta'
import { isOverdue } from './taskUtils'

export function TaskList({ tasks, milestoneById, onToggle, onEdit, onDelete }) {
  return (
    <div className="todo-list">
      <ShowInSteps items={tasks} renderItem={(task) => (
        <div
          className={`todo-item ${task.completed ? 'completed' : ''} ${isOverdue(task) ? 'is-overdue' : ''}`}
          data-record-id={task.id}
          key={task.id}
        >
          <button
            type="button"
            className="todo-check"
            onClick={() => onToggle(task)}
            aria-label={`${task.completed ? 'Mark active' : 'Complete'} ${task.title}`}
          >
            {task.completed && <Check size={12} strokeWidth={2.5} />}
          </button>
          <div className="todo-item-copy">
            <span>{task.title}</span>
            <TaskMeta task={task} milestone={milestoneById.get(task.milestoneId)} />
          </div>
          <div className="todo-item-actions">
            <button className="todo-delete" type="button" onClick={() => onEdit(task)} aria-label={`Edit ${task.title}`}>
              <Pencil size={15} />
            </button>
            <button className="todo-delete" type="button" onClick={() => onDelete(task)} aria-label={`Delete ${task.title}`}>
              <Trash2 size={16} />
            </button>
          </div>
        </div>
      )} />
    </div>
  )
}
