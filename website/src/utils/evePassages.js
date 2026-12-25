/** A passage the user selected in a document, deck or code file, to ask Eve about only that part. */

export const MAX_PASSAGE_CHARS = 8_000

export const PASSAGE_REQUESTS = [
  { label: 'Rewrite', text: 'Rewrite the selected passage so that it reads better. Keep what it says.' },
  { label: 'Shorten', text: 'Shorten the selected passage to about half.' },
  { label: 'Explain', text: 'Explain the selected passage in simple words. Do not change the file.' },
]

/** The attachment that tells Eve which passage of which file is meant. */
export function passageAttachment(artifact, passage) {
  const text = `Passage the user selected in "${artifact.title}" (artifact_id: ${artifact.id}):\n${passage}`
  return { name: `Selection from ${artifact.title}`.slice(0, 200), size: passage.length, mime_type: 'text/plain', text }
}
