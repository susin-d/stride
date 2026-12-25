/** Compact horizontal progress rows for active projects. */
export function ProjectsCard({ projects, onOpenProject, onCreateProject }) {
  if (!projects.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No projects yet.</p>
        {onCreateProject && (
          <button type="button" className="dashboard-empty-action" onClick={onCreateProject}>
            New project
          </button>
        )}
      </div>
    )
  }

  return (
    <ul className="project-bars dashboard-card-scroll">
      {projects.map((project, index) => {
        const progress = Math.min(100, Math.max(0, Number(project.progress) || 0))
        return (
          <li key={project.id}>
            <button
              type="button"
              style={{ '--progress': `${progress}%`, '--i': index }}
              title={`${project.name} (${progress}%)`}
              onClick={() => onOpenProject(project.id)}
            >
              <span className="project-bar-head">
                <strong>{project.name}</strong>
                <span>{progress}%</span>
              </span>
              <span className="project-bar-track" aria-hidden="true">
                <i className="project-bar-fill" />
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
