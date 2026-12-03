import {
  Activity,
  Bell,
  BriefcaseBusiness,
  CalendarDays,
  CheckSquare2,
  FolderKanban,
  Gauge,
  Rocket,
  Trophy,
} from 'lucide-react'
import { DASHBOARD_KEY } from '../lib/storageKeys'

export const DASHBOARD_STORAGE_KEY = DASHBOARD_KEY
export const DASHBOARD_SCHEMA_VERSION = 4

export const dashboardWidgets = [
  { id: 'today', title: 'Today', icon: Gauge, destination: 'calendar', section: 'focus' },
  { id: 'todo', title: 'Tasks', icon: CheckSquare2, destination: 'todo', section: 'focus' },
  { id: 'projects', title: 'Projects', icon: FolderKanban, destination: 'projects', section: 'main' },
  { id: 'calendar', title: 'Upcoming', icon: CalendarDays, destination: 'calendar', section: 'main' },
  { id: 'jobs', title: 'Applications', icon: BriefcaseBusiness, destination: 'jobs', section: 'rail' },
  { id: 'competitive-coding', title: 'Contests', icon: Trophy, destination: 'compete', section: 'rail' },
  { id: 'hackathons', title: 'Hackathons', icon: Rocket, destination: 'hackathons', section: 'rail' },
  { id: 'documents', title: 'Activity', icon: Activity, destination: 'documents', section: 'rail' },
  { id: 'notifications', title: 'Alerts', icon: Bell, destination: null, section: 'rail' },
]

export const DASHBOARD_SECTIONS = [
  { id: 'focus', label: 'Focus' },
  { id: 'main', label: 'Work & Schedule' },
  { id: 'rail', label: 'Radar & Activity' },
]

export function normalizeDashboardPreferences(stored) {
  const definitions = new Map(dashboardWidgets.map((widget) => [widget.id, widget]))
  const sections = new Set(DASHBOARD_SECTIONS.map(({ id }) => id))
  const layout = new Map()
  for (const entry of Array.isArray(stored?.layout) ? stored.layout : []) {
    const widget = definitions.get(entry?.id)
    if (!widget || layout.has(widget.id)) continue
    layout.set(widget.id, {
      ...widget,
      section: sections.has(entry.section) ? entry.section : widget.section,
      width: ['narrow', 'wide', 'full'].includes(entry.width) ? entry.width : undefined,
    })
  }
  for (const widget of dashboardWidgets) {
    if (!layout.has(widget.id)) layout.set(widget.id, widget)
  }
  return {
    version: DASHBOARD_SCHEMA_VERSION,
    hiddenWidgetIds: Array.isArray(stored?.hiddenWidgetIds)
      ? stored.hiddenWidgetIds.filter((id) => definitions.has(id))
      : [],
    density: ['compact', 'balanced', 'spacious'].includes(stored?.density) ? stored.density : 'balanced',
    layout: [...layout.values()],
  }
}

export function loadDashboardPreferences() {
  try {
    return normalizeDashboardPreferences(JSON.parse(localStorage.getItem(DASHBOARD_STORAGE_KEY)))
  } catch {
    return normalizeDashboardPreferences()
  }
}

export function moveDashboardWidget(layout, widget, offset) {
  const peers = layout.filter(({ section }) => section === widget.section)
  const neighbor = peers[peers.indexOf(widget) + offset]
  return neighbor ? layout.map((entry) => {
    if (entry === widget) return neighbor
    if (entry === neighbor) return widget
    return entry
  }) : layout
}
