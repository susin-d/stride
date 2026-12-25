import '../../styles/pages/eve-skills.css'
import { useState } from 'react'
import { Copy, Download, MessageSquare, Pencil, Plus, Trash2, WandSparkles } from 'lucide-react'
import { Alert, Badge, ConfirmDialog, EmptyState, FilterBar, LoadingState, SearchBar } from '../../components/ui'
import { EveSkillModal } from './EveSkillModal'
import { EveSkillInstallModal } from './EveSkillInstallModal'

function SkillCard({ skill, onUse, onToggle, onEdit, onCopy, onDelete }) {
  return (
    <li className={`eve-skill ${skill.enabled ? '' : 'is-off'}`}>
      <div className="eve-skill-head">
        <h3>{skill.name}</h3>
        <label className="eve-skill-toggle">
          <input type="checkbox" checked={skill.enabled} onChange={() => onToggle(skill)} />
          <span>{skill.enabled ? 'On' : 'Off'}</span>
          <span className="visually-hidden">{skill.name}</span>
        </label>
      </div>
      <p>{skill.description || 'No description'}</p>
      <div className="eve-skill-foot">
        <code>/{skill.command}</code>
        {!skill.built_in && <Badge>Yours</Badge>}
        <span className="eve-skill-actions">
          {skill.built_in ? (
            <button type="button" className="icon-button" onClick={() => onCopy(skill)} aria-label={`Copy ${skill.name} to change it`} title="Copy to change it"><Copy size={14} /></button>
          ) : (
            <>
              <button type="button" className="icon-button" onClick={() => onEdit(skill)} aria-label={`Edit ${skill.name}`} title="Edit"><Pencil size={14} /></button>
              <button type="button" className="icon-button" onClick={() => onDelete(skill)} aria-label={`Delete ${skill.name}`} title="Delete"><Trash2 size={14} /></button>
            </>
          )}
          <button type="button" className="secondary-button" onClick={() => onUse(skill)} disabled={!skill.enabled}>
            <MessageSquare size={14} aria-hidden="true" /> Use
          </button>
        </span>
      </div>
    </li>
  )
}

function copyOf(skill) {
  return {
    name: `My ${skill.name.toLowerCase()}`,
    command: `my-${skill.command}`,
    description: skill.description,
    instructions: skill.instructions,
  }
}

export function EveSkillsSection({ library, onUseSkill }) {
  const { skills, isLoading, error, toggle, save, install, remove } = library
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState(null)
  const [installing, setInstalling] = useState(false)
  const [toDelete, setToDelete] = useState(null)
  const term = query.trim().toLowerCase()
  const shown = skills.filter((skill) => `${skill.name} ${skill.command} ${skill.description}`.toLowerCase().includes(term))

  return (
    <section className="eve-subpage-section" aria-label="Eve's skills">
      <FilterBar
        search={<SearchBar placeholder="Search skills…" ariaLabel="Search skills" value={query} onChange={setQuery} />}
        actions={
          <>
            <button type="button" className="secondary-button" onClick={() => setInstalling(true)}>
              <Download size={14} aria-hidden="true" /> Install skill
            </button>
            <button type="button" className="primary-button" onClick={() => setEditing({})}>
              <Plus size={14} aria-hidden="true" /> New skill
            </button>
          </>
        }
      />
      <p className="eve-skills-intro">
        A skill tells Eve how to do one kind of work. Type / in the chat to choose one; she also picks a fitting one by herself.
      </p>
      {error && <Alert variant="error">{error}</Alert>}
      {isLoading && <LoadingState label="Loading skills" bar />}
      {shown.length ? (
        <ul className="eve-skills-grid">
          {shown.map((skill) => (
            <SkillCard
              key={skill.id}
              skill={skill}
              onUse={onUseSkill}
              onToggle={toggle}
              onEdit={setEditing}
              onCopy={(source) => setEditing(copyOf(source))}
              onDelete={setToDelete}
            />
          ))}
        </ul>
      ) : !error && (
        <EmptyState icon={WandSparkles} title="No matching skills" description="Try other words, or create a skill of your own." />
      )}
      {editing && <EveSkillModal skill={editing} onSave={save} onClose={() => setEditing(null)} />}
      {installing && <EveSkillInstallModal onInstall={install} onClose={() => setInstalling(false)} />}
      <ConfirmDialog
        isOpen={Boolean(toDelete)}
        title="Delete skill"
        message={`Delete "${toDelete?.name}"? Eve will not follow it anymore.`}
        confirmLabel="Delete skill"
        onConfirm={async () => {
          await remove(toDelete)
          setToDelete(null)
        }}
        onCancel={() => setToDelete(null)}
      />
    </section>
  )
}
