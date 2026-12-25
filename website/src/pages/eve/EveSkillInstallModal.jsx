import { useRef, useState } from 'react'
import { FileUp, Link2 } from 'lucide-react'
import { Alert, FilterPills, FormField, Modal, ModalActions } from '../../components/ui'

export function EveSkillInstallModal({ onInstall, onClose }) {
  const [mode, setMode] = useState('file')
  const [url, setUrl] = useState('')
  const [content, setContent] = useState('')
  const [filename, setFilename] = useState('')
  const [command, setCommand] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const fileRef = useRef(null)

  const handleFile = async (file) => {
    if (!file) return
    try {
      const text = await file.text()
      setContent(text)
      setFilename(file.name)
      setError('')
    } catch {
      setError('Could not read the selected file.')
    }
  }

  const canSubmit = mode === 'url' ? Boolean(url.trim()) : Boolean(content.trim())

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (!canSubmit || busy) return
    setBusy(true)
    setError('')
    try {
      await onInstall({
        ...(mode === 'url' ? { url: url.trim() } : { content, filename: filename || 'SKILL.md' }),
        ...(command.trim() ? { command: command.trim() } : {}),
      })
      onClose()
    } catch (failure) {
      setError(failure.message || 'Could not install skill.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal isOpen title="Install custom skill" onClose={onClose}>
      <form className="sched-modal-form" onSubmit={handleSubmit}>
        <FilterPills
          ariaLabel="Install source"
          items={[
            { id: 'file', label: 'Upload SKILL.md' },
            { id: 'url', label: 'From URL' },
            { id: 'paste', label: 'Paste Markdown' },
          ]}
          activeId={mode}
          onChange={(next) => {
            setMode(next)
            setError('')
          }}
        />

        {mode === 'file' && (
          <div className="eve-skill-upload">
            <input
              ref={fileRef}
              type="file"
              accept=".md,.markdown,.txt,text/markdown,text/plain"
              hidden
              onChange={(e) => {
                handleFile(e.target.files?.[0])
                e.target.value = ''
              }}
            />
            <button
              type="button"
              className="secondary-button"
              onClick={() => fileRef.current?.click()}
            >
              <FileUp size={15} aria-hidden="true" />
              <span>{filename ? `Loaded: ${filename}` : 'Choose SKILL.md file'}</span>
            </button>
            {content && (
              <FormField label="Preview" htmlFor="skill-install-preview">
                <textarea
                  id="skill-install-preview"
                  rows={6}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                />
              </FormField>
            )}
          </div>
        )}

        {mode === 'url' && (
          <FormField label="Raw SKILL.md URL" htmlFor="skill-install-url">
            <input
              id="skill-install-url"
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://raw.githubusercontent.com/user/repo/main/SKILL.md"
              required
            />
          </FormField>
        )}

        {mode === 'paste' && (
          <FormField label="SKILL.md content (YAML frontmatter + instructions)" htmlFor="skill-install-paste">
            <textarea
              id="skill-install-paste"
              rows={8}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder={'---\nname: Code Reviewer\ndescription: Review diffs for security and bugs\n---\n1. Check inputs...'}
              required
            />
          </FormField>
        )}

        <FormField label="Custom /command (optional — auto-detected from skill name)" htmlFor="skill-install-cmd">
          <input
            id="skill-install-cmd"
            type="text"
            value={command}
            onChange={(e) => setCommand(e.target.value)}
            placeholder="code-reviewer"
            maxLength={40}
          />
        </FormField>

        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}

        <ModalActions>
          <button type="button" className="secondary-button" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="primary-button" disabled={!canSubmit || busy}>
            {mode === 'url' ? <Link2 size={14} aria-hidden="true" /> : <FileUp size={14} aria-hidden="true" />}
            <span>{busy ? 'Installing…' : 'Install skill'}</span>
          </button>
        </ModalActions>
      </form>
    </Modal>
  )
}
