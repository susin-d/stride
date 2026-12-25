import { useState } from 'react'
import { ChevronDown, Lightbulb } from 'lucide-react'

/** What the model thought. Open while it thinks, closed once it answers, unless the user chose otherwise. */
export function EveThoughtHistory({ thinking, isLive = false }) {
  const [choice, setChoice] = useState(null)
  if (!thinking) return null
  const isOpen = choice ?? isLive
  return (
    <div className="eve-thought-container">
      <button type="button" className="eve-steps-toggle" onClick={() => setChoice(!isOpen)} aria-expanded={isOpen}>
        <Lightbulb size={13} aria-hidden="true" />
        <span>{isLive ? 'Thinking…' : 'Thoughts'}</span>
        <ChevronDown size={13} className="eve-steps-chevron" aria-hidden="true" />
      </button>
      {isOpen && <div className="eve-thought-content">{thinking}</div>}
    </div>
  )
}
