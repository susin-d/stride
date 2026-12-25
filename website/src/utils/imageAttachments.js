/**
 * Pure frontend helpers for Eve multimodal image attachments and active-screen context.
 */

const MAX_EDGE_PX = 1600
const MAX_DATA_URL_CHARS = 4_000_000

function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(new Error('Could not read image file.'))
    reader.readAsDataURL(file)
  })
}

function resizeDataUrl(dataUrl, mimeType) {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = () => {
      const { naturalWidth: w, naturalHeight: h } = img
      const scale = Math.min(1, MAX_EDGE_PX / Math.max(w || 1, h || 1))
      if (scale >= 1 && dataUrl.length <= MAX_DATA_URL_CHARS) {
        resolve({ dataUrl, mimeType })
        return
      }
      const canvas = document.createElement('canvas')
      canvas.width = Math.max(1, Math.round(w * scale))
      canvas.height = Math.max(1, Math.round(h * scale))
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        resolve({ dataUrl, mimeType })
        return
      }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
      const targetMime = mimeType === 'image/png' ? 'image/png' : 'image/jpeg'
      const resized = canvas.toDataURL(targetMime, 0.85)
      resolve({ dataUrl: resized, mimeType: targetMime })
    }
    img.onerror = () => resolve({ dataUrl, mimeType })
    img.src = dataUrl
  })
}

export async function imageFileToAttachment(file) {
  if (!file || !String(file.type || '').startsWith('image/')) return null
  const rawUrl = await readFileAsDataUrl(file)
  const { dataUrl, mimeType } = await resizeDataUrl(rawUrl, file.type)
  if (!/^data:image\/(png|jpeg|webp|gif);base64,/.test(dataUrl)) return null
  return {
    name: file.name || `screenshot-${Date.now()}.png`,
    mime_type: mimeType,
    size: file.size || 0,
    data_url: dataUrl,
  }
}

const PAGE_LABELS = {
  scheduler: 'Scheduler',
  calendar: 'Calendar',
  sources: 'Sources',
  dashboard: 'Dashboard',
  projects: 'Projects',
  'project-detail': 'Project',
  documents: 'Documents',
  'document-opener': 'Document',
  todo: 'Tasks',
  payments: 'Payments',
  workspace: 'Workspace IDE',
  mails: 'Mail',
  inbox: 'Inbox',
  whatsapp: 'WhatsApp',
  chats: 'Team Chats',
  calls: 'Calls',
  contacts: 'Contacts',
  jobs: 'Jobs',
  hackathons: 'Hackathons',
  'hackathon-detail': 'Hackathon',
  compete: 'Contests',
  stats: 'Stats',
  setting: 'Settings',
}

export function buildActivePageContext(activePage) {
  if (!activePage) return null
  const page = String(activePage)
  const title = PAGE_LABELS[page] || page.charAt(0).toUpperCase() + page.slice(1)
  const context = { page, title }
  if (typeof window === 'undefined') return context

  const { pathname, search } = window.location
  const params = new URLSearchParams(search)
  const recordParam = params.get('record')
  if (recordParam) {
    context.record_id = recordParam
  }
  const detailMatch = pathname.match(/^\/(?:app\/)?(projects|documents|hackathons)\/([^/]+)/)
  if (detailMatch) {
    const kindMap = { projects: 'project', documents: 'document', hackathons: 'hackathon' }
    context.record_type = kindMap[detailMatch[1]]
    context.record_id = decodeURIComponent(detailMatch[2])
  }
  return context
}
