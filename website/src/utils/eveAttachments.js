/** Files the user attaches to a message, in the shape the API takes. */
import { readAttachedFile } from '../lib/eveAttachmentsApi'

const MAX_TEXT_CHARS = 40_000
const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const MAX_TEXT_BYTES = 5 * 1024 * 1024
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024
export const MAX_ATTACHMENTS = 10

const IMAGE_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/gif'])
// The server reads these; the whole table is kept there for calculations
const UPLOADED_NAMES = /\.(pdf|docx|pptx|csv|tsv)$/i
const TEXT_TYPES = /^(text\/|application\/(json|xml|javascript|x-yaml|sql))/
const TEXT_NAMES = /\.(txt|md|json|jsx?|tsx?|html?|css|py|xml|ya?ml|toml|ini|sql|sh|log|rs|go|java|kt|rb|php|c|cpp|h|hpp|cs|svg)$/i

/** 'image', 'upload', 'text', or null when Eve cannot read the file. */
export function attachmentKind({ name, type }) {
  if (UPLOADED_NAMES.test(name)) return 'upload'
  if (IMAGE_TYPES.has(type)) return 'image'
  if (TEXT_TYPES.test(type || '') || TEXT_NAMES.test(name)) return 'text'
  return null
}

function problemWith(file) {
  const kind = attachmentKind(file)
  if (/\.xlsx?$/i.test(file.name)) return `Eve cannot read ${file.name}. Save the sheet as a CSV file and attach that.`
  if (!kind) return `Eve cannot read ${file.name}. Attach PDF, Word, PowerPoint, CSV, text, code or image files.`
  if (kind === 'upload' && file.size > MAX_UPLOAD_BYTES) return `${file.name} is larger than 10 MB.`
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
  if (attachmentKind(file) === 'upload') return readAttachedFile(file)
  const attachment = { name: file.name, size: file.size, mime_type: file.type }
  if (attachmentKind(file) === 'image') return { ...attachment, data_url: await readDataUrl(file) }
  const text = await file.text()
  return {
    ...attachment,
    text: text.length > MAX_TEXT_CHARS ? `${text.slice(0, MAX_TEXT_CHARS)}\n\n[...truncated]` : text,
  }
}
