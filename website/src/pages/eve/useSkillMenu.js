import { useState } from 'react'
import { matchingSkills } from '../../utils/eveSkills'
import { SKILL_MENU_ID } from './EveSkillMenu'

const STEPS = { ArrowDown: 1, ArrowUp: -1 }

/** Keyboard use of the skill menu while a command is typed in the message field. */
export function useSkillMenu({ draft, skills, onChoose }) {
  const [activeIndex, setActiveIndex] = useState(0)
  const [closedDraft, setClosedDraft] = useState(null)
  const matches = draft === closedDraft ? null : matchingSkills(draft, skills)
  const isOpen = matches !== null
  const index = matches?.length ? Math.min(activeIndex, matches.length - 1) : -1

  const choose = (skill) => {
    setActiveIndex(0)
    onChoose(skill)
  }

  /** Returns whether the key was for the menu. */
  const handleKeyDown = (event) => {
    if (!isOpen) return false
    if (event.key === 'Escape') {
      setClosedDraft(draft)
    } else if (STEPS[event.key] && matches.length) {
      setActiveIndex((index + STEPS[event.key] + matches.length) % matches.length)
    } else if ((event.key === 'Enter' || event.key === 'Tab') && matches.length) {
      choose(matches[index])
    } else {
      return false
    }
    event.preventDefault()
    return true
  }

  const fieldProps = {
    role: 'combobox',
    'aria-autocomplete': 'list',
    'aria-expanded': isOpen,
    'aria-controls': isOpen ? SKILL_MENU_ID : undefined,
    'aria-activedescendant': index >= 0 ? `${SKILL_MENU_ID}-${index}` : undefined,
  }
  return { isOpen, matches: matches ?? [], activeIndex: index, choose, handleKeyDown, fieldProps }
}
