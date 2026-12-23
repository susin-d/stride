import {
  CalendarClock,
  Compass,
  Files,
  FolderKanban,
  Inbox,
  LayoutDashboard,
  ListTodo,
  Settings,
  SquareTerminal,
} from 'lucide-react'

// Consolidated IA groups: Home · Work · Connect · Growth · Account.
// Legacy route ids resolve to their parent hub via resolveNavId().
export const navigationItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, group: 'Home', module: 'home' },
  { id: 'scheduler', label: 'Scheduler', icon: CalendarClock, group: 'Home', module: 'home' },
  { id: 'workspace', label: 'Workspace', icon: SquareTerminal, group: 'Work', module: 'workspace' },
  { id: 'projects', label: 'Projects', icon: FolderKanban, group: 'Work', module: 'projects' },
  { id: 'documents', label: 'Documents', icon: Files, group: 'Work', module: 'documents' },
  { id: 'todo', label: 'Tasks', icon: ListTodo, group: 'Work', module: 'todo' },
  { id: 'inbox', label: 'Inbox', icon: Inbox, group: 'Connect', module: 'mail' },
  { id: 'opportunities', label: 'Opportunities', icon: Compass, group: 'Growth', module: 'growth' },
  { id: 'setting', label: 'Settings', icon: Settings, group: 'Account', module: 'account' },
]

export const NAV_PARENT_MAP = {
  calendar: 'scheduler',
  sources: 'scheduler',
  'project-detail': 'projects',
  'document-opener': 'documents',
  mails: 'inbox',
  whatsapp: 'inbox',
  chats: 'inbox',
  calls: 'inbox',
  contacts: 'inbox',
  jobs: 'opportunities',
  hackathons: 'opportunities',
  'hackathon-detail': 'opportunities',
  compete: 'opportunities',
  'competitive-coding': 'opportunities',
  stats: 'opportunities',
  profile: 'setting',
  themes: 'setting',
  usage: 'setting',
}

export function resolveNavId(pageId) {
  return NAV_PARENT_MAP[pageId] || pageId
}

export const GROUP_MODULE_MAP = {
  Home: 'home',
  Work: 'work',
  Connect: 'comm',
  Growth: 'growth',
  Account: 'account',
}

export function getGroupModuleKey(group) {
  return GROUP_MODULE_MAP[group] || 'work'
}
