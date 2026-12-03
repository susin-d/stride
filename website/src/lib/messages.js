const ACCENTS = { a: 'á', e: 'ë', i: 'ï', o: 'ö', u: 'ü', A: 'Á', E: 'Ë', I: 'Ï', O: 'Ö', U: 'Ü' }
const PLACEHOLDER = /(\{\w+\})/
const pseudoLocale = import.meta.env.DEV && typeof window !== 'undefined'
  && new URLSearchParams(window.location.search).get('locale') === 'en-XA'

export function formatMessage(template, values = {}, expand = pseudoLocale) {
  const segments = template.split(PLACEHOLDER)
  const message = segments.map((segment, index) => {
    if (index % 2) return String(values[segment.slice(1, -1)] ?? segment)
    return expand ? segment.replace(/[aeiou]/gi, (letter) => ACCENTS[letter]) : segment
  }).join('')
  if (!expand || !message) return message
  const literalLength = segments.reduce((length, segment, index) => index % 2 ? length : length + segment.length, 0)
  return `［${message}${'·'.repeat(Math.max(0, Math.round(literalLength * 0.4) - 2))}］`
}
