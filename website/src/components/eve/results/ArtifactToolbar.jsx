import { Code, Download, History, Pencil, Play, Printer } from 'lucide-react'
import { downloadArtifact } from '../../../lib/eveArtifactsApi'
import { saveBlob } from '../../../lib/fileDownloads'
import { codeFileName } from '../../../utils/codeFiles'

const FORMATS = {
  document: [['docx', 'Word'], ['md', 'Markdown']],
  presentation: [['pptx', 'PowerPoint']],
}

function saveCode({ title, content }) {
  saveBlob(new Blob([content.code], { type: 'text/plain;charset=utf-8' }), codeFileName(title, content.language))
}

/** `attempt` runs an action and shows its error in the panel. */
export function ArtifactToolbar({ artifact, attempt, onPrint, onEdit, showsCode, onToggleCode, showsVersions, onToggleVersions }) {
  const isCode = artifact.kind === 'code'
  return (
    <>
      {FORMATS[artifact.kind]?.map(([format, label]) => (
        <button key={format} type="button" className="secondary-button" onClick={() => attempt(() => downloadArtifact(artifact, format))}>
          <Download size={14} aria-hidden="true" /> {label}
        </button>
      ))}
      {isCode ? (
        <button type="button" className="secondary-button" onClick={() => attempt(() => saveCode(artifact))}>
          <Download size={14} aria-hidden="true" /> Download
        </button>
      ) : (
        <button type="button" className="secondary-button" title="Opens the print dialog, where you can save a PDF" onClick={() => attempt(onPrint)}>
          <Printer size={14} aria-hidden="true" /> PDF
        </button>
      )}
      {artifact.preview_html && (
        <button type="button" className="secondary-button" onClick={onToggleCode}>
          {showsCode ? <><Play size={14} aria-hidden="true" /> Run</> : <><Code size={14} aria-hidden="true" /> Code</>}
        </button>
      )}
      <span className="eve-result-toolbar-end">
        {artifact.kind !== 'presentation' && (
          <button type="button" className="icon-button" onClick={onEdit} aria-label="Edit" title="Edit"><Pencil size={15} /></button>
        )}
        {artifact.previous_versions.length > 0 && (
          <button type="button" className="icon-button" onClick={onToggleVersions} aria-expanded={showsVersions} aria-label="Older versions" title="Older versions"><History size={15} /></button>
        )}
      </span>
    </>
  )
}
