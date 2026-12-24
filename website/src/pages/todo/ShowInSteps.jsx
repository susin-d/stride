import { useState } from 'react'

const STEP = 100

/** Draws a long list a step at a time: over a thousand rows at once make every filter and keystroke slow. */
export function ShowInSteps({ items, renderItem }) {
  const [limit, setLimit] = useState(STEP)
  const hiddenCount = items.length - limit
  return (
    <>
      {items.slice(0, limit).map(renderItem)}
      {hiddenCount > 0 && (
        <button className="secondary-button todo-show-more" type="button" onClick={() => setLimit(limit + STEP)}>
          Show more ({hiddenCount} left)
        </button>
      )}
    </>
  )
}
