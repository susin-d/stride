import { useEffect, useState } from 'react'
import { loadTodoColumns, saveTodoColumns } from '../../lib/todosApi'
import { TASK_STATUSES } from './taskUtils'

const REQUIRED_IDS = new Set(['todo', 'done'])
const MAX_COLUMNS = 12

function slugifyColumnLabel(label, existingIds) {
  const base = label
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 26) || 'label'
  if (!existingIds.has(base)) return base
  let suffix = 2
  while (existingIds.has(`${base}_${suffix}`)) suffix += 1
  return `${base}_${suffix}`
}

/** Persistent custom Kanban columns backed by `/todos/columns`. */
export function useBoardColumns({ tasks, onMoveTask }) {
  const [columns, setColumns] = useState(TASK_STATUSES)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    loadTodoColumns()
      .then((loaded) => {
        if (active && loaded.length) setColumns(loaded)
      })
      .catch(() => {})
    return () => { active = false }
  }, [])

  const persist = async (next, previous) => {
    setError('')
    setColumns(next)
    try {
      const saved = await saveTodoColumns(next)
      if (saved.length) setColumns(saved)
    } catch (saveError) {
      setColumns(previous)
      setError(saveError.message || 'Could not save board labels.')
    }
  }

  const addColumn = async (rawLabel) => {
    const label = rawLabel.trim()
    if (!label) return false
    if (columns.length >= MAX_COLUMNS) {
      setError(`You can have up to ${MAX_COLUMNS} board labels.`)
      return false
    }
    const existingIds = new Set(columns.map(({ id }) => id))
    const id = slugifyColumnLabel(label, existingIds)
    const doneIndex = columns.findIndex((col) => col.id === 'done')
    const next = doneIndex >= 0
      ? [...columns.slice(0, doneIndex), { id, label }, ...columns.slice(doneIndex)]
      : [...columns, { id, label }]
    await persist(next, columns)
    return true
  }

  const renameColumn = async (id, rawLabel) => {
    const label = rawLabel.trim()
    if (!label) return
    const next = columns.map((col) => (col.id === id ? { ...col, label } : col))
    await persist(next, columns)
  }

  const removeColumn = async (id) => {
    if (REQUIRED_IDS.has(id)) return
    const affected = tasks.filter((task) => task.status === id)
    const next = columns.filter((col) => col.id !== id)
    await persist(next, columns)
    for (const task of affected) {
      await onMoveTask(task, 'todo')
    }
  }

  return {
    columns,
    columnError: error,
    clearColumnError: () => setError(''),
    addColumn,
    renameColumn,
    removeColumn,
    canAddColumn: columns.length < MAX_COLUMNS,
    isRequiredColumn: (id) => REQUIRED_IDS.has(id),
  }
}
