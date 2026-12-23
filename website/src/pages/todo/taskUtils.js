export const TASK_STATUSES = [
  { id: 'todo', label: 'To do' },
  { id: 'in_progress', label: 'In progress' },
  { id: 'done', label: 'Done' },
]

export function toDateKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

export function isOverdue(task, todayKey = toDateKey(new Date())) {
  return !task.completed && Boolean(task.dueDate) && task.dueDate < todayKey
}

export function formatDueDate(dueDate) {
  return new Date(`${dueDate}T00:00:00`).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function filterTasks(tasks, { completion = 'all', query = '', milestoneId = null }) {
  const needle = query.trim().toLowerCase()
  return tasks.filter((task) => {
    if (completion === 'active' && task.completed) return false
    if (completion === 'completed' && !task.completed) return false
    if (milestoneId && task.milestoneId !== milestoneId) return false
    return !needle || task.title.toLowerCase().includes(needle)
  })
}

export function taskProgress(tasks) {
  const done = tasks.filter((task) => task.completed).length
  return { done, total: tasks.length, percent: tasks.length ? Math.round((done / tasks.length) * 100) : 0 }
}

export const PERCENT_UNIT = '%'
export const PERCENT_TARGET = 100

/** How a milestone is measured: 'tasks', 'number' (300/900) or 'percent' (24/100%). */
export function milestoneProgressType({ progressTarget, progressUnit }) {
  if (!progressTarget) return 'tasks'
  return progressUnit === PERCENT_UNIT && progressTarget === PERCENT_TARGET ? 'percent' : 'number'
}

export function milestoneProgress(milestone, tasks) {
  const type = milestoneProgressType(milestone)
  const { done, total, percent } = taskProgress(tasks.filter((task) => task.milestoneId === milestone.id))
  const taskLabel = `${done} of ${total} ${total === 1 ? 'task' : 'tasks'} done`
  if (type === 'tasks') return { percent, label: total ? taskLabel : 'No tasks yet', taskLabel: '' }

  const { progressCurrent, progressTarget, progressUnit } = milestone
  const count = `${progressCurrent.toLocaleString()}/${progressTarget.toLocaleString()}`
  return {
    percent: Math.min(100, Math.round((progressCurrent / progressTarget) * 100)),
    label: type === 'percent' ? `${count}%` : `${count} ${progressUnit}`.trim(),
    taskLabel: total ? taskLabel : '',
  }
}
