import { expect, it } from 'vitest'
import { fitScale } from './live2dFraming'

const modelAt = (scale) => ({ width: 2000 * scale, height: 4000 * scale, scale: { x: scale, y: scale } })

it('fits the whole model into the view', () => {
  expect(fitScale(modelAt(1), 400, 400)).toBeCloseTo(0.092)
})

it('does not zoom in when the view is measured again', () => {
  const first = fitScale(modelAt(1), 400, 400)
  expect(fitScale(modelAt(first), 400, 400)).toBeCloseTo(first)
})
