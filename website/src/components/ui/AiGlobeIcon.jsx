/**
 * Minimalist animated AI orb with expressive blinking eyes for Eve.
 * Uses `currentColor` so it adapts cleanly across Light, Dark, and Void themes.
 */
export function AiGlobeIcon({
  size = 18,
  className = '',
  animated = true,
  thinking = false,
  showRing = true,
  ...props
}) {
  const classes = [
    'ai-globe-icon',
    animated ? 'is-animated' : '',
    thinking ? 'is-thinking' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      className={classes}
      aria-hidden="true"
      {...props}
    >
      {/* Clean outer orb contour (omitted when the host avatar/button is already a circle) */}
      {showRing && (
        <circle
          className="ai-globe-ring"
          cx="12"
          cy="12"
          r="9.25"
          stroke="currentColor"
          strokeWidth="1.75"
        />
      )}
      {/* Subtle top-left orb sheen */}
      <path
        className="ai-globe-sheen"
        d="M6.8 8.2A6.6 6.6 0 0 1 11.2 5.4"
        stroke="currentColor"
        strokeWidth="1.35"
        strokeLinecap="round"
      />
      {/* Friendly expressive blinking eyes */}
      <g className="ai-globe-eyes">
        <rect
          className="ai-globe-eye ai-globe-eye--left"
          x="8.2"
          y="9.5"
          width="2.5"
          height="5"
          rx="1.25"
          fill="currentColor"
        />
        <rect
          className="ai-globe-eye ai-globe-eye--right"
          x="13.3"
          y="9.5"
          width="2.5"
          height="5"
          rx="1.25"
          fill="currentColor"
        />
      </g>
    </svg>
  )
}
