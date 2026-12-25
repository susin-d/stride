import { Globe, PanelRightOpen } from 'lucide-react'

/** A website or app that Eve wrote files for. */
export function ProjectCard({ project, onOpen }) {
  return (
    <div className="eve-result-card">
      <Globe size={20} aria-hidden="true" />
      <span className="eve-result-card-text">
        <strong title={project.name}>{project.name}</strong>
        <small>Website or app</small>
      </span>
      <button type="button" className="secondary-button" onClick={() => onOpen({ type: 'project', id: project.id })}>
        <PanelRightOpen size={14} aria-hidden="true" /> Open
      </button>
    </div>
  )
}
