import { useEffect, useState } from 'react'
import {
  DASHBOARD_SCHEMA_VERSION,
  DASHBOARD_STORAGE_KEY,
  loadDashboardPreferences,
  moveDashboardWidget,
  normalizeDashboardPreferences,
} from '../../dashboard/dashboardConfig'

export function useDashboardPreferences() {
  const [initial] = useState(loadDashboardPreferences)
  const [hiddenWidgetIds, setHiddenWidgetIds] = useState(initial.hiddenWidgetIds)
  const [density, setDensity] = useState(initial.density)
  const [widgetLayout, setWidgetLayout] = useState(initial.layout)
  const [layoutAnnouncement, setLayoutAnnouncement] = useState('')

  useEffect(() => {
    try {
      localStorage.setItem(
        DASHBOARD_STORAGE_KEY,
        JSON.stringify({
          version: DASHBOARD_SCHEMA_VERSION,
          hiddenWidgetIds,
          density,
          layout: widgetLayout.map(({ id, section, width }) => ({ id, section, width })),
        }),
      )
    } catch (error) {
      console.warn('Could not save the dashboard layout.', error)
    }
  }, [hiddenWidgetIds, density, widgetLayout])

  const toggleWidget = (id) => {
    setHiddenWidgetIds((current) =>
      current.includes(id)
        ? current.filter((widgetId) => widgetId !== id)
        : [...current, id],
    )
  }

  const resetDashboard = () => {
    setHiddenWidgetIds([])
    setDensity('balanced')
    setWidgetLayout(normalizeDashboardPreferences().layout)
    setLayoutAnnouncement('Default layout restored.')
  }

  const applyPlanningLayout = () => {
    const { layout } = normalizeDashboardPreferences()
    setWidgetLayout(layout.map((widget) => widget.id === 'calendar' ? { ...widget, width: 'full' } : widget))
    setHiddenWidgetIds(['jobs', 'competitive-coding', 'hackathons', 'documents'])
    setDensity('balanced')
    setLayoutAnnouncement('Planning layout applied.')
  }

  const moveWidget = (widget, offset) => {
    const layout = moveDashboardWidget(widgetLayout, widget, offset)
    if (layout === widgetLayout) return
    setWidgetLayout(layout)
    const position = layout.filter(({ section }) => section === widget.section).indexOf(widget) + 1
    setLayoutAnnouncement(`${widget.title} moved to position ${position}.`)
  }

  const updateWidget = (widget, changes, announcement) => {
    setWidgetLayout((layout) => layout.map((entry) => entry.id === widget.id ? { ...entry, ...changes } : entry))
    setLayoutAnnouncement(`${widget.title}: ${announcement}.`)
  }

  return {
    hiddenWidgetIds, density, setDensity, widgetLayout, layoutAnnouncement,
    toggleWidget, resetDashboard, applyPlanningLayout, moveWidget, updateWidget,
  }
}
