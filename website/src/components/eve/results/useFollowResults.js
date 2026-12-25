import { useEffect, useRef } from 'react'
import { describeStep, stepResult } from '../../../utils/eveSteps'
import { openResult, useOpenedResult } from './openResult'

// On smaller screens the panel would cover the reply that is still being written
const HAS_ROOM = '(min-width: 1100px)'

/** While Eve works: opens what she makes, and shows her changes in what is already open. */
export function useFollowResults(steps) {
  const opened = useOpenedResult()
  const seenRef = useRef(new Set())
  // Once closed by the user, a result does not open again by itself
  const autoOpenedRef = useRef(new Set())

  useEffect(() => {
    for (const step of steps.map(describeStep)) {
      const result = step.status === 'done' && stepResult(step)
      if (!result || seenRef.current.has(step.id)) continue
      seenRef.current.add(step.id)
      const isOpen = opened?.type === result.type && opened.id === result.id
      const mayOpen = result.isNew && !autoOpenedRef.current.has(result.id) && window.matchMedia(HAS_ROOM).matches
      if (!isOpen && !mayOpen) continue
      autoOpenedRef.current.add(result.id)
      openResult(result)
    }
  }, [steps, opened])
}
