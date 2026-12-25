import { useState } from 'react'
import { Download, Globe, PanelRightOpen } from 'lucide-react'
import { downloadStudioProject } from '../../../lib/studioApi'

/** A website or app that Eve wrote files for. */
export function ProjectCard({ project, onOpen }) {
  const [downloading, setDownloading] = useState(false)

  const handleDownload = async () => {
    setDownloading(true)
    try {
      await downloadStudioProject(project)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="eve-result-card">
      <Globe size={20} aria-hidden="true" />
      <span className="eve-result-card-text">
        <strong title={project.name}>{project.name}</strong>
        <small>Website or app</small>
      </span>
      <button
        type="button"
        className="icon-button"
        disabled={downloading}
        onClick={handleDownload}
        aria-label={`Download ${project.name} as ZIP`}
        title="Download ZIP"
      >
        <Download size={14} aria-hidden="true" />
      </button>
      <button type="button" className="secondary-button" onClick={() => onOpen({ type: 'project', id: project.id })}>
        <PanelRightOpen size={14} aria-hidden="true" /> Open
      </button>
    </div>
  )
}
