import { describe, expect, it } from 'vitest'
import { describeRecord, formatLinkDate, LINK_KINDS, linkCandidates, linkRef } from './linkKinds'

const task = { kind: 'todos', id: '1' }

describe('linked records', () => {
  it('opens each record on its own page', () => {
    expect(LINK_KINDS.projects.path('7')).toBe('/app/projects/project-7')
    expect(LINK_KINDS.projects.path('github-me-app')).toBe('/app/projects/github-me-app')
    expect(LINK_KINDS.todos.path('a b')).toBe('/app/todo?record=a%20b')
  })

  it('keeps a plain day on that day in every time zone', () => {
    expect(formatLinkDate('2026-12-31')).toBe(formatLinkDate(new Date(2026, 11, 31, 12).toISOString()))
  })

  it('leaves out what a record does not have', () => {
    expect(describeRecord({ kind: 'todos', detail: 'To do', date: null, reason: null })).toBe('Task · To do')
  })

  it('does not offer a project to itself, whatever its id looks like in the app', () => {
    expect(linkCandidates([{ kind: 'projects', id: '7' }], linkRef('projects', 'project-7'), [])).toEqual([])
  })

  it('offers neither the record itself nor what it is linked with by hand', () => {
    const found = [task, { kind: 'jobs', id: '1' }, { kind: 'jobs', id: '2' }, { kind: 'contacts', id: '3' }]
    const linked = [{ kind: 'jobs', id: '2', linkId: 'x' }, { kind: 'contacts', id: '3', linkId: null }]
    expect(linkCandidates(found, task, linked)).toEqual([found[1], found[3]])
  })
})
