import { Code, FileText, PanelRightOpen, Presentation } from 'lucide-react'

const KINDS = {
  document: { Icon: FileText, label: 'Document' },
  code: { Icon: Code, label: 'Code' },
  presentation: { Icon: Presentation, label: 'Presentation' },
}

/** A document, presentation or code file that Eve made, in the chat or in a list. */
export function ArtifactCard({ artifact, detail, onOpen, children }) {
  const { Icon, label } = KINDS[artifact.kind] ?? KINDS.document
  return (
    <div className="eve-result-card">
      <Icon size={20} aria-hidden="true" />
      <span className="eve-result-card-text">
        <strong title={artifact.title}>{artifact.title}</strong>
        <small>{detail ? `${label} · ${detail}` : label}</small>
      </span>
      {children}
      <button type="button" className="secondary-button" onClick={() => onOpen({ type: 'artifact', id: artifact.id, version: artifact.version })}>
        <PanelRightOpen size={14} aria-hidden="true" /> Open
      </button>
    </div>
  )
}
