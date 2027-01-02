import {
  BriefcaseBusiness,
  CalendarClock,
  CalendarDays,
  ChartNoAxesCombined,
  Compass,
  Contact,
  CreditCard,
  Files,
  Film,
  FolderKanban,
  Inbox,
  LayoutDashboard,
  ListTodo,
  Mail,
  MessageCircle,
  MessageSquare,
  Phone,
  Rocket,
  Settings,
  SquareTerminal,
  Trash2,
  Trophy,
  Workflow,
} from 'lucide-react'

import { AiGlobeIcon } from '../components/ui/AiGlobeIcon'

// Consolidated IA groups: Home · Work · Connect · Growth · Account.
// Legacy route ids resolve to their parent hub via resolveNavId().
export const navigationItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, group: 'Home', module: 'home' },
  { id: 'scheduler', label: 'Scheduler', icon: CalendarClock, group: 'Home', module: 'scheduler' },
  { id: 'eve', label: 'AI', icon: AiGlobeIcon, group: 'Home', module: 'eve' },
  { id: 'watchlist', label: 'Watchlist', icon: Film, group: 'Home', module: 'watchlist' },
  { id: 'workspace', label: 'Workspace', icon: SquareTerminal, group: 'Work', module: 'workspace' },
  { id: 'projects', label: 'Projects', icon: FolderKanban, group: 'Work', module: 'projects' },
  { id: 'documents', label: 'Documents', icon: Files, group: 'Work', module: 'documents' },
  { id: 'todo', label: 'Tasks', icon: ListTodo, group: 'Work', module: 'todo' },
  { id: 'payments', label: 'Payments', icon: CreditCard, group: 'Work', module: 'payments' },
  { id: 'inbox', label: 'Inbox', icon: Inbox, group: 'Connect', module: 'mail' },
  { id: 'opportunities', label: 'Opportunities', icon: Compass, group: 'Growth', module: 'growth' },
  { id: 'setting', label: 'Settings', icon: Settings, group: 'Account', module: 'account' },
  { id: 'trash', label: 'Trash', icon: Trash2, group: 'Account', module: 'trash' },
]

export const HUB_TABS = {
  scheduler: [
    { id: 'scheduler', label: 'Timetable', icon: CalendarClock },
    { id: 'calendar', label: 'Calendar', icon: CalendarDays },
    { id: 'sources', label: 'Sources', icon: Workflow },
  ],
  inbox: [
    { id: 'mails', label: 'Mail', icon: Mail },
    { id: 'whatsapp', label: 'WhatsApp', icon: MessageCircle },
    { id: 'chats', label: 'Team Chats', icon: MessageSquare },
    { id: 'calls', label: 'Calls', icon: Phone },
    { id: 'contacts', label: 'Contacts', icon: Contact },
  ],
  opportunities: [
    { id: 'jobs', label: 'Jobs', icon: BriefcaseBusiness },
    { id: 'hackathons', label: 'Hackathons', icon: Rocket },
    { id: 'compete', label: 'Contests', icon: Trophy },
    { id: 'stats', label: 'Stats', icon: ChartNoAxesCombined },
  ],
}

const NAV_PARENT_MAP = {
  calendar: 'scheduler',
  sources: 'scheduler',
  'eve-chat': 'eve',
  'eve-sessions': 'eve',
  'eve-skills': 'eve',
  'eve-memory': 'eve',
  'eve-call': 'eve',
  'eve-schedules': 'eve',
  'project-detail': 'projects',
  'document-opener': 'documents',
  'watchlist-detail': 'watchlist',
  'watchlist-entity': 'watchlist',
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

const HUB_TAB_ALIAS = {
  inbox: 'mails',
  opportunities: 'jobs',
  'competitive-coding': 'compete',
  'hackathon-detail': 'hackathons',
}

export function resolveNavId(pageId) {
  return NAV_PARENT_MAP[pageId] || pageId
}

/** Sidebar colour key for a page, or undefined for pages outside the sidebar. */
export function resolveSection(pageId) {
  const navId = resolveNavId(pageId)
  return navigationItems.find((item) => item.id === navId)?.module
}

export function resolveHubTab(pageId) {
  return HUB_TAB_ALIAS[pageId] || pageId
}

const GROUP_MODULE_MAP = {
  Home: 'home',
  Work: 'work',
  Connect: 'comm',
  Growth: 'growth',
  Account: 'account',
}

export function getGroupModuleKey(group) {
  return GROUP_MODULE_MAP[group] || 'work'
}
