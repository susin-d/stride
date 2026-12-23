/** Two-way choice shown as a segmented control. Options: { value, label, icon? }. */
export function CallOptionToggle({ label, options, value, onChange }) {
  return (
    <div className="calls-toggle" role="group" aria-label={label}>
      {options.map(({ value: optionValue, label: optionLabel, icon: Icon }) => (
        <button
          key={optionValue}
          type="button"
          className={`calls-toggle-option ${value === optionValue ? 'active' : ''}`}
          onClick={() => onChange(optionValue)}
          aria-pressed={value === optionValue}
        >
          {Icon && <Icon size={15} aria-hidden="true" />}
          <span>{optionLabel}</span>
        </button>
      ))}
    </div>
  )
}
