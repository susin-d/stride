import { useState } from 'react'
import { Code, Download, ExternalLink, Monitor, RotateCw, Smartphone } from 'lucide-react'
import { ACTIVE_WORKSPACE_KEY } from '../../../lib/storageKeys'
import { downloadStudioProject } from '../../../lib/studioApi'
import { Alert, EmptyState, LoadingState } from '../../ui'
import { PanelFrame } from './PanelFrame'
import { useProjectPreview } from './useProjectPreview'

// Without "allow-same-origin": what Eve wrote runs apart from Stride and cannot read the user's session
const SANDBOX = 'allow-scripts allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox'

function Preview({ project, preview, files, loadCount, isPhone }) {
  if (!files.length) {
    return <EmptyState icon={Code} title="No files yet" description="The preview appears when Eve has written the first page." />
  }
  if (preview.needsBuild) {
    return (
      <EmptyState
        icon={Code}
        title="This app has to be built first"
        description={preview.canBuild
          ? 'Ask Eve to install the packages and build it. Then it appears here.'
          : 'This server does not run builds. Download the files and run "npm install" and "npm run dev" on your computer.'}
      />
    )
  }
  return (
    <iframe
      key={loadCount}
      className={`eve-project-frame ${isPhone ? 'is-phone' : ''}`}
      src={preview.url}
      title={`Preview of ${project.name}`}
      sandbox={SANDBOX}
      referrerPolicy="no-referrer"
    />
  )
}

/** A website or app that Eve builds: live preview, files and download. */
export function ProjectPanel({ id, change, onNavigate, onClose }) {
  const { project, preview, files, loadCount, error, setError, reload } = useProjectPreview(id, change)
  const [isPhone, setIsPhone] = useState(false)

  if (!project) {
    return (
      <PanelFrame title={error ? 'Not available' : 'Opening…'} onClose={onClose}>
        {error ? <Alert variant="error">{error}</Alert> : <LoadingState label="Opening" />}
      </PanelFrame>
    )
  }

  const openInWorkspace = () => {
    localStorage.setItem(ACTIVE_WORKSPACE_KEY, id)
    onNavigate('workspace')
  }
  const hasPreview = files.length > 0 && !preview.needsBuild

  return (
    <PanelFrame
      title={project.name}
      detail={project.stack || 'Website or app'}
      onClose={onClose}
      notice={error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
      toolbar={
        <>
          <button type="button" className="secondary-button" disabled={!files.length} onClick={() => downloadStudioProject(project).catch((downloadError) => setError(downloadError.message))}>
            <Download size={14} aria-hidden="true" /> ZIP
          </button>
          <button type="button" className="secondary-button" onClick={openInWorkspace}>
            <Code size={14} aria-hidden="true" /> Edit files
          </button>
          <span className="eve-result-toolbar-end">
            <button type="button" className="icon-button" onClick={() => setIsPhone(false)} aria-pressed={!isPhone} aria-label="Full width" title="Full width"><Monitor size={15} /></button>
            <button type="button" className="icon-button" onClick={() => setIsPhone(true)} aria-pressed={isPhone} aria-label="Phone width" title="Phone width"><Smartphone size={15} /></button>
            <button type="button" className="icon-button" onClick={reload} aria-label="Reload the preview" title="Reload"><RotateCw size={15} /></button>
            {hasPreview && <a className="icon-button" href={preview.url} target="_blank" rel="noopener noreferrer" aria-label="Open the preview in a new tab" title="Open in a new tab"><ExternalLink size={15} /></a>}
          </span>
        </>
      }
    >
      <Preview {...{ project, preview, files, loadCount, isPhone }} />
      {files.length > 0 && (
        <details className="eve-project-files">
          <summary>{files.length} {files.length === 1 ? 'file' : 'files'}</summary>
          <ul>{files.map((path) => <li key={path}><code>{path}</code></li>)}</ul>
        </details>
      )}
    </PanelFrame>
  )
}
