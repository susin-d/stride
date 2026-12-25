/** Files the user attaches to a message, in the shape the API takes. */

const MAX_TEXT_CHARS = 40_000
const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const MAX_TEXT_BYTES = 5 * 1024 * 1024
export const MAX_ATTACHMENTS = 10

const IMAGE_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/gif'])
const TEXT_TYPES = /^(text\/|application\/(json|xml|javascript|x-yaml|sql))/
const TEXT_NAMES = /\.(txt|md|json|jsx?|tsx?|html?|css|py|csv|tsv|xml|ya?ml|toml|ini|sql|sh|log|rs|go|java|kt|rb|php|c|cpp|h|hpp|cs|svg)$/i

/** 'image', 'text', or null when Eve cannot read the file. */
export function attachmentKind({ name, type }) {
  if (IMAGE_TYPES.has(type)) return 'image'
  if (TEXT_TYPES.test(type || '') || TEXT_NAMES.test(name)) return 'text'
  return null
}

function problemWith(file) {
  const kind = attachmentKind(file)
  if (!kind) return `Eve cannot read ${file.name}. Attach text, code, CSV or image files.`
  if (kind === 'image' && file.size > MAX_IMAGE_BYTES) return `${file.name} is larger than 5 MB.`
  if (kind === 'text' && file.size > MAX_TEXT_BYTES) return `${file.name} is larger than 5 MB.`
  return null
}

function readDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = () => reject(new Error(`Could not read ${file.name}.`))
    reader.readAsDataURL(file)
  })
}

/** Rejects with a message for the user when the file cannot be used. */
export async function readAttachment(file) {
  const problem = problemWith(file)
  if (problem) throw new Error(problem)
  const attachment = { name: file.name, size: file.size, mime_type: file.type }
  if (attachmentKind(file) === 'image') return { ...attachment, data_url: await readDataUrl(file) }
  const text = await file.text()
  return {
    ...attachment,
    text: text.length > MAX_TEXT_CHARS ? `${text.slice(0, MAX_TEXT_CHARS)}\n\n[...truncated]` : text,
  }
}
