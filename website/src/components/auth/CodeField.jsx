import { useRef } from 'react'
import { EMPTY_CODE } from './emptyCode'

const CODE_LENGTH = EMPTY_CODE.length

/** The boxes for an emailed 6-digit code. `digits` has one entry per box. */
export function CodeField({ label, digits, onChange }) {
  const inputs = useRef([])

  const changeDigit = (index, value) => {
    if (!/^\d*$/.test(value)) return
    onChange(digits.map((digit, i) => (i === index ? value.slice(-1) : digit)))
    if (value && index < CODE_LENGTH - 1) inputs.current[index + 1]?.focus()
  }

  const stepBack = (index, event) => {
    if (event.key === 'Backspace' && !digits[index] && index > 0) inputs.current[index - 1]?.focus()
  }

  const paste = (event) => {
    event.preventDefault()
    const pasted = event.clipboardData.getData('text').replace(/\D/g, '').slice(0, CODE_LENGTH)
    if (!pasted) return
    onChange(digits.map((digit, i) => pasted[i] ?? digit))
    inputs.current[Math.min(pasted.length, CODE_LENGTH - 1)]?.focus()
  }

  return (
    <label>
      {label}
      <div className="auth-otp-group" onPaste={paste}>
        {digits.map((digit, index) => (
          <input
            key={index}
            ref={(element) => { inputs.current[index] = element }}
            type="text"
            inputMode="numeric"
            maxLength={1}
            value={digit}
            onChange={(event) => changeDigit(index, event.target.value)}
            onKeyDown={(event) => stepBack(index, event)}
            className="auth-otp-field"
            aria-label={`Digit ${index + 1}`}
            required
            autoFocus={index === 0}
          />
        ))}
      </div>
    </label>
  )
}
