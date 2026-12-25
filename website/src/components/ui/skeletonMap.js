/**
 * Canonical route-to-skeleton mapping for LoadingState.
 */

export const SKELETON_VARIANTS = [
  'scheduler',
  'calendar',
  'dashboard',
  'cards',
  'list',
  'split',
  'chat-list',
  'metrics',
  'detail',
]

const PAGE_SKELETON_MAP = {
  scheduler: 'scheduler',
  timetable: 'scheduler',
  calendar: 'calendar',
  dashboard: 'dashboard',
  projects: 'cards',
  hackathons: 'cards',
  sources: 'cards',
  contacts: 'cards',
  calls: 'cards',
  themes: 'cards',
  todo: 'list',
  payments: 'list',
  jobs: 'list',
  compete: 'list',
  'competitive-coding': 'list',
  mails: 'split',
  inbox: 'split',
  whatsapp: 'split',
  chats: 'split',
  eve: 'split',
  'eve-chat': 'split',
  'eve-sessions': 'list',
  'eve-skills': 'cards',
  'eve-memory': 'list',
  'eve-schedules': 'list',
  'eve-call': 'detail',
  workspace: 'split',
  usage: 'metrics',
  stats: 'metrics',
  documents: 'list',
  'document-opener': 'detail',
  'project-detail': 'detail',
  'hackathon-detail': 'detail',
  setting: 'detail',
  profile: 'detail',
}

export function skeletonForPage(pageId) {
  return PAGE_SKELETON_MAP[pageId] || 'list'
}
