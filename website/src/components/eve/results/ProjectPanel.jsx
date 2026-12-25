import { useState } from 'react'
import { Code, Download, ExternalLink, Globe, Hammer, Monitor, RotateCw, Smartphone } from 'lucide-react'
import { ACTIVE_WORKSPACE_KEY } from '../../../lib/storageKeys'
import { buildStudioProject, downloadStudioProject } from '../../../lib/studioApi'
import { downloadWorkspaceFile } from '../../../lib/workspaceFilesApi'
import { Alert, EmptyState, LoadingState } from '../../ui'
import { PanelFrame } from './PanelFrame'
import { PublishModal } from './PublishModal'
import { SandboxFrame } from './SandboxFrame'
import { useProjectPreview } from './useProjectPreview'

function Preview({ project, preview, files, loadCount, isPhone, isBuilding, onBuild }) {
  if (!files.length) {
    return <EmptyState icon={Code} title="No files yet" description="The preview appears when Eve has written the first page." />
  }
  if (preview.needsBuild) {
    return (
      <EmptyState
        icon={Code}
        title="This app has to be built first"
        description={preview.canBuild
          ? 'Build the project to render a live website preview right here.'
          : 'This server does not run builds. Download the files and run "npm install" and "npm run dev" on your computer.'}
        action={preview.canBuild && (
          <button type="button" className="primary-button" disabled={isBuilding} onClick={onBuild}>
            <Hammer size={14} aria-hidden="true" /> {isBuilding ? 'Building preview…' : 'Build & preview'}
          </button>
        )}
      />
    )
  }
  return <SandboxFrame key={loadCount} title={`Preview of ${project.name}`} src={preview.url} isPhone={isPhone} />
}

/** A website or app that Eve builds: live preview, publish to subdomain, files and download. */
export function ProjectPanel({ id, change, onNavigate, onClose }) {
  const { project, preview, files, loadCount, error, setError, reload } = useProjectPreview(id, change)
  const [isPhone, setIsPhone] = useState(false)
  const [isBuilding, setIsBuilding] = useState(false)
  const [publishOpen, setPublishOpen] = useState(false)

  const buildAndPreview = async () => {
    setIsBuilding(true)
    setError('')
    try {
      const result = await buildStudioProject(id)
      if (result?.exit_code && result.exit_code !== 0) {
        setError(result.stderr || result.stdout || 'Build failed.')
        return
      }
      await reload()
    } catch (buildError) {
      setError(buildError.message || 'Could not build preview.')
    } finally {
      setIsBuilding(false)
    }
  }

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
  const isPublished = Boolean(project.published_slug)

  return (
    <PanelFrame
      title={project.name}
      detail={project.stack || 'Website or app'}
      onClose={onClose}
      notice={error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
      toolbar={
        <>
          <button
            type="button"
            className={isPublished ? 'primary-button' : 'secondary-button'}
            disabled={!files.length}
            onClick={() => setPublishOpen(true)}
          >
            <Globe size={14} aria-hidden="true" /> {isPublished ? 'Published' : 'Publish'}
          </button>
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
      <Preview {...{ project, preview, files, loadCount, isPhone, isBuilding, onBuild: buildAndPreview }} />
      {files.length > 0 && (
        <details className="eve-project-files">
          <summary>{files.length} {files.length === 1 ? 'file' : 'files'}</summary>
          <ul>
            {files.map((path) => (
              <li key={path}>
                <code>{path}</code>
                <button
                  type="button"
                  className="icon-button"
                  onClick={() => downloadWorkspaceFile(path, id).catch((downloadError) => setError(downloadError.message))}
                  aria-label={`Download ${path}`}
                  title={`Download ${path}`}
                >
                  <Download size={13} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
      <PublishModal
        isOpen={publishOpen}
        onClose={() => setPublishOpen(false)}
        project={project}
        onPublished={() => reload()}
      />
    </PanelFrame>
  )
}
