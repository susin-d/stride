import * as React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it, vi } from 'vitest'
import { ShowInSteps } from './ShowInSteps'

// Vitest compiles JSX to calls of a global React; the app's build imports it instead
vi.stubGlobal('React', React)

const render = (count) => renderToStaticMarkup(
  <ShowInSteps items={Array.from({ length: count }, (_, index) => index)} renderItem={(item) => <i key={item} />} />,
)

it('says how many tasks are not drawn yet', () => {
  const html = render(1200)
  expect(html.match(/<i>/g)).toHaveLength(100)
  expect(html).toContain('Show more (1100 left)')
})

it('draws a short list completely', () => {
  const html = render(100)
  expect(html.match(/<i>/g)).toHaveLength(100)
  expect(html).not.toContain('button')
})
