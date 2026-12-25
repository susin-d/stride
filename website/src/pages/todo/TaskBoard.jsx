import { useState } from 'react'
import { Check, ChevronLeft, ChevronRight, Pencil, Plus, Trash2, X } from 'lucide-react'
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

/** Kanban board: drag cards between columns, or add/rename/remove custom labels. */
export function TaskBoard({
  tasks,
  columns = TASK_STATUSES,
  milestoneById,
  onMove,
  onAdd,
  onEdit,
  onDelete,
  onAddColumn,
  onRenameColumn,
  onRemoveColumn,
  canAddColumn = true,
  isRequiredColumn = (id) => id === 'todo' || id === 'done',
}) {
  const [draggedId, setDraggedId] = useState(null)
  const [dropStatus, setDropStatus] = useState(null)
  const [addingColumn, setAddingColumn] = useState(false)
  const [newColumnLabel, setNewColumnLabel] = useState('')
  const [renamingId, setRenamingId] = useState(null)
  const [renameDraft, setRenameDraft] = useState('')

  const columnIds = new Set(columns.map(({ id }) => id))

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

  const submitNewColumn = async (event) => {
    event.preventDefault()
    const trimmed = newColumnLabel.trim()
    if (!trimmed) return
    const ok = await onAddColumn?.(trimmed)
    if (ok !== false) {
      setNewColumnLabel('')
      setAddingColumn(false)
    }
  }

  const startRename = (column) => {
    setRenamingId(column.id)
    setRenameDraft(column.label)
  }

  const submitRename = async (event, id) => {
    event.preventDefault()
    const trimmed = renameDraft.trim()
    setRenamingId(null)
    if (trimmed) await onRenameColumn?.(id, trimmed)
  }

  return (
    <div className="task-board">
      {columns.map((column, index) => {
        const cards = tasks.filter((task) =>
          task.status === column.id || (column.id === 'todo' && !columnIds.has(task.status)),
        )
        const isRenaming = renamingId === column.id
        const removable = !isRequiredColumn(column.id)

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
              {isRenaming ? (
                <form className="task-column-rename" onSubmit={(event) => submitRename(event, column.id)}>
                  <input
                    value={renameDraft}
                    onChange={(event) => setRenameDraft(event.target.value)}
                    maxLength={40}
                    aria-label="Column label"
                    autoFocus
                    onKeyDown={(event) => { if (event.key === 'Escape') setRenamingId(null) }}
                  />
                  <button className="icon-button" type="submit" aria-label="Save label">
                    <Check size={14} />
                  </button>
                  <button className="icon-button" type="button" onClick={() => setRenamingId(null)} aria-label="Cancel rename">
                    <X size={14} />
                  </button>
                </form>
              ) : (
                <>
                  <h2 onDoubleClick={() => onRenameColumn && startRename(column)} title="Double-click to rename">
                    {column.label}
                  </h2>
                  <span>{cards.length}</span>
                  <div className="task-column-actions">
                    {onRenameColumn && (
                      <button className="icon-button task-column-action" type="button" onClick={() => startRename(column)} aria-label={`Rename ${column.label}`} title="Rename label">
                        <Pencil size={13} />
                      </button>
                    )}
                    {removable && onRemoveColumn && (
                      <button className="icon-button task-column-action" type="button" onClick={() => onRemoveColumn(column.id)} aria-label={`Remove ${column.label}`} title="Remove label">
                        <X size={14} />
                      </button>
                    )}
                    <button className="icon-button" type="button" onClick={() => onAdd(column.id)} aria-label={`Add task to ${column.label}`} title={`Add task to ${column.label}`}>
                      <Plus size={16} />
                    </button>
                  </div>
                </>
              )}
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
                  <MoveButton task={task} target={columns[index - 1]} icon={ChevronLeft} onMove={onMove} />
                  <MoveButton task={task} target={columns[index + 1]} icon={ChevronRight} onMove={onMove} />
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

      {onAddColumn && canAddColumn && (
        <div className="task-column-add">
          {addingColumn ? (
            <form className="task-column-add-form" onSubmit={submitNewColumn}>
              <input
                value={newColumnLabel}
                onChange={(event) => setNewColumnLabel(event.target.value)}
                placeholder="Label name (e.g. Review)"
                maxLength={40}
                aria-label="New board label name"
                autoFocus
                onKeyDown={(event) => { if (event.key === 'Escape') setAddingColumn(false) }}
              />
              <div className="task-column-add-buttons">
                <button className="primary-button" type="submit" disabled={!newColumnLabel.trim()}>
                  Add label
                </button>
                <button className="secondary-button" type="button" onClick={() => { setAddingColumn(false); setNewColumnLabel('') }}>
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <button className="task-column-add-trigger" type="button" onClick={() => setAddingColumn(true)}>
              <Plus size={16} aria-hidden="true" /> Add label
            </button>
          )}
        </div>
      )}
    </div>
  )
}
