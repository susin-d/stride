import { describe, expect, it } from 'vitest'
import { filterTasks, isOverdue, taskProgress } from './taskUtils'

const tasks = [
  { id: '1', title: 'Write docs', completed: false, dueDate: '2026-01-01', milestoneId: 'm1' },
  { id: '2', title: 'Ship beta', completed: true, dueDate: '2026-01-01', milestoneId: 'm1' },
  { id: '3', title: 'Plan docs', completed: false, dueDate: '', milestoneId: null },
]
const ids = (list) => list.map((task) => task.id)

describe('task helpers', () => {
  it('filters by completion, text and milestone together', () => {
    expect(ids(filterTasks(tasks, {}))).toEqual(['1', '2', '3'])
    expect(ids(filterTasks(tasks, { completion: 'active', query: ' DOCS ' }))).toEqual(['1', '3'])
    expect(ids(filterTasks(tasks, { completion: 'completed', milestoneId: 'm1' }))).toEqual(['2'])
  })

  it('only marks unfinished tasks past their date as overdue', () => {
    expect(tasks.map((task) => isOverdue(task, '2026-01-02'))).toEqual([true, false, false])
    expect(isOverdue(tasks[0], '2026-01-01')).toBe(false)
  })

  it('reports progress without dividing by zero', () => {
    expect(taskProgress(tasks)).toEqual({ done: 1, total: 3, percent: 33 })
    expect(taskProgress([])).toEqual({ done: 0, total: 0, percent: 0 })
  })
})
