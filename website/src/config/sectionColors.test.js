import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { navigationItems, resolveSection } from './navigation'

const readTheme = (name) => readFileSync(new URL(`../styles/themes/${name}.css`, import.meta.url), 'utf8')

describe('section colours', () => {
  it.each(['index', 'dark'])('gives every sidebar item its own colour in %s.css', (theme) => {
    const css = readTheme(theme)
    const colors = navigationItems.map(({ module }) => css.match(new RegExp(`--module-${module}: (#\\w+);`))?.[1])
    expect(colors).not.toContain(undefined)
    expect(new Set(colors).size).toBe(navigationItems.length)
  })

  it('maps every section to its page', () => {
    const css = readTheme('sections')
    navigationItems.forEach(({ module }) => expect(css).toContain(`html[data-section="${module}"]`))
    expect(resolveSection('stats')).toBe('growth')
    expect(resolveSection('project-detail')).toBe('projects')
    expect(resolveSection('custom-page')).toBeUndefined()
  })
})
