import { beforeEach, expect, it, vi } from 'vitest'
import { apiRequest } from '../request'
import { loadTodos } from '../todosApi'

vi.mock('../request', () => ({ apiRequest: vi.fn() }))

beforeEach(() => apiRequest.mockReset())

it('loads every page of tasks in order', async () => {
  apiRequest
    .mockResolvedValueOnce({ items: [{ id: 'c' }, { id: 'b' }], next_cursor: 'b=', has_more: true })
    .mockResolvedValueOnce({ items: [{ id: 'a' }], next_cursor: null, has_more: false })
  expect((await loadTodos()).map((task) => task.id)).toEqual(['c', 'b', 'a'])
  expect(apiRequest.mock.calls.map(([path]) => path)).toEqual(['?limit=200', '?limit=200&cursor=b%3D'])
})

it('does not show part of the tasks as all of them when a page fails', async () => {
  apiRequest
    .mockResolvedValueOnce({ items: [{ id: 'b' }], next_cursor: 'b', has_more: true })
    .mockRejectedValueOnce(new Error('offline'))
  await expect(loadTodos()).rejects.toThrow('offline')
})
