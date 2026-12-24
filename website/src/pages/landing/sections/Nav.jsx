import { useEffect, useState } from 'react'
import { ArrowUpRight, Menu, Moon, Sun, X } from 'lucide-react'
import { StrideLogo } from '../../../components/StrideLogo'
import { CUSTOM_THEME_KEY, THEME_MODE_KEY } from '../../../lib/storageKeys'
import { applyTheme } from '../../../themes/themeApplicator'

const NAV_ITEMS = [
  { label: 'Why Stride', href: '#intake' },
  { label: 'Features', href: '#features' },
  { label: 'FAQ', href: '#faq' },
]

function isDarkActive() {
  if (typeof document === 'undefined') return false
  return document.documentElement.classList.contains('dark-theme')
}

export function Nav({ onNavigate, reducedMotion, compact, darkBand, activeSection }) {
  const [open, setOpen] = useState(false)
  const [isDark, setIsDark] = useState(isDarkActive)

  useEffect(() => {
    const syncTheme = () => setIsDark(isDarkActive())
    window.addEventListener('stride:theme-change', syncTheme)
    return () => window.removeEventListener('stride:theme-change', syncTheme)
  }, [])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const toggleTheme = () => {
    const nextMode = isDark ? 'light' : 'dark'
    let currentConfig = {}
    try {
      const saved = localStorage.getItem(CUSTOM_THEME_KEY)
      if (saved) currentConfig = JSON.parse(saved) || {}
    } catch (error) {
      console.debug('Could not read the saved look:', error)
    }
    const nextState = { ...currentConfig, mode: nextMode }
    document.documentElement.classList.remove('void-theme')
    applyTheme(nextState)
    setIsDark(nextMode === 'dark')
    try {
      localStorage.setItem(THEME_MODE_KEY, nextMode)
      localStorage.setItem(CUSTOM_THEME_KEY, JSON.stringify(nextState))
    } catch (error) {
      console.debug('Could not keep the look:', error)
    }
    window.dispatchEvent(new CustomEvent('stride:theme-change', { detail: nextState }))
  }

  const scrollTo = (href) => {
    setOpen(false)
    const id = href.replace('#', '')
    document.getElementById(id)?.scrollIntoView({
      behavior: reducedMotion ? 'auto' : 'smooth',
      block: 'start',
    })
  }

  const navClass = `lp-nav${compact ? ' is-compact' : ''}${darkBand ? ' is-dark-band' : ''}`

  return (
    <header className={navClass}>
      <nav className="lp-nav__pill" aria-label="Primary">
        <a
          href="#top"
          className="lp-nav__brand"
          onClick={(e) => { e.preventDefault(); onNavigate('/') }}
        >
          <StrideLogo size={20} />
          <span>Stride</span>
        </a>

        <div className="lp-nav__links">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className={`lp-nav__link${activeSection === item.href ? ' is-active' : ''}`}
              onClick={(e) => { e.preventDefault(); scrollTo(item.href) }}
            >
              {item.label}
            </a>
          ))}
        </div>

        <div className="lp-nav__actions">
          <button
            type="button"
            className="lp-nav__icon-btn"
            onClick={toggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {isDark ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
          </button>

          <button
            type="button"
            className={`lp-cta${darkBand ? ' lp-cta--light' : ''}`}
            onClick={() => onNavigate('/signup')}
          >
            <span className="lp-cta__arrow" aria-hidden="true">
              <ArrowUpRight size={16} strokeWidth={2.4} />
            </span>
            <span className="lp-cta__pill">Sign up for free</span>
          </button>

          <button
            type="button"
            className="lp-nav__icon-btn lp-nav__burger"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            onClick={() => setOpen((p) => !p)}
          >
            {open ? <X size={16} aria-hidden="true" /> : <Menu size={16} aria-hidden="true" />}
          </button>
        </div>
      </nav>

      {open && (
        <div className="lp-nav__drawer" role="region" aria-label="Mobile navigation">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="lp-nav__drawer-link"
              onClick={(e) => { e.preventDefault(); scrollTo(item.href) }}
            >
              {item.label}
            </a>
          ))}
          <div className="lp-nav__drawer-actions">
            <button
              type="button"
              className="lp-triage-btn"
              onClick={() => { setOpen(false); onNavigate('/login') }}
            >
              Sign in
            </button>
            <button
              type="button"
              className="lp-cta"
              onClick={() => { setOpen(false); onNavigate('/signup') }}
            >
              <span className="lp-cta__arrow" aria-hidden="true">
                <ArrowUpRight size={15} />
              </span>
              <span className="lp-cta__pill">Sign up for free</span>
            </button>
          </div>
        </div>
      )}
    </header>
  )
}
