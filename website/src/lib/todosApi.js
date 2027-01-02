import { apiRequest } from './request'

const BASE_PATH = '/todos'
// The progress of a project follows from its tasks
const CHANGED_PATHS = ['/todos', '/projects', '/dashboard-overview']
const PAGE_SIZE = 200
const ERROR_MESSAGE = 'The todo database is unavailable.'
const TOKEN_MESSAGE = 'Sign in to access your todo list.'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

export function mapTodoFromApi(todo) {
  return {
    id: todo.id,
    title: todo.title,
    completed: todo.completed,
    status: todo.status ?? (todo.completed ? 'done' : 'todo'),
    milestoneId: todo.milestone_id ?? null,
    dueDate: todo.due_date ?? '',
    priority: todo.priority ?? 'medium',
    durationMinutes: todo.duration_minutes ?? 30,
    scheduledStart: todo.scheduled_start ?? null,
    scheduledEnd: todo.scheduled_end ?? null,
    preferredWindow: todo.preferred_window ?? 'any',
    energyLevel: todo.energy_level ?? 'medium',
    source: todo.source ?? 'manual',
    autoScheduled: Boolean(todo.auto_scheduled),
    locked: Boolean(todo.locked),
    description: todo.description ?? '',
    parentId: todo.parent_id ?? null,
    recurrenceRule: todo.recurrence_rule ?? null,
    dependsOn: Array.isArray(todo.depends_on) ? todo.depends_on : [],
    actualMinutes: todo.actual_minutes ?? 0,
  }
}

/** Every task: the pages that use them search, filter and count in the browser. */
export async function loadTodos() {
  const items = []
  let cursor = null
  do {
    const page = await request(`?limit=${PAGE_SIZE}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`)
    items.push(...page.items)
    cursor = page.next_cursor
  } while (cursor)
  return items.map(mapTodoFromApi)
}

export async function createTodo(todo) {
  const body = {
    title: todo.title,
    status: todo.status ?? 'todo',
    milestone_id: todo.milestoneId || null,
    due_date: todo.dueDate || null,
  }
  if (todo.priority) body.priority = todo.priority
  if (todo.durationMinutes) body.duration_minutes = Number(todo.durationMinutes)
  if (todo.preferredWindow) body.preferred_window = todo.preferredWindow
  if (todo.energyLevel) body.energy_level = todo.energyLevel
  if (todo.scheduledStart) body.scheduled_start = todo.scheduledStart
  if (todo.scheduledEnd) body.scheduled_end = todo.scheduledEnd
  if (todo.description) body.description = todo.description
  if (todo.parentId) body.parent_id = todo.parentId
  if (todo.recurrenceRule) body.recurrence_rule = todo.recurrenceRule
  if (Array.isArray(todo.dependsOn) && todo.dependsOn.length) body.depends_on = todo.dependsOn
  const created = await request('', {
    method: 'POST',
    invalidate: CHANGED_PATHS,
    body: JSON.stringify(body),
  })
  return mapTodoFromApi(created)
}

export async function updateTodo(todoId, changes) {
  const payload = {}
  if ('title' in changes) payload.title = changes.title
  if ('completed' in changes) payload.completed = changes.completed
  if ('status' in changes) payload.status = changes.status
  if ('milestoneId' in changes) payload.milestone_id = changes.milestoneId || null
  if ('dueDate' in changes) payload.due_date = changes.dueDate || null
  if ('priority' in changes) payload.priority = changes.priority
  if ('durationMinutes' in changes) payload.duration_minutes = Number(changes.durationMinutes)
  if ('preferredWindow' in changes) payload.preferred_window = changes.preferredWindow
  if ('energyLevel' in changes) payload.energy_level = changes.energyLevel
  if ('scheduledStart' in changes) payload.scheduled_start = changes.scheduledStart || null
  if ('scheduledEnd' in changes) payload.scheduled_end = changes.scheduledEnd || null
  if ('locked' in changes) payload.locked = Boolean(changes.locked)
  if ('description' in changes) payload.description = changes.description ?? ''
  if ('parentId' in changes) payload.parent_id = changes.parentId || null
  if ('recurrenceRule' in changes) payload.recurrence_rule = changes.recurrenceRule || null
  if ('dependsOn' in changes) payload.depends_on = Array.isArray(changes.dependsOn) ? changes.dependsOn : []
  if ('actualMinutes' in changes) payload.actual_minutes = Number(changes.actualMinutes) || 0
  const updated = await request(`/${encodeURIComponent(todoId)}`, {
    method: 'PATCH',
    invalidate: CHANGED_PATHS,
    body: JSON.stringify(payload),
  })
  return mapTodoFromApi(updated)
}

export function deleteTodo(todoId) {
  return request(`/${encodeURIComponent(todoId)}`, { method: 'DELETE', invalidate: CHANGED_PATHS })
}

export async function restoreTodo(todoId) {
  return mapTodoFromApi(await request(`/${encodeURIComponent(todoId)}/restore`, { method: 'POST', invalidate: CHANGED_PATHS }))
}

export async function loadTodoColumns() {
  const data = await request('/columns', { useCache: false })
  return data?.columns ?? []
}

export async function saveTodoColumns(columns) {
  const data = await request('/columns', {
    method: 'PUT',
    body: JSON.stringify({ columns }),
  })
  return data?.columns ?? columns
}
