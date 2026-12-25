import { useState } from 'react'
import { Alert, Modal, ModalActions } from '../../components/ui'
import { commandFromName } from '../../utils/eveSkills'

const NEW_SKILL = { name: '', command: '', description: '', instructions: '' }

/** Create or edit a skill. Mount it only while open. */
export function EveSkillModal({ skill, onSave, onClose }) {
  const [values, setValues] = useState({ ...NEW_SKILL, ...skill })
  // Until the user writes a command, it follows the name
  const [ownCommand, setOwnCommand] = useState(Boolean(skill.command))
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const change = (name) => (event) => setValues((current) => ({ ...current, [name]: event.target.value }))
  const command = ownCommand ? values.command : commandFromName(values.name)

  const submit = async (event) => {
    event.preventDefault()
    setIsSaving(true)
    setError('')
    try {
      await onSave({ ...values, command })
      onClose()
    } catch (saveError) {
      setError(saveError.message)
      setIsSaving(false)
    }
  }

  return (
    <Modal isOpen onClose={onClose} subtitle={skill.id ? 'Edit skill' : 'New skill'} title={skill.id ? skill.name : 'What should Eve learn to do?'}>
      <form className="eve-skill-form" onSubmit={submit} aria-busy={isSaving}>
        <label htmlFor="skill-name">Name</label>
        <input id="skill-name" value={values.name} onChange={change('name')} maxLength={80} placeholder="e.g. Project update" data-modal-initial-focus required />
        <label htmlFor="skill-command">Command</label>
        <input
          id="skill-command"
          value={command}
          onChange={(event) => {
            setOwnCommand(true)
            change('command')(event)
          }}
          maxLength={40}
          pattern="[a-z0-9]+(-[a-z0-9]+)*"
          title="Small letters, numbers and single hyphens"
          aria-describedby="skill-command-hint"
          required
        />
        <small id="skill-command-hint">Type /{command || 'command'} in the chat to use it.</small>
        <label htmlFor="skill-description">When to use it</label>
        <input id="skill-description" value={values.description} onChange={change('description')} maxLength={300} placeholder="Eve reads this to pick the skill by herself" />
        <label htmlFor="skill-instructions">Instructions</label>
        <textarea
          id="skill-instructions"
          value={values.instructions}
          onChange={change('instructions')}
          maxLength={8000}
          rows={9}
          placeholder={'Describe the steps, the format and what to avoid. For example:\n1. Read my open tasks for the project.\n2. Write three short sections: done, next, blocked.'}
          required
        />
        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        <ModalActions>
          <button type="button" className="secondary-button" onClick={onClose} disabled={isSaving}>Cancel</button>
          <button type="submit" className="primary-button" disabled={isSaving}>{isSaving ? 'Saving…' : skill.id ? 'Save changes' : 'Create skill'}</button>
        </ModalActions>
      </form>
    </Modal>
  )
}
