import { ArrowDown, ArrowUp } from 'lucide-react'
import { Modal } from '../../components/ui'
import { DASHBOARD_SECTIONS } from '../../dashboard/dashboardConfig'

const WIDTHS = { default: 'Default', narrow: 'Narrow', wide: 'Wide', full: 'Full row' }

export function DashboardCustomizePanel({
  isOpen, onClose, hiddenWidgetIds, onToggleWidget, density, onChangeDensity,
  onReset, onPlanning, layout, announcement, onMove, onUpdate,
}) {
  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Customize dashboard" className="dashboard-customize-panel">
      <div className="dashboard-customize-controls">
        <button type="button" className="secondary-button" onClick={onReset}>Reset to Default</button>
        <button type="button" className="secondary-button" onClick={onPlanning}>Apply Planning layout</button>
        <label>
          Density
          <select className="form-input" value={density} onChange={(event) => onChangeDensity(event.target.value)}>
            <option value="compact">Compact</option>
            <option value="balanced">Balanced</option>
            <option value="spacious">Spacious</option>
          </select>
        </label>
      </div>
      <div role="status" aria-atomic="true">{announcement}</div>
      {DASHBOARD_SECTIONS.map(({ id, label }) => {
        const widgets = layout.filter((widget) => widget.section === id)
        return (
          <section key={id}>
            <h3>{label}</h3>
            <div className="dashboard-widget-toggles">
              {widgets.map((widget, index) => (
                <div className="dashboard-widget-control" key={widget.id}>
                  <label>
                    <input type="checkbox" checked={!hiddenWidgetIds.includes(widget.id)} onChange={() => onToggleWidget(widget.id)} />
                    Show {widget.title}
                  </label>
                  <div className="dashboard-customize-controls">
                    <button type="button" className="icon-button" aria-label={`Move ${widget.title} up`} aria-disabled={index === 0} onClick={() => onMove(widget, -1)}><ArrowUp size={16} /></button>
                    <button type="button" className="icon-button" aria-label={`Move ${widget.title} down`} aria-disabled={index === widgets.length - 1} onClick={() => onMove(widget, 1)}><ArrowDown size={16} /></button>
                    <select className="form-input" aria-label={`Section for ${widget.title}`} value={id} onChange={(event) => {
                      const section = DASHBOARD_SECTIONS.find((item) => item.id === event.target.value)
                      onUpdate(widget, { section: section.id }, `moved to ${section.label}`)
                    }}>
                      {DASHBOARD_SECTIONS.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}
                    </select>
                    {id !== 'rail' && (
                      <select className="form-input" aria-label={`Width for ${widget.title}`} value={widget.width ?? 'default'} onChange={(event) => {
                        const value = event.target.value
                        onUpdate(widget, { width: value === 'default' ? undefined : value }, `${WIDTHS[value]} width`)
                      }}>
                        {Object.entries(WIDTHS).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
                      </select>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )
      })}
    </Modal>
  )
}
