import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { ChevronDown, Search, X } from 'lucide-react'

export function CustomDropdown({
  value,
  options,
  onChange,
  ariaLabel,
  id,
  className = '',
  disabled = false,
  searchable = false,
  searchPlaceholder = 'Search…',
}) {
  const [open, setOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const optionRefs = useRef([])
  const triggerRef = useRef(null)
  const rootRef = useRef(null)
  const searchInputRef = useRef(null)
  const generatedId = useId()
  const controlId = id || generatedId
  const selected = options.find((option) => String(option.value) === String(value)) || options[0]

  useEffect(() => {
    const handlePointerDown = (event) => {
      if (!rootRef.current?.contains(event.target)) {
        setOpen(false)
        setSearchQuery('')
      }
    }
    document.addEventListener('pointerdown', handlePointerDown)
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown)
    }
  }, [])

  useEffect(() => {
    if (open && searchable && searchInputRef.current) {
      searchInputRef.current.focus()
    }
  }, [open, searchable])

  const filteredOptions = useMemo(() => {
    if (!searchable || !searchQuery.trim()) return options
    const query = searchQuery.trim().toLowerCase()
    return options.filter((option) =>
      String(option.label || option.value).toLowerCase().includes(query),
    )
  }, [options, searchable, searchQuery])

  const close = (restoreFocus = false) => {
    setOpen(false)
    setSearchQuery('')
    if (restoreFocus) triggerRef.current?.focus()
  }

  const selectOption = (option) => {
    onChange(option.value)
    close(true)
  }

  const handleKeyDown = (event) => {
    if (disabled) return
    if (event.key === 'Escape' && open) {
      event.preventDefault()
      event.stopPropagation()
      close(true)
      return
    }
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return
    if (event.target === searchInputRef.current && ['Home', 'End'].includes(event.key)) return
    event.preventDefault()
    if (!open) {
      setOpen(true)
      return
    }
    const count = filteredOptions.length
    if (!count) return
    const focused = optionRefs.current.indexOf(document.activeElement)
    const next = {
      ArrowDown: (focused + 1) % count,
      ArrowUp: focused <= 0 ? count - 1 : focused - 1,
      Home: 0,
      End: count - 1,
    }[event.key]
    optionRefs.current[next]?.focus()
  }

  return (
    <div className={`custom-dropdown ${className}`} ref={rootRef} onKeyDown={handleKeyDown}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) close() }}>
      <button
        id={controlId}
        ref={triggerRef}
        type="button"
        className="custom-dropdown-trigger"
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? `${controlId}-options` : undefined}
        disabled={disabled}
        onClick={() => {
          setOpen((current) => !current)
          if (open) setSearchQuery('')
        }}
      >
        <span>{selected?.label}</span>
        <ChevronDown size={15} aria-hidden="true" />
      </button>
      {open && (
        <div className="custom-dropdown-menu">
          {searchable && (
            <div className="custom-dropdown-search" onClick={(e) => e.stopPropagation()}>
              <Search size={13} className="custom-dropdown-search-icon" aria-hidden="true" />
              <input
                ref={searchInputRef}
                type="text"
                className="custom-dropdown-search-input"
                placeholder={searchPlaceholder}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                aria-label={searchPlaceholder}
              />
              {searchQuery && (
                <button
                  type="button"
                  className="custom-dropdown-search-clear"
                  onClick={() => {
                    setSearchQuery('')
                    searchInputRef.current?.focus()
                  }}
                  aria-label="Clear search"
                >
                  <X size={12} />
                </button>
              )}
            </div>
          )}
          <div id={`${controlId}-options`} className="custom-dropdown-options-list" role="listbox" aria-label={ariaLabel}>
            {filteredOptions.length === 0 ? (
              <div className="custom-dropdown-empty">No matching options</div>
            ) : (
              filteredOptions.map((option, index) => (
                <button
                  key={option.value}
                  type="button"
                  role="option"
                  ref={(node) => { optionRefs.current[index] = node }}
                  tabIndex={-1}
                  aria-selected={String(option.value) === String(value)}
                  className={`custom-dropdown-option ${String(option.value) === String(value) ? 'selected' : ''}`}
                  onClick={() => selectOption(option)}
                >
                  {option.label}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  )
}
