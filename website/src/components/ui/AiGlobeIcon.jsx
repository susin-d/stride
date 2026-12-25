/**
 * Animated Globe-with-Eyes AI icon for Eve.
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
      {/* Outer globe silhouette (omitted when the host button/avatar is already circular) */}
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
      {/* Subtle meridian & lower latitude arc */}
      <ellipse
        className="ai-globe-meridian"
        cx="12"
        cy="12"
        rx="4.2"
        ry="9.25"
        stroke="currentColor"
        strokeWidth="1.15"
      />
      <path
        className="ai-globe-arc"
        d="M3.4 15.2C6 16.9 9 17.6 12 17.6C15 17.6 18 16.9 20.6 15.2"
        stroke="currentColor"
        strokeWidth="1.15"
        strokeLinecap="round"
      />
      {/* Expressive blinking eyes */}
      <g className="ai-globe-eyes">
        <rect
          className="ai-globe-eye ai-globe-eye--left"
          x="8.2"
          y="8.4"
          width="2.2"
          height="3.6"
          rx="1.1"
          fill="currentColor"
        />
        <rect
          className="ai-globe-eye ai-globe-eye--right"
          x="13.6"
          y="8.4"
          width="2.2"
          height="3.6"
          rx="1.1"
          fill="currentColor"
        />
      </g>
    </svg>
  )
}
