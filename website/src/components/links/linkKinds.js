import {
  BriefcaseBusiness, CalendarDays, CheckSquare, CreditCard, FileText, Flag, FolderKanban, MessageCircle, Phone, Rocket, Users,
} from 'lucide-react'

const DAY_KEY = /^\d{4}-\d{2}-\d{2}$/
const projectPageId = (id) => (id.startsWith('github-') ? id : `project-${id}`)
const listPath = (page) => (id) => `/app/${page}?record=${encodeURIComponent(id)}`

export const LINK_KINDS = {
  todos: { label: 'Task', icon: CheckSquare, path: listPath('todo') },
  milestones: { label: 'Milestone', icon: Flag, path: listPath('todo') },
  projects: { label: 'Project', icon: FolderKanban, path: (id) => `/app/projects/${encodeURIComponent(projectPageId(id))}` },
  contacts: { label: 'Contact', icon: Users, path: listPath('contacts') },
  documents: { label: 'Document', icon: FileText, path: listPath('documents') },
  jobs: { label: 'Job', icon: BriefcaseBusiness, path: listPath('jobs') },
  hackathons: { label: 'Hackathon', icon: Rocket, path: (id) => `/app/hackathons/${encodeURIComponent(id)}` },
  payments: { label: 'Payment', icon: CreditCard, path: listPath('payments') },
  calendar_events: { label: 'Timetable', icon: CalendarDays, path: () => '/app/scheduler' },
  whatsapp_chats: { label: 'Chat', icon: MessageCircle, path: () => '/app/whatsapp' },
  calls: { label: 'Call', icon: Phone, path: () => '/app/calls' },
}

/** A record as links know it. The app puts "project-" before the ids of projects; the server does not know it. */
export function linkRef(kind, id) {
  return { kind, id: kind === 'projects' ? String(id).replace(/^project-/, '') : String(id) }
}

/** A day or a time, as a short local date. */
export function formatLinkDate(value) {
  // A plain day read by `new Date` would be midnight UTC, which is another day in some places
  const date = new Date(DAY_KEY.test(value) ? `${value}T00:00:00` : value)
  return date.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

/** One line below the title: what it is, its state, its date and why it is here. */
export function describeRecord({ kind, detail, date, reason }) {
  return [LINK_KINDS[kind].label, detail, date && formatLinkDate(date), reason].filter(Boolean).join(' · ')
}

/** Without the record itself and those it is linked with already. */
export function linkCandidates(found, record, linked) {
  const taken = new Set([record, ...linked.filter(({ linkId }) => linkId)].map(({ kind, id }) => `${kind}:${id}`))
  return found.filter(({ kind, id }) => !taken.has(`${kind}:${id}`))
}
