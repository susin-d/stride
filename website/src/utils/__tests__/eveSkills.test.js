import { describe, expect, it } from 'vitest'
import { commandFromName, matchingSkills, readSkillCommand } from '../eveSkills'

const skills = [
  { id: '1', name: 'Meeting notes', command: 'meeting-notes', enabled: true },
  { id: '2', name: 'Study guide', command: 'study-guide', enabled: true },
  { id: '3', name: 'Notes to self', command: 'notes', enabled: true },
  { id: '4', name: 'Old one', command: 'old', enabled: false },
]
const commands = (found) => found.map(({ command }) => command)

describe('matchingSkills', () => {
  it('lists all enabled skills after a slash', () => {
    expect(commands(matchingSkills('/', skills))).toEqual(['meeting-notes', 'study-guide', 'notes'])
  })

  it('puts commands that start with the typed text first', () => {
    expect(commands(matchingSkills('/Notes', skills))).toEqual(['notes', 'meeting-notes'])
  })

  it('stays closed for text and paths', () => {
    expect(matchingSkills('hello /notes', skills)).toBeNull()
    expect(matchingSkills('/notes about today', skills)).toBeNull()
    expect(matchingSkills('/etc/hosts', skills)).toBeNull()
  })
})

describe('readSkillCommand', () => {
  it('separates the skill from the message', () => {
    expect(readSkillCommand('/study-guide Biology\nchapter 3', skills)).toEqual({ skill: skills[1], text: 'Biology\nchapter 3' })
  })

  it('leaves unknown and disabled commands in the message', () => {
    expect(readSkillCommand('/old text', skills)).toEqual({ skill: null, text: '/old text' })
    expect(readSkillCommand('/nothing', skills)).toEqual({ skill: null, text: '/nothing' })
  })
})

it('makes a valid command from a name', () => {
  expect(commandFromName('  Résumé & Weekly Report! ')).toBe('resume-weekly-report')
  expect(commandFromName('!!!')).toBe('')
})
