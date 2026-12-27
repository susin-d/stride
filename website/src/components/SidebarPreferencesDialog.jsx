import { ArrowDown, ArrowUp } from 'lucide-react'
import { Modal } from './ui/Modal'
import { ModalActions } from './ui/ModalActions'
import { moveItem } from './sidebarPreferences'
import '../styles/components/sidebar-preferences.css'

export function SidebarPreferencesDialog({ open, onClose, groups, onChange }) {
  const hidden = groups.flatMap(({ items }) => items.filter(item => item.hidden).map(item => item.id))
  const order = groups.flatMap(({ items }) => items.map(item => item.id))
  return (
    <Modal isOpen={open} onClose={onClose} title="Customize sidebar"
      subtitle="Choose shortcuts and change their order within each section. Changes are saved on this device.">
      <div className="sidebar-preferences">
        {groups.map(({ group, items }) => (
          <fieldset key={group}>
            <legend>{group}</legend>
            {items.map((item, index) => (
              <div key={item.id} className="sidebar-preferences-row">
                <label>
                  <input type="checkbox" checked={!item.hidden} disabled={item.required}
                    onChange={() => onChange({ order, hidden: item.hidden
                      ? hidden.filter(id => id !== item.id) : [...hidden, item.id] })} />
                  {item.label}{item.required && <small>Always shown</small>}
                </label>
                {items.length > 1 && [-1, 1].map(offset => {
                  const direction = offset < 0 ? 'up' : 'down'
                  const Icon = offset < 0 ? ArrowUp : ArrowDown
                  return (
                    <button key={offset} type="button" className="icon-button"
                      aria-label={`Move ${item.label} ${direction}`}
                      disabled={index + offset < 0 || index + offset >= items.length}
                      onClick={() => onChange({ hidden, order: moveItem(groups, group, index, offset) })}>
                      <Icon size={16} aria-hidden="true" />
                    </button>
                  )
                })}
              </div>
            ))}
          </fieldset>
        ))}
      </div>
      <ModalActions>
        <button type="button" className="secondary-button" onClick={() => onChange({})}>Reset to defaults</button>
        <button type="button" className="primary-button" onClick={onClose}>Done</button>
      </ModalActions>
    </Modal>
  )
}
