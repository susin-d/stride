import { useState } from 'react'
import { Code, Download, FileText, PanelRightOpen, Presentation } from 'lucide-react'
import { downloadArtifact, getArtifact } from '../../../lib/eveArtifactsApi'
import { saveBlob } from '../../../lib/fileDownloads'
import { codeFileName } from '../../../utils/codeFiles'

const KINDS = {
  document: { Icon: FileText, label: 'Document', format: 'docx' },
  code: { Icon: Code, label: 'Code', format: null },
  presentation: { Icon: Presentation, label: 'Presentation', format: 'pptx' },
}

/** A document, presentation or code file that Eve made, in the chat or in a list. */
export function ArtifactCard({ artifact, detail, onOpen, children }) {
  const [downloading, setDownloading] = useState(false)
  const { Icon, label, format } = KINDS[artifact.kind] ?? KINDS.document

  const handleDownload = async () => {
    setDownloading(true)
    try {
      if (format) {
        await downloadArtifact(artifact, format)
      } else {
        const full = artifact.content?.code != null ? artifact : await getArtifact(artifact.id)
        const code = full?.content?.code ?? ''
        saveBlob(
          new Blob([code], { type: 'text/plain;charset=utf-8' }),
          codeFileName(full.title || artifact.title, full?.content?.language),
        )
      }
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="eve-result-card">
      <Icon size={20} aria-hidden="true" />
      <span className="eve-result-card-text">
        <strong title={artifact.title}>{artifact.title}</strong>
        <small>{detail ? `${label} · ${detail}` : label}</small>
      </span>
      {children}
      <button
        type="button"
        className="icon-button"
        disabled={downloading}
        onClick={handleDownload}
        aria-label={`Download ${artifact.title}`}
        title={`Download ${artifact.title}`}
      >
        <Download size={14} aria-hidden="true" />
      </button>
      <button type="button" className="secondary-button" onClick={() => onOpen({ type: 'artifact', id: artifact.id, version: artifact.version })}>
        <PanelRightOpen size={14} aria-hidden="true" /> Open
      </button>
    </div>
  )
}
