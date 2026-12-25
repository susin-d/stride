import { useEffect, useState } from 'react'
import { MAX_PASSAGE_CHARS } from '../../../utils/evePassages'

/** The text that is selected inside the element. It is kept while the user types a request about it. */
export function usePassage(elementRef) {
  const [passage, setPassage] = useState('')

  useEffect(() => {
    const update = () => {
      const selection = document.getSelection()
      const element = elementRef.current
      if (!element?.contains(selection.anchorNode) || !element.contains(selection.focusNode)) return
      setPassage(selection.toString().trim().slice(0, MAX_PASSAGE_CHARS))
    }
    document.addEventListener('selectionchange', update)
    return () => document.removeEventListener('selectionchange', update)
  }, [elementRef])

  return [passage, () => setPassage('')]
}
