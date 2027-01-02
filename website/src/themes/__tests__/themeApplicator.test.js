import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { THEME_MODE_KEY } from '../../lib/storageKeys'
import {
  DEFAULT_APPEARANCE,
  FONT_OPTIONS,
  MODE_IDS,
  THEME_MODES,
  applyTheme,
  readStoredMode,
  resetThemeVariables,
  resolveMode,
} from '../themeApplicator'

function createMockDom() {
  const classes = new Set()
  const styleProps = new Map()
  const metaAttrs = new Map([['name', 'theme-color'], ['content', '#F4F7FB']])

  const metaThemeColor = {
    getAttribute: (attr) => metaAttrs.get(attr) ?? null,
    setAttribute: (attr, val) => {
      metaAttrs.set(attr, String(val))
    },
  }

  const documentElement = {
    classList: {
      add: (...tokens) => tokens.forEach((t) => classes.add(t)),
      remove: (...tokens) => tokens.forEach((t) => classes.delete(t)),
      contains: (token) => classes.has(token),
    },
    style: {
      setProperty: (key, val) => styleProps.set(key, String(val)),
      removeProperty: (key) => styleProps.delete(key),
      getPropertyValue: (key) => styleProps.get(key) ?? '',
    },
  }

  const mockDocument = {
    documentElement,
    querySelector: (selector) => (selector === 'meta[name="theme-color"]' ? metaThemeColor : null),
  }

  const store = new Map()
  const mockStorage = {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, val) => store.set(key, String(val)),
  }

  vi.stubGlobal('document', mockDocument)
  vi.stubGlobal('localStorage', mockStorage)
  vi.stubGlobal('getComputedStyle', () => ({ getPropertyValue: () => '' }))

  return { classes, styleProps, metaThemeColor, store }
}

describe('themeApplicator (Loopsii editorial defaults & mode switching)', () => {
  let dom

  beforeEach(() => {
    dom = createMockDom()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('resolveMode defaults to light for missing/invalid inputs and preserves light, dark, and void', () => {
    expect(resolveMode(undefined)).toBe('light')
    expect(resolveMode(null)).toBe('light')
    expect(resolveMode('')).toBe('light')
    expect(resolveMode('monochrome')).toBe('light')

    expect(resolveMode('light')).toBe('light')
    expect(resolveMode('dark')).toBe('dark')
    expect(resolveMode('void')).toBe('void')
  })

  it('readStoredMode defaults to light when empty or invalid and preserves stored modes', () => {
    const createStore = (val) => ({
      getItem: (key) => (key === THEME_MODE_KEY ? val : null),
    })

    expect(readStoredMode(createStore(null))).toBe('light')
    expect(readStoredMode(createStore(''))).toBe('light')
    expect(readStoredMode(createStore('unknown'))).toBe('light')
    expect(readStoredMode(null)).toBe('light')

    expect(readStoredMode(createStore('light'))).toBe('light')
    expect(readStoredMode(createStore('dark'))).toBe('dark')
    expect(readStoredMode(createStore('void'))).toBe('void')
  })

  it('uses unified Google Sans defaults (Google Sans only, rounded radius, subtle elevation)', () => {
    expect(DEFAULT_APPEARANCE).toMatchObject({
      fontFamily: 'google-sans',
      radius: 'rounded',
      density: 'default',
      elevation: 'subtle',
      motion: 'normal',
    })

    expect(FONT_OPTIONS).toHaveLength(1)
    expect(FONT_OPTIONS[0]).toMatchObject({
      id: 'google-sans',
    })
    expect(FONT_OPTIONS[0].name).toMatch(/Google Sans/i)
    expect(FONT_OPTIONS[0].value).toContain('Google Sans')
  })

  it('defines light, dark, and void modes with Loopsii Paper, Drafting Dark, and Void Obsidian labels', () => {
    expect(MODE_IDS).toEqual(['light', 'dark', 'void'])

    const byId = Object.fromEntries(THEME_MODES.map((mode) => [mode.id, mode]))
    expect(byId.light.name).toMatch(/paper/i)
    expect(byId.dark.name).toMatch(/drafting/i)
    expect(byId.void.name).toMatch(/void/i)
    expect(byId.void.name).toMatch(/obsidian/i)
  })

  it('applyTheme switches root classes, theme-color meta, and storage cleanly across light, dark, and void', () => {
    applyTheme({ ...DEFAULT_APPEARANCE, mode: 'dark' })
    expect(dom.classes.has('dark-theme')).toBe(true)
    expect(dom.classes.has('void-theme')).toBe(false)
    expect(dom.metaThemeColor.getAttribute('content')).toBe('#0F131A')
    expect(dom.store.get(THEME_MODE_KEY)).toBe('dark')

    applyTheme({ ...DEFAULT_APPEARANCE, mode: 'void' })
    expect(dom.classes.has('void-theme')).toBe(true)
    expect(dom.classes.has('dark-theme')).toBe(false)
    expect(dom.metaThemeColor.getAttribute('content')).toBe('#161616')
    expect(dom.store.get(THEME_MODE_KEY)).toBe('void')

    applyTheme({ ...DEFAULT_APPEARANCE, mode: 'light' })
    expect(dom.classes.has('dark-theme')).toBe(false)
    expect(dom.classes.has('void-theme')).toBe(false)
    expect(dom.metaThemeColor.getAttribute('content')).toBe('#F4F7FB')
    expect(dom.store.get(THEME_MODE_KEY)).toBe('light')
  })

  it('applyTheme applies typography/geometry CSS vars and resetThemeVariables clears them', () => {
    applyTheme({ ...DEFAULT_APPEARANCE, mode: 'light' })
    expect(dom.styleProps.get('--font-family')).toContain('Google Sans')
    expect(dom.styleProps.has('--radius-md')).toBe(true)
    expect(dom.styleProps.has('--shadow-sm')).toBe(true)

    applyTheme({ ...DEFAULT_APPEARANCE, fontFamily: 'jakarta', mode: 'light' })
    expect(dom.styleProps.get('--font-family')).toContain('Google Sans')

    resetThemeVariables()
    expect(dom.styleProps.has('--font-family')).toBe(false)
    expect(dom.styleProps.has('--radius-md')).toBe(false)
    expect(dom.styleProps.has('--shadow-sm')).toBe(false)
  })
})
