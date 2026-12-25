import { useState } from 'react'
import { Send, X } from 'lucide-react'
import { PASSAGE_REQUESTS } from '../../../utils/evePassages'

/** Asks Eve about the selected passage only. */
export function PassageBar({ passage, onAsk, onClose }) {
  const [request, setRequest] = useState('')
  return (
    <form
      className="eve-passage-bar"
      aria-label="Ask Eve about the selection"
      onSubmit={(event) => {
        event.preventDefault()
        if (request.trim()) onAsk(request.trim())
      }}
    >
      <p title={passage}>“{passage}”</p>
      <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={14} /></button>
      <div className="eve-passage-requests">
        {PASSAGE_REQUESTS.map(({ label, text }) => (
          <button key={label} type="button" className="secondary-button" onClick={() => onAsk(text)}>{label}</button>
        ))}
      </div>
      <input value={request} onChange={(event) => setRequest(event.target.value)} maxLength={1000} placeholder="Or say what to change" aria-label="What should Eve do with the selection?" />
      <button type="submit" className="icon-button" disabled={!request.trim()} aria-label="Ask Eve"><Send size={14} /></button>
    </form>
  )
}
