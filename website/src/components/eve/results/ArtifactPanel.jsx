import '../../../styles/components/eve-slides.css'
import { useRef, useState } from 'react'
import { printElement } from '../../../lib/printElement'
import { passageAttachment } from '../../../utils/evePassages'
import { Alert, LoadingState } from '../../ui'
import { ArtifactToolbar } from './ArtifactToolbar'
import { CodePreview } from './CodePreview'
import { DocumentPreview } from './DocumentPreview'
import { PanelFrame } from './PanelFrame'
import { PassageBar } from './PassageBar'
import { SlidesPreview } from './SlidesPreview'
import { TextEditor } from './TextEditor'
import { useArtifact } from './useArtifact'
import { usePassage } from './usePassage'
import { VersionList } from './VersionList'

const PREVIEWS = { document: DocumentPreview, presentation: SlidesPreview, code: CodePreview }

function detailOf({ kind, content, version }) {
  if (kind === 'presentation') return `${content.slides.length} slides · Version ${version}`
  if (kind === 'code') return `${content.language} · Version ${version}`
  return `Version ${version}`
}

/** A document, presentation or code file: preview, edit, ask about a passage, older versions and download. */
export function ArtifactPanel({ id, latestVersion, onAsk, onClose }) {
  const { artifact, error, setError, isSaving, save, restore } = useArtifact(id, latestVersion)
  // The version that is being edited; Eve may save a newer one meanwhile
  const [editing, setEditing] = useState(null)
  const [showsVersions, setShowsVersions] = useState(false)
  const [showsCode, setShowsCode] = useState(false)
  const previewRef = useRef(null)
  const [passage, clearPassage] = usePassage(previewRef)

  if (!artifact) {
    return (
      <PanelFrame title={error ? 'Not available' : 'Opening…'} onClose={onClose}>
        {error ? <Alert variant="error">{error}</Alert> : <LoadingState label="Opening" />}
      </PanelFrame>
    )
  }

  const Preview = PREVIEWS[artifact.kind]
  const attempt = async (action) => {
    setError('')
    try {
      await action()
    } catch (actionError) {
      setError(actionError.message)
    }
  }
  const saveEdit = async (changes) => {
    if (await save(changes, editing.version)) setEditing(null)
  }
  const startEdit = () => {
    clearPassage()
    setEditing(artifact)
  }
  const ask = (request) => {
    onAsk(request, [passageAttachment(artifact, passage)])
    clearPassage()
  }

  return (
    <PanelFrame
      title={artifact.title}
      detail={detailOf(artifact)}
      toolbar={!editing && (
        <ArtifactToolbar
          artifact={artifact}
          attempt={attempt}
          onPrint={() => printElement(previewRef.current, { title: artifact.title, className: `print-${artifact.kind}` })}
          onEdit={startEdit}
          showsCode={showsCode}
          onToggleCode={() => setShowsCode((shown) => !shown)}
          showsVersions={showsVersions}
          onToggleVersions={() => setShowsVersions((shown) => !shown)}
        />
      )}
      notice={error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
      footer={passage && !editing && <PassageBar passage={passage} onAsk={ask} onClose={clearPassage} />}
      onClose={onClose}
    >
      {showsVersions && !editing && <VersionList versions={artifact.previous_versions} isBusy={isSaving} onRestore={restore} />}
      {editing ? (
        <TextEditor artifact={editing} isSaving={isSaving} onSave={saveEdit} onCancel={() => setEditing(null)} />
      ) : (
        <div ref={previewRef} className={`eve-artifact-preview is-${artifact.kind}`}>
          <Preview artifact={artifact} showsCode={showsCode} />
        </div>
      )}
    </PanelFrame>
  )
}
