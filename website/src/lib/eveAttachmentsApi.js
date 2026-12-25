/** Documents and tables attached to a chat with Eve. */
import { apiRequest } from './request'

/** Returns the attachment with the text the server found in the file. */
export async function readAttachedFile(file) {
  const form = new FormData()
  form.append('file', file)
  try {
    return await apiRequest('', {
      basePath: '/eve/attachments',
      method: 'POST',
      body: form,
      errorMessage: 'The file could not be read.',
      missingTokenMessage: 'Sign in to attach files.',
    })
  } catch (error) {
    throw new Error(`${file.name}: ${error.message}`, { cause: error })
  }
}
