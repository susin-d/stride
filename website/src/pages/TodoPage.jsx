import '../styles/pages/todo.css'
import '../styles/pages/todo-board.css'
import { useEffect, useMemo, useState } from 'react'
import { Check, Flag, Plus, Search, SquareKanban, List } from 'lucide-react'
import { createTodo, deleteTodo, restoreTodo, updateTodo } from '../lib/todosApi'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, PageTemplate, SearchBar, TabNav, UndoAction } from '../components/ui'
import { useRecordFromUrl } from '../hooks/useRecordFromUrl'
import { usePersistentState } from '../hooks/usePersistentState'
import { TODO_FILTER_KEY, TODO_VIEW_KEY } from '../lib/storageKeys'
import { MilestoneFormModal } from './todo/MilestoneFormModal'
import { MilestoneStrip } from './todo/MilestoneStrip'
import { TaskBoard } from './todo/TaskBoard'
import { TaskFormModal } from './todo/TaskFormModal'
import { TaskList } from './todo/TaskList'
import { filterTasks, isOverdue, taskProgress } from './todo/taskUtils'
import { useBoardColumns } from './todo/useBoardColumns'
import { useMilestones } from './todo/useMilestones'

const VIEW_TABS = [
  { id: 'list', label: 'List', icon: List },
  { id: 'board', label: 'Board', icon: SquareKanban },
]

const NO_TASKS = []

export function TodoPage({ tasks, setTasks, createIntent }) {
  const [view, setView] = usePersistentState(TODO_VIEW_KEY, 'list')
  const [filter, setFilter] = usePersistentState(TODO_FILTER_KEY, 'all')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedMilestoneId, setSelectedMilestoneId] = useState(null)
  const [taskForm, setTaskForm] = useState(null)
  const [milestoneForm, setMilestoneForm] = useState(null)
  const [deleteRequest, setDeleteRequest] = useState(null)
  const [removed, setRemoved] = useState(null)
  const [taskError, setTaskError] = useState('')
  const { milestones, loaded: milestonesLoaded, error: milestoneError, clearError, ...milestoneActions } = useMilestones()

  useEffect(() => {
    if (createIntent?.type === 'todo') setTaskForm({})
  }, [createIntent?.requestId, createIntent?.type])

  // The task form drops a milestone it does not know, so it has to wait for them
  useRecordFromUrl(milestonesLoaded ? tasks : NO_TASKS, (task) => {
    setMilestoneForm(null)
    setTaskForm(task)
  })
  useRecordFromUrl(milestones, (milestone) => {
    setTaskForm(null)
    setMilestoneForm(milestone)
  })

  const milestoneById = useMemo(() => new Map(milestones.map((item) => [item.id, item])), [milestones])
  const milestoneId = milestoneById.has(selectedMilestoneId) ? selectedMilestoneId : null
  const isBoard = view === 'board'
  // Board columns already split tasks by completion, so the pills apply to the list only
  const completion = isBoard ? 'all' : filter
  const visibleTasks = useMemo(
    () => filterTasks(tasks, { completion, query: searchQuery, milestoneId }),
    [completion, milestoneId, searchQuery, tasks],
  )

  const progress = taskProgress(tasks)
  const overdueCount = tasks.filter((task) => isOverdue(task)).length
  const isFiltered = Boolean(searchQuery || completion !== 'all' || milestoneId)

  const replaceTask = (next) => setTasks((current) => current.map((item) => (item.id === next.id ? next : item)))

  const saveTask = async ({ id, ...values }) => {
    if (id) replaceTask(await updateTodo(id, values))
    else {
      const created = await createTodo(values)
      setTasks((current) => [created, ...current])
    }
  }

  const moveTask = async (task, status) => {
    setTaskError('')
    replaceTask({ ...task, status, completed: status === 'done' })
    try {
      replaceTask(await updateTodo(task.id, { status }))
    } catch (error) {
      replaceTask(task)
      setTaskError(error.message)
    }
  }

  const {
    columns,
    columnError,
    clearColumnError,
    addColumn,
    renameColumn,
    removeColumn,
    canAddColumn,
    isRequiredColumn,
  } = useBoardColumns({ tasks, onMoveTask: moveTask })

  const openNewTask = (status = 'todo') => setTaskForm({ status, milestoneId })

  const resetFilters = () => {
    setSearchQuery('')
    setFilter('all')
    setSelectedMilestoneId(null)
  }

  const confirmDelete = async () => {
    const { kind, record } = deleteRequest
    if (kind === 'milestone') await milestoneActions.remove(record.id)
    else {
      await deleteTodo(record.id)
      setTasks((current) => current.filter((item) => item.id !== record.id))
    }
    setRemoved(deleteRequest)
    setDeleteRequest(null)
  }

  const undoRemoval = async () => {
    const { kind, record } = removed
    if (kind === 'milestone') await milestoneActions.restore(record.id)
    else {
      const restored = await restoreTodo(record.id)
      setTasks((current) => (current.some((item) => item.id === restored.id) ? current : [restored, ...current]))
    }
    setRemoved((current) => (current?.record.id === record.id ? null : current))
  }

  const taskActions = {
    milestoneById,
    onEdit: setTaskForm,
    onDelete: (record) => setDeleteRequest({ kind: 'task', record }),
  }

  const emptyState = (
    <EmptyState
      icon={isFiltered ? Search : Check}
      title={isFiltered ? 'No tasks match' : 'No tasks here'}
      description={isFiltered ? 'Try a different search, filter or milestone.' : 'Create your first task to get started.'}
      action={isFiltered ? (
        <button className="secondary-button" type="button" onClick={resetFilters}>Clear filters</button>
      ) : (
        <button className="primary-button" type="button" onClick={() => openNewTask()}>Add task</button>
      )}
    />
  )

  return (
    <PageTemplate
      title="Tasks"
      tabs={<TabNav tabs={VIEW_TABS} activeTab={view} onChange={setView} ariaLabel="Task views" />}
      notices={
        <>
          {removed && (
            <UndoAction
              key={removed.record.id}
              title={`Removed “${removed.record.title}”`}
              onUndo={undoRemoval}
              onDismiss={() => setRemoved(null)}
            />
          )}
          {taskError && <Alert variant="error" onDismiss={() => setTaskError('')}>{taskError}</Alert>}
          {columnError && <Alert variant="error" onDismiss={clearColumnError}>{columnError}</Alert>}
          {milestoneError && <Alert variant="error" onDismiss={clearError}>{milestoneError}</Alert>}
        </>
      }
      toolbar={
        <FilterBar
          search={
            <SearchBar
              value={searchQuery}
              onChange={setSearchQuery}
              placeholder="Search tasks by title..."
              ariaLabel="Search tasks"
            />
          }
          filters={!isBoard && (
            <FilterPills
              className="todo-filters"
              ariaLabel="Filter tasks"
              items={[
                { id: 'all', label: 'All', count: progress.total },
                { id: 'active', label: 'Active', count: progress.total - progress.done },
                { id: 'completed', label: 'Completed', count: progress.done },
              ]}
              activeId={filter}
              onChange={setFilter}
            />
          )}
          actions={
            <>
              <button className="secondary-button" type="button" onClick={() => setMilestoneForm({})}>
                <Flag size={15} /> New milestone
              </button>
              <button className="primary-button" type="button" onClick={() => openNewTask()}>
                <Plus size={15} /> Add task
              </button>
            </>
          }
          isFiltered={isFiltered}
          onReset={resetFilters}
        />
      }
      metrics={(tasks.length > 0 || milestones.length > 0) && (
        <>
          {tasks.length > 0 && (
            <div className="todo-progress" role="status">
              <div className="todo-progress-track"><i style={{ '--progress': `${progress.percent}%` }} /></div>
              <span>
                {progress.done} of {progress.total} done
                {overdueCount > 0 && ` · ${overdueCount} overdue`}
              </span>
            </div>
          )}
          {milestones.length > 0 && (
            <MilestoneStrip
              milestones={milestones}
              tasks={tasks}
              activeId={milestoneId}
              onSelect={setSelectedMilestoneId}
              onEdit={setMilestoneForm}
              onDelete={(record) => setDeleteRequest({ kind: 'milestone', record })}
            />
          )}
        </>
      )}
      overlays={
        <>
          {taskForm && (
            <TaskFormModal key={taskForm.id} task={taskForm} milestones={milestones} columns={columns} onSave={saveTask} onClose={() => setTaskForm(null)} />
          )}
          {milestoneForm && (
            <MilestoneFormModal key={milestoneForm.id} milestone={milestoneForm} onSave={milestoneActions.save} onClose={() => setMilestoneForm(null)} />
          )}
          <ConfirmDialog
            isOpen={Boolean(deleteRequest)}
            title={`Delete ${deleteRequest?.kind ?? 'task'}?`}
            message={
              deleteRequest?.kind === 'milestone'
                ? `“${deleteRequest.record.title}” will be removed. Its tasks stay in your list. You can undo this after removal.`
                : `“${deleteRequest?.record.title}” will be removed from the task list. You can undo this after removal.`
            }
            confirmLabel={`Delete ${deleteRequest?.kind ?? 'task'}`}
            onCancel={() => setDeleteRequest(null)}
            onConfirm={confirmDelete}
          />
        </>
      }
    >
      {!visibleTasks.length && !isBoard ? emptyState : isBoard ? (
        <TaskBoard
          tasks={visibleTasks}
          columns={columns}
          onMove={moveTask}
          onAdd={openNewTask}
          onAddColumn={addColumn}
          onRenameColumn={renameColumn}
          onRemoveColumn={removeColumn}
          canAddColumn={canAddColumn}
          isRequiredColumn={isRequiredColumn}
          {...taskActions}
        />
      ) : (
        <TaskList
          tasks={visibleTasks}
          onToggle={(task) => moveTask(task, task.completed ? 'todo' : 'done')}
          {...taskActions}
        />
      )}
    </PageTemplate>
  )
}
