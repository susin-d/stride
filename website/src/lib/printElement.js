/** Prints one element, without the page around it. The print dialog can save it as a PDF. */

const REMOVE_AFTER_MS = 60_000

function whenLoaded(link) {
  if (link.sheet) return Promise.resolve()
  return new Promise((resolve) => {
    link.addEventListener('load', resolve, { once: true })
    link.addEventListener('error', resolve, { once: true })
  })
}

export async function printElement(element, { title, className }) {
  const frame = document.createElement('iframe')
  frame.className = 'print-frame'
  frame.setAttribute('aria-hidden', 'true')
  document.body.appendChild(frame)
  const page = frame.contentDocument
  // Only this class, not that of the theme, so it prints in the light colors
  page.title = title
  page.documentElement.className = className
  const styles = [...document.querySelectorAll('style, link[rel="stylesheet"]')].map((style) => page.importNode(style, true))
  page.head.append(...styles)
  page.body.append(page.importNode(element, true))
  await Promise.all(styles.filter((style) => style.tagName === 'LINK').map(whenLoaded))
  await page.fonts.ready

  frame.contentWindow.addEventListener('afterprint', () => frame.remove(), { once: true })
  window.setTimeout(() => frame.remove(), REMOVE_AFTER_MS)
  frame.contentWindow.focus()
  frame.contentWindow.print()
}
