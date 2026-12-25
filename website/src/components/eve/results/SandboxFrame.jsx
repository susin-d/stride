// Without "allow-same-origin": what Eve wrote runs apart from Stride and cannot read the user's session
const SANDBOX = 'allow-scripts allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox'

/** Runs a page that Eve made. Give its address as `src` or its text as `srcDoc`. */
export function SandboxFrame({ title, isPhone = false, ...source }) {
  return (
    <iframe
      {...source}
      className={`eve-sandbox-frame ${isPhone ? 'is-phone' : ''}`}
      title={title}
      sandbox={SANDBOX}
      referrerPolicy="no-referrer"
    />
  )
}
