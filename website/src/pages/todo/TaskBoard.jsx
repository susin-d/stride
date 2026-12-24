import { useState } from 'react'
import { ChevronLeft, ChevronRight, Pencil, Plus, Trash2 } from 'lucide-react'
import { ShowInSteps } from './ShowInSteps'
import { TaskMeta } from './TaskMeta'
import { TASK_STATUSES, isOverdue } from './taskUtils'

function MoveButton({ task, target, icon: Icon, onMove }) {
  if (!target) return null
  return (
    <button className="todo-delete" type="button" onClick={() => onMove(task, target.id)} aria-label={`Move ${task.title} to ${target.label}`}>
      <Icon size={16} />
    </button>
  )
}

/** Kanban board: drag cards between columns, or use the arrow buttons (touch and keyboard). */
export function TaskBoard({ tasks, milestoneById, onMove, onAdd, onEdit, onDelete }) {
  const [draggedId, setDraggedId] = useState(null)
  const [dropStatus, setDropStatus] = useState(null)

  const endDrag = () => {
    setDraggedId(null)
    setDropStatus(null)
  }

  const drop = (event, status) => {
    event.preventDefault()
    const task = tasks.find((item) => item.id === draggedId)
    endDrag()
    if (task && task.status !== status) onMove(task, status)
  }

  return (
    <div className="task-board">
      {TASK_STATUSES.map((column, index) => {
        const cards = tasks.filter((task) => task.status === column.id)
        return (
          <section
            key={column.id}
            className={`task-column ${dropStatus === column.id ? 'is-drop-target' : ''}`}
            data-status={column.id}
            aria-label={column.label}
            onDragOver={(event) => {
              if (!draggedId) return
              event.preventDefault()
              setDropStatus(column.id)
            }}
            onDragLeave={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget)) setDropStatus(null)
            }}
            onDrop={(event) => drop(event, column.id)}
          >
            <header className="task-column-header">
              <h2>{column.label}</h2>
              <span>{cards.length}</span>
              <button className="icon-button" type="button" onClick={() => onAdd(column.id)} aria-label={`Add task to ${column.label}`}>
                <Plus size={16} />
              </button>
            </header>
            {cards.length === 0 && <p className="task-column-empty">No tasks</p>}
            <ShowInSteps items={cards} renderItem={(task) => (
              <article
                key={task.id}
                className={`task-card ${isOverdue(task) ? 'is-overdue' : ''} ${draggedId === task.id ? 'is-dragging' : ''}`}
                data-record-id={task.id}
                draggable
                onDragStart={(event) => {
                  event.dataTransfer.effectAllowed = 'move'
                  event.dataTransfer.setData('text/plain', task.title)
                  setDraggedId(task.id)
                }}
                onDragEnd={endDrag}
              >
                <div className="todo-item-copy">
                  <span>{task.title}</span>
                  <TaskMeta task={task} milestone={milestoneById.get(task.milestoneId)} />
                </div>
                <div className="task-card-actions">
                  <MoveButton task={task} target={TASK_STATUSES[index - 1]} icon={ChevronLeft} onMove={onMove} />
                  <MoveButton task={task} target={TASK_STATUSES[index + 1]} icon={ChevronRight} onMove={onMove} />
                  <button className="todo-delete" type="button" onClick={() => onEdit(task)} aria-label={`Edit ${task.title}`}>
                    <Pencil size={15} />
                  </button>
                  <button className="todo-delete" type="button" onClick={() => onDelete(task)} aria-label={`Delete ${task.title}`}>
                    <Trash2 size={15} />
                  </button>
                </div>
              </article>
            )} />
          </section>
        )
      })}
    </div>
  )
}
