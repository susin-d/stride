/**
 * Grok-inspired slime bot icon (minimalist circle face with tilted pill eyes).
 * Designed to sit inside `.eve-panel-avatar` using `currentColor` (`--text-inverse`).
 */
export function GrokBotIcon({ size = 34, className = '', ...props }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="currentColor"
      className={className}
      {...props}
    >
      <rect
        x="12.7"
        y="6.1"
        width="2.4"
        height="4.6"
        rx="1.2"
        transform="rotate(-22 13.9 8.4)"
      />
      <rect
        x="16.5"
        y="5.5"
        width="2.4"
        height="4.6"
        rx="1.2"
        transform="rotate(-22 17.7 7.8)"
      />
    </svg>
  )
}
